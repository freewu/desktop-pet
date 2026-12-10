"""扫描本机的 Codex Pet 资源目录。"""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path

from .config import pets_dir
from .importers import import_from_url as download_remote_pet
from .package import (
    MANIFEST_NAME,
    PetEntry,
    PetError,
    build_meta,
    builtin_meta,
    find_sheet,
)
from .petzip import pack_pet, unpack_pet


def codex_home() -> Path:
    env = os.environ.get("CODEX_HOME")
    if env:
        return Path(env).expanduser()
    return Path.home() / ".codex"


@dataclass(frozen=True)
class SearchRoot:
    path: Path
    label: str


def default_roots(extra_dirs: tuple[Path, ...] = ()) -> list[SearchRoot]:
    """按优先级返回宠物搜索目录。"""
    roots = [
        SearchRoot(pets_dir(), "已导入"),
        SearchRoot(codex_home() / "pets", "Codex"),
        SearchRoot(Path.home() / ".petdex" / "pets", "Petdex"),
        SearchRoot(Path(__file__).resolve().parent.parent / "pets", "随程序附带"),
    ]
    roots.extend(SearchRoot(Path(p), "自定义目录") for p in extra_dirs)
    return roots


class PetLibrary:
    """收集所有可用宠物，按目录去重。"""

    def __init__(self, extra_dirs: tuple[Path, ...] = ()):
        self.extra_dirs = tuple(Path(p).expanduser() for p in extra_dirs)
        self._entries: list[PetEntry] = []
        self.builtin = PetEntry(builtin_meta())

    # -- 扫描 ---------------------------------------------------------
    def scan(self) -> list[PetEntry]:
        seen: set[Path] = set()
        entries: list[PetEntry] = []
        for root in default_roots(self.extra_dirs):
            if not root.path.is_dir():
                continue
            for child in sorted(root.path.iterdir(), key=lambda p: p.name.lower()):
                if not child.is_dir():
                    continue
                try:
                    key = child.resolve()
                except OSError:
                    key = child
                if key in seen:
                    continue
                if not (child / MANIFEST_NAME).is_file() and find_sheet(child, {}) is None:
                    continue
                seen.add(key)
                try:
                    meta = build_meta(child)
                except PetError:
                    continue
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
        """把外部宠物目录复制进本地宠物库。"""
        source = Path(source)
        if not source.is_dir():
            raise PetError("请选择一个宠物目录")
        if find_sheet(source, {}) is None:
            raise PetError("该目录下没有 spritesheet.webp / spritesheet.png")
        dest_root = Path(dest_root).expanduser()
        dest_root.mkdir(parents=True, exist_ok=True)
        dest = dest_root / source.name
        if dest.exists():
            raise PetError(f"“{source.name}” 已经存在")
        shutil.copytree(source, dest)
        self.add_search_root(dest_root)
        self.scan()
        entry = self.get(build_meta(dest).id)
        if entry is None:
            raise PetError("导入后未能识别该宠物")
        return entry

    def download_pet(self, url: str, dest_root: Path | None = None) -> Path:
        """把链接里的宠物下载到本地宠物库，返回宠物目录。

        支持的站点由 :mod:`pet.importers` 的插件注册表决定（petscodex.com /
        codex-pets.net / codexpets.org）。只做网络 + 文件操作（不创建
        ``QPixmap``），所以可以在后台线程里调用；下载完成后需要在主线程调用
        :meth:`register_folder` 才会真正生效。
        """
        target = Path(dest_root or pets_dir()).expanduser()
        target.mkdir(parents=True, exist_ok=True)
        folder = download_remote_pet(url, target)
        self.add_search_root(target)
        return folder

    def register_folder(self, folder: Path) -> PetEntry:
        """扫描并校验刚导入的目录（必须在主线程调用，会加载 QPixmap）。"""
        folder = Path(folder)
        self.scan()
        entry = self.get(build_meta(folder).id)
        if entry is None:
            raise PetError("导入后未能识别该宠物")
        package = entry.package()
        if package is None or package.first_visible_state() is None:
            raise PetError(f"「{entry.name}」的精灵图里没有可见画面，请换一只")
        return entry

    def import_from_url(self, url: str, dest_root: Path | None = None) -> PetEntry:
        """从链接导入宠物并返回条目（同步，会阻塞主线程）。"""
        return self.register_folder(self.download_pet(url, dest_root))

    # -- zip 导入 / 导出 ----------------------------------------------
    def import_zip(self, zip_path: Path, dest_root: Path | None = None) -> PetEntry:
        """解包一个宠物 .zip 到宠物库并返回条目。

        同名目录已存在时会被覆盖（方便“改一版重新导入”）；解包后依然要过
        :meth:`register_folder` 的可见性校验。
        """
        target = Path(dest_root or pets_dir()).expanduser()
        target.mkdir(parents=True, exist_ok=True)
        folder = unpack_pet(Path(zip_path), target)
        self.add_search_root(target)
        return self.register_folder(folder)

    def export_pet(self, entry: PetEntry, target: Path) -> Path:
        """把已安装的宠物导出成 .zip，返回 zip 路径。"""
        folder = entry.meta.folder
        if entry.meta.builtin or folder is None:
            raise PetError("内置宠物没有文件夹，无法导出")
        return pack_pet(Path(folder), Path(target))

    def add_search_root(self, path: Path) -> None:
        """把目录加入本次会话的扫描范围（导入到自定义目录后仍然可见）。"""
        path = Path(path).expanduser()
        if path not in self.extra_dirs:
            self.extra_dirs = self.extra_dirs + (path,)
