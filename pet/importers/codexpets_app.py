"""codexpets.app 导入插件（社区宠物详情页 ``/pets/<slug>``）。

页面是 Next.js App Router，宠物信息在 ``self.__next_f.push`` 的 RSC flight
数据里（``pet`` 对象）：``displayName`` / ``description`` / ``authorName`` /
``tags`` / ``spritesheetUrl`` / ``manifestUrl`` / ``packageUrl``。图集和标准包
放在 Firebase Storage（``firebasestorage.googleapis.com``），直接按
``spritesheetUrl``（带 access token）下载即可；元数据统一由本插件生成
``pet.json``，不依赖站点自己的清单格式。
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
    url_host,
)

logger = get_logger("import")

SITE_ORIGIN = "https://www.codexpets.app"
SITE_HOSTS = frozenset({"codexpets.app", "www.codexpets.app"})

#: 站点 slug：小写字母 / 数字 / 连字符（如 ``github-com-stephenqiu30-deepseek``）。
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,79}$")

_PATH_RE = re.compile(r"^/pets/([^/]+)/?$")
_RSC_PUSH_RE = re.compile(
    r'self\.__next_f\.push\(\[\s*1\s*,\s*("(?:[^"\\]|\\.)*")\s*\]\)',
    re.DOTALL,
)


def page_url(slug: str) -> str:
    return f"{SITE_ORIGIN}/pets/{urllib.parse.quote(slug)}"


def _text(value) -> str:
    return value.strip() if isinstance(value, str) else ""


def _flight(page: str) -> str:
    """拼回页面里所有 ``self.__next_f.push`` 的 RSC flight 文本。"""
    parts: list[str] = []
    for raw in _RSC_PUSH_RE.findall(page or ""):
        try:
            chunk = json.loads(raw)
        except ValueError as exc:
            logger.debug("跳过无法解析的 RSC 分片：%s", exc)
            continue
        if isinstance(chunk, str):
            parts.append(chunk)
    return "".join(parts)


def _find_pet(value) -> dict | None:
    if isinstance(value, dict):
        pet = value.get("pet")
        if isinstance(pet, dict) and (
            "spritesheetUrl" in pet or "manifestUrl" in pet
        ):
            return pet
        for child in value.values():
            found = _find_pet(child)
            if found is not None:
                return found
    elif isinstance(value, list):
        for child in value:
            found = _find_pet(child)
            if found is not None:
                return found
    return None


def parse_page(page: str, slug: str) -> dict:
    """从 RSC flight 数据里取出 ``pet`` 对象（纯函数）。"""
    flight = _flight(page)
    for line in flight.splitlines():
        prefix, sep, payload = line.partition(":")
        if not sep or not payload.startswith("["):
            continue
        try:
            data = json.loads(payload)
        except ValueError as exc:
            logger.debug("跳过无法解析的 flight 行 %s：%s", prefix, exc)
            continue
        pet = _find_pet(data)
        if pet is not None:
            return pet
    raise PetImportError(
        f"codexpets.app 的页面里没找到「{slug}」的宠物数据（站点可能改版了）"
    )


class CodexPetsApp(PetSource):
    """codexpets.app：``/pets/<slug>`` 页面 RSC 数据 + Firebase 图集。"""

    name = "Codex Pets.app"
    title = "CodexPets.app"
    home = "https://www.codexpets.app/"
    accent = "#e11d48"
    blurb = "Codex Pets 社区站：上传、下载与浏览社区宠物包，页面内嵌宠物信息与图集地址。"
    hosts = SITE_HOSTS
    example = "https://www.codexpets.app/pets/scoomdroll-jimothy"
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
        pet = parse_page(html, target.slug)

        name = _text(pet.get("displayName")) or _text(pet.get("originalDisplayName"))
        if not name:
            name = target.slug
        description = _text(pet.get("description"))
        author = (
            _text(pet.get("authorName"))
            or _text(pet.get("creatorTag"))
            or _text(pet.get("creatorSlug"))
        )
        sheet = _text(pet.get("spritesheetUrl"))
        if not sheet:
            raise PetImportError(
                f"codexpets.app 的页面里没有「{target.slug}」的图集地址（站点可能改版了）"
            )

        tags = pet.get("tags")
        keywords = (
            ", ".join(tag.strip() for tag in tags if isinstance(tag, str) and tag.strip())
            if isinstance(tags, list)
            else ""
        )
        extra: dict = {}
        if keywords:
            extra["keywords"] = keywords

        return RemotePet(
            slug=target.slug,
            name=name,
            description=description,
            author=author,
            page_url=target.page_url,
            sheet_url=sheet,
            extra=extra,
        )
