"""宠物包的 .zip 打包 / 解包（导入导出用，纯文件操作）。"""

from __future__ import annotations

import json
import re
import shutil
import zipfile
from pathlib import Path, PurePosixPath

from .i18n import tr
from .logs import get_logger
from .package import MANIFEST_NAME, PetError

logger = get_logger("petzip")

#: 打包时忽略的文件 / 目录（版本库与系统垃圾）。
IGNORED_NAMES = frozenset(
    {
        "__pycache__",
        ".git",
        ".gitignore",
        ".DS_Store",
        "Thumbs.db",
        "desktop.ini",
    }
)

#: 解包的大小上限：单包 64 MB、展开后不超过 128 MB、条目不超过 64 个。
MAX_ZIP_BYTES = 64 * 1024 * 1024
MAX_UNPACKED_BYTES = 128 * 1024 * 1024
MAX_MEMBERS = 64

#: 目录名只保留这些字符（与宠物 id / slug 一致）。
_SLUG_SAFE_RE = re.compile(r"[^a-z0-9-]+")

#: 退一步用目录原名（保留中文），只去掉文件系统不允许的字符。
_ILLEGAL_FS_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def _iter_pet_files(folder: Path) -> list[Path]:
    """宠物目录里要打进 zip 的文件（只取根目录下的文件）。"""
    files: list[Path] = []
    for path in sorted(folder.iterdir(), key=lambda item: item.name.lower()):
        if not path.is_file():
            continue
        if path.name in IGNORED_NAMES or path.name.startswith("."):
            continue
        files.append(path)
    return files


def pack_pet(folder: Path, target: Path) -> Path:
    """把宠物目录打成 ``target``，返回 zip 路径。

    只打包目录根下的文件（``pet.json`` + 精灵图），跳过缓存 / 系统垃圾；
    没有 ``pet.json`` 或没有精灵图时抛 :class:`PetError`。
    """
    folder = Path(folder).expanduser()
    target = Path(target).expanduser()
    if not folder.is_dir():
        raise PetError(tr("这只宠物没有对应的文件夹，无法导出（内置宠物无法导出）"))
    files = _iter_pet_files(folder)
    names = {path.name.lower() for path in files}
    if MANIFEST_NAME not in names:
        raise PetError(tr("「{folder}」缺少 pet.json，无法导出", folder=folder.name))
    if not any(path.suffix.lower() in {".webp", ".png", ".gif"} for path in files):
        raise PetError(tr("「{folder}」里没有精灵图，无法导出", folder=folder.name))
    if target.suffix.lower() != ".zip":
        target = target.with_suffix(".zip")
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
            for path in files:
                archive.write(path, arcname=path.name)
    except OSError as exc:
        logger.warning("写 zip 失败：%s（%s）", target, exc, exc_info=exc)
        raise PetError(tr("写 zip 失败：{error}", error=exc)) from exc
    return target


def _members(archive: zipfile.ZipFile) -> list[tuple[PurePosixPath, zipfile.ZipInfo]]:
    """过滤后的成员列表（去掉目录、macOS 资源叉与隐藏文件）。"""
    result: list[tuple[PurePosixPath, zipfile.ZipInfo]] = []
    for info in archive.infolist():
        if info.is_dir():
            continue
        pure = PurePosixPath(info.filename.replace("\\", "/"))
        if pure.is_absolute() or ".." in pure.parts:
            raise PetError(tr("压缩包里含有不安全的路径，已拒绝解包"))
        if info.filename.startswith("__MACOSX/"):
            continue
        if any(part.startswith(".") for part in pure.parts) or not pure.parts:
            continue
        result.append((pure, info))
    return result


def _pet_root(paths: list[PurePosixPath]) -> PurePosixPath:
    """压缩包里宠物目录的相对前缀（兼容「直接打包目录内容」和「整包套一层」两种）。"""
    for path in paths:
        if path.name.lower() == MANIFEST_NAME:
            return path.parent
    for path in paths:
        if path.suffix.lower() in {".webp", ".png", ".gif"}:
            return path.parent
    tops = {path.parts[0] for path in paths if len(path.parts) > 1}
    if len(tops) == 1:
        return PurePosixPath(tops.pop())
    return PurePosixPath()


def safe_folder_name(name: str) -> str:
    """把宠物 id / 目录名净化成可用的文件夹名（保留中文与空格，去掉非法字符）。"""
    cleaned = _ILLEGAL_FS_RE.sub("-", str(name).strip())
    cleaned = re.sub(r"-{2,}", "-", cleaned).strip(" .-")[:63]
    return cleaned or "imported-pet"


def _slug_from(folder_name: str, manifest: dict) -> str:
    """宠物目录名：优先用 ``pet.json`` 里的 id，其次用 zip 里的目录名。"""
    declared = manifest.get("id")
    if isinstance(declared, str) and declared.strip():
        slug = _SLUG_SAFE_RE.sub("-", declared.strip().lower()).strip("-")
        slug = re.sub(r"-{2,}", "-", slug)[:63].strip("-")
        if slug:
            return slug
    fallback = _ILLEGAL_FS_RE.sub("-", folder_name).strip(" .-")[:63]
    return fallback or "imported-pet"


def unpack_pet(zip_path: Path, dest_root: Path) -> Path:
    """把 zip 解包成 ``dest_root/<slug>``，返回宠物目录。

    只解出宠物根目录下的文件（``pet.json`` + 精灵图 + 额外资源），其它文件
    （README、预览图目录等）忽略；同名宠物目录已存在时先清空再写。
    """
    zip_path = Path(zip_path).expanduser()
    dest_root = Path(dest_root).expanduser()
    if not zip_path.is_file():
        raise PetError(tr("找不到这个 zip 文件"))
    if zip_path.stat().st_size > MAX_ZIP_BYTES:
        raise PetError(tr("压缩包太大了（上限 {limit} MB）", limit=64))
    try:
        with zipfile.ZipFile(zip_path) as archive:
            members = _members(archive)
            if not members:
                raise PetError(tr("压缩包里没有文件"))
            if len(members) > MAX_MEMBERS:
                raise PetError(tr("压缩包里文件太多了（上限 {limit} 个）", limit=MAX_MEMBERS))
            total = sum(info.file_size for _, info in members)
            if total > MAX_UNPACKED_BYTES:
                raise PetError(tr("压缩包解开后太大了（上限 {limit} MB）", limit=128))
            paths = [path for path, _ in members]
            root = _pet_root(paths)
            payload: list[tuple[PurePosixPath, bytes]] = []
            for path, info in members:
                if root.parts and path.parts[: len(root.parts)] != root.parts:
                    continue
                relative = path.relative_to(root) if root.parts else path
                if not relative.parts:
                    continue
                payload.append((relative, archive.read(info)))
    except zipfile.BadZipFile as exc:
        logger.warning("解包失败（不是 zip）：%s（%s）", zip_path, exc)
        raise PetError(tr("这不是一个有效的 zip 文件")) from exc
    except OSError as exc:
        logger.warning("读取 zip 失败：%s（%s）", zip_path, exc, exc_info=exc)
        raise PetError(tr("读取 zip 失败：{error}", error=exc)) from exc

    manifest: dict = {}
    for relative, data in payload:
        if relative.name.lower() != MANIFEST_NAME:
            continue
        try:
            loaded = json.loads(data.decode("utf-8-sig"))
        except (UnicodeDecodeError, ValueError) as exc:
            logger.warning("zip 里的 pet.json 解析失败（%s）：%s", zip_path, exc)
            break
        if isinstance(loaded, dict):
            manifest = loaded
        break

    folder_name = root.name if root.parts else zip_path.stem
    folder = dest_root / _slug_from(folder_name, manifest)
    if folder.exists():
        try:
            shutil.rmtree(folder)
        except OSError as exc:  # pragma: no cover - 权限问题
            logger.warning("覆盖旧宠物目录失败：%s（%s）", folder, exc, exc_info=exc)
            raise PetError(tr("覆盖旧宠物失败：{error}", error=exc)) from exc
    folder.mkdir(parents=True, exist_ok=True)
    for relative, data in payload:
        target = folder.joinpath(*relative.parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    if not any(path.suffix.lower() in {".webp", ".png", ".gif"} for path in folder.iterdir()):
        shutil.rmtree(folder, ignore_errors=True)
        raise PetError(tr("压缩包里没有精灵图（spritesheet.webp / spritesheet.png）"))
    return folder
