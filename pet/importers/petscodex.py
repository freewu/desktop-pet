"""petscodex.com 导入插件。

站点提供两个稳定入口，都不需要登录 / CSRF（``/download.php`` 那套带限流和
ticket，不适合程序自动调用）：

* 详情页 ``https://petscodex.com/pets/<slug>``（中文站点是 ``/zh/pets/<slug>``）
  —— 从中取名字、介绍、作者、图集地址；
* ``/pet-image.php?pet=<slug>&image=spritesheet.webp`` —— 直接返回精灵图。

拿不到 ``pet.json`` 时由本模块按站点信息生成一份，图集版本（v1 / v2）由
:func:`pet.importers.base.write_pet_folder` 按实测行数推断。
"""

from __future__ import annotations

import html as html_lib
import re
import urllib.parse

from .base import (
    SLUG_RE,
    TIMEOUT,
    PetSource,
    RemotePet,
    Target,
    slug_in_link,
    url_host,
)

SITE_ORIGIN = "https://petscodex.com"
SITE_HOSTS = frozenset({"petscodex.com", "www.petscodex.com"})
SHEET_ENDPOINT = SITE_ORIGIN + "/pet-image.php?pet={slug}&image=spritesheet.webp"


def page_url(slug: str) -> str:
    return f"{SITE_ORIGIN}/pets/{slug}"


def sheet_url(slug: str) -> str:
    return SHEET_ENDPOINT.format(slug=urllib.parse.quote(slug))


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


class PetsCodex(PetSource):
    """petscodex.com：服务端渲染的详情页 + 固定图集接口。"""

    name = "Pets Codex"
    title = "Pets Codex"
    home = SITE_ORIGIN
    accent = "#3d7cf4"
    blurb = "老牌 Codex 宠物站，宠物数量多、更新勤，详情页直接给图集。"
    hosts = SITE_HOSTS
    example = "https://petscodex.com/pets/cozy-roco-abu"
    accepts_bare_slug = True
    slug_re = SLUG_RE

    def parse(self, text: str) -> Target | None:
        value = (text or "").strip()
        if not value:
            return None
        host = url_host(value)
        if host is None:
            # 裸 slug（不带域名）沿用老用法，默认按 Pets Codex 处理
            slug = self.normalize_slug(value) if self.accepts_bare_slug else None
        elif self.claims(host):
            slug = self.normalize_slug(slug_in_link(value))
        else:
            return None
        if slug is None:
            return None
        return Target(slug=slug, page_url=page_url(slug), raw=value)

    def fetch_remote(self, target: Target, fetch, timeout: float = TIMEOUT) -> RemotePet:
        raw, _content_type = fetch(target.page_url, timeout=timeout)
        return parse_page(raw.decode("utf-8", "replace"), target.slug, target.page_url)


_SOURCE = PetsCodex()


def petscodex_slug(text: str) -> str | None:
    """从链接或裸 slug 里取出 Pets Codex 的宠物 slug，不像就返回 ``None``。

    保留这个函数是为了兼容旧调用方，新代码优先用
    :func:`pet.importers.find_source` / :func:`pet.importers.can_import`。
    """
    target = _SOURCE.parse(text)
    return target.slug if target is not None else None
