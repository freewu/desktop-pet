"""codex-pets.net 导入插件（hash 路由 SPA + 公开 JSON API）。

站点是 ``https://codex-pets.net/#/pets/<slug>`` 形式的纯前端应用 —— ``#``
后面的部分不会发给服务器，所以详情页 HTML 里没有宠物信息，得走它的 JSON
接口：

* ``GET /api/pets/<slug>`` → ``{"pet": {"displayName", "description",
  "spritesheetUrl", "spriteVersionNumber", "kind", ...}}``
* ``GET /api/pets?limit=20&search=<词>`` → ``{"pets": [...]}``（搜索用，导入不需要）

图集地址用接口返回的 ``spritesheetUrl``（可能是 CDN 上的绝对地址）；版本号
仍以实测行数为准（见 :func:`pet.importers.base.write_pet_folder`）。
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

SITE_ORIGIN = "https://codex-pets.net"
SITE_HOSTS = frozenset({"codex-pets.net", "www.codex-pets.net"})
DETAIL_API = SITE_ORIGIN + "/api/pets/{slug}"

#: 站点的宠物 id 由上传者命名，比 Pets Codex 宽松一点（允许点 / 下划线 / 更长）。
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,79}$")


def page_url(slug: str) -> str:
    return f"{SITE_ORIGIN}/#/pets/{urllib.parse.quote(slug)}"


def api_url(slug: str) -> str:
    return DETAIL_API.format(slug=urllib.parse.quote(slug))


def parse_api_payload(raw: bytes, slug: str) -> dict:
    """从 ``/api/pets/<slug>`` 的响应里取出宠物对象（纯函数，方便测试）。"""
    try:
        data = json.loads(raw.decode("utf-8", "replace"))
    except ValueError as exc:
        logger.warning("codex-pets.net 的 API 不是合法 JSON：%s", exc)
        raise PetImportError("codex-pets.net 返回的不是合法 JSON（站点可能改版了）") from exc
    pet = data.get("pet") if isinstance(data, dict) else data
    if isinstance(pet, list) and pet:
        pet = pet[0]
    if not isinstance(pet, dict) or not pet:
        raise PetImportError(f"codex-pets.net 里没有「{slug}」这只宠物（可能已下架）")
    return pet


def _first_text(pet: dict, *keys: str) -> str:
    for key in keys:
        value = pet.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def _author(pet: dict) -> str:
    """作者字段各家叫法不同，可能还是 ``{"name": ...}`` 这样的对象。"""
    direct = _first_text(pet, "author", "uploader", "creator", "owner", "username", "by")
    if direct:
        return direct
    for key in ("author", "uploader", "user", "creator", "owner"):
        nested = pet.get(key)
        if isinstance(nested, dict):
            name = _first_text(nested, "name", "displayName", "username", "handle")
            if name:
                return name
    return ""


class CodexPetsNet(PetSource):
    """codex-pets.net：hash 路由详情页 + ``/api/pets/<slug>`` JSON。"""

    name = "Codex Pets"
    title = "Codex Pets"
    home = SITE_ORIGIN
    accent = "#a855f7"
    blurb = "社区投稿型站点，按 slug 提供宠物详情接口（hash 路由）。"
    hosts = SITE_HOSTS
    example = "https://codex-pets.net/#/pets/shockwave-tfp-04-worn-metal"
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
        raw, _content_type = fetch(api_url(target.slug), timeout=timeout)
        pet = parse_api_payload(raw, target.slug)

        sheet = _first_text(
            pet, "spritesheetUrl", "spritesheetURL", "spritesheet", "sheetUrl", "spriteUrl"
        )
        if not sheet:
            raise PetImportError(f"codex-pets.net 没有给出「{target.slug}」的图集地址")

        extra = {
            key: value
            for key, value in pet.items()
            if isinstance(value, (str, int, float, bool)) and key not in _CANONICAL_KEYS
        }
        return RemotePet(
            slug=target.slug,
            name=_first_text(pet, "displayName", "name", "title") or target.slug,
            description=_first_text(pet, "description", "summary", "bio"),
            author=_author(pet),
            page_url=target.page_url,
            sheet_url=absolute_url(sheet, SITE_ORIGIN),
            kind=_first_text(pet, "kind", "category", "type"),
            extra=extra,
        )


#: 由本程序统一重写的字段，不原样搬进 ``pet.json``。
_CANONICAL_KEYS = frozenset(
    {
        "id",
        "slug",
        "name",
        "displayName",
        "title",
        "description",
        "summary",
        "bio",
        "author",
        "spritesheetUrl",
        "spritesheetURL",
        "spritesheet",
        "sheetUrl",
        "spriteUrl",
        "spritesheetPath",
        "spriteVersionNumber",
    }
)
