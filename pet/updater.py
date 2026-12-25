"""更新检测与自更新：问 GitHub Release 要最新版、下载安装包、替换当前程序。

分工：

* :func:`check_for_update` / :func:`fetch_latest` —— 只联网读 JSON，可以放后台线程；
* :func:`download_update` / :func:`stage_update` —— 下载 zip 并安全解压到暂存目录；
* :func:`schedule_install` —— 写一个等待当前进程退出的辅助脚本，由它替换可执行文件
  并重新启动新版本（Windows 用 PowerShell，macOS / Linux 用 sh）。当前 exe 正在运行，
  Windows 上没法原地覆盖，所以替换必须交给外部脚本在退出后动手。

本模块不创建任何 Qt 图形对象，网络与文件逻辑可以在 ``QThread`` 里跑。
"""

from __future__ import annotations

import html
import http.client
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from pathlib import Path

from . import PROJECT_URL, RELEASES_API_URL, RELEASES_FEED_URL, RELEASES_URL, __version__
from .config import app_data_dir, normalize_proxy
from .i18n import tr
from .logs import get_logger

logger = get_logger("update")

#: 置位后完全不联网（测试与无网环境用），检查更新直接报离线。
OFFLINE_ENV = "DESKTOP_PET_OFFLINE"

#: 检查更新（读 JSON）的超时秒数。
UPDATE_TIMEOUT = 15.0

#: 下载更新包的 socket 超时秒数（不是整个下载的总时长）。
DOWNLOAD_TIMEOUT = 60.0

MAX_JSON_BYTES = 512 * 1024
MAX_DOWNLOAD_BYTES = 256 * 1024 * 1024
MAX_EXTRACT_BYTES = 512 * 1024 * 1024
MAX_ZIP_FILES = 64

#: 发行说明最多显示这么多字符（GitHub 的 body 可能很长）。
MAX_NOTES_CHARS = 4000

#: 每次从网络读取的块大小（下载进度按这个粒度刷新）。
CHUNK_SIZE = 64 * 1024

EXECUTABLE_NAME = "DesktopPet"

#: 发布产物的平台标签（和 scripts/build.py 保持一致；Atom 订阅里没有
#: 资产列表，只能按这些标签拼下载地址）。
RELEASES_ASSET_PLATFORMS = ("windows-x86_64", "macos-arm64", "linux-x86_64")

USER_AGENT = f"DesktopPet/{__version__} (+{PROJECT_URL})"


class UpdateError(Exception):
    """检查更新 / 下载 / 安装失败（消息可以直接显示给用户）。"""


class UpdateCancelled(UpdateError):
    """用户取消下载（不是错误，界面不用提示红字）。"""


class _RateLimited(UpdateError):
    """GitHub API 未登录请求被限流（可以退回 Atom 订阅再试一次）。"""


@dataclass(frozen=True)
class UpdateAsset:
    """一个可下载的发行产物（zip）。"""

    name: str
    url: str
    size: int = 0


@dataclass(frozen=True)
class UpdateInfo:
    """GitHub 最新 Release 的信息。"""

    version: str
    tag: str
    notes: str = ""
    page_url: str = RELEASES_URL
    assets: tuple[UpdateAsset, ...] = ()
    published_at: str = ""

    def asset_for(self, tag: str | None = None) -> UpdateAsset | None:
        """挑出当前平台对应的安装包。"""
        return pick_asset(self.assets, tag=tag)


# -- 版本号 ---------------------------------------------------------------
def parse_version(text: str) -> tuple[int, ...]:
    """把 ``v0.8.2`` / ``0.8.2`` / ``0.8.2-beta1`` 解析成 ``(0, 8, 2)``。

    解析不出来返回空元组（调用方把它当作「不认识」，绝不判定为更新）。
    """
    match = re.match(r"^[vV]?(\d+(?:\.\d+)*)", str(text or "").strip())
    if match is None:
        return ()
    return tuple(int(part) for part in match.group(1).split("."))


def is_newer(latest: str, current: str) -> bool:
    """``latest`` 是否比 ``current`` 新（按数字段比较，长度不足补 0）。"""
    left, right = parse_version(latest), parse_version(current)
    if not left or not right:
        return False
    width = max(len(left), len(right))
    left = left + (0,) * (width - len(left))
    right = right + (0,) * (width - len(right))
    return left > right


# -- 平台与产物匹配 ---------------------------------------------------------
def platform_tag() -> str:
    """产物名里的平台标签，和 ``scripts/build.py`` 的命名规则保持一致。"""
    system = {"win32": "windows", "darwin": "macos"}.get(sys.platform, "linux")
    machine = platform.machine().lower() or "unknown"
    if machine in {"amd64", "x86_64"}:
        machine = "x86_64"
    elif machine in {"arm64", "aarch64"}:
        machine = "arm64"
    return f"{system}-{machine}"


def pick_asset(assets, tag: str | None = None) -> UpdateAsset | None:
    """从产物里挑出当前平台的 zip：文件名以 ``-<平台>-<架构>.zip`` 结尾。"""
    wanted = f"-{(tag or platform_tag()).lower()}.zip"
    for asset in assets:
        name = str(getattr(asset, "name", "") or "").lower()
        if name.endswith(wanted):
            return asset
    return None


# -- 检查更新 -------------------------------------------------------------
def _socks_proxy_config(address: str) -> tuple:
    """socks 代理地址 → ``socks.socksocket.set_proxy()`` 的参数元组。"""
    import socks

    parts = urllib.parse.urlsplit(address)
    scheme = parts.scheme.lower()
    if scheme in ("socks", "socks5", "socks5h"):
        proxy_type = socks.SOCKS5
        rdns = scheme in ("socks", "socks5h")
    else:
        proxy_type = socks.SOCKS4
        rdns = scheme == "socks4a"
    port = parts.port or 1080
    username = urllib.parse.unquote(parts.username) if parts.username else None
    password = urllib.parse.unquote(parts.password) if parts.password else None
    return (proxy_type, parts.hostname, port, rdns, username, password)


def _connect_socks(config: tuple, address: tuple[str, int], timeout: float | None):
    import socks

    proxy_type, host, port, rdns, username, password = config
    sock = socks.socksocket()
    sock.set_proxy(proxy_type, host, port, rdns, username, password)
    if timeout is not None:
        sock.settimeout(timeout)
    sock.connect(address)
    return sock


class _SocksHTTPConnection(http.client.HTTPConnection):
    socks_config: tuple = ()

    def connect(self) -> None:
        self.sock = _connect_socks(
            self.socks_config, (self.host, self.port), self.timeout
        )
        try:
            self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except OSError:
            pass
        if self._tunnel_host:
            self._tunnel()


class _SocksHTTPSConnection(http.client.HTTPSConnection):
    socks_config: tuple = ()

    def connect(self) -> None:
        self.sock = _connect_socks(
            self.socks_config, (self.host, self.port), self.timeout
        )
        try:
            self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except OSError:
            pass
        if self._tunnel_host:
            self._tunnel()
            server_hostname = self._tunnel_host
        else:
            server_hostname = self.host
        self.sock = self._context.wrap_socket(
            self.sock, server_hostname=server_hostname
        )


class _SocksProxyHandler(urllib.request.HTTPHandler, urllib.request.HTTPSHandler):
    """把 http / https 请求经 SOCKS 代理转发（替代 urllib 自带的 ProxyHandler）。"""

    def __init__(self, config: tuple):
        urllib.request.HTTPHandler.__init__(self)
        urllib.request.HTTPSHandler.__init__(self)
        self._http_conn = type(
            "_BoundSocksHTTPConnection",
            (_SocksHTTPConnection,),
            {"socks_config": config},
        )
        self._https_conn = type(
            "_BoundSocksHTTPSConnection",
            (_SocksHTTPSConnection,),
            {"socks_config": config},
        )

    def http_open(self, req):
        return self.do_open(self._http_conn, req)

    def https_open(self, req):
        return self.do_open(
            self._https_conn,
            req,
            context=self._context,
            check_hostname=self._check_hostname,
        )


def _proxy_opener(proxy: str | None):
    """按代理地址建 ``urlopen`` 替换品；空代理返回 ``None``（走默认 / 环境变量）。"""
    try:
        address = normalize_proxy(proxy or "")
    except ValueError as exc:
        logger.warning("代理地址不合法：%r（%s）", proxy, exc, exc_info=exc)
        raise UpdateError(tr("代理地址不合法：{value}", value=proxy)) from exc
    if not address:
        return None
    scheme = urllib.parse.urlsplit(address).scheme.lower()
    if scheme in ("http", "https"):
        handler = urllib.request.ProxyHandler({"http": address, "https": address})
        return urllib.request.build_opener(handler)
    try:
        config = _socks_proxy_config(address)
    except ImportError as exc:
        logger.warning("缺少 PySocks，无法使用 SOCKS 代理：%s", exc, exc_info=exc)
        raise UpdateError(tr("缺少 PySocks 依赖，无法使用 SOCKS 代理")) from exc
    handler = _SocksProxyHandler(config)
    # 空的 ProxyHandler 把 urllib 默认的环境变量 / 系统代理顶掉
    return urllib.request.build_opener(handler, urllib.request.ProxyHandler({}))


def _is_rate_limited(exc: urllib.error.HTTPError) -> bool:
    """是否 GitHub API 的未登录请求限流（403 / 429）。"""
    if getattr(exc, "code", None) not in (403, 429):
        return False
    headers = getattr(exc, "headers", None)
    if headers is not None:
        try:
            remaining = headers.get("X-RateLimit-Remaining")
        except Exception:  # noqa: BLE001 - 假响应 / 怪 headers 一律当作非限流
            remaining = None
        if remaining is not None and str(remaining).strip() == "0":
            return True
    return "rate limit" in str(exc).lower()


def _http_get(
    url: str, *, timeout: float = UPDATE_TIMEOUT, proxy: str | None = None
) -> bytes:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/vnd.github+json, application/json, application/atom+xml",
        },
    )
    opener = _proxy_opener(proxy)
    try:
        if opener is None:
            handle = urllib.request.urlopen(request, timeout=timeout)
        else:
            handle = opener.open(request, timeout=timeout)
        with handle as response:
            data = response.read(MAX_JSON_BYTES + 1)
    except urllib.error.HTTPError as exc:
        if _is_rate_limited(exc):
            logger.warning(
                "GitHub API 请求被限流：%s（HTTP %s）", url, exc.code, exc_info=exc
            )
            raise _RateLimited(tr("GitHub 接口请求过于频繁，请稍后再试")) from exc
        logger.warning("读取发布信息失败：%s（%s）", url, exc, exc_info=exc)
        raise UpdateError(tr("检查更新失败：{error}", error=exc)) from exc
    except (urllib.error.URLError, OSError, ValueError) as exc:
        logger.warning("读取发布信息失败：%s（%s）", url, exc, exc_info=exc)
        raise UpdateError(tr("检查更新失败：{error}", error=exc)) from exc
    if len(data) > MAX_JSON_BYTES:
        raise UpdateError(tr("检查更新失败：返回内容过大"))
    return data


def parse_release(payload) -> UpdateInfo:
    """把 GitHub 的 Release JSON（bytes / str / dict）解析成 :class:`UpdateInfo`。"""
    if isinstance(payload, (bytes, bytearray, str)):
        try:
            data = json.loads(payload)
        except ValueError as exc:
            logger.warning("发布信息不是合法 JSON：%s", exc, exc_info=exc)
            raise UpdateError(tr("检查更新失败：返回内容无法解析")) from exc
    else:
        data = payload
    if not isinstance(data, dict):
        raise UpdateError(tr("检查更新失败：返回内容无法解析"))

    tag = str(data.get("tag_name") or data.get("name") or "").strip()
    version = tag[1:] if tag[:1] in ("v", "V") else tag
    if not version or not parse_version(version):
        raise UpdateError(tr("检查更新失败：找不到版本号"))

    assets: list[UpdateAsset] = []
    for item in data.get("assets") or []:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()
        url = str(item.get("browser_download_url") or "").strip()
        if not name or not url:
            continue
        try:
            size = int(item.get("size") or 0)
        except (TypeError, ValueError):
            size = 0
        assets.append(UpdateAsset(name=name, url=url, size=size))

    notes = str(data.get("body") or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if len(notes) > MAX_NOTES_CHARS:
        notes = notes[:MAX_NOTES_CHARS] + "…"
    return UpdateInfo(
        version=version,
        tag=tag,
        notes=notes,
        page_url=str(data.get("html_url") or RELEASES_URL),
        assets=tuple(assets),
        published_at=str(data.get("published_at") or ""),
    )


def _strip_html(text: str) -> str:
    """把 Release Atom 里的 HTML 正文转成可读纯文本。"""
    text = re.sub(r"(?i)<br\s*/?>", "\n", text)
    text = re.sub(r"(?i)</(p|li|div|h[1-6]|tr|blockquote)>", "\n", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text)
    lines = [line.strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line).strip()


def parse_feed(payload) -> UpdateInfo:
    """解析 GitHub Release 的 Atom 订阅（API 被限流时的备用来源）。

    订阅里没有资产列表，下载地址按 ``releases/download/<tag>/DesktopPet-…``
    的固定命名规则拼出来。
    """
    raw = payload.encode("utf-8") if isinstance(payload, str) else bytes(payload)
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        logger.warning("Release 订阅不是合法 Atom XML：%s", exc, exc_info=exc)
        raise UpdateError(tr("检查更新失败：返回内容无法解析")) from exc

    entry = None
    for child in root:
        if child.tag.rsplit("}", 1)[-1] == "entry":
            entry = child
            break
    if entry is None:
        raise UpdateError(tr("检查更新失败：找不到版本号"))

    href = ""
    ident = ""
    updated = ""
    content = ""
    for child in entry:
        name = child.tag.rsplit("}", 1)[-1]
        if name == "link" and not href:
            if child.attrib.get("rel", "alternate") == "alternate":
                href = str(child.attrib.get("href") or "")
        elif name == "id":
            ident = (child.text or "").strip()
        elif name == "updated":
            updated = (child.text or "").strip()
        elif name in ("content", "summary") and not content:
            content = child.text or ""

    tag = ""
    if "/tag/" in href:
        tag = urllib.parse.unquote(href.rsplit("/tag/", 1)[-1]).strip("/")
    if not tag and "/" in ident:
        tag = ident.rsplit("/", 1)[-1]
    version = tag[1:] if tag[:1] in ("v", "V") else tag
    if not version or not parse_version(version):
        raise UpdateError(tr("检查更新失败：找不到版本号"))

    notes = _strip_html(content)
    if len(notes) > MAX_NOTES_CHARS:
        notes = notes[:MAX_NOTES_CHARS] + "…"
    base = f"{PROJECT_URL}/releases/download/{tag}"
    assets = tuple(
        UpdateAsset(
            name=f"{EXECUTABLE_NAME}-{version}-{platform_name}.zip",
            url=f"{base}/{EXECUTABLE_NAME}-{version}-{platform_name}.zip",
        )
        for platform_name in RELEASES_ASSET_PLATFORMS
    )
    return UpdateInfo(
        version=version,
        tag=tag,
        notes=notes,
        page_url=href or f"{RELEASES_URL}/tag/{tag}",
        assets=assets,
        published_at=updated,
    )


def fetch_latest(
    fetch=None,
    *,
    timeout: float = UPDATE_TIMEOUT,
    proxy: str | None = None,
) -> UpdateInfo:
    """读取 GitHub 最新 Release；离线 / 网络 / 格式问题抛 :class:`UpdateError`。

    ``fetch`` 默认是 :func:`_http_get`（调用时才查，方便测试替换）；
    GitHub API 未登录限流时自动改用 ``releases.atom`` 订阅（不计入 API 限额）。
    ``proxy`` 只作用于默认实现；传了自定义 ``fetch`` 就由它自己负责网络。
    """
    if os.environ.get(OFFLINE_ENV):
        raise UpdateError(tr("当前离线，无法检查更新"))
    use_feed_fallback = fetch is None
    if fetch is None:
        def fetch(url, timeout):
            return _http_get(url, timeout=timeout, proxy=proxy)
    try:
        raw = fetch(RELEASES_API_URL, timeout=timeout)
    except _RateLimited:
        if not use_feed_fallback:
            raise
        logger.info("GitHub API 限流，改用 releases.atom 查询最新版本")
        try:
            raw = fetch(RELEASES_FEED_URL, timeout=timeout)
        except UpdateError:
            raise
        except Exception as exc:  # noqa: BLE001 - 网络异常统一成 UpdateError
            logger.warning("检查更新失败：%s", exc, exc_info=exc)
            raise UpdateError(tr("检查更新失败：{error}", error=exc)) from exc
        return parse_feed(raw)
    except UpdateError:
        raise
    except Exception as exc:  # noqa: BLE001 - 测试替换 / 网络异常统一成 UpdateError
        logger.warning("检查更新失败：%s", exc, exc_info=exc)
        raise UpdateError(tr("检查更新失败：{error}", error=exc)) from exc
    return parse_release(raw)


def check_for_update(
    *,
    current: str | None = None,
    fetch=None,
    timeout: float = UPDATE_TIMEOUT,
    proxy: str | None = None,
) -> UpdateInfo | None:
    """检查是否有比 ``current``（默认当前版本）更新的版本；没有返回 ``None``。"""
    current = current or __version__
    info = fetch_latest(fetch=fetch, timeout=timeout, proxy=proxy)
    if not is_newer(info.version, current):
        logger.info("已是最新版：v%s（当前 v%s）", info.version, current)
        return None
    logger.info("发现新版本：v%s（当前 v%s）", info.version, current)
    return info


# -- 下载与解压 -------------------------------------------------------------
def updates_dir() -> Path:
    """更新包与暂存目录所在位置：``<配置目录>/updates``。"""
    path = app_data_dir() / "updates"
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        logger.warning("无法创建更新目录 %s：%s", path, exc, exc_info=exc)
        raise UpdateError(tr("无法创建更新目录：{error}", error=exc)) from exc
    return path


def _open_url(url: str, *, timeout: float, proxy: str | None = None):
    request = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": "*/*"},
    )
    opener = _proxy_opener(proxy)
    if opener is None:
        return urllib.request.urlopen(request, timeout=timeout)
    return opener.open(request, timeout=timeout)


def _unlink(path: Path) -> None:
    try:
        path.unlink(missing_ok=True)
    except OSError as exc:
        logger.debug("删除临时文件失败：%s（%s）", path, exc)


def download_update(
    asset: UpdateAsset,
    dest_dir: Path | None = None,
    *,
    progress=None,
    should_cancel=None,
    opener=None,
    timeout: float = DOWNLOAD_TIMEOUT,
    proxy: str | None = None,
) -> Path:
    """下载更新 zip 到 ``dest_dir``（默认 :func:`updates_dir`），返回保存路径。

    先写 ``.part``，下载完用 :mod:`zipfile` 确认是合法 zip 再改名，坏包不会留在
    正式文件名上。``progress(done, total)`` 每读一块调用一次（总长未知时 ``total=0``）；
    ``should_cancel()`` 返回真就中止并抛 :class:`UpdateCancelled`。
    """
    if not str(asset.url or "").lower().startswith("https://"):
        raise UpdateError(tr("更新包地址不合法"))
    folder = Path(dest_dir) if dest_dir is not None else updates_dir()
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        logger.warning("无法创建更新目录 %s：%s", folder, exc, exc_info=exc)
        raise UpdateError(tr("无法创建更新目录：{error}", error=exc)) from exc

    name = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(str(asset.name)).name)
    if not name:
        name = f"{EXECUTABLE_NAME}.zip"
    if not name.lower().endswith(".zip"):
        name += ".zip"
    target = folder / name
    part = target.with_name(target.name + ".part")
    if opener is not None:
        open_url = opener
    else:
        def open_url(url, timeout):
            return _open_url(url, timeout=timeout, proxy=proxy)

    done = 0
    total = int(asset.size or 0)
    try:
        with open_url(asset.url, timeout=timeout) as response:
            headers = getattr(response, "headers", None)
            raw_length = None
            if headers is not None and hasattr(headers, "get"):
                raw_length = headers.get("Content-Length")
            try:
                length = int(raw_length or 0)
            except (TypeError, ValueError):
                length = 0
            total = length or total
            if total > MAX_DOWNLOAD_BYTES:
                raise UpdateError(
                    tr("更新包超过 {limit} MB，已取消", limit=MAX_DOWNLOAD_BYTES // 1024 // 1024)
                )
            with open(part, "wb") as handle:
                while True:
                    if should_cancel is not None and should_cancel():
                        raise UpdateCancelled(tr("已取消下载更新"))
                    chunk = response.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    done += len(chunk)
                    if done > MAX_DOWNLOAD_BYTES:
                        raise UpdateError(
                            tr(
                                "更新包超过 {limit} MB，已取消",
                                limit=MAX_DOWNLOAD_BYTES // 1024 // 1024,
                            )
                        )
                    handle.write(chunk)
                    if progress is not None:
                        progress(done, total)
    except UpdateError:
        _unlink(part)
        raise
    except Exception as exc:  # noqa: BLE001 - 网络 / 文件异常都变成可显示的错误
        _unlink(part)
        logger.warning("下载更新包失败（%s）：%s", asset.url, exc, exc_info=exc)
        raise UpdateError(tr("下载更新失败：{error}", error=exc)) from exc

    if not zipfile.is_zipfile(part):
        _unlink(part)
        raise UpdateError(tr("下载到的更新包不是有效的 zip 文件"))
    try:
        part.replace(target)
    except OSError as exc:
        _unlink(part)
        logger.warning("保存更新包失败：%s（%s）", target, exc, exc_info=exc)
        raise UpdateError(tr("保存更新包失败：{error}", error=exc)) from exc
    logger.info("更新包已下载：%s（%d B）", target, done)
    return target


def _safe_member_path(name: str) -> bool:
    """zip 成员路径是否安全（拒绝绝对路径、``..``、盘符）。"""
    text = str(name)
    if not text or text.startswith(("/", "\\")):
        return False
    if ":" in text:  # C:\... 或 ADS 写法
        return False
    pure = Path(text.replace("\\", "/"))
    return not any(part == ".." for part in pure.parts)


def find_payload(folder: Path, *, windows: bool | None = None) -> Path | None:
    """在解压出来的目录里找到要替换的可执行文件 / 应用包。"""
    if windows is None:
        windows = os.name == "nt"
    root = Path(folder)
    if windows:
        wanted = f"{EXECUTABLE_NAME}.exe".lower()
        candidates = [
            path for path in sorted(root.rglob("*"))
            if path.is_file() and path.name.lower() == wanted
        ]
        if not candidates:
            return None
        # 优先顶层那个，嵌套的（比如套了一层目录）其次
        candidates.sort(key=lambda path: (len(path.relative_to(root).parts), str(path)))
        return candidates[0]
    apps = [path for path in sorted(root.rglob("*.app")) if path.is_dir()]
    if apps:
        apps.sort(key=lambda path: (len(path.relative_to(root).parts), str(path)))
        return apps[0]
    binaries = [
        path for path in sorted(root.rglob(EXECUTABLE_NAME))
        if path.is_file() and path.name == EXECUTABLE_NAME
    ]
    if not binaries:
        return None
    binaries.sort(key=lambda path: (len(path.relative_to(root).parts), str(path)))
    return binaries[0]


def stage_update(
    zip_path: Path, staging_dir: Path | None = None, *, windows: bool | None = None
) -> Path:
    """把更新 zip 安全解压到暂存目录，返回要装上去的可执行文件路径。

    先校验成员路径（拒绝绝对路径 / ``..`` / 盘符）、文件数与解压后总大小，再解压。
    """
    archive = Path(zip_path)
    folder = Path(staging_dir) if staging_dir is not None else updates_dir() / "staging"
    if folder.exists():
        try:
            shutil.rmtree(folder)
        except OSError as exc:
            logger.warning("清理更新暂存目录失败：%s（%s）", folder, exc, exc_info=exc)
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        logger.warning("无法创建更新暂存目录 %s：%s", folder, exc, exc_info=exc)
        raise UpdateError(tr("无法创建更新目录：{error}", error=exc)) from exc

    try:
        with zipfile.ZipFile(archive) as handle:
            members = handle.infolist()
            if len(members) > MAX_ZIP_FILES:
                raise UpdateError(tr("更新包里的文件过多，已取消"))
            total = 0
            for member in members:
                if not _safe_member_path(member.filename):
                    raise UpdateError(tr("更新包包含非法路径，已取消"))
                total += int(member.file_size or 0)
                if total > MAX_EXTRACT_BYTES:
                    raise UpdateError(tr("更新包解压后过大，已取消"))
            handle.extractall(folder)
    except UpdateError:
        raise
    except (zipfile.BadZipFile, OSError) as exc:
        logger.warning("解压更新包失败（%s）：%s", archive, exc, exc_info=exc)
        raise UpdateError(tr("解压更新包失败：{error}", error=exc)) from exc

    payload = find_payload(folder, windows=windows)
    if payload is None:
        raise UpdateError(tr("更新包里没有找到可执行文件"))
    logger.info("更新包已解压，待安装：%s", payload)
    return payload


# -- 替换当前程序 -----------------------------------------------------------
def is_frozen() -> bool:
    """当前是否是以打包后的单文件在运行（只有这时才能替换本体）。"""
    return bool(getattr(sys, "frozen", False))


def can_self_update() -> bool:
    return is_frozen()


def current_executable() -> Path:
    return Path(sys.executable).resolve()


def install_target(executable: Path | None = None) -> Path:
    """要被替换的目标：macOS 若是从 ``.app`` 启动就替换整个 ``.app``。"""
    exe = Path(executable) if executable is not None else current_executable()
    if sys.platform == "darwin":
        for parent in exe.resolve().parents:
            if parent.name.lower().endswith(".app"):
                return parent
    return exe


def _ps_quote(value) -> str:
    """PowerShell 单引号字符串字面量（里面的单引号写两遍）。"""
    return "'" + str(value).replace("'", "''") + "'"


def _sh_quote(value) -> str:
    """POSIX sh 单引号字面量。"""
    return "'" + str(value).replace("'", "'\\''") + "'"


def windows_install_script(payload: Path, target: Path, pid: int) -> str:
    """Windows 用的替换脚本（PowerShell）：等旧进程退出 → 覆盖 exe → 重新启动。"""
    return (
        "# 由 Desktop Pet 生成：等旧进程退出后替换程序并重新启动\r\n"
        "$ErrorActionPreference = 'SilentlyContinue'\r\n"
        f"Wait-Process -Id {int(pid)} -Timeout 30\r\n"
        "Start-Sleep -Milliseconds 400\r\n"
        f"$source = {_ps_quote(payload)}\r\n"
        f"$target = {_ps_quote(target)}\r\n"
        f"$staged = {_ps_quote(str(target) + '.new')}\r\n"
        "$copied = $false\r\n"
        "for ($i = 0; $i -lt 40; $i++) {\r\n"
        "    try {\r\n"
        "        Copy-Item -LiteralPath $source -Destination $staged -Force -ErrorAction Stop\r\n"
        "        [System.IO.File]::Copy($staged, $target, $true)\r\n"
        "        Remove-Item -LiteralPath $staged -Force -ErrorAction SilentlyContinue\r\n"
        "        $copied = $true\r\n"
        "        break\r\n"
        "    } catch {\r\n"
        "        Start-Sleep -Milliseconds 300\r\n"
        "    }\r\n"
        "}\r\n"
        "if ($copied) {\r\n"
        "    Start-Process -FilePath $target -WorkingDirectory (Split-Path -Parent $target)\r\n"
        "}\r\n"
        "Remove-Item -LiteralPath $MyInvocation.MyCommand.Path -Force\r\n"
    )


def posix_install_script(payload: Path, target: Path, pid: int) -> str:
    """macOS / Linux 用的替换脚本（sh）：等旧进程退出 → 替换 → 重新启动。"""
    return (
        "#!/bin/sh\n"
        "# 由 Desktop Pet 生成：等旧进程退出后替换程序并重新启动\n"
        "i=0\n"
        f'while kill -0 {int(pid)} 2>/dev/null && [ "$i" -lt 150 ]; do\n'
        "  sleep 0.2\n"
        "  i=$((i + 1))\n"
        "done\n"
        f"src={_sh_quote(payload)}\n"
        f"dst={_sh_quote(target)}\n"
        'if [ -d "$src" ]; then\n'
        '  rm -rf "$dst.old"\n'
        '  mv "$dst" "$dst.old" 2>/dev/null\n'
        '  mv "$src" "$dst"\n'
        '  rm -rf "$dst.old"\n'
        '  chmod +x "$dst/Contents/MacOS/DesktopPet" 2>/dev/null\n'
        '  open "$dst" >/dev/null 2>&1 &\n'
        "else\n"
        "  i=0\n"
        '  while [ "$i" -lt 40 ]; do\n'
        '    mv -f "$src" "$dst" && break\n'
        "    sleep 0.3\n"
        "    i=$((i + 1))\n"
        "  done\n"
        '  chmod +x "$dst" 2>/dev/null\n'
        '  nohup "$dst" >/dev/null 2>&1 &\n'
        "fi\n"
        'rm -f -- "$0"\n'
    )


def _spawn_detached(cmd: list[str]) -> None:
    """独立启动辅助脚本（不占着当前进程的控制台 / 会话）。"""
    kwargs: dict = {
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
        "close_fds": True,
    }
    if os.name == "nt":
        kwargs["creationflags"] = (
            getattr(subprocess, "DETACHED_PROCESS", 0)
            | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        )
    else:
        kwargs["start_new_session"] = True
    subprocess.Popen(cmd, **kwargs)


def schedule_install(
    payload: Path,
    target: Path | None = None,
    pid: int | None = None,
    *,
    spawn=None,
    folder: Path | None = None,
) -> Path:
    """写好替换脚本并独立启动它，返回脚本路径。

    脚本会先等 ``pid``（默认当前进程）退出，再覆盖 ``target``（默认当前可执行文件）
    并重新启动新版本。调用方随后应当关闭程序，让脚本接着干活。
    """
    source = Path(payload).resolve()
    destination = Path(target) if target is not None else install_target()
    process_id = os.getpid() if pid is None else int(pid)
    script_dir = Path(folder) if folder is not None else updates_dir()
    windows = os.name == "nt"
    script_path = script_dir / ("apply-update.ps1" if windows else "apply-update.sh")
    if windows:
        text = windows_install_script(source, destination, process_id)
        # 带 BOM：Windows PowerShell 5.1 读不带 BOM 的 UTF-8 会按 ANSI 解，中文路径会乱
        encoding = "utf-8-sig"
        cmd = [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-WindowStyle",
            "Hidden",
            "-File",
            str(script_path),
        ]
    else:
        text = posix_install_script(source, destination, process_id)
        encoding = "utf-8"
        cmd = ["/bin/sh", str(script_path)]
    try:
        script_path.parent.mkdir(parents=True, exist_ok=True)
        script_path.write_text(text, encoding=encoding)
        if not windows:
            script_path.chmod(0o755)
    except OSError as exc:
        logger.warning("写入更新脚本失败：%s（%s）", script_path, exc, exc_info=exc)
        raise UpdateError(tr("无法写入更新脚本：{error}", error=exc)) from exc
    runner = spawn or _spawn_detached
    try:
        runner(cmd)
    except Exception as exc:  # noqa: BLE001 - Popen 失败 / 测试替身抛错
        logger.warning("启动更新脚本失败：%s（%s）", cmd, exc, exc_info=exc)
        raise UpdateError(tr("无法启动更新程序：{error}", error=exc)) from exc
    logger.info("更新脚本已启动：%s → %s", source, destination)
    return script_path
