"""Codex Pet 包解析与帧缓存。"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .i18n import tr
from .logs import get_logger

logger = get_logger("package")

from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QImage, QPixmap

from . import builtin
from .animations import (
    CELL_HEIGHT,
    CELL_WIDTH,
    COLUMNS,
    DEFAULT_STATE,
    AnimSpec,
    specs_for_version,
)

SHEET_NAMES = ("spritesheet.webp", "spritesheet.png", "spritesheet.gif", "sheet.webp", "sheet.png")
MANIFEST_NAME = "pet.json"
#: 清单文件的候选名，读取时第一个存在的生效（写回也写到那个文件）
MANIFEST_NAMES = (MANIFEST_NAME, "pet.jsonc", "manifest.json")

BUILTIN_PET_ID = "__builtin__"

ALPHA_THRESHOLD = 8


def frame_is_blank(pixmap: QPixmap) -> bool:
    """像素里是否一个可见点都没有（用于检测空行 / 空图集）。"""
    if pixmap is None or pixmap.isNull():
        return True
    image = pixmap.toImage()
    if image.isNull():
        return True
    step = max(1, min(image.width(), image.height()) // 24)
    for y in range(0, image.height(), step):
        for x in range(0, image.width(), step):
            if image.pixelColor(x, y).alpha() > ALPHA_THRESHOLD:
                return False
    return True


class PetError(Exception):
    """宠物包无法加载。"""


@dataclass
class PetMeta:
    """宠物元信息，来自 ``pet.json`` 或目录推断。"""

    id: str
    name: str
    description: str = ""
    author: str = ""
    version: int = 1
    folder: Path | None = None
    sheet: Path | None = None
    builtin: bool = False

    @property
    def short_description(self) -> str:
        return self.description.strip() or tr("还没有填写介绍")

    @property
    def version_label(self) -> str:
        return tr("内置") if self.builtin else f"v{self.version}"


def read_manifest(folder: Path) -> dict:
    """读取 ``pet.json``，兼容带 BOM 的文件。"""
    for name in MANIFEST_NAMES:
        path = folder / name
        if not path.is_file():
            continue
        try:
            raw = path.read_text(encoding="utf-8-sig")
            data = json.loads(raw)
        except (OSError, ValueError) as exc:
            logger.warning("读取 %s 失败：%s", path, exc, exc_info=exc)
            raise PetError(tr("无法读取 {file}：{error}", file=path.name, error=exc)) from exc
        if not isinstance(data, dict):
            raise PetError(tr("{file} 格式不正确", file=path.name))
        return data
    return {}


def manifest_path(folder: Path) -> Path:
    """宠物目录里要写回的清单文件：优先已有的那个，没有就用 ``pet.json``。"""
    folder = Path(folder)
    for name in MANIFEST_NAMES:
        candidate = folder / name
        if candidate.is_file():
            return candidate
    return folder / MANIFEST_NAME


def write_manifest_meta(folder: Path, *, name: str, description: str) -> Path:
    """把编辑后的名称 / 介绍写回宠物的清单文件，保留其他字段（原子写）。

    名称写进 ``displayName``（清单里原本就有 ``name`` 时一并更新，避免两个键
    不一致）；介绍写进 ``description``。返回实际写入的文件路径。
    """
    folder = Path(folder)
    path = manifest_path(folder)
    data: dict = {}
    if path.is_file():
        try:
            raw = path.read_text(encoding="utf-8-sig")
            parsed = json.loads(raw)
        except (OSError, ValueError) as exc:
            logger.warning("读取 %s 失败：%s", path, exc, exc_info=exc)
            raise PetError(
                tr("无法读取 {file}：{error}", file=path.name, error=exc)
            ) from exc
        if not isinstance(parsed, dict):
            raise PetError(tr("{file} 格式不正确", file=path.name))
        data = parsed
    data["displayName"] = name
    if "name" in data:
        data["name"] = name
    data["description"] = description
    tmp = path.with_name(f".{path.name}.tmp")
    try:
        tmp.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        tmp.replace(path)
    except OSError as exc:
        logger.warning("写入 %s 失败：%s", path, exc, exc_info=exc)
        try:
            tmp.unlink(missing_ok=True)
        except OSError as cleanup_exc:
            logger.debug("清理临时文件失败 %s：%s", tmp, cleanup_exc)
        raise PetError(tr("写入宠物目录失败：{error}", error=exc)) from exc
    return path


def find_sheet(folder: Path, manifest: dict) -> Path | None:
    declared = manifest.get("spritesheetPath") or manifest.get("spritesheet")
    if isinstance(declared, str) and declared:
        candidate = (folder / declared).resolve()
        if candidate.is_file():
            return candidate
    for name in SHEET_NAMES:
        candidate = folder / name
        if candidate.is_file():
            return candidate
    for pattern in ("*.webp", "*.png"):
        for candidate in sorted(folder.glob(pattern)):
            if "preview" in candidate.name.lower() or "source" in candidate.name.lower():
                continue
            return candidate
    return None


def build_meta(folder: Path) -> PetMeta:
    """从目录构造元信息（不加载精灵图）。"""
    manifest = read_manifest(folder)
    sheet = find_sheet(folder, manifest)
    sheet_name = sheet.name if sheet else ""
    raw_version = manifest.get("spriteVersionNumber") or manifest.get("spriteVersion") or 1
    try:
        version = int(raw_version)
    except (TypeError, ValueError) as exc:
        logger.warning("忽略非法的 spriteVersionNumber=%r（%s）", raw_version, exc)
        version = 1
    if version < 1:
        version = 1
    if "v2" in sheet_name.lower():
        version = max(version, 2)
    return PetMeta(
        id=str(manifest.get("id") or folder.name),
        name=str(manifest.get("displayName") or manifest.get("name") or folder.name),
        description=str(manifest.get("description") or ""),
        author=str(manifest.get("author") or ""),
        version=version,
        folder=folder,
        sheet=sheet,
    )


def builtin_meta() -> PetMeta:
    return PetMeta(
        id=BUILTIN_PET_ID,
        name="小团子",
        description="内置的备用宠物：一个会呼吸、会挥手的小团子。\n安装好 Codex Pet 之后可以在设置里切换。",
        author="Desktop Pet",
        version=1,
        builtin=True,
    )


class PetPackage:
    """一只可播放的宠物。``frame()`` 返回未缩放的 192x208 像素帧。"""
    def __init__(self, meta: PetMeta, specs: dict[str, AnimSpec]):
        self.meta = meta
        self.specs = specs
        self._cache: dict[str, list[QPixmap]] = {}
        self._blank_cache: dict[str, bool] = {}

    # -- 查询 ---------------------------------------------------------
    @property
    def state_names(self) -> list[str]:
        return list(self.specs)

    def has_state(self, state: str) -> bool:
        return state in self.specs

    def spec(self, state: str) -> AnimSpec:
        return self.specs.get(state) or self.specs[DEFAULT_STATE]

    def frames(self, state: str) -> list[QPixmap]:
        spec = self.spec(state)
        key = spec.name
        if key not in self._cache:
            self._cache[key] = [self._render(spec, i) for i in range(spec.frames)]
        return self._cache[key]

    def frame(self, state: str, index: int) -> QPixmap:
        frames = self.frames(state)
        return frames[index % len(frames)]

    # -- 可见性检查 ---------------------------------------------------
    def is_blank(self, state: str) -> bool:
        """该状态的首帧是否完全没有可见像素。

        有些图集的某些行是空的（或者精灵图裁切位置不对），直接播放会让
        桌面上「什么也看不见」，所以切换宠物前先检查一下。
        """
        if state not in self._blank_cache:
            self._blank_cache[state] = frame_is_blank(self.frame(state, 0))
        return self._blank_cache[state]

    def first_visible_state(self) -> str | None:
        """第一个有可见画面的状态；整张图都是空的则返回 None。"""
        if DEFAULT_STATE in self.specs and not self.is_blank(DEFAULT_STATE):
            return DEFAULT_STATE
        for state in self.specs:
            if not self.is_blank(state):
                return state
        return None

    def thumbnail(self, height: int = 48) -> QPixmap:
        """取 idle 首帧作为缩略图/托盘图标。"""
        pix = self.frame(DEFAULT_STATE, 0)
        scaled = pix.scaled(
            QSize(height * CELL_WIDTH // CELL_HEIGHT, height),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        return scaled

    def _render(self, spec: AnimSpec, index: int) -> QPixmap:  # pragma: no cover - 抽象
        raise NotImplementedError


class AtlasPackage(PetPackage):
    """从 Codex Pet 精灵图集加载的宠物。"""

    def __init__(self, meta: PetMeta, image: QImage, rows: int, cell: tuple[int, int]):
        self.image = image
        self._cell_w, self._cell_h = cell
        super().__init__(meta, specs_for_version(meta.version, rows))

    @classmethod
    def load(cls, meta: PetMeta) -> "AtlasPackage":
        if meta.sheet is None or not meta.sheet.is_file():
            raise PetError(tr("找不到 spritesheet.webp / spritesheet.png"))
        image = QImage(str(meta.sheet))
        if image.isNull():
            raise PetError(tr("无法解码精灵图：{file}", file=meta.sheet.name))
        cell_w = image.width() // COLUMNS
        if cell_w < 8:
            raise PetError(tr("精灵图宽度异常：{width}px", width=image.width()))
        cell_h = max(8, round(cell_w * CELL_HEIGHT / CELL_WIDTH))
        rows = image.height() // cell_h
        if rows < 1:
            raise PetError(tr("精灵图高度异常：{height}px", height=image.height()))
        meta.version = max(meta.version, 2 if rows >= 11 else 1)
        return cls(meta, image, rows, (cell_w, cell_h))

    def _render(self, spec: AnimSpec, index: int) -> QPixmap:
        rect = QRect(index * self._cell_w, spec.row * self._cell_h, self._cell_w, self._cell_h)
        return QPixmap.fromImage(self.image.copy(rect))


class BuiltinPackage(PetPackage):
    """程序化生成的内置宠物。"""

    def __init__(self, meta: PetMeta):
        super().__init__(meta, specs_for_version(1))

    def _render(self, spec: AnimSpec, index: int) -> QPixmap:
        return QPixmap.fromImage(builtin.render_frame(spec.name, index, spec.frames))


def load_package(meta: PetMeta) -> PetPackage:
    if meta.builtin:
        return BuiltinPackage(meta)
    return AtlasPackage.load(meta)


@dataclass
class PetEntry:
    """宠物列表中的一项，精灵图按需加载。"""

    meta: PetMeta
    _package: PetPackage | None = field(default=None, repr=False)
    _error: str = ""
    _thumb: QPixmap | None = field(default=None, repr=False)

    @property
    def id(self) -> str:
        return self.meta.id

    @property
    def name(self) -> str:
        return self.meta.name

    @property
    def error(self) -> str:
        return self._error

    def package(self) -> PetPackage | None:
        if self._package is None and not self._error:
            try:
                self._package = load_package(self.meta)
            except PetError as exc:
                logger.warning("宠物「%s」加载失败：%s", self.meta.id, exc, exc_info=exc)
                self._error = str(exc)
            except Exception as exc:  # noqa: BLE001 - 第三方资源不可信
                logger.exception("宠物「%s」加载时出现意外错误", self.meta.id)
                self._error = f"加载失败：{exc}"
        return self._package

    def thumbnail(self, height: int = 48) -> QPixmap | None:
        if self._thumb is None:
            package = self.package()
            if package is None:
                return None
            self._thumb = package.thumbnail(height)
        return self._thumb

    def dispose(self) -> None:
        self._package = None
