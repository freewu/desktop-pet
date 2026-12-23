"""codexpets.net 导入插件（Next.js 站点，图库与自有宠物页 + R2 图集）。

站点有两种详情页，链接形如：

* ``https://codexpets.net/gallery/<slug>`` —— 社区图库（部分来自 Petdex）；
* ``https://codexpets.net/pets/<slug>`` —— 站点自有宠物。

两种页面都以 ``#pet`` 结尾的 JSON-LD ``CreativeWork`` 节点给出名称 / 介绍 /
作者 / 关键词，页面的 Next.js flight data 与精灵图预览里带 R2 上的
``spritesheet.webp|png`` 绝对地址（目录里带 ``imported/petdex`` 或 ``pets``
前缀，不能靠 slug 拼出来）。所以这里解析详情页拿这些信息，图集下载 / 校验 /
推断 v1-v2 / 生成 ``pet.json`` 仍由公共流程完成。
"""

from __future__ import annotations

import json
import re
import urllib.parse

from ..logs import get_logger
from .base import (
    TIMEOUT,
    PetImportError,
    PetSource,
    RemotePet,
    Target,
    absolute_url,
    url_host,
)

logger = get_logger("import")

SITE_ORIGIN = "https://codexpets.net"
SITE_HOSTS = frozenset({"codexpets.net", "www.codexpets.net"})

#: 站点 slug：小写字母 / 数字 / 点 / 下划线 / 连字符。
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,79}$")

_PATH_RE = re.compile(r"^/(gallery|pets)/([^/]+)/?$")
_LDJSON_RE = re.compile(
    r"""<script[^>]+type=["']application/ld\+json["'][^>]*>(.*?)</script>""",
    re.DOTALL | re.IGNORECASE,
)
_URL_RE = re.compile(r"""(?:https?:)?//[^\s"'<>\\]+""", re.IGNORECASE)
_NAME_SUFFIX_RE = re.compile(r"\s+Codex\s+Pet\s*$", re.IGNORECASE)


def page_url(slug: str, section: str = "gallery") -> str:
    section = "pets" if section == "pets" else "gallery"
    return f"{SITE_ORIGIN}/{section}/{urllib.parse.quote(slug)}"


def _iter_nodes(data) -> list[dict]:
    nodes: list[dict] = []

    def walk(value) -> None:
        if isinstance(value, dict):
            nodes.append(value)
            for child in value.values():
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)

    walk(data)
    return nodes


def _is_pet_node(node: dict) -> bool:
    if str(node.get("@id", "")).endswith("#pet"):
        return True
    raw = node.get("@type")
    types = raw if isinstance(raw, list) else [raw]
    return "CreativeWork" in types and bool(node.get("name") or node.get("description"))


def _text(node: dict, key: str) -> str:
    value = node.get(key)
    return value.strip() if isinstance(value, str) else ""


def _author(node: dict) -> str:
    creator = node.get("creator")
    if isinstance(creator, str):
        return creator.strip()
    if isinstance(creator, dict):
        return _text(creator, "name")
    if isinstance(creator, list):
        for item in creator:
            name = _author({"creator": item})
            if name:
                return name
    return ""


def parse_page(page: str, slug: str) -> dict:
    """从详情页 HTML 取出那只宠物的 JSON-LD ``#pet`` 节点（纯函数）。"""
    for block in _LDJSON_RE.findall(page or ""):
        try:
            data = json.loads(block)
        except ValueError as exc:
            logger.debug("跳过无法解析的 JSON-LD 块：%s", exc)
            continue
        for node in _iter_nodes(data):
            if _is_pet_node(node):
                return node
    raise PetImportError(
        f"codexpets.net 的页面里没找到「{slug}」的宠物数据（站点可能改版了）"
    )


def _sheet_from_page(page: str, slug: str) -> str:
    """从页面里的绝对 URL 找这只宠物的 ``spritesheet.*``（目录名必须匹配 slug）。"""
    target = slug.lower()
    for raw in _URL_RE.findall(page or ""):
        url = raw.strip().rstrip(".,);")
        try:
            parsed = urllib.parse.urlsplit(url)
        except ValueError:
            continue
        path = parsed.path
        directory, _, filename = path.rpartition("/")
        parent = urllib.parse.unquote(directory.rsplit("/", 1)[-1]).lower()
        if parent != target:
            continue
        if filename.lower() not in ("spritesheet.webp", "spritesheet.png", "spritesheet.gif"):
            continue
        if not parsed.netloc:
            continue
        return absolute_url(url, SITE_ORIGIN)
    return ""


def _sheet_from_preview(node: dict, slug: str) -> str:
    """兜底：JSON-LD 的预览图就在同一目录，把 ``preview.*`` 换成 ``spritesheet.*``。"""
    preview = _text(node, "image")
    if not preview:
        media = node.get("associatedMedia")
        if isinstance(media, dict):
            preview = _text(media, "contentUrl")
    if not preview:
        return ""
    parsed = urllib.parse.urlsplit(preview)
    directory, _, filename = parsed.path.rpartition("/")
    stem, _, suffix = filename.rpartition(".")
    if not stem or stem.lower() not in ("preview", "sprite", "thumbnail"):
        return ""
    if suffix.lower() not in ("webp", "png", "gif"):
        return ""
    directory_name = urllib.parse.unquote(directory.rsplit("/", 1)[-1]).lower()
    if directory_name != slug.lower():
        return ""
    candidate = urllib.parse.urlunsplit(
        (parsed.scheme, parsed.netloc, f"{directory}/spritesheet.{suffix}", "", "")
    )
    return absolute_url(candidate, SITE_ORIGIN)


def _sheet_url(page: str, node: dict, slug: str) -> str:
    sheet = _sheet_from_page(page, slug)
    if not sheet:
        sheet = _text(node, "contentUrl")
    if not sheet:
        sheet = _sheet_from_preview(node, slug)
    if not sheet:
        raise PetImportError(
            f"codexpets.net 的页面里没有「{slug}」的图集地址（站点可能改版了）"
        )
    return absolute_url(sheet, SITE_ORIGIN)


class CodexPetsNetGallery(PetSource):
    """codexpets.net：``/gallery/<slug>``、``/pets/<slug>`` 详情页 JSON-LD → R2 图集。"""

    name = "CodexPets.net"
    title = "CodexPets.net"
    home = "https://codexpets.net/gallery"
    accent = "#06b6d4"
    blurb = "CodexPets.net 社区图库：收录站内与 Petdex 来源的宠物包，页面给出图集地址。"
    hosts = SITE_HOSTS
    example = "https://codexpets.net/gallery/bankr"
    accepts_bare_slug = False
    slug_re = SLUG_RE

    def parse(self, text: str) -> Target | None:
        value = (text or "").strip()
        host = url_host(value)
        if host is None or not self.claims(host):
            return None
        url = value if "://" in value else "https://" + value
        try:
            path = urllib.parse.urlsplit(url).path
        except ValueError:
            return None
        match = _PATH_RE.match(path)
        if match is None:
            return None
        slug = self.normalize_slug(match.group(2))
        if slug is None:
            return None
        section = match.group(1)
        return Target(slug=slug, page_url=page_url(slug, section), raw=value)

    def fetch_remote(self, target: Target, fetch, timeout: float = TIMEOUT) -> RemotePet:
        raw, _content_type = fetch(target.page_url, timeout=timeout)
        html = raw.decode("utf-8", "replace")
        node = parse_page(html, target.slug)
        sheet = _sheet_url(html, node, target.slug)

        name = _NAME_SUFFIX_RE.sub("", _text(node, "name")).strip() or target.slug
        extra: dict = {}
        for key in ("keywords", "license", "version", "datePublished", "dateModified", "isBasedOn"):
            value = _text(node, key)
            if value:
                extra[key] = value

        return RemotePet(
            slug=target.slug,
            name=name,
            description=_text(node, "description"),
            author=_author(node),
            page_url=target.page_url,
            sheet_url=sheet,
            extra=extra,
        )
