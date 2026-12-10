"""codexpets.org 导入插件（Next.js 站点，直接分发标准 Codex Pet 包）。

站点把每只宠物按 Codex Pet 的标准目录结构发布在
``https://codexpets.org/pets/<slug>/`` 下：

* ``pet.json`` —— ``{"id", "displayName", "description", "spritesheetPath", ...}``
* ``spritesheet.webp`` —— 8 列 × 9/11 行图集

所以这里只用 ``pet.json`` 拿名字 / 介绍 / 图集文件名，图集再由公共流程下载
校验；``pet.json`` 里其它字段（例如 ``author`` / ``kind``）原样保留到本地
``pet.json`` 里。图集版本仍以实测行数为准。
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

SITE_ORIGIN = "https://codexpets.org"
SITE_HOSTS = frozenset({"codexpets.org", "www.codexpets.org"})

#: 站点 slug：小写字母 / 数字 / 连字符（``otterumells``、``shockwave-tfp-04``）。
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,79}$")


def page_url(slug: str) -> str:
    return f"{SITE_ORIGIN}/pets/{urllib.parse.quote(slug)}"


def manifest_url(slug: str) -> str:
    return f"{SITE_ORIGIN}/pets/{urllib.parse.quote(slug)}/pet.json"


def parse_manifest(raw: bytes, slug: str) -> dict:
    """解析站点上的 ``pet.json``（纯函数，方便测试）。"""
    try:
        data = json.loads(raw.decode("utf-8", "replace"))
    except ValueError as exc:
        logger.warning("codexpets.org 的 pet.json 解析失败：%s", exc)
        raise PetImportError("codexpets.org 返回的 pet.json 不是合法 JSON（站点可能改版了）") from exc
    if not isinstance(data, dict) or not data:
        raise PetImportError(f"codexpets.org 里没有「{slug}」这只宠物（可能已下架）")
    return data


def _first_text(manifest: dict, *keys: str) -> str:
    for key in keys:
        value = manifest.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


class CodexPetsOrg(PetSource):
    """codexpets.org：``/pets/<slug>/pet.json`` + ``/pets/<slug>/spritesheet.webp``。"""

    name = "Codex Pets"
    title = "CodexPets"
    home = SITE_ORIGIN
    accent = "#22c55e"
    blurb = "宠物以标准包发布（pet.json + 图集），元信息最完整。"
    hosts = SITE_HOSTS
    example = "https://codexpets.org/pets/otterumells"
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
        raw, _content_type = fetch(manifest_url(target.slug), timeout=timeout)
        manifest = parse_manifest(raw, target.slug)

        sheet = _first_text(manifest, "spritesheetPath", "spritesheet", "sheet") or (
            "spritesheet.webp"
        )
        # 相对路径相对「宠物目录」解析：pet.json 里的 spritesheetPath 就是文件名
        base = page_url(target.slug) + "/"

        extra = {
            key: value
            for key, value in manifest.items()
            if isinstance(value, (str, int, float, bool)) and key not in _CANONICAL_KEYS
        }
        return RemotePet(
            slug=target.slug,
            name=_first_text(manifest, "displayName", "name", "title") or target.slug,
            description=_first_text(manifest, "description", "summary"),
            author=_first_text(manifest, "author", "uploadedBy", "creator", "owner"),
            page_url=target.page_url,
            sheet_url=absolute_url(sheet, base),
            kind=_first_text(manifest, "kind", "category", "type"),
            extra=extra,
        )


#: 由本程序统一重写的字段，不原样搬进本地 ``pet.json``。
_CANONICAL_KEYS = frozenset(
    {
        "id",
        "slug",
        "name",
        "displayName",
        "title",
        "description",
        "summary",
        "author",
        "uploadedBy",
        "creator",
        "owner",
        "spritesheetPath",
        "spritesheet",
        "sheet",
        "spriteVersionNumber",
        "source",
    }
)
