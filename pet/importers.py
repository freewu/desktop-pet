"""从 Pets Codex 站点（petscodex.com）按链接导入宠物。

站点本身提供两个稳定入口，都不需要登录 / CSRF（``/download.php`` 那套
带限流和 ticket，不适合程序自动调用）：

* 详情页 ``https://petscodex.com/pets/<slug>``（中文站点是 ``/zh/pets/<slug>``）
  —— 从中取名字、介绍、作者、图集地址；
* ``/pet-image.php?pet=<slug>&image=spritesheet.webp`` —— 直接返回精灵图。

拿不到 ``pet.json`` 时由本模块按站点信息生成一份，图集版本（v1 / v2）按
图片尺寸推断（8 列 × 192×208 单元格，行数 ≥ 11 即 v2）。

本模块只做「网络 + 文件 + 图片尺寸解析」（``QImageReader``，不创建
``QPixmap``），可以在后台线程里安全调用。
"""

from __future__ import annotations

import html as html_lib
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QIODevice
from PySide6.QtGui import QImageReader

from .animations import CELL_HEIGHT, CELL_WIDTH, COLUMNS, ROWS_V2
from .package import MANIFEST_NAME, PetError

SITE_ORIGIN = "https://petscodex.com"
SITE_HOSTS = frozenset({"petscodex.com", "www.petscodex.com"})
USER_AGENT = "DesktopPet/0.2 (+https://github.com/freewu/desktop-pet)"
TIMEOUT = 20.0
MAX_BYTES = 32 * 1024 * 1024

SHEET_ENDPOINT = SITE_ORIGIN + "/pet-image.php?pet={slug}&image=spritesheet.webp"


class PetImportError(PetError):
    """链接导入失败（链接不合法 / 网络 / 图片不像 Codex Pet 图集）。"""


@dataclass(frozen=True)
class RemotePet:
    """从详情页解析出来的宠物信息。"""

    slug: str
    name: str
    description: str = ""
    author: str = ""
    page_url: str = ""
    sheet_url: str = ""

    def manifest(self, version: int, sheet_name: str) -> dict:
        """生成与 Codex Pet 兼容的 ``pet.json``。"""
        name = self.name or self.slug
        return {
            "id": self.slug,
            "displayName": name,
            "name": name,
            "description": self.description,
            "author": self.author,
            "spriteVersionNumber": version,
            "spritesheetPath": sheet_name,
            "source": self.page_url,
        }


# -- 链接解析 ---------------------------------------------------------
_SLUG_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")


def _valid_slug(slug: str) -> bool:
    return bool(_SLUG_RE.match(slug)) and ".." not in slug


def petscodex_slug(text: str) -> str | None:
    """从链接或裸 slug 里取出 Pets Codex 的宠物 slug，不像就返回 ``None``。"""
    value = (text or "").strip()
    if not value:
        return None
    if "://" not in value and "/" not in value:
        candidate = value.lower()
        return candidate if _valid_slug(candidate) else None
    parsed = urllib.parse.urlparse(value if "://" in value else f"https://{value}")
    if parsed.scheme not in ("http", "https"):
        return None
    if (parsed.hostname or "").lower() not in SITE_HOSTS:
        return None
    match = re.search(r"/pets/([^/?#]+)", parsed.path)
    if match is None:
        return None
    candidate = urllib.parse.unquote(match.group(1)).lower()
    return candidate if _valid_slug(candidate) else None


def page_url(slug: str) -> str:
    return f"{SITE_ORIGIN}/pets/{slug}"


def sheet_url(slug: str) -> str:
    return SHEET_ENDPOINT.format(slug=urllib.parse.quote(slug))


# -- 下载 -------------------------------------------------------------
def fetch_bytes(url: str, *, timeout: float = TIMEOUT, max_bytes: int = MAX_BYTES):
    """下载 ``url``，返回 ``(内容, content-type)``；失败抛 ``PetImportError``。"""
    request = urllib.request.Request(
        url, headers={"User-Agent": USER_AGENT, "Accept": "*/*"}
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            content_type = (response.headers.get("Content-Type") or "")
            data = response.read(max_bytes + 1)
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise PetImportError(f"下载失败：{exc}") from exc
    if len(data) > max_bytes:
        raise PetImportError("下载内容超过 32 MB，已取消")
    return data, content_type.split(";")[0].strip().lower()


# -- 详情页解析 -------------------------------------------------------
_ATTR_RE = re.compile(r"""([\w:-]+)\s*=\s*(["'])(.*?)\2""", re.S)
_META_RE = re.compile(r"<meta\b[^>]*>", re.I)
_H1_RE = re.compile(r"<h1[^>]*>(.*?)</h1>", re.S | re.I)
_DESCRIPTION_RE = re.compile(
    r"""<p[^>]*\bclass\s*=\s*["'][^"']*\bdescription\b[^"']*["'][^>]*>(.*?)</p>""",
    re.S | re.I,
)
_TAG_RE = re.compile(r"<[^>]+>")
_UPLOADER_RE = re.compile(r"Uploaded by\s*([^<\n]+)", re.I)
_TITLE_NOISE_RE = re.compile(
    r"\s*(?:Codex\s+Pet)?\s*[-|–—]\s*(?:Preview|Pets\s+Codex).*$", re.I
)
_INSTALL_NOISE_RE = re.compile(
    r"\s*Install with npx or download the package for macOS and Windows\.?\s*$", re.I
)


def _meta_content(page: str, key: str, kind: str = "property") -> str:
    for tag in _META_RE.findall(page):
        attrs = {m.group(1).lower(): m.group(3) for m in _ATTR_RE.finditer(tag)}
        if attrs.get(kind, "").strip().lower() == key:
            return html_lib.unescape(attrs.get("content", "")).strip()
    return ""


def _text(raw: str) -> str:
    text = html_lib.unescape(_TAG_RE.sub(" ", raw or ""))
    return re.sub(r"\s+", " ", text).strip()


def parse_page(page: str, slug: str, url: str | None = None) -> RemotePet:
    """从详情页 HTML 里提取宠物信息（纯函数，方便测试）。"""
    url = url or page_url(slug)
    heading = _H1_RE.search(page)
    name = _text(heading.group(1)) if heading is not None else ""
    if not name:
        name = _TITLE_NOISE_RE.sub("", _text(_meta_content(page, "og:title")))
    if not name:
        name = _TITLE_NOISE_RE.sub("", _text(_meta_content(page, "title", kind="name")))
    name = name or slug

    description = ""
    match = _DESCRIPTION_RE.search(page)
    if match is not None:
        description = _text(match.group(1))
    if not description:
        description = _text(
            _meta_content(page, "og:description") or _meta_content(page, "description", "name")
        )
    description = _INSTALL_NOISE_RE.sub("", description).strip()

    uploader = _UPLOADER_RE.search(page)
    author = _text(uploader.group(1)) if uploader is not None else ""

    remote_sheet = _meta_content(page, "og:image")
    parsed = urllib.parse.urlparse(remote_sheet)
    if parsed.scheme in ("http", "https") and (parsed.hostname or "").lower() in SITE_HOSTS:
        remote_sheet = remote_sheet.replace("http://", "https://", 1)
    else:
        remote_sheet = sheet_url(slug)

    return RemotePet(
        slug=slug,
        name=name,
        description=description,
        author=author,
        page_url=url,
        sheet_url=remote_sheet,
    )


# -- 图片校验 ---------------------------------------------------------
_SIGNATURES = (
    (b"RIFF", 8, b"WEBP", ".webp"),
    (b"\x89PNG\r\n\x1a\n", 0, b"", ".png"),
    (b"GIF87a", 0, b"", ".gif"),
    (b"GIF89a", 0, b"", ".gif"),
)


def image_suffix(data: bytes) -> str:
    """按文件头判断图片格式，返回文件后缀。"""
    for head, offset, tail, suffix in _SIGNATURES:
        if data.startswith(head) and (not tail or data[offset : offset + len(tail)] == tail):
            return suffix
    raise PetImportError("下载到的不是可识别的图片（需要 webp / png / gif）")


def sheet_rows(data: bytes) -> int:
    """读出精灵图行数（8 列、单元格 192×208 的网格）。"""
    buffer = QBuffer()
    buffer.setData(QByteArray(data))
    buffer.open(QIODevice.OpenModeFlag.ReadOnly)
    reader = QImageReader(buffer)
    size = reader.size()
    if not size.isValid():
        size = reader.read().size()
    if size.width() < COLUMNS * 8 or size.height() < 16:
        raise PetImportError(f"精灵图尺寸异常：{size.width()}x{size.height()}")
    cell_width = size.width() // COLUMNS
    cell_height = max(8, round(cell_width * CELL_HEIGHT / CELL_WIDTH))
    rows = size.height() // cell_height
    if rows < 1:
        raise PetImportError(f"精灵图尺寸异常：{size.width()}x{size.height()}")
    return rows


# -- 导入 -------------------------------------------------------------
def import_from_url(text: str, dest_root: Path, *, fetch=None, timeout: float = TIMEOUT) -> Path:
    """下载链接对应的宠物到 ``dest_root/<slug>``，返回宠物目录。

    不做 ``QPixmap`` 相关操作，因此可以在后台线程调用；
    真正的「能不能播放」检查由调用方在主线程里做。
    """
    fetch = fetch or fetch_bytes
    slug = petscodex_slug(text)
    if slug is None:
        raise PetImportError(
            "只支持 Pets Codex 的宠物链接，"
            "例如 https://petscodex.com/pets/cozy-roco-abu"
        )

    url = page_url(slug)
    raw, _content_type = fetch(url, timeout=timeout)
    remote = parse_page(raw.decode("utf-8", "replace"), slug, url)

    sheet, _content_type = fetch(remote.sheet_url, timeout=timeout)
    suffix = image_suffix(sheet)
    rows = sheet_rows(sheet)
    version = 2 if rows >= ROWS_V2 else 1

    dest_root = Path(dest_root).expanduser()
    folder = dest_root / slug
    try:
        folder.mkdir(parents=True, exist_ok=True)
        # 重新导入时先清掉旧图集，避免 pet.json 与残留文件对不上
        for stale in folder.glob("spritesheet.*"):
            stale.unlink(missing_ok=True)
        sheet_name = f"spritesheet{suffix}"
        (folder / sheet_name).write_bytes(sheet)
        (folder / MANIFEST_NAME).write_text(
            json.dumps(remote.manifest(version, sheet_name), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    except OSError as exc:
        raise PetImportError(f"写入宠物目录失败：{exc}") from exc
    return folder
