"""扫描本机的 Codex Pet 资源目录。"""

from __future__ import annotations

import hashlib
import os
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

from .i18n import tr
from .config import pets_dir
from .importers import import_from_url as download_remote_pet
from .logs import get_logger
from .package import (
    MANIFEST_NAME,
    PetEntry,
    PetError,
    build_meta,
    builtin_meta,
    find_sheet,
    write_manifest_meta,
)
from .petzip import pack_pet, safe_folder_name, unpack_pet

logger = get_logger("library")

#: 精灵图哈希缓存：path -> ((size, mtime), digest)，导入时不必反复重算所有宠物
_DIGESTS: dict[Path, tuple[tuple[int, int], str]] = {}


def _file_digest(path: Path) -> str | None:
    """文件内容 sha256（带 mtime / 大小缓存），读不到时返回 None。"""
    path = Path(path)
    try:
        stat = path.stat()
    except OSError as exc:
        logger.warning("读取精灵图失败：%s（%s）", path, exc, exc_info=exc)
        return None
    stamp = (stat.st_size, int(stat.st_mtime))
    cached = _DIGESTS.get(path)
    if cached is not None and cached[0] == stamp:
        return cached[1]
    digest = hashlib.sha256()
    try:
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1 << 20), b""):
                digest.update(chunk)
    except OSError as exc:
        logger.warning("读取精灵图失败：%s（%s）", path, exc, exc_info=exc)
        return None
    value = digest.hexdigest()
    _DIGESTS[path] = (stamp, value)
    return value


def pet_digest(folder: Path) -> str | None:
    """宠物内容指纹（精灵图的 sha256），用来判断两次导入的是不是同一只。"""
    try:
        meta = build_meta(Path(folder))
    except PetError as exc:
        logger.debug("计算指纹时跳过 %s：%s", folder, exc, exc_info=exc)
        return None
    if meta.sheet is None:
        return None
    return _file_digest(Path(meta.sheet).resolve())


def codex_home() -> Path:
    env = os.environ.get("CODEX_HOME")
    if env:
        return Path(env).expanduser()
    return Path.home() / ".codex"


@dataclass(frozen=True)
class ImportOutcome:
    """一次导入的结果：``action`` 为 added / updated / existing。"""

    entry: PetEntry
    action: str

    @property
    def created(self) -> bool:
        return self.action == "added"

    @property
    def message(self) -> str:
        where = f"\n{self.entry.meta.folder}" if self.entry.meta.folder else ""
        if self.action == "existing":
            return tr("「{name}」已经在宠物库里了，没有重复导入。{where}", name=self.entry.name, where=where)
        if self.action == "updated":
            return tr("已更新「{name}」。{where}", name=self.entry.name, where=where)
        return tr("已导入「{name}」。{where}", name=self.entry.name, where=where)


@dataclass(frozen=True)
class SearchRoot:
    path: Path
    label: str


def default_roots(extra_dirs: tuple[Path, ...] = ()) -> list[SearchRoot]:
    """按优先级返回宠物搜索目录。"""
    roots = [
        SearchRoot(pets_dir(), tr("已导入")),
        SearchRoot(codex_home() / "pets", "Codex"),
        SearchRoot(Path.home() / ".petdex" / "pets", "Petdex"),
        SearchRoot(Path(__file__).resolve().parent.parent / "pets", tr("随程序附带")),
    ]
    roots.extend(SearchRoot(Path(p), tr("自定义目录")) for p in extra_dirs)
    return roots


class PetLibrary:
    """收集所有可用宠物，按目录去重。"""

    def __init__(self, extra_dirs: tuple[Path, ...] = ()):
        self.extra_dirs = tuple(Path(p).expanduser() for p in extra_dirs)
        self._entries: list[PetEntry] = []
        self.builtin = PetEntry(builtin_meta())
        #: 最近一次导入的结果（``ImportOutcome``），界面用它决定提示文案
        self.last_import: ImportOutcome | None = None

    # -- 扫描 ---------------------------------------------------------
    def scan(self) -> list[PetEntry]:
        """按根目录优先级扫描，同一个路径 / 同一只宠物（id）只保留第一份。"""
        seen: set[Path] = set()
        seen_ids: set[str] = set()
        entries: list[PetEntry] = []
        for root in default_roots(self.extra_dirs):
            if not root.path.is_dir():
                continue
            for child in sorted(root.path.iterdir(), key=lambda p: p.name.lower()):
                if not child.is_dir():
                    continue
                try:
                    key = child.resolve()
                except OSError as exc:
                    logger.debug("解析路径失败，退回原始路径 %s：%s", child, exc)
                    key = child
                if key in seen:
                    continue
                if not (child / MANIFEST_NAME).is_file() and find_sheet(child, {}) is None:
                    continue
                seen.add(key)
                try:
                    meta = build_meta(child)
                except PetError as exc:
                    logger.warning("跳过无法识别的宠物目录 %s：%s", child, exc, exc_info=exc)
                    continue
                if meta.id in seen_ids:
                    logger.debug("「%s」已在更靠前的目录里，跳过 %s", meta.id, child)
                    continue
                seen_ids.add(meta.id)
                entries.append(PetEntry(meta))
        entries.sort(key=lambda e: e.name.lower())
        self._entries = entries
        return entries

    def refresh(self) -> list[PetEntry]:
        """重新扫描（设置页刷新按钮）。"""
        return self.scan()

    @property
    def entries(self) -> list[PetEntry]:
        return self._entries

    def all_entries(self) -> list[PetEntry]:
        """内置宠物 + 已安装宠物。"""
        return [self.builtin] + self._entries

    def find_duplicate(self, source: Path) -> PetEntry | None:
        """库里是否已有内容完全相同的宠物（按精灵图哈希判断）。"""
        digest = pet_digest(source)
        if digest is None:
            return None
        for entry in self._entries:
            folder = entry.meta.folder
            if folder is None:
                continue
            if pet_digest(folder) == digest:
                return entry
        return None

    def get(self, pet_id: str) -> PetEntry | None:
        for entry in self.all_entries():
            if entry.id == pet_id:
                return entry
        return None

    def resolve(self, pet_id: str) -> PetEntry:
        """找不到指定宠物时回退到第一只可用宠物。"""
        entry = self.get(pet_id)
        if entry is not None:
            return entry
        for candidate in self.all_entries():
            if candidate is self.builtin:
                continue
            return candidate
        return self.builtin

    # -- 导入 ---------------------------------------------------------
    def import_folder(self, source: Path, dest_root: Path) -> PetEntry:
        """把外部宠物目录复制进本地宠物库。

        去重策略：

        * 库里已有内容相同的宠物（精灵图哈希一致）→ **不复制**，直接返回已有条目；
        * 目标目录已存在但内容不同 → 同一只宠物（manifest id 相同）就覆盖更新，
          否则报错让人改名，避免顶掉别的宠物。
        """
        source = Path(source)
        if not source.is_dir():
            raise PetError(tr("请选择一个宠物目录"))
        if find_sheet(source, {}) is None:
            raise PetError(tr("该目录下没有 spritesheet.webp / spritesheet.png"))
        existing = self.find_duplicate(source)
        if existing is not None:
            return self._finish(existing, "existing")

        dest_root = Path(dest_root).expanduser()
        dest_root.mkdir(parents=True, exist_ok=True)
        # 落到「宠物 id」命名的目录：同一只宠物永远进同一个文件夹，去重更可靠
        dest = dest_root / safe_folder_name(build_meta(source).id)
        action = "added"
        if dest.exists():
            if not self._same_pet(source, dest):
                raise PetError(
                    tr("「{folder}」已经存在且是另一只宠物，请改名后再导入", folder=dest.name)
                )
            shutil.rmtree(dest)
            action = "updated"
        shutil.copytree(source, dest)
        self.add_search_root(dest_root)
        self.scan()
        entry = self.get(build_meta(dest).id)
        if entry is None:
            raise PetError(tr("导入后未能识别该宠物"))
        return self._finish(entry, action)

    def download_pet(self, url: str, dest_root: Path | None = None) -> Path:
        """把链接里的宠物下载到本地宠物库，返回宠物目录。

        支持的站点由 :mod:`pet.importers` 的插件注册表决定（petscodex.com /
        codex-pets.net / codexpets.org / petdex.dev）。只做网络 + 文件操作
        （不创建 ``QPixmap``），所以可以在后台线程里调用；下载完成后需要在
        主线程调用 :meth:`register_download` 才会真正生效。
        """
        target = Path(dest_root or pets_dir()).expanduser()
        target.mkdir(parents=True, exist_ok=True)
        folder = download_remote_pet(url, target)
        self.add_search_root(target)
        return folder

    def register_download(self, folder: Path) -> PetEntry:
        """主线程完成下载后的登记：先去重，再校验可见性。

        下载目标和库里某只宠物内容完全一致时，会删掉这份刚下载的副本，
        直接复用已有的那只——同一个链接点两次不会多出一份。
        """
        folder = Path(folder)
        existing = self.find_duplicate(folder)
        if existing is not None:
            folder_key = self._key(folder)
            keep = self._key(existing.meta.folder) if existing.meta.folder else None
            if keep != folder_key:
                logger.info("下载的宠物与「%s」内容相同，删除副本 %s", existing.name, folder)
                shutil.rmtree(folder, ignore_errors=True)
            return self._finish(existing, "existing")
        had = any(
            entry.meta.folder is not None and self._key(entry.meta.folder) == self._key(folder)
            for entry in self._entries
        )
        entry = self.register_folder(folder)
        return self._finish(entry, "updated" if had else "added")

    def register_folder(self, folder: Path) -> PetEntry:
        """扫描并校验刚导入的目录（必须在主线程调用，会加载 QPixmap）。"""
        folder = Path(folder)
        self.scan()
        entry = self.get(build_meta(folder).id)
        if entry is None:
            raise PetError(tr("导入后未能识别该宠物"))
        package = entry.package()
        if package is None or package.first_visible_state() is None:
            raise PetError(tr("「{name}」的精灵图里没有可见画面，请换一只", name=entry.name))
        return entry

    def import_from_url(self, url: str, dest_root: Path | None = None) -> PetEntry:
        """从链接导入宠物并返回条目（同步，会阻塞主线程）。"""
        return self.register_download(self.download_pet(url, dest_root))

    # -- zip 导入 / 导出 ----------------------------------------------
    def import_zip(self, zip_path: Path, dest_root: Path | None = None) -> PetEntry:
        """解包一个宠物 .zip 到宠物库并返回条目。

        先解到同级的临时目录里做去重：内容已经在库里就直接丢掉解包结果；
        否则按 ``pet.json`` 的 id 落到 ``<宠物库>/<id>``（同名目录会被替换，
        方便“改一版重新导入”），最后过 :meth:`register_folder` 的可见性校验。
        """
        target = Path(dest_root or pets_dir()).expanduser()
        target.mkdir(parents=True, exist_ok=True)
        staging = Path(tempfile.mkdtemp(prefix=".incoming-", dir=target))
        try:
            folder = unpack_pet(Path(zip_path), staging)
            existing = self.find_duplicate(folder)
            if existing is not None:
                return self._finish(existing, "existing")
            final = target / folder.name
            action = "updated" if final.exists() else "added"
            if final.exists():
                shutil.rmtree(final)
            shutil.move(str(folder), str(final))
        finally:
            shutil.rmtree(staging, ignore_errors=True)
        self.add_search_root(target)
        entry = self.register_folder(final)
        return self._finish(entry, action)

    def export_pet(self, entry: PetEntry, target: Path) -> Path:
        """把已安装的宠物导出成 .zip，返回 zip 路径。"""
        folder = entry.meta.folder
        if entry.meta.builtin or folder is None:
            raise PetError(tr("内置宠物没有文件夹，无法导出"))
        return pack_pet(Path(folder), Path(target))

    def update_pet_meta(self, pet_id: str, name: str, description: str) -> PetEntry:
        """把编辑后的名称 / 介绍写回宠物目录里的清单，并更新内存里的条目。

        只改显示名与介绍，清单里的其他字段（id / author / spritesheetPath /
        spriteVersionNumber 与站点附带字段）原样保留。内置宠物没有文件可写。
        """
        entry = self.get(pet_id)
        if entry is None:
            raise PetError(tr("找不到这只宠物"))
        if entry.meta.builtin or entry.meta.folder is None:
            raise PetError(tr("内置宠物没有 pet.json，无法修改名称与介绍"))
        clean_name = name.strip()
        if not clean_name:
            raise PetError(tr("宠物名称不能为空"))
        clean_desc = description.strip()
        folder = Path(entry.meta.folder)
        path = write_manifest_meta(folder, name=clean_name, description=clean_desc)
        entry.meta.name = clean_name
        entry.meta.description = clean_desc
        if entry._package is not None:
            entry._package.meta = entry.meta
        logger.info("更新宠物信息：%s → %s", entry.id, path)
        return entry

    # -- 内部 ---------------------------------------------------------
    def _finish(self, entry: PetEntry, action: str) -> PetEntry:
        self.last_import = ImportOutcome(entry, action)
        logger.info(
            "导入宠物：%s（%s）→ %s", entry.id, action, entry.meta.folder
        )
        return entry

    @staticmethod
    def _key(folder: Path) -> Path:
        try:
            return Path(folder).resolve()
        except OSError as exc:
            logger.debug("解析路径失败，退回原始路径 %s：%s", folder, exc)
            return Path(folder)

    @staticmethod
    def _same_pet(a: Path, b: Path) -> bool:
        """两个目录是不是同一只宠物（manifest id 相同）。"""
        try:
            return build_meta(Path(a)).id == build_meta(Path(b)).id
        except PetError as exc:
            logger.debug("比较宠物 id 失败（%s / %s）：%s", a, b, exc)
            return False

    def add_search_root(self, path: Path) -> None:
        """把目录加入本次会话的扫描范围（导入到自定义目录后仍然可见）。"""
        path = Path(path).expanduser()
        if path not in self.extra_dirs:
            self.extra_dirs = self.extra_dirs + (path,)
