"""站点 favicon：抓取、落盘缓存、给设置页「市场」用。

只做「网络 + 字节 + 文件」，**不创建 QPixmap**（``QPixmap`` 只能在主线程用），
所以 :func:`fetch_icon` 可以在后台线程里跑，主线程拿到字节后再解码。

缓存：``<配置目录>/cache/favicons/<host>.<后缀>``，命中就不再联网；
图标换过想强制刷新时删掉缓存目录即可（或在 URL 后加 ``&v=2`` 之类的思路不适用于
这里——直接删文件最简单）。
"""

from __future__ import annotations

import os
import re
import urllib.parse
from pathlib import Path

from .config import app_data_dir
from .importers.base import TIMEOUT, fetch_bytes
from .logs import get_logger

logger = get_logger("favicon")

#: 置位后完全不联网（测试与无网环境用），只读缓存。
OFFLINE_ENV = "DESKTOP_PET_OFFLINE"

#: 单张图标最大 256 KB，超出就别要了。
MAX_ICON_BYTES = 256 * 1024

#: 读首页 HTML 的上限（只为拿到 ``<link rel="icon">``）。
PAGE_BYTES = 2 * 1024 * 1024

#: 图标文件后缀 → 允许写入的缓存文件名。
_ICON_SUFFIXES = (".ico", ".png", ".webp", ".gif", ".svg")

#: ``<link rel="icon" href="...">`` / ``<link rel="shortcut icon">`` / ``apple-touch-icon``。
_ICON_LINK_RE = re.compile(
    r"""<link[^>]+rel=["']?(?:shortcut\s+)?(?:apple-touch-)?icon["']?[^>]*>""",
    re.IGNORECASE,
)
_HREF_RE = re.compile(r"""href=["']([^"']+)["']""", re.IGNORECASE)
_SIZES_RE = re.compile(r"""sizes=["']?(\d+)""", re.IGNORECASE)

#: 首页没声明图标时按顺序试这几个约定路径。
FALLBACK_PATHS = ("/favicon.ico", "/favicon.png")


def favicon_dir() -> Path:
    """favicon 缓存目录（不可写时返回一个不存在的路径，调用方忽略即可）。"""
    path = app_data_dir() / "cache" / "favicons"
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        logger.warning("无法创建 favicon 缓存目录 %s：%s", path, exc, exc_info=exc)
    return path


def _cache_key(home: str) -> str:
    host = urllib.parse.urlparse(home).hostname or home
    return re.sub(r"[^a-z0-9.-]+", "_", host.lower()) or "site"


def cached_icon(home: str) -> bytes | None:
    """读取缓存里的图标字节，没有就返回 ``None``。"""
    folder = favicon_dir()
    key = _cache_key(home)
    for suffix in _ICON_SUFFIXES:
        path = folder / f"{key}{suffix}"
        try:
            if path.is_file() and path.stat().st_size > 0:
                return path.read_bytes()
        except OSError as exc:
            logger.warning("读取 favicon 缓存失败：%s（%s）", path, exc, exc_info=exc)
    return None


def save_icon(home: str, data: bytes, suffix: str) -> Path | None:
    """把图标字节写进缓存，返回文件路径；写不了就返回 ``None``（不影响使用）。"""
    if suffix not in _ICON_SUFFIXES:
        suffix = ".png"
    folder = favicon_dir()
    key = _cache_key(home)
    path = folder / f"{key}{suffix}"
    try:
        path.write_bytes(data)
    except OSError as exc:
        logger.warning("写入 favicon 缓存失败：%s（%s）", path, exc, exc_info=exc)
        return None
    return path


def icon_links(page: bytes) -> list[str]:
    """从首页 HTML 里挑出图标地址（按 ``sizes`` 从大到小，纯函数）。"""
    text = page.decode("utf-8", "replace")
    found: list[tuple[int, str]] = []
    for tag in _ICON_LINK_RE.findall(text):
        href = _HREF_RE.search(tag)
        if href is None:
            continue
        sizes = _SIZES_RE.search(tag)
        found.append((int(sizes.group(1)) if sizes else 0, href.group(1).strip()))
    found.sort(key=lambda item: item[0], reverse=True)
    return [href for _size, href in found]


def image_suffix_for_icon(data: bytes) -> str | None:
    """按文件头判断图标格式；认不出来返回 ``None``。"""
    if data[:4] == b"\x00\x00\x01\x00":
        return ".ico"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return ".gif"
    head = data[:300].lstrip()
    if head.startswith(b"<svg") or (head.startswith(b"<?xml") and b"<svg" in data[:600]):
        return ".svg"
    return None


def _try(url: str, fetch, timeout: float) -> tuple[bytes, str] | None:
    try:
        data, content_type = fetch(url, timeout=timeout, max_bytes=MAX_ICON_BYTES)
    except Exception as exc:  # noqa: BLE001 - 图标拿不到就退回占位图，不该抛给用户
        logger.debug("favicon 下载失败 %s：%s", url, exc)
        return None
    suffix = image_suffix_for_icon(data)
    if suffix is None:
        logger.debug("favicon 不是可识别的图片（%s，content-type=%s）", url, content_type)
        return None
    return data, suffix


def fetch_icon(
    home: str, *, fetch=None, timeout: float = TIMEOUT
) -> tuple[bytes, str] | None:
    """抓站点图标，返回 ``(字节, 后缀)``；抓不到返回 ``None``。

    先看缓存；否则读首页里的 ``<link rel="icon">``，再退回 ``/favicon.ico``。
    可以在后台线程调用（不碰 Qt 图形对象）。

    ``fetch`` 默认取模块里的 :func:`~pet.importers.base.fetch_bytes`
    （调用时才查，方便测试替换）。
    """
    if not home:
        return None
    fetch = fetch or fetch_bytes
    cached = cached_icon(home)
    if cached is not None:
        suffix = image_suffix_for_icon(cached) or ".png"
        return cached, suffix

    if os.environ.get(OFFLINE_ENV):
        logger.debug("离线模式，跳过抓取 %s 的 favicon", home)
        return None

    origin = "{0.scheme}://{0.netloc}".format(urllib.parse.urlparse(home))
    candidates: list[str] = []
    try:
        page, _content_type = fetch(home, timeout=timeout, max_bytes=PAGE_BYTES)
    except Exception as exc:  # noqa: BLE001 - 首页抓不到也还能试 /favicon.ico
        logger.debug("读取首页失败 %s：%s", home, exc)
    else:
        candidates.extend(
            urllib.parse.urljoin(home, href) for href in icon_links(page)[:3]
        )
    candidates.extend(urllib.parse.urljoin(origin + "/", path) for path in FALLBACK_PATHS)

    seen: set[str] = set()
    for url in candidates:
        if not url or url in seen or not url.startswith(("http://", "https://")):
            continue
        seen.add(url)
        got = _try(url, fetch, timeout)
        if got is None:
            continue
        data, suffix = got
        save_icon(home, data, suffix)
        logger.info("已缓存 %s 的 favicon（%s，%d B）", home, suffix, len(data))
        return data, suffix
    logger.debug("%s 没有可用的 favicon", home)
    return None
