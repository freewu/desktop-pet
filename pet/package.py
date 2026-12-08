"""Codex Pet 包解析与帧缓存。"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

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

BUILTIN_PET_ID = "__builtin__"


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
        return self.description.strip() or "还没有填写介绍"

    @property
    def version_label(self) -> str:
        return "内置" if self.builtin else f"v{self.version}"


def read_manifest(folder: Path) -> dict:
    """读取 ``pet.json``，兼容带 BOM 的文件。"""
    for name in (MANIFEST_NAME, "pet.jsonc", "manifest.json"):
        path = folder / name
        if not path.is_file():
            continue
        try:
            raw = path.read_text(encoding="utf-8-sig")
            data = json.loads(raw)
        except (OSError, ValueError) as exc:
            raise PetError(f"无法读取 {path.name}: {exc}") from exc
        if not isinstance(data, dict):
            raise PetError(f"{path.name} 格式不正确")
        return data
    return {}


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
    except (TypeError, ValueError):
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
            raise PetError("找不到 spritesheet.webp / spritesheet.png")
        image = QImage(str(meta.sheet))
        if image.isNull():
            raise PetError(f"无法解码精灵图：{meta.sheet.name}")
        cell_w = image.width() // COLUMNS
        if cell_w < 8:
            raise PetError(f"精灵图宽度异常：{image.width()}px")
        cell_h = max(8, round(cell_w * CELL_HEIGHT / CELL_WIDTH))
        rows = image.height() // cell_h
        if rows < 1:
            raise PetError(f"精灵图高度异常：{image.height()}px")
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
                self._error = str(exc)
            except Exception as exc:  # noqa: BLE001 - 第三方资源不可信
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
