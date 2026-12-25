"""链接导入（插件式）：按域名挑一个站点插件，把宠物下载进本地宠物库。

已支持的站点（见 :data:`SOURCES`）：

===========================  ==========================================
域名                         实现
===========================  ==========================================
``petscodex.com``            :mod:`.petscodex`：详情页 HTML + 固定图集接口
``codex-pets.net``           :mod:`.codexpets_net`：hash 路由 SPA + ``/api/pets/<slug>``
``codexpets.org``            :mod:`.codexpets_org`：``/pets/<slug>/pet.json`` 标准包
``codexpets.net``            :mod:`.codexpets_net_gallery`：``/gallery/<slug>`` 页面 JSON-LD → R2 图集
``codex-pets.org``           :mod:`.codex_pets_org`：``/pets/<slug>`` 内嵌详情 + 来源站图集兜底
``codexpets.app``            :mod:`.codexpets_app`：``/pets/<slug>`` RSC 数据 → Firebase 图集
``codingpets.com``           :mod:`.codingpets`：``/pets/<slug>`` 页面 JSON-LD → Convex 图集
``petdex.dev``               :mod:`.petdex`：宠物页 JSON-LD → CDN 图集
===========================  ==========================================

**新增站点**：写一个 :class:`~pet.importers.base.PetSource` 子类，声明
:attr:`~pet.importers.base.PetSource.hosts` / ``example``，实现
``parse()``（链接 → :class:`~pet.importers.base.Target`，纯函数、不联网）和
``fetch_remote()``（→ :class:`~pet.importers.base.RemotePet`），然后加进
:data:`SOURCES` 即可。下载图集、校验尺寸、推断 v1/v2、生成 ``pet.json``、
写盘都由 :func:`~pet.importers.base.write_pet_folder` 统一处理。

整个包只做「网络 + 文件 + 图片尺寸解析」（``QImageReader``，不创建
``QPixmap``），可以在后台线程里安全调用。
"""

from __future__ import annotations

from pathlib import Path

from ..package import PetError  # noqa: F401 - 兼容旧调用方（PetError 是父类）
from .base import (
    MAX_BYTES,  # noqa: F401 - 对外保留常量
    SLUG_RE,  # noqa: F401
    TIMEOUT,
    USER_AGENT,  # noqa: F401
    PetImportError,
    PetSource,
    RemotePet,
    Target,
    absolute_url,  # noqa: F401
    fetch_bytes,
    image_suffix,  # noqa: F401
    sheet_rows,  # noqa: F401
    slug_in_link,  # noqa: F401
    url_host,  # noqa: F401
    write_pet_folder,
)
from .codex_pets_org import CodexPetsOrgSite
from .codexpets_app import CodexPetsApp
from .codexpets_net import CodexPetsNet
from .codexpets_net_gallery import CodexPetsNetGallery
from .codexpets_org import CodexPetsOrg
from .codingpets import CodingPets
from .petdex import PetDex
from .petscodex import (  # noqa: F401 - 兼容旧调用方
    SHEET_ENDPOINT,
    SITE_HOSTS as PETSCODEX_HOSTS,
    SITE_ORIGIN as PETSCODEX_ORIGIN,
    PetsCodex,
    page_url,
    parse_page,
    petscodex_slug,
    sheet_url,
)

#: 所有导入插件，按「谁先认领就谁处理」的顺序排列。
SOURCES: tuple[PetSource, ...] = (
    PetsCodex(),
    CodexPetsNet(),
    CodexPetsOrg(),
    CodexPetsNetGallery(),
    CodexPetsOrgSite(),
    CodexPetsApp(),
    CodingPets(),
    PetDex(),
)


# -- 注册表 -----------------------------------------------------------
def sources() -> tuple[PetSource, ...]:
    """返回所有已注册的站点插件。"""
    return SOURCES


def find_source(text: str) -> PetSource | None:
    """按域名（或裸 slug）找到能处理 ``text`` 的插件，没有则返回 ``None``。"""
    host = url_host(text)
    if host is not None:
        for source in SOURCES:
            if source.claims(host):
                return source
        return None
    # 裸 slug（不带域名）只有声明支持的那一家能接
    for source in SOURCES:
        if source.accepts_bare_slug and source.parse(text) is not None:
            return source
    return None


def supported_hosts() -> tuple[str, ...]:
    """所有能识别的域名（已去掉 ``www.`` 变体、去重、排序）。"""
    hosts: list[str] = []
    for source in SOURCES:
        for host in sorted(source.hosts):
            if host.startswith("www.") or host in hosts:
                continue
            hosts.append(host)
    return tuple(hosts)


def market_sites() -> tuple[PetSource, ...]:
    """设置页「市场」tab 要展示的站点（按 :data:`SOURCES` 顺序）。"""
    return tuple(source for source in SOURCES if source.market_home())


def sites_hint() -> str:
    """给用户看的一句话：「Pets Codex（petscodex.com）、Codex Pets（codexpets.org）…」。"""
    return "、".join(source.label() for source in SOURCES)


def example_links() -> tuple[str, ...]:
    """每个站点一条链接示例（设置页提示用）。"""
    return tuple(source.example for source in SOURCES if source.example)


def can_import(text: str) -> bool:
    """``text`` 是不是一条现在就能处理的链接（裸 slug 也认）。"""
    source = find_source(text)
    return source is not None and source.parse(text) is not None


# -- 导入 -------------------------------------------------------------
def import_from_url(
    text: str, dest_root: Path, *, fetch=None, timeout: float = TIMEOUT
) -> Path:
    """把链接对应的宠物下载到 ``dest_root/<slug>``，返回宠物目录。

    不做 ``QPixmap`` 相关操作，因此可以在后台线程调用；真正的「能不能播放」
    检查由调用方在主线程里做（``PetLibrary.register_folder``）。
    """
    fetch = fetch or fetch_bytes
    source = find_source(text)
    if source is None:
        raise PetImportError(
            "只支持这些站点的宠物链接：\n"
            + "\n".join(f"  {link}" for link in example_links())
        )
    target = source.parse(text)
    if target is None:
        raise PetImportError(
            f"没能从链接里认出宠物 id，{source.name} 的链接形如：\n  {source.example}"
        )

    remote = source.fetch_remote(target, fetch, timeout=timeout)
    remote, sheet, suffix = source.download_sheet(remote, fetch, timeout=timeout)
    return write_pet_folder(remote, sheet, suffix, Path(dest_root))
