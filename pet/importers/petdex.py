"""petdex.dev 导入插件（Next.js 站点，宠物页里内嵌 JSON-LD + CDN 图集）。

宠物页 ``https://petdex.dev/pets/<slug>`` 的 ``<script type="application/ld+json">``
里有一个 ``@id`` 形如 ``…#pet`` 的节点：

* ``name`` / ``description`` —— 宠物名字与介绍；
* ``image`` / ``contentUrl`` —— 图集地址（放在 ``assets.petdex.dev`` CDN 上，
  目录名带内容哈希，例如 ``/pets/deepseek-c3fa684cfe03/sprite.webp``）；
* ``creator.name`` —— 作者；``keywords`` / ``genre`` 等原样保留。

所以这里只解析页面里的 JSON-LD 拿名字与图集地址，下载 / 校验 / 推断 v1-v2 /
写 ``pet.json`` 仍由 :func:`pet.importers.base.write_pet_folder` 统一完成。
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
    slug_in_link,
    url_host,
)

logger = get_logger("import")

SITE_ORIGIN = "https://petdex.dev"
SITE_HOSTS = frozenset({"petdex.dev", "www.petdex.dev"})

#: 站点 slug：小写字母 / 数字 / 连字符（``deepseek``、``deepseek-2``）。
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,79}$")

_LDJSON_RE = re.compile(
    r"""<script[^>]+type=["']application/ld\+json["'][^>]*>(.*?)</script>""",
    re.DOTALL | re.IGNORECASE,
)


def page_url(slug: str) -> str:
    return f"{SITE_ORIGIN}/pets/{urllib.parse.quote(slug)}"


def _iter_nodes(data) -> list[dict]:
    """把 JSON-LD 里所有对象节点摊平（兼容 ``@graph`` 与裸数组）。"""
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


def _types(node: dict) -> tuple[str, ...]:
    raw = node.get("@type")
    if isinstance(raw, str):
        return (raw,)
    if isinstance(raw, list):
        return tuple(item for item in raw if isinstance(item, str))
    return ()


def _is_pet_node(node: dict) -> bool:
    """``…#pet`` 那个节点：``@id`` 以 ``#pet`` 结尾，或 CreativeWork + 有图集地址。"""
    if str(node.get("@id", "")).endswith("#pet"):
        return True
    types = _types(node)
    return "CreativeWork" in types and bool(node.get("contentUrl") or node.get("image"))


def parse_page(html: str, slug: str) -> dict:
    """从宠物页 HTML 里取出那只宠物的 JSON-LD 节点（纯函数，方便测试）。"""
    for block in _LDJSON_RE.findall(html or ""):
        try:
            data = json.loads(block)
        except ValueError as exc:
            logger.debug("跳过无法解析的 JSON-LD 块：%s", exc)
            continue
        for node in _iter_nodes(data):
            if _is_pet_node(node):
                return node
    raise PetImportError(
        f"petdex.dev 的页面里没找到「{slug}」的宠物数据（站点可能改版了）"
    )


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


class PetDex(PetSource):
    """petdex.dev：宠物页 JSON-LD → CDN 上的 ``sprite.webp``。"""

    name = "Petdex"
    title = "PetDex"
    home = SITE_ORIGIN
    accent = "#f59e0b"
    blurb = "宠物图鉴站，页面用 JSON-LD 描述宠物，图集走自有 CDN。"
    hosts = SITE_HOSTS
    example = "https://petdex.dev/pets/deepseek"
    accepts_bare_slug = False
    slug_re = SLUG_RE

    def parse(self, text: str) -> Target | None:
        value = (text or "").strip()
        host = url_host(value)
        if host is None or not self.claims(host):
            return None
        slug = self.normalize_slug(slug_in_link(value))
        if slug is None:
            return None
        return Target(slug=slug, page_url=page_url(slug), raw=value)

    def fetch_remote(self, target: Target, fetch, timeout: float = TIMEOUT) -> RemotePet:
        raw, _content_type = fetch(target.page_url, timeout=timeout)
        try:
            html = raw.decode("utf-8", "replace")
        except UnicodeDecodeError as exc:  # pragma: no cover - decode 不会抛
            logger.warning("petdex.dev 页面解码失败：%s", exc)
            raise PetImportError("petdex.dev 内容无法解码") from exc
        node = parse_page(html, target.slug)

        sheet = _text(node, "contentUrl") or _text(node, "image")
        if not sheet:
            raise PetImportError(f"petdex.dev 上「{target.slug}」没有图集地址（可能已下架）")

        extra: dict = {}
        keywords = _text(node, "keywords")
        if keywords:
            extra["keywords"] = keywords
        published = _text(node, "datePublished")
        if published:
            extra["datePublished"] = published
        return RemotePet(
            slug=target.slug,
            name=_text(node, "name") or target.slug,
            description=_text(node, "description"),
            author=_author(node),
            page_url=target.page_url,
            sheet_url=absolute_url(sheet, SITE_ORIGIN),
            kind=_text(node, "genre"),
            extra=extra,
        )
