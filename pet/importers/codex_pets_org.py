"""codex-pets.org 导入插件（宠物索引页 ``/pets/<slug>``，聚合来源站点）。

站点把宠物页放在 ``https://codex-pets.org/pets/<slug>/``，页面里既有：

* JSON-LD 的 ``CreativeWork``（``#pet-reference``）：名称 / 介绍 / 作者 / 关键词 /
  图集地址；
* 服务端嵌入的宠物记录：更完整的介绍、作者、物种、标签，以及 ``source.pageUrls``
  列出的来源站点链接（例如 ``codexpets.net/gallery/<slug>``、``petdex.dev/pets/<slug>``）。

官方图集放在 ``assets.codex-pet.org``（经常被 Cloudflare 403 拦掉），所以
``download_sheet()`` 先试主图集地址，失败后再按照 ``pageUrls`` 调已注册的站点
插件（codexpets.net / petdex.dev 等）抓同一只宠物的图集；元数据仍保留
codex-pets.org 页面的内容，``pet.json`` 的 ``source`` 也仍是这只页面的地址。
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

SITE_ORIGIN = "https://codex-pets.org"
SITE_HOSTS = frozenset({"codex-pets.org", "www.codex-pets.org"})

#: 站点 slug：小写字母 / 数字 / 连字符（如 ``aemeath``、``american-shorthair-silver-cat``）。
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,79}$")

_PATH_RE = re.compile(r"^/pets/([^/]+)/?$")
_LDJSON_RE = re.compile(
    r"""<script[^>]+type=["']application/ld\+json["'][^>]*>(.*?)</script>""",
    re.DOTALL | re.IGNORECASE,
)
_URL_RE = re.compile(r"""(?:https?:)?//[^\s"'<>\\]+""", re.IGNORECASE)
_JS_RECORD_RE = re.compile(r'(?<![\w$])slug\s*:\s*"([^"]+)"')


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
    if str(node.get("@id", "")).endswith("#pet-reference"):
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
    """从详情页取出 JSON-LD 的 ``CreativeWork`` 节点（纯函数）。"""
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
        f"codex-pets.org 的页面里没找到「{slug}」的宠物数据（站点可能改版了）"
    )


def _decode_js_string(raw: str) -> str:
    """解出 flight data 里的双引号 JS 字符串。"""
    try:
        value = json.loads('"' + raw + '"')
    except ValueError:
        return raw
    return value if isinstance(value, str) else ""


def _js_string(region: str, key: str) -> str:
    if not region:
        return ""
    match = re.search(
        r'(?<![\w$])' + re.escape(key) + r'\s*:\s*"((?:[^"\\]|\\.)*)"',
        region,
    )
    if match is None:
        return ""
    return _decode_js_string(match.group(1)).strip()


def _js_string_list(region: str, key: str) -> list[str]:
    if not region:
        return []
    match = re.search(
        r'(?<![\w$])'
        + re.escape(key)
        + r'\s*:\s*(?:\$R\[\d+\]\s*=\s*)?\[([^\]]*)\]',
        region,
    )
    if match is None:
        return []
    values: list[str] = []
    for raw in re.findall(r'"((?:[^"\\]|\\.)*)"', match.group(1)):
        value = _decode_js_string(raw).strip()
        if value:
            values.append(value)
    return values


def _record_region(page: str, slug: str) -> str:
    """截出该宠物在 flight data 里的记录片段（字段是 ``slug:"<slug>"``）。"""
    pattern = re.compile(
        r'(?<![\w$])slug\s*:\s*"' + re.escape(slug) + r'"', re.IGNORECASE
    )
    match = pattern.search(page or "")
    if match is None:
        return ""
    return page[match.start() : match.start() + 12000]


def _sheet_from_page(page: str, slug: str) -> str:
    """从页面里的绝对 URL 找这只宠物的 ``spritesheet.*``（目录名匹配 slug）。"""
    target = slug.lower()
    for raw in _URL_RE.findall(page or ""):
        url = raw.strip().rstrip(".,);")
        try:
            parsed = urllib.parse.urlsplit(url)
        except ValueError:
            continue
        directory, _, filename = parsed.path.rpartition("/")
        parent = urllib.parse.unquote(directory.rsplit("/", 1)[-1]).lower()
        if parent != target:
            continue
        if filename.lower() not in ("spritesheet.webp", "spritesheet.png", "spritesheet.gif"):
            continue
        if not parsed.netloc:
            continue
        return absolute_url(url, SITE_ORIGIN)
    return ""


def _sheet_from_node(node: dict, slug: str) -> str:
    """JSON-LD 的 ``image`` 是目标宠物的图集（或同目录的预览图）。"""
    raw = _text(node, "image")
    if not raw:
        return ""
    try:
        parsed = urllib.parse.urlsplit(raw)
    except ValueError:
        return ""
    directory, _, filename = parsed.path.rpartition("/")
    lower = filename.lower()
    if lower in ("spritesheet.webp", "spritesheet.png", "spritesheet.gif"):
        return absolute_url(raw, SITE_ORIGIN)
    stem, _, suffix = filename.rpartition(".")
    if stem.lower() not in ("preview", "sprite", "thumbnail"):
        return ""
    if suffix.lower() not in ("webp", "png", "gif"):
        return ""
    parent = urllib.parse.unquote(directory.rsplit("/", 1)[-1]).lower()
    if parent != slug.lower():
        return ""
    candidate = f"{directory}/spritesheet.{suffix}"
    return absolute_url(
        urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, candidate, "", "")),
        SITE_ORIGIN,
    )


def _sheet_url(page: str, node: dict, region: str, slug: str) -> str:
    sheet = _sheet_from_page(page, slug)
    if not sheet:
        candidate = _js_string(region, "image_url") or _js_string(region, "spritesheetUrl")
        if candidate:
            sheet = absolute_url(candidate, SITE_ORIGIN)
    if not sheet:
        sheet = _sheet_from_node(node, slug)
    if not sheet:
        raise PetImportError(
            f"codex-pets.org 的页面里没有「{slug}」的图集地址（站点可能改版了）"
        )
    return sheet


def _fallback_pages(page: str, slug: str, region: str) -> tuple[str, ...]:
    """从 ``source.pageUrls``（再兜底扫整页）找已支持站点上同一只宠物的页面。"""
    # 延迟导入：本模块在 pet.importers.__init__ 注册表构建期间被导入
    from . import find_source

    candidates = _js_string_list(region, "pageUrls")
    candidates.extend(_URL_RE.findall(page or ""))
    pages: list[str] = []
    for raw in candidates:
        url = raw.strip().rstrip(".,);")
        if not url:
            continue
        host = url_host(url)
        if host is None or host in SITE_HOSTS:
            continue
        source = find_source(url)
        if source is None:
            continue
        try:
            target = source.parse(url)
        except (ValueError, TypeError):
            target = None
        if target is None or target.slug.lower() != slug.lower():
            continue
        if target.page_url not in pages:
            pages.append(target.page_url)
    return tuple(pages)


class CodexPetsOrgSite(PetSource):
    """codex-pets.org：``/pets/<slug>`` 页面元数据 + 图集（失败时走来源页兜底）。"""

    name = "Codex Pets.org"
    title = "Codex Pets.org"
    home = "https://codex-pets.org/pets/"
    accent = "#ec4899"
    blurb = "Codex Pets 索引站：聚合 codex-pet.org 等来源，页面内嵌详情与图集线索。"
    hosts = SITE_HOSTS
    example = "https://codex-pets.org/pets/aemeath"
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
        region = _record_region(html, target.slug)
        sheet = _sheet_url(html, node, region, target.slug)

        name = (
            _js_string(region, "name") or _text(node, "name") or target.slug
        ).strip()
        description = _js_string(region, "description") or _text(node, "description")
        author = _js_string(region, "creator") or _author(node)
        species = _js_string(region, "species")
        tags = _js_string_list(region, "tags")
        keywords = ", ".join(tags) if tags else _text(node, "keywords")

        extra: dict = {}
        if keywords:
            extra["keywords"] = keywords
        if species:
            extra["species"] = species

        return RemotePet(
            slug=target.slug,
            name=name,
            description=description,
            author=author,
            page_url=target.page_url,
            sheet_url=sheet,
            kind=species.lower() if species else "",
            extra=extra,
            fallback_pages=_fallback_pages(html, target.slug, region),
        )

    def download_sheet(self, remote: RemotePet, fetch, timeout: float = TIMEOUT):
        try:
            return super().download_sheet(remote, fetch, timeout=timeout)
        except PetImportError as direct_error:
            if not remote.fallback_pages:
                raise
            logger.warning(
                "codex-pets.org 图集直连失败，尝试来源站点「%s」：%s",
                remote.slug,
                direct_error,
            )

        from . import find_source

        for page in remote.fallback_pages:
            source = find_source(page)
            if source is None or source is self:
                continue
            target = source.parse(page)
            if target is None:
                continue
            try:
                alt = source.fetch_remote(target, fetch, timeout=timeout)
                alt, data, suffix = source.download_sheet(alt, fetch, timeout=timeout)
            except PetImportError as exc:
                logger.warning(
                    "来源站点 %s 下载「%s」失败：%s", page, remote.slug, exc
                )
                continue
            logger.info(
                "codex-pets.org「%s」改用来源站点图集：%s", remote.slug, alt.sheet_url
            )
            extra = dict(alt.extra)
            extra.update(remote.extra)
            merged = RemotePet(
                slug=remote.slug,
                name=remote.name or alt.name,
                description=remote.description or alt.description,
                author=remote.author or alt.author,
                page_url=remote.page_url,
                sheet_url=alt.sheet_url,
                kind=remote.kind or alt.kind,
                extra=extra,
            )
            return merged, data, suffix
        raise direct_error
