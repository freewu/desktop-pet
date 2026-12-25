"""codingpets.com 导入插件（TanStack Start 详情页 ``/pets/<slug>``）。

宠物页 ``https://codingpets.com/pets/<slug>`` 里有 ``SoftwareApplication`` 的
JSON-LD 节点：

* ``name`` / ``alternateName`` —— ``"Biscuit Codex Pet"`` / ``"Biscuit"``；
* ``description`` —— 宠物介绍；
* ``author.name`` —— 作者；
* ``image`` —— 图集地址（Convex 存储上的绝对地址）；
* ``downloadUrl`` —— 站点打包的 zip（不调用）；
* ``keywords`` —— 逗号分隔的标签（前两项是站点通用词，导入时去掉）。

页面渲染数据里另有 ``spritesheet_url:"…"`` 字段，JSON-LD 缺图集地址时兜底。
下载 / 校验 / 推断 v1-v2 / 生成 ``pet.json`` 由
:func:`pet.importers.base.write_pet_folder` 统一完成。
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

SITE_ORIGIN = "https://codingpets.com"
SITE_HOSTS = frozenset({"codingpets.com", "www.codingpets.com"})

#: 站点 slug：小写字母 / 数字 / 连字符（如 ``biscuit-wes``）。
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,79}$")

_PATH_RE = re.compile(r"^/pets/([^/]+)/?$")
_LDJSON_RE = re.compile(
    r"""<script[^>]+type=["']application/ld\+json["'][^>]*>(.*?)</script>""",
    re.DOTALL | re.IGNORECASE,
)
_NAME_SUFFIX_RE = re.compile(r"\s+Codex\s+Pet\s*$", re.IGNORECASE)
_SHEET_FIELD_RE = re.compile(
    r"""spritesheet_url["']?\s*:\s*["'](https?://[^"']+)["']""", re.IGNORECASE
)
_GENERIC_KEYWORDS = {"codex pet", "codex pets"}


def page_url(slug: str) -> str:
    return f"{SITE_ORIGIN}/pets/{urllib.parse.quote(slug)}"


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
    raw = node.get("@type")
    types = raw if isinstance(raw, list) else [raw]
    return "SoftwareApplication" in types and bool(
        node.get("name") or node.get("description")
    )


def _text(node: dict, key: str) -> str:
    value = node.get(key)
    return value.strip() if isinstance(value, str) else ""


def _author(node: dict) -> str:
    author = node.get("author")
    if isinstance(author, str):
        return author.strip()
    if isinstance(author, dict):
        return _text(author, "name")
    if isinstance(author, list):
        for item in author:
            name = _author({"author": item})
            if name:
                return name
    return ""


def _media_url(node: dict, key: str) -> str:
    value = node.get(key)
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, dict):
        return _text(value, "contentUrl") or _text(value, "url")
    if isinstance(value, list):
        for item in value:
            url = _media_url({"image": item}, "image")
            if url:
                return url
    return ""


def parse_page(page: str, slug: str) -> dict:
    """从详情页 HTML 取出那只宠物的 JSON-LD 节点（纯函数）。"""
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
        f"codingpets.com 的页面里没找到「{slug}」的宠物数据（站点可能改版了）"
    )


def _sheet_url(page: str, node: dict, slug: str) -> str:
    sheet = _media_url(node, "image")
    if not sheet:
        match = _SHEET_FIELD_RE.search(page or "")
        if match is not None:
            sheet = match.group(1)
    if not sheet:
        raise PetImportError(
            f"codingpets.com 的页面里没有「{slug}」的图集地址（站点可能改版了）"
        )
    return absolute_url(sheet, SITE_ORIGIN)


def _keywords(node: dict) -> str:
    raw = _text(node, "keywords")
    if not raw:
        return ""
    tokens = [
        item.strip()
        for item in raw.split(",")
        if item.strip() and item.strip().lower() not in _GENERIC_KEYWORDS
    ]
    return ", ".join(tokens)


class CodingPets(PetSource):
    """codingpets.com：``/pets/<slug>`` 页面 JSON-LD → Convex 存储图集。"""

    name = "Coding Pets"
    title = "Coding Pets"
    home = "https://codingpets.com/"
    accent = "#2f7445"
    blurb = "Coding Pets 社区宠物站：预览并下载 Codex 宠物包，详情页内嵌宠物信息与图集地址。"
    hosts = SITE_HOSTS
    example = "https://codingpets.com/pets/biscuit-wes"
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
        slug = self.normalize_slug(match.group(1))
        if slug is None:
            return None
        return Target(slug=slug, page_url=page_url(slug), raw=value)

    def fetch_remote(self, target: Target, fetch, timeout: float = TIMEOUT) -> RemotePet:
        raw, _content_type = fetch(target.page_url, timeout=timeout)
        html = raw.decode("utf-8", "replace")
        node = parse_page(html, target.slug)
        sheet = _sheet_url(html, node, target.slug)

        name = (
            _text(node, "alternateName")
            or _NAME_SUFFIX_RE.sub("", _text(node, "name")).strip()
            or target.slug
        )
        extra: dict = {}
        keywords = _keywords(node)
        if keywords:
            extra["keywords"] = keywords

        return RemotePet(
            slug=target.slug,
            name=name,
            description=_text(node, "description"),
            author=_author(node),
            page_url=target.page_url,
            sheet_url=sheet,
            extra=extra,
        )
