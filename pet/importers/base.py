"""链接导入插件的公共设施：错误类型、宠物描述、下载 / 校验 / 写盘。

``pet.importers`` 里的每个站点插件（:mod:`pet.importers.petscodex`、
:mod:`pet.importers.codexpets`）只负责一件事：把自己的链接和接口解析成
:class:`RemotePet`。真正下载图集、校验图集尺寸、生成 ``pet.json``、写盘
都由本模块统一完成，插件之间不重复实现。

本模块只做「网络 + 文件 + 图片尺寸解析」（``QImageReader``，不创建
``QPixmap``），可以在后台线程里安全调用。
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QIODevice
from PySide6.QtGui import QImageReader

from ..i18n import tr
from ..animations import CELL_HEIGHT, CELL_WIDTH, COLUMNS, ROWS_V2
from ..logs import get_logger
from ..package import MANIFEST_NAME, PetError

logger = get_logger("import")

USER_AGENT = "DesktopPet/0.3 (+https://github.com/freewu/desktop-pet)"
TIMEOUT = 20.0
MAX_BYTES = 32 * 1024 * 1024

#: Pets Codex 风格的 slug：小写字母 / 数字 / 连字符，最长 63。
SLUG_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")

#: 链接的 path / hash 里定位 ``/pets/<slug>``（hash 路由的站点 hash 里没有前导斜杠）。
_PETS_PATH_RE = re.compile(r"(?:^|/)pets/([^/?#]+)")


class PetImportError(PetError):
    """链接导入失败（链接不合法 / 网络 / 图片不像 Codex Pet 图集）。"""


@dataclass(frozen=True)
class RemotePet:
    """一只远端宠物的信息（插件解析出来的结果）。"""

    slug: str
    name: str
    description: str = ""
    author: str = ""
    page_url: str = ""
    sheet_url: str = ""
    kind: str = ""
    #: 站点自带的 ``pet.json`` 字段（原样保留，见 :meth:`manifest`）
    extra: dict = field(default_factory=dict)
    #: 主图集下载失败时可改抓的备用宠物页（不写进 ``pet.json``）
    fallback_pages: tuple[str, ...] = ()

    def manifest(self, version: int, sheet_name: str) -> dict:
        """生成与 Codex Pet 兼容的 ``pet.json``。

        ``extra`` 里的原始字段先铺底，再用本程序的规范字段覆盖，这样既不丢
        站点自带的元信息（例如 ``author`` / ``kind``），版本与图集路径又始终
        以本次导入的实际情况为准。
        """
        name = self.name or self.slug
        data = dict(self.extra)
        data.update({
            "id": self.slug,
            "displayName": name,
            "name": name,
            "description": self.description,
            "author": self.author,
            "spriteVersionNumber": version,
            "spritesheetPath": sheet_name,
            "source": self.page_url,
        })
        if self.kind:
            data["kind"] = self.kind
        return data


@dataclass(frozen=True)
class Target:
    """插件从链接里解析出来的目标（还没联网）。"""

    slug: str
    page_url: str
    raw: str = ""


class PetSource:
    """一个站点的导入插件。

    子类只需要声明 :attr:`hosts`（认领哪些域名）与 :attr:`example`（给用户的
    链接示例），并实现：

    * :meth:`parse` —— 链接 → :class:`Target`，**纯函数**、不联网，方便测试；
    * :meth:`fetch_remote` —— :class:`Target` → :class:`RemotePet`，需要联网。

    需要更特殊的图集获取方式时再覆盖 :meth:`download_sheet`。
    """

    #: 展示用的站点名字，例如 ``"Pets Codex"``。
    name: str = ""
    #: 设置页「市场」tab 里的短名字（同名的站点靠它区分）。
    title: str = ""
    #: 站点主页（点市场卡片 / 图标时跳转）。
    home: str = ""
    #: 市场卡片的强调色 ``#rrggbb``（画图标底色用）。
    accent: str = "#3d7cf4"
    #: 市场卡片上的一句话介绍。
    blurb: str = ""
    #: 认领的域名（小写，`www.` 变体可一起列上）。
    hosts: frozenset[str] = frozenset()
    #: 给用户看的链接示例。
    example: str = ""
    #: 是否接受不带域名的裸 slug（只有一家支持时才有意义）。
    accepts_bare_slug: bool = False
    #: slug 校验规则。
    slug_re: re.Pattern[str] = SLUG_RE

    # -- 匹配 / 展示 --------------------------------------------------
    def claims(self, host: str) -> bool:
        """这个域名是不是本插件的。"""
        host = (host or "").lower()
        if not host:
            return False
        return host in self.hosts or host.removeprefix("www.") in self.hosts

    def market_title(self) -> str:
        """市场用的短名字：没配 ``title`` 时退回 ``name`` 或首个域名。"""
        if self.title:
            return self.title
        if self.name:
            return self.name
        hosts = sorted(h for h in self.hosts if not h.startswith("www."))
        return hosts[0] if hosts else tr("宠物站")

    def market_home(self) -> str:
        """市场卡片点开后的地址：没配 ``home`` 时用 ``https://<首个域名>``。"""
        if self.home:
            return self.home
        hosts = sorted(h for h in self.hosts if not h.startswith("www."))
        return f"https://{hosts[0]}" if hosts else ""

    def market_host(self) -> str:
        """市场卡片上显示的域名（去掉 ``www.``）。"""
        hosts = sorted(h for h in self.hosts if not h.startswith("www."))
        return hosts[0] if hosts else ""

    def label(self) -> str:
        """``"Pets Codex（petscodex.com）"`` 这样的展示名。"""
        hosts = sorted(h for h in self.hosts if not h.startswith("www."))
        return f"{self.name}（{'、'.join(hosts)}）" if self.name else "、".join(hosts)

    def normalize_slug(self, slug: str | None) -> str | None:
        """规范化并校验 slug，不合法返回 ``None``（挡住 ``..`` 之类的路径穿越）。"""
        candidate = urllib.parse.unquote(slug or "").strip().lower()
        if not candidate or ".." in candidate or candidate.startswith("."):
            return None
        return candidate if self.slug_re.match(candidate) else None

    # -- 解析 / 抓取 --------------------------------------------------
    def parse(self, text: str) -> Target | None:  # pragma: no cover - 抽象方法
        raise NotImplementedError

    def fetch_remote(
        self, target: Target, fetch, timeout: float = TIMEOUT
    ) -> RemotePet:  # pragma: no cover - 抽象方法
        raise NotImplementedError

    def download_sheet(
        self, remote: RemotePet, fetch, timeout: float = TIMEOUT
    ) -> tuple[RemotePet, bytes, str]:
        """下载图集，返回 ``(RemotePet, 图片字节, 后缀)``。

        默认实现直接下 ``remote.sheet_url``；需要「多地址探测」的站点可以覆盖。
        """
        data, _content_type = fetch(remote.sheet_url, timeout=timeout)
        return remote, data, image_suffix(data)


# -- 链接工具 ---------------------------------------------------------
def _looks_like_host(value: str) -> bool:
    first = value.split("/", 1)[0].split("#", 1)[0].split("?", 1)[0]
    return "." in first and not first.startswith(".")


def url_host(text: str) -> str | None:
    """``text`` 看着像链接就返回小写主机名，否则（裸 slug 等）返回 ``None``。"""
    value = (text or "").strip()
    if not value:
        return None
    if "://" not in value:
        if not _looks_like_host(value):
            return None
        value = "https://" + value
    parsed = urllib.parse.urlparse(value)
    if parsed.scheme not in ("http", "https"):
        return None
    return (parsed.hostname or "").lower() or None


def slug_in_link(text: str) -> str | None:
    """从链接的 path 或 hash 里取出 ``/pets/<slug>`` 中的 slug（未校验）。"""
    value = (text or "").strip()
    if not value:
        return None
    if "://" not in value and _looks_like_host(value):
        value = "https://" + value
    parsed = urllib.parse.urlparse(value)
    # hash 路由（``https://codex-pets.net/#/pets/<slug>``）的路径在 fragment 里
    for part in (parsed.fragment, parsed.path):
        match = _PETS_PATH_RE.search(part or "")
        if match is not None:
            return urllib.parse.unquote(match.group(1))
    return None


def absolute_url(url: str, origin: str) -> str:
    """把相对的图集地址补成绝对地址（``origin`` 形如 ``https://example.com``）。"""
    url = (url or "").strip()
    if not url:
        return ""
    if url.startswith("//"):
        return "https:" + url
    return urllib.parse.urljoin(origin.rstrip("/") + "/", url)


# -- 下载 -------------------------------------------------------------
def fetch_bytes(url: str, *, timeout: float = TIMEOUT, max_bytes: int = MAX_BYTES):
    """下载 ``url``，返回 ``(内容, content-type)``；失败抛 :class:`PetImportError`。"""
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "*/*",
            "Referer": urllib.parse.urljoin(url, "/"),
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            content_type = response.headers.get("Content-Type") or ""
            data = response.read(max_bytes + 1)
    except (urllib.error.URLError, OSError, ValueError) as exc:
        logger.warning("下载失败：%s（%s）", url, exc, exc_info=exc)
        raise PetImportError(tr("下载失败：{error}", error=exc)) from exc
    if len(data) > max_bytes:
        raise PetImportError(tr("下载内容超过 {limit} MB，已取消", limit=32))
    return data, content_type.split(";")[0].strip().lower()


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
    raise PetImportError(tr("下载到的不是可识别的图片（需要 webp / png / gif）"))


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
        raise PetImportError(tr("精灵图尺寸异常：{size}", size=f"{size.width()}x{size.height()}"))
    cell_width = size.width() // COLUMNS
    cell_height = max(8, round(cell_width * CELL_HEIGHT / CELL_WIDTH))
    rows = size.height() // cell_height
    if rows < 1:
        raise PetImportError(tr("精灵图尺寸异常：{size}", size=f"{size.width()}x{size.height()}"))
    return rows


# -- 写盘 -------------------------------------------------------------
def write_pet_folder(remote: RemotePet, sheet: bytes, suffix: str, dest_root: Path) -> Path:
    """把图集与生成的 ``pet.json`` 写到 ``dest_root/<slug>``，返回宠物目录。

    图集版本按实测行数推断（行数 ≥ 11 即 v2），不信任站点自报的版本号：
    版本决定播放哪几行动画，量出来最准。
    """
    version = 2 if sheet_rows(sheet) >= ROWS_V2 else 1
    dest_root = Path(dest_root).expanduser()
    folder = dest_root / remote.slug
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
        logger.error("写入宠物目录失败：%s（%s）", folder, exc, exc_info=exc)
        raise PetImportError(tr("写入宠物目录失败：{error}", error=exc)) from exc
    return folder
