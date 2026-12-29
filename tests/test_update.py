"""更新检测与自更新（pet/updater.py + pet/updatedialog.py）。"""

from __future__ import annotations

import json
import sys
import time
import zipfile
from pathlib import Path

import pytest

from pet import RELEASES_API_URL, updater
from pet.i18n import tr

# -- 版本号 ---------------------------------------------------------------
def test_parse_version_and_is_newer():
    assert updater.parse_version("v0.8.2") == (0, 8, 2)
    assert updater.parse_version("0.8.2-beta1") == (0, 8, 2)
    assert updater.parse_version("garbage") == ()

    assert updater.is_newer("0.9.0", "0.8.2")
    assert updater.is_newer("0.8.10", "0.8.2")  # 按数字比，不是字符串
    assert updater.is_newer("1.0", "0.9.9")
    assert updater.is_newer("0.9", "0.9.0") is False  # 缺的段补 0
    assert updater.is_newer("0.8.2", "0.8.2") is False
    assert updater.is_newer("0.8.1", "0.8.2") is False
    assert updater.is_newer("garbage", "0.8.2") is False
    assert updater.is_newer("1.0.0", "") is False


# -- 解析 Release JSON -----------------------------------------------------
def _release_json(**overrides):
    data = {
        "tag_name": "v0.9.0",
        "name": "Desktop Pet v0.9.0",
        "body": "## 本版本改动\r\n- 更新检测\r\n",
        "html_url": "https://github.com/freewu/desktop-pet/releases/tag/v0.9.0",
        "published_at": "2026-01-01T00:00:00Z",
        "assets": [
            {
                "name": "DesktopPet-0.9.0-windows-x86_64.zip",
                "browser_download_url": "https://example.com/win.zip",
                "size": 1234,
            },
            {
                "name": "DesktopPet-0.9.0-linux-x86_64.zip",
                "browser_download_url": "https://example.com/linux.zip",
                "size": 2345,
            },
        ],
    }
    data.update(overrides)
    return data


def test_parse_release_extracts_version_notes_and_assets():
    info = updater.parse_release(json.dumps(_release_json()).encode("utf-8"))
    assert info.version == "0.9.0"
    assert info.tag == "v0.9.0"
    assert info.notes.startswith("## 本版本改动")
    assert "\r" not in info.notes
    assert info.page_url.endswith("/v0.9.0")
    assert [a.name for a in info.assets] == [
        "DesktopPet-0.9.0-windows-x86_64.zip",
        "DesktopPet-0.9.0-linux-x86_64.zip",
    ]
    assert info.assets[0].size == 1234


def test_parse_release_truncates_long_notes():
    info = updater.parse_release(_release_json(body="x" * (updater.MAX_NOTES_CHARS + 50)))
    assert len(info.notes) == updater.MAX_NOTES_CHARS + 1
    assert info.notes.endswith("…")


@pytest.mark.parametrize(
    "payload",
    [
        b"not json",
        b"[]",
        json.dumps({"tag_name": ""}),
        json.dumps({"tag_name": "nightly"}),
    ],
)
def test_parse_release_rejects_bad_payload(payload):
    with pytest.raises(updater.UpdateError):
        updater.parse_release(payload)


# -- 平台匹配 -------------------------------------------------------------
def test_pick_asset_matches_current_platform(monkeypatch):
    info = updater.parse_release(_release_json())
    windows = info.asset_for("windows-x86_64")
    linux = info.asset_for("linux-x86_64")
    assert windows is not None and windows.url.endswith("win.zip")
    assert linux is not None and linux.url.endswith("linux.zip")
    assert info.asset_for("macos-arm64") is None


def test_platform_tag_normalizes(monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(updater.platform, "machine", lambda: "AMD64")
    assert updater.platform_tag() == "windows-x86_64"

    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(updater.platform, "machine", lambda: "arm64")
    assert updater.platform_tag() == "macos-arm64"

    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(updater.platform, "machine", lambda: "aarch64")
    assert updater.platform_tag() == "linux-arm64"


# -- 检查更新 -------------------------------------------------------------
def test_check_for_update_uses_api_and_detects_newer(monkeypatch):
    monkeypatch.delenv(updater.OFFLINE_ENV, raising=False)
    calls = []

    def fake_fetch(url, timeout=0):
        calls.append((url, timeout))
        return json.dumps(_release_json()).encode("utf-8")

    info = updater.check_for_update(current="0.8.2", fetch=fake_fetch)
    assert info is not None and info.version == "0.9.0"
    assert calls == [(RELEASES_API_URL, updater.UPDATE_TIMEOUT)]


def test_check_for_update_returns_none_when_not_newer(monkeypatch):
    monkeypatch.delenv(updater.OFFLINE_ENV, raising=False)
    fetch = lambda url, timeout=0: json.dumps(_release_json(tag_name="v0.8.2"))
    assert updater.check_for_update(current="0.8.2", fetch=fetch) is None
    older = updater.check_for_update(current="0.9.0", fetch=fetch)
    assert older is None


def test_check_for_update_reports_offline():
    # conftest 默认置位 DESKTOP_PET_OFFLINE=1
    with pytest.raises(updater.UpdateError) as caught:
        updater.check_for_update(current="0.8.2", fetch=lambda *a, **k: b"{}")
    assert "离线" in str(caught.value)


_ATOM_FEED = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <id>tag:github.com,2008:Repository/1340764651/v0.9.6</id>
    <updated>2026-12-23T06:42:28Z</updated>
    <link rel="alternate" type="text/html" href="https://github.com/freewu/desktop-pet/releases/tag/v0.9.6"/>
    <title>Desktop Pet 0.9.6</title>
    <content type="html">&lt;h2&gt;本版本改动&lt;/h2&gt;
&lt;ul&gt;
&lt;li&gt;feat: foo (&lt;code&gt;9d1bc6a&lt;/code&gt;)&lt;/li&gt;
&lt;/ul&gt;</content>
  </entry>
</feed>
"""


def test_parse_feed_extracts_latest_release():
    info = updater.parse_feed(_ATOM_FEED.encode("utf-8"))
    assert info.version == "0.9.6"
    assert info.tag == "v0.9.6"
    assert "本版本改动" in info.notes and "feat: foo (9d1bc6a)" in info.notes
    assert "<" not in info.notes
    assert info.page_url.endswith("/releases/tag/v0.9.6")
    assert info.published_at == "2026-12-23T06:42:28Z"
    asset = info.asset_for("windows-x86_64")
    assert asset is not None
    assert asset.name == "DesktopPet-0.9.6-windows-x86_64.zip"
    assert asset.url == (
        "https://github.com/freewu/desktop-pet/releases/download/v0.9.6/"
        "DesktopPet-0.9.6-windows-x86_64.zip"
    )


def test_parse_feed_rejects_bad_payload():
    for payload in (b"not xml", b'<feed xmlns="http://www.w3.org/2005/Atom"></feed>'):
        with pytest.raises(updater.UpdateError):
            updater.parse_feed(payload)


def test_fetch_latest_falls_back_to_atom_when_rate_limited(monkeypatch):
    monkeypatch.delenv(updater.OFFLINE_ENV, raising=False)
    calls = []

    def fake_http(url, *, timeout=0, proxy=None):
        calls.append(url)
        if url == RELEASES_API_URL:
            raise updater._RateLimited(tr("GitHub 接口请求过于频繁，请稍后再试"))
        assert url == updater.RELEASES_FEED_URL
        return _ATOM_FEED.encode("utf-8")

    monkeypatch.setattr(updater, "_http_get", fake_http)
    info = updater.check_for_update(current="0.9.5")
    assert info is not None and info.version == "0.9.6"
    assert calls == [RELEASES_API_URL, updater.RELEASES_FEED_URL]


def test_http_get_reports_friendly_rate_limit_error(monkeypatch):
    import urllib.error

    def boom(request, timeout=0):
        raise urllib.error.HTTPError(
            RELEASES_API_URL,
            403,
            "rate limit exceeded",
            {"X-RateLimit-Remaining": "0"},
            None,
        )

    monkeypatch.setattr(updater.urllib.request, "urlopen", boom)
    with pytest.raises(updater.UpdateError) as caught:
        updater._http_get(RELEASES_API_URL)
    assert "频繁" in str(caught.value)
    assert isinstance(caught.value, updater._RateLimited)


def test_check_for_update_wraps_network_error(monkeypatch):
    monkeypatch.delenv(updater.OFFLINE_ENV, raising=False)

    def boom(url, timeout=0):
        raise RuntimeError("network down")

    with pytest.raises(updater.UpdateError) as caught:
        updater.check_for_update(current="0.8.2", fetch=boom)
    assert "network down" in str(caught.value)


# -- 代理 -----------------------------------------------------------------
def test_normalize_proxy_accepts_host_port_and_rejects_bad_values():
    from pet.config import normalize_proxy

    assert normalize_proxy("") == ""
    assert normalize_proxy("   ") == ""
    assert normalize_proxy("127.0.0.1:7890") == "http://127.0.0.1:7890"
    assert normalize_proxy(" http://127.0.0.1:7890/ ") == "http://127.0.0.1:7890"
    assert (
        normalize_proxy("HTTPS://user:pass@proxy.example.com:8443")
        == "https://user:pass@proxy.example.com:8443"
    )
    # SOCKS 代理：接受 socks / socks4 / socks4a / socks5 / socks5h，缺端口补 1080
    assert normalize_proxy("socks5://127.0.0.1:1080") == "socks5://127.0.0.1:1080"
    assert normalize_proxy("socks5://127.0.0.1") == "socks5://127.0.0.1:1080"
    assert normalize_proxy("SOCKS5H://u:p@127.0.0.1") == "socks5h://u:p@127.0.0.1:1080"
    assert normalize_proxy("socks4://127.0.0.1:9050") == "socks4://127.0.0.1:9050"
    assert normalize_proxy("socks://127.0.0.1") == "socks://127.0.0.1:1080"
    for bad in (
        "ftp://127.0.0.1:1080",
        "http://",
        "http://host:notaport",
        "http://host:8080/path",
        "http://ho st:8080",
    ):
        with pytest.raises(ValueError):
            normalize_proxy(bad)


def test_http_get_uses_proxy_handler(monkeypatch):
    seen = []

    class FakeOpener:
        def open(self, request, timeout=0):
            seen.append(("open", timeout))
            return _FakeResponse([b'{"tag_name": "v9.9.9"}'])

    def fake_build(handler):
        seen.append(("proxies", dict(handler.proxies)))
        return FakeOpener()

    monkeypatch.setattr(updater.urllib.request, "build_opener", fake_build)
    data = updater._http_get(
        RELEASES_API_URL, timeout=3, proxy="127.0.0.1:7890"
    )
    assert json.loads(data)["tag_name"] == "v9.9.9"
    assert (
        "proxies",
        {"http": "http://127.0.0.1:7890", "https": "http://127.0.0.1:7890"},
    ) in seen
    assert ("open", 3) in seen


def test_check_for_update_passes_proxy_to_http_get(monkeypatch):
    monkeypatch.delenv(updater.OFFLINE_ENV, raising=False)
    seen = []

    def fake_http(url, *, timeout=0, proxy=None):
        seen.append((url, timeout, proxy))
        return json.dumps(_release_json()).encode("utf-8")

    monkeypatch.setattr(updater, "_http_get", fake_http)
    info = updater.check_for_update(
        current="0.8.2", proxy="http://127.0.0.1:7890"
    )
    assert info is not None and info.version == "0.9.0"
    assert seen == [(RELEASES_API_URL, updater.UPDATE_TIMEOUT, "http://127.0.0.1:7890")]


def test_proxy_opener_returns_none_for_empty_and_errors_on_bad_proxy():
    assert updater._proxy_opener("") is None
    with pytest.raises(updater.UpdateError):
        updater._proxy_opener("ftp://127.0.0.1:1080")


def test_socks_proxy_config_parsing():
    import socks

    assert updater._socks_proxy_config("socks5://127.0.0.1:1080") == (
        socks.SOCKS5,
        "127.0.0.1",
        1080,
        False,
        None,
        None,
    )
    assert updater._socks_proxy_config("socks5h://u%40x:p%3Aw@host:1081") == (
        socks.SOCKS5,
        "host",
        1081,
        True,
        "u@x",
        "p:w",
    )
    assert updater._socks_proxy_config("socks4://127.0.0.1") == (
        socks.SOCKS4,
        "127.0.0.1",
        1080,
        False,
        None,
        None,
    )
    assert updater._socks_proxy_config("socks4a://127.0.0.1:1080") == (
        socks.SOCKS4,
        "127.0.0.1",
        1080,
        True,
        None,
        None,
    )
    # socks:// 默认按 SOCKS5 + 远程解析处理
    assert updater._socks_proxy_config("socks://127.0.0.1")[:4] == (
        socks.SOCKS5,
        "127.0.0.1",
        1080,
        True,
    )


def test_proxy_opener_builds_socks_handler():
    opener = updater._proxy_opener("socks5://127.0.0.1:1080")
    assert any(isinstance(h, updater._SocksProxyHandler) for h in opener.handlers)


def test_socks_proxy_without_pysocks_raises(monkeypatch):
    import sys

    monkeypatch.setitem(sys.modules, "socks", None)
    with pytest.raises(updater.UpdateError):
        updater._proxy_opener("socks5://127.0.0.1:1080")


def test_download_update_passes_proxy_to_default_opener(tmp_path, monkeypatch):
    payload = _zip_bytes(tmp_path)
    seen = []

    def fake_open_url(url, *, timeout=0, proxy=None):
        seen.append((url, proxy))
        return _FakeResponse([payload], length=len(payload))

    monkeypatch.setattr(updater, "_open_url", fake_open_url)
    asset = updater.UpdateAsset(
        "DesktopPet-0.9.0-test.zip", "https://example.com/a.zip", len(payload)
    )
    dest = tmp_path / "dest"
    path = updater.download_update(asset, dest, proxy="127.0.0.1:7890")
    assert seen == [(asset.url, "127.0.0.1:7890")]
    assert path.is_file() and path.read_bytes() == payload


def test_settings_proxy_roundtrip_and_bad_config_falls_back():
    from pet.config import AppSettings, config_path

    settings = AppSettings()
    assert settings.proxy == ""
    settings.proxy = " 127.0.0.1:7890 "
    settings.save()
    assert AppSettings.load().proxy == "http://127.0.0.1:7890"

    path = config_path()
    data = json.loads(path.read_text(encoding="utf-8"))
    data["proxy"] = "socks5://127.0.0.1:1080"
    path.write_text(json.dumps(data), encoding="utf-8")
    assert AppSettings.load().proxy == "socks5://127.0.0.1:1080"

    data["proxy"] = "ftp://127.0.0.1:1080"
    path.write_text(json.dumps(data), encoding="utf-8")
    assert AppSettings.load().proxy == ""


# -- 下载 -----------------------------------------------------------------
class _FakeResponse:
    def __init__(self, chunks, length=None):
        self._chunks = list(chunks)
        self.headers = {} if length is None else {"Content-Length": str(length)}

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self, size=-1):
        return self._chunks.pop(0) if self._chunks else b""


def _zip_bytes(tmp_path: Path, names=("DesktopPet.exe",)) -> bytes:
    path = tmp_path / "payload.zip"
    with zipfile.ZipFile(path, "w") as zf:
        for name in names:
            zf.writestr(name, b"payload")
    return path.read_bytes()


def test_download_update_writes_valid_zip_and_reports_progress(tmp_path):
    payload = _zip_bytes(tmp_path)
    chunks = [payload[:10], payload[10:]]
    asset = updater.UpdateAsset("DesktopPet-0.9.0-test.zip", "https://example.com/a.zip", len(payload))
    seen = []

    def opener(url, timeout=0):
        assert url == asset.url
        return _FakeResponse(chunks, length=len(payload))

    path = updater.download_update(
        asset, tmp_path, progress=lambda done, total: seen.append((done, total)), opener=opener
    )
    assert path == tmp_path / "DesktopPet-0.9.0-test.zip"
    assert path.is_file() and path.read_bytes() == payload
    assert not path.with_name(path.name + ".part").exists()
    assert seen and seen[-1] == (len(payload), len(payload))


def test_download_update_rejects_non_zip_and_cleans_up(tmp_path):
    dest = tmp_path / "dest"
    asset = updater.UpdateAsset("update.zip", "https://example.com/a.zip")
    opener = lambda url, timeout=0: _FakeResponse([b"not a zip"])
    with pytest.raises(updater.UpdateError) as caught:
        updater.download_update(asset, dest, opener=opener)
    assert "zip" in str(caught.value)
    assert list(dest.glob("*")) == []


def test_download_update_rejects_bad_url(tmp_path):
    for url in ("ftp://example.com/a.zip", "http://example.com/a.zip"):
        asset = updater.UpdateAsset("update.zip", url)
        with pytest.raises(updater.UpdateError):
            updater.download_update(asset, tmp_path, opener=lambda *a, **k: None)


def test_download_update_rejects_oversized_package(tmp_path):
    payload = _zip_bytes(tmp_path)
    asset = updater.UpdateAsset(
        "big.zip", "https://example.com/a.zip", updater.MAX_DOWNLOAD_BYTES + 1
    )
    opener = lambda url, timeout=0: _FakeResponse([payload])
    dest = tmp_path / "dest"
    with pytest.raises(updater.UpdateError) as caught:
        updater.download_update(asset, dest, opener=opener)
    assert "MB" in str(caught.value)
    assert list(dest.glob("*")) == []


def test_download_update_can_be_cancelled(tmp_path):
    payload = _zip_bytes(tmp_path)
    asset = updater.UpdateAsset("cancel.zip", "https://example.com/a.zip")
    opener = lambda url, timeout=0: _FakeResponse([payload[:10], payload[10:]])
    dest = tmp_path / "dest"
    with pytest.raises(updater.UpdateCancelled):
        updater.download_update(
            asset, dest, opener=opener, should_cancel=lambda: True
        )
    assert list(dest.glob("*")) == []


def test_download_update_wraps_network_error(tmp_path):
    asset = updater.UpdateAsset("x.zip", "https://example.com/a.zip")

    def boom(url, timeout=0):
        raise OSError("connection reset")

    with pytest.raises(updater.UpdateError) as caught:
        updater.download_update(asset, tmp_path, opener=boom)
    assert "connection reset" in str(caught.value)


# -- 解压 / 找可执行文件 ---------------------------------------------------
def test_stage_update_finds_windows_exe(tmp_path):
    archive = tmp_path / "update.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("DesktopPet-0.9.0-windows-x86_64/DesktopPet.exe", b"exe")
        zf.writestr("DesktopPet-0.9.0-windows-x86_64/README.txt", b"readme")
    payload = updater.stage_update(archive, tmp_path / "staging", windows=True)
    assert payload.name == "DesktopPet.exe"
    assert payload.read_bytes() == b"exe"


def test_stage_update_finds_mac_app_and_linux_binary(tmp_path):
    mac_archive = tmp_path / "mac.zip"
    with zipfile.ZipFile(mac_archive, "w") as zf:
        zf.writestr("DesktopPet.app/Contents/MacOS/DesktopPet", b"bin")
    payload = updater.stage_update(mac_archive, tmp_path / "mac", windows=False)
    assert payload.name == "DesktopPet.app" and payload.is_dir()

    linux_archive = tmp_path / "linux.zip"
    with zipfile.ZipFile(linux_archive, "w") as zf:
        zf.writestr("DesktopPet", b"bin")
    payload = updater.stage_update(linux_archive, tmp_path / "linux", windows=False)
    assert payload.name == "DesktopPet" and payload.read_bytes() == b"bin"


def test_stage_update_rejects_path_traversal(tmp_path):
    archive = tmp_path / "evil.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("../evil.txt", b"x")
        zf.writestr("DesktopPet.exe", b"exe")
    with pytest.raises(updater.UpdateError) as caught:
        updater.stage_update(archive, tmp_path / "staging", windows=True)
    assert not (tmp_path / "evil.txt").exists()
    assert "非法路径" in str(caught.value)


def test_stage_update_rejects_too_many_files(tmp_path):
    archive = tmp_path / "many.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        for index in range(updater.MAX_ZIP_FILES + 1):
            zf.writestr(f"f{index}.txt", b"")
    with pytest.raises(updater.UpdateError):
        updater.stage_update(archive, tmp_path / "staging", windows=True)


def test_stage_update_requires_executable(tmp_path):
    archive = tmp_path / "empty.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("README.txt", b"nothing")
    with pytest.raises(updater.UpdateError) as caught:
        updater.stage_update(archive, tmp_path / "staging", windows=True)
    assert "可执行文件" in str(caught.value)


# -- 替换脚本 -------------------------------------------------------------
def test_install_target_handles_macos_app_bundle(tmp_path, monkeypatch):
    app = tmp_path / "DesktopPet.app"
    exe = app / "Contents" / "MacOS" / "DesktopPet"
    monkeypatch.setattr(sys, "platform", "darwin")
    assert updater.install_target(exe) == app.resolve()

    monkeypatch.setattr(sys, "platform", "linux")
    assert updater.install_target(exe) == exe


def test_install_script_builders_quote_paths_and_wait_for_pid():
    payload = Path("C:/tmp/Desktop Pet's/DesktopPet.exe")
    target = Path("C:/Program Files/DesktopPet/DesktopPet.exe")

    ps = updater.windows_install_script(payload, target, 4321)
    assert "Wait-Process -Id 4321 -Timeout 30" in ps
    assert "Desktop Pet''s" in ps  # PowerShell 单引号转义
    assert "Copy-Item -LiteralPath $source" in ps
    assert "Start-Process -FilePath $target" in ps
    assert "Remove-Item -LiteralPath $MyInvocation.MyCommand.Path" in ps

    sh_text = updater.posix_install_script(payload, target, 4321)
    assert "kill -0 4321" in sh_text
    assert "Desktop Pet'\\''s" in sh_text  # sh 单引号转义
    assert 'mv -f "$src" "$dst"' in sh_text
    assert 'chmod +x "$dst/Contents/MacOS/DesktopPet"' in sh_text
    assert 'nohup "$dst"' in sh_text


def test_schedule_install_writes_script_and_spawns_detached(tmp_path):
    payload = tmp_path / "staging" / "DesktopPet.exe"
    payload.parent.mkdir()
    payload.write_bytes(b"exe")
    target = tmp_path / "app" / "DesktopPet.exe"
    spawned = []

    script = updater.schedule_install(
        payload,
        target=target,
        pid=777,
        spawn=spawned.append,
        folder=tmp_path / "updates",
    )
    assert script.is_file()
    assert len(spawned) == 1
    cmd = spawned[0]
    if sys.platform == "win32":
        assert script.name == "apply-update.ps1"
        assert cmd[:4] == ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass"]
        assert str(script) in cmd
        raw = script.read_bytes()
        assert raw.startswith(b"\xef\xbb\xbf")  # PS 5.1 读 UTF-8 需要 BOM
        assert "777" in raw.decode("utf-8-sig")
    else:
        assert script.name == "apply-update.sh"
        assert cmd == ["/bin/sh", str(script)]
        assert script.stat().st_mode & 0o111


def test_schedule_install_reports_spawn_failure(tmp_path):
    payload = tmp_path / "DesktopPet.exe"
    payload.write_bytes(b"exe")

    def boom(cmd):
        raise OSError("no powershell")

    with pytest.raises(updater.UpdateError) as caught:
        updater.schedule_install(
            payload, target=tmp_path / "t.exe", pid=1, spawn=boom, folder=tmp_path
        )
    assert "no powershell" in str(caught.value)


def test_can_self_update_requires_frozen(monkeypatch):
    monkeypatch.delattr(sys, "frozen", raising=False)
    assert updater.is_frozen() is False
    assert updater.can_self_update() is False
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    assert updater.can_self_update() is True


# -- 更新对话框 -------------------------------------------------------------
def _info(notes="## 改动\n- 更新检测", assets=True):
    tag = updater.platform_tag()
    items = (
        [
            {
                "name": f"DesktopPet-0.9.0-{tag}.zip",
                "browser_download_url": "https://example.com/update.zip",
                "size": 2048,
            }
        ]
        if assets
        else []
    )
    return updater.parse_release(_release_json(assets=items, body=notes))


def _wait_until(predicate, timeout=3.0):
    from PySide6.QtWidgets import QApplication

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        QApplication.processEvents()
        if predicate():
            return True
        time.sleep(0.01)
    QApplication.processEvents()
    return predicate()


def test_update_dialog_up_to_date_and_error_states(qapp):
    from pet.updatedialog import UpdateDialog

    fresh = UpdateDialog(None, current="0.8.2")
    try:
        assert fresh.title_label.text() == tr("已是最新版本")
        assert "0.8.2" in fresh.body_label.text()
        assert fresh.install_button.isHidden()
    finally:
        fresh.close()

    failed = UpdateDialog(None, current="0.8.2", error="网络不可用")
    try:
        assert failed.title_label.text() == tr("检查更新失败")
        assert failed.body_label.text() == "网络不可用"
        assert failed.install_button.isHidden()
    finally:
        failed.close()


def test_update_dialog_shows_new_version_and_notes(qapp):
    from pet.updatedialog import UpdateDialog

    info = _info()
    dialog = UpdateDialog(info, current="0.8.2", can_install=True)
    try:
        assert dialog.title_label.text() == tr("发现新版本 v{version}", version="0.9.0")
        assert "0.8.2" in dialog.body_label.text() and "0.9.0" in dialog.body_label.text()
        assert dialog.notes_view is not None
        assert "更新检测" in dialog.notes_view.toPlainText()
        assert dialog.install_button.isEnabled()
        assert dialog.page_button.isVisible() or not dialog.isVisible()
    finally:
        dialog.close()


def test_update_dialog_disables_install_when_source_run(qapp):
    from pet.updatedialog import UpdateDialog

    dialog = UpdateDialog(_info(), current="0.8.2", can_install=False)
    try:
        assert not dialog.install_button.isEnabled()
        assert "源码" in dialog.hint_label.text()
    finally:
        dialog.close()


def test_update_dialog_hints_missing_platform_asset(qapp):
    from pet.updatedialog import UpdateDialog

    dialog = UpdateDialog(_info(assets=False), current="0.8.2", can_install=True)
    try:
        assert not dialog.install_button.isEnabled()
        assert "安装包" in dialog.hint_label.text()
    finally:
        dialog.close()


def test_update_dialog_installs_and_signals_scheduled(qapp, tmp_path, monkeypatch):
    from pet.updatedialog import UpdateDialog

    info = _info()
    archive = tmp_path / "update.zip"
    archive.write_bytes(b"zip")
    payload = tmp_path / "staging" / "DesktopPet.exe"
    payload.parent.mkdir()
    payload.write_bytes(b"exe")
    scheduled = []
    downloaded = []

    def fake_download(asset, dest_dir=None, *, progress=None, should_cancel=None, **kwargs):
        downloaded.append(asset.name)
        if progress is not None:
            progress(512, 1024)
            progress(1024, 1024)
        return archive

    monkeypatch.setattr(updater, "download_update", fake_download)
    monkeypatch.setattr(updater, "stage_update", lambda path, staging_dir=None: payload)
    monkeypatch.setattr(
        updater,
        "schedule_install",
        lambda path, *a, **k: scheduled.append(path) or tmp_path / "apply.ps1",
    )

    dialog = UpdateDialog(info, current="0.8.2", can_install=True)
    emitted = []
    dialog.installScheduled.connect(lambda: emitted.append(True))
    try:
        dialog.install_button.click()
        assert _wait_until(lambda: bool(scheduled))
        assert _wait_until(lambda: bool(emitted))
        assert downloaded and downloaded[0].endswith(".zip")
        assert scheduled == [payload]
        assert dialog.status_label.text() == tr("正在安装更新并重启…")
        assert dialog.progress.value() == 100
        assert not dialog.close_button.isEnabled()
    finally:
        dialog.close()


def test_update_dialog_reports_download_failure(qapp, tmp_path, monkeypatch):
    from pet.updatedialog import UpdateDialog

    def boom(*args, **kwargs):
        raise updater.UpdateError("网络中断了")

    monkeypatch.setattr(updater, "download_update", boom)
    dialog = UpdateDialog(_info(), current="0.8.2", can_install=True)
    try:
        dialog.install_button.click()
        assert _wait_until(
            lambda: tr("更新失败：{error}", error="网络中断了") in dialog.status_label.text()
        )
        assert dialog.install_button.isEnabled()  # 可以重试
        assert "color" in dialog.status_label.styleSheet()
    finally:
        dialog.close()


def test_update_dialog_reports_cancel(qapp, monkeypatch):
    from pet.updatedialog import UpdateDialog

    def cancel(*args, **kwargs):
        raise updater.UpdateCancelled("cancelled")

    monkeypatch.setattr(updater, "download_update", cancel)
    dialog = UpdateDialog(_info(), current="0.8.2", can_install=True)
    try:
        dialog.install_button.click()
        assert _wait_until(
            lambda: dialog.status_label.text() == tr("已取消下载更新")
        )
        assert dialog.install_button.isEnabled()
    finally:
        dialog.close()


def test_update_dialog_page_button_opens_release_url(qapp, monkeypatch):
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QDesktopServices

    from pet.updatedialog import UpdateDialog

    opened = []
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda url: opened.append(url) or True)
    info = _info()
    dialog = UpdateDialog(info, current="0.8.2", can_install=True)
    try:
        dialog.page_button.click()
        assert [url.toString() for url in opened] == [info.page_url]
    finally:
        dialog.close()


# -- 控制器 / 托盘 / 设置页接线 ---------------------------------------------
def test_tray_has_check_update_item_and_notification_click(controller):
    actions = {a.text(): a for a in controller.tray._menu.actions()}
    assert "检查更新…" in actions
    assert not actions["检查更新…"].icon().isNull()

    clicked = []
    controller.tray.updateNotificationClicked.connect(lambda: clicked.append(True))
    notified = []
    controller.tray.notify = lambda title, message: notified.append((title, message))
    controller.tray.notify_update("0.9.0")
    assert controller.tray._pending_update_version == "0.9.0"
    assert notified and "0.9.0" in notified[0][0]
    controller.tray._tray.messageClicked.emit()
    assert clicked == [True]
    # 没有待处理版本时再点通知不会重复触发
    controller.tray._tray.messageClicked.emit()
    assert clicked == [True]


def test_pet_menu_has_check_update_item(controller):
    menu = controller._build_pet_menu()
    try:
        titles = [a.text() for a in menu.actions()]
        assert "检查更新…" in titles
    finally:
        menu.close()


def test_settings_update_checkbox_and_button(controller):
    from pet.config import AppSettings

    controller.open_settings()
    dialog = controller._dialog
    assert dialog.update_check.isChecked() is True
    assert dialog.basic_page.isAncestorOf(dialog.update_check)
    assert dialog.check_update_button.objectName() == "accent"
    assert dialog.info_page.isAncestorOf(dialog.check_update_button)

    dialog.update_check.setChecked(False)
    assert controller.settings.check_updates is False
    assert dialog.result_settings().check_updates is False
    assert AppSettings.load().check_updates is False


def test_settings_proxy_field_validation_and_apply(controller):
    from pet.config import AppSettings

    controller.open_settings()
    dialog = controller._dialog
    assert dialog.basic_page.isAncestorOf(dialog.proxy_edit)
    assert dialog.proxy_edit.text() == ""
    assert dialog.proxy_error.isHidden()

    dialog.proxy_edit.setText("127.0.0.1:7890")
    assert dialog.proxy_error.isHidden()
    assert dialog.result_settings().proxy == "http://127.0.0.1:7890"
    assert controller.settings.proxy == "http://127.0.0.1:7890"
    assert AppSettings.load().proxy == "http://127.0.0.1:7890"

    dialog.proxy_edit.setText("socks5://127.0.0.1:1080")
    assert dialog.proxy_error.isHidden()
    assert dialog.result_settings().proxy == "socks5://127.0.0.1:1080"
    assert controller.settings.proxy == "socks5://127.0.0.1:1080"

    dialog.proxy_edit.setText("ftp://127.0.0.1:1080")
    assert not dialog.proxy_error.isHidden()
    assert dialog._proxy_valid() is False
    # 非法输入不落盘、不覆盖上一个合法值
    assert dialog.result_settings().proxy == "socks5://127.0.0.1:1080"
    assert controller.settings.proxy == "socks5://127.0.0.1:1080"
    assert AppSettings.load().proxy == "socks5://127.0.0.1:1080"

    dialog.proxy_edit.setText("127.0.0.1:7890")
    dialog.close()
    assert controller.settings.proxy == "http://127.0.0.1:7890"
    assert AppSettings.load().proxy == "http://127.0.0.1:7890"


def test_manual_check_uses_configured_proxy(controller, monkeypatch):
    monkeypatch.delenv(updater.OFFLINE_ENV, raising=False)
    seen = []

    def fake(**kwargs):
        seen.append(kwargs.get("proxy"))
        return None

    monkeypatch.setattr(updater, "check_for_update", fake)
    controller.settings.proxy = "http://127.0.0.1:7890"
    controller.check_for_updates(manual=False)
    assert _wait_until(lambda: bool(seen))
    assert seen == ["http://127.0.0.1:7890"]
    assert _wait_until(lambda: controller._update_checker is None)


def test_update_dialog_download_passes_proxy(qapp, monkeypatch):
    from pet.updatedialog import UpdateDialog

    seen = []

    def fake_download(asset, dest_dir=None, *, progress=None, should_cancel=None, proxy=None, **kwargs):
        seen.append(proxy)
        raise updater.UpdateError("stop")

    monkeypatch.setattr(updater, "download_update", fake_download)
    dialog = UpdateDialog(
        _info(), current="0.8.2", can_install=True, proxy="http://127.0.0.1:7890"
    )
    try:
        dialog.install_button.click()
        assert _wait_until(lambda: bool(seen))
        assert seen == ["http://127.0.0.1:7890"]
    finally:
        dialog.close()


def test_manual_check_reports_offline(controller):
    assert controller._update_dialog is None
    controller.check_for_updates(manual=True)
    dialog = controller._update_dialog
    assert dialog is not None and dialog.isVisible()
    assert dialog.title_label.text() == tr("检查更新失败")
    assert dialog.body_label.text() == tr("当前离线，无法检查更新")
    dialog.close()
    from PySide6.QtWidgets import QApplication

    QApplication.processEvents()
    assert controller._update_dialog is None


def test_manual_check_is_async_and_shows_checking_state(controller, monkeypatch):
    import threading

    released = threading.Event()
    info = _info()
    monkeypatch.delenv(updater.OFFLINE_ENV, raising=False)

    def slow(**kwargs):
        assert released.wait(5.0)
        return info

    monkeypatch.setattr(updater, "check_for_update", slow)
    started = time.monotonic()
    controller.check_for_updates(manual=True)
    elapsed = time.monotonic() - started
    try:
        # 主线程立刻返回，并且马上有「正在检查更新…」反馈，不干等网络
        assert elapsed < 0.5
        dialog = controller._update_dialog
        assert dialog is not None and dialog.isVisible()
        assert dialog.is_checking
        assert dialog.title_label.text() == tr("正在检查更新…")
        assert dialog.progress.isVisible() and dialog.progress.minimum() == 0
        assert dialog.progress.maximum() == 0  # 忙碌态
        assert dialog.install_button.isHidden()
        assert dialog.close_button.text() == tr("取消")

        # 检查还在后台跑的时候，主线程事件循环照常转（能跑定时器）
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QApplication

        ticks = []
        timer = QTimer()
        timer.timeout.connect(lambda: ticks.append(1))
        timer.start(10)
        deadline = time.monotonic() + 0.3
        while time.monotonic() < deadline:
            QApplication.processEvents()
            time.sleep(0.01)
        timer.stop()
        assert ticks, "后台检查期间主线程事件循环被卡住了"
        assert dialog.is_checking  # 还没回来，窗口保持忙碌态

        released.set()
        assert _wait_until(
            lambda: controller._update_dialog is not None
            and not controller._update_dialog.is_checking
        )
        assert controller._update_checker is None  # 手工检查完成后也要清掉
        dialog = controller._update_dialog
        assert dialog.isVisible()
        assert "0.9.0" in dialog.title_label.text()
        assert controller._update_info is info
    finally:
        released.set()
        if controller._update_dialog is not None:
            controller._update_dialog.close()
        _wait_until(lambda: controller._update_checker is None)

    # 再查一次仍然可用（之前如果没清 _update_checker 就会一直被跳过）
    controller.check_for_updates(manual=True)
    assert _wait_until(
        lambda: controller._update_dialog is not None
        and not controller._update_dialog.is_checking
    )
    controller._update_dialog.close()


def test_manual_check_failure_shows_error_dialog(controller, monkeypatch):
    monkeypatch.delenv(updater.OFFLINE_ENV, raising=False)

    def boom(**kwargs):
        raise updater.UpdateError("GitHub 连不上")

    monkeypatch.setattr(updater, "check_for_update", boom)
    controller.check_for_updates(manual=True)
    assert controller._update_dialog is not None  # 先开「正在检查更新…」，不阻塞
    assert _wait_until(
        lambda: controller._update_dialog is not None
        and not controller._update_dialog.is_checking
    )
    assert controller._update_checker is None
    dialog = controller._update_dialog
    assert dialog.title_label.text() == tr("检查更新失败")
    assert dialog.body_label.text() == "GitHub 连不上"
    dialog.close()


def test_manual_check_dismissing_checking_dialog_drops_late_result(controller, monkeypatch):
    import threading

    released = threading.Event()
    info = _info()
    monkeypatch.delenv(updater.OFFLINE_ENV, raising=False)

    def slow(**kwargs):
        released.wait(5.0)
        return info

    monkeypatch.setattr(updater, "check_for_update", slow)
    try:
        controller.check_for_updates(manual=True)
        dialog = controller._update_dialog
        assert dialog is not None and dialog.is_checking
        dialog.close()  # 用户等不及先关掉「正在检查更新…」
        assert _wait_until(lambda: controller._update_dialog is None)
        released.set()
        assert _wait_until(lambda: controller._update_checker is None)
        # 结果回来也别再弹出一个窗口
        from PySide6.QtWidgets import QApplication

        QApplication.processEvents()
        assert controller._update_dialog is None
    finally:
        released.set()
        _wait_until(lambda: controller._update_checker is None)


def test_update_dialog_checking_state_and_apply_result(qapp):
    from pet.updatedialog import UpdateDialog

    dialog = UpdateDialog(None, current="0.8.2", checking=True)
    dialog.show()
    try:
        assert dialog.is_checking
        assert dialog.title_label.text() == tr("正在检查更新…")
        assert dialog.body_label.text() == tr("正在向 GitHub 查询最新版本，请稍候。")
        assert dialog.progress.isVisible() and dialog.progress.maximum() == 0
        assert dialog.install_button.isHidden()
        assert dialog.page_button.isHidden()
        assert dialog.close_button.text() == tr("取消")

        dialog.apply_result(None)
        assert not dialog.is_checking
        assert dialog.title_label.text() == tr("已是最新版本")
        assert "0.8.2" in dialog.body_label.text()
        assert not dialog.progress.isVisible()
        assert dialog.close_button.text() == tr("关闭")
    finally:
        dialog.close()

    failed = UpdateDialog(None, current="0.8.2", checking=True)
    try:
        failed.apply_result(None, error="网络不可用")
        assert not failed.is_checking
        assert failed.title_label.text() == tr("检查更新失败")
        assert failed.body_label.text() == "网络不可用"
    finally:
        failed.close()

    found = UpdateDialog(None, current="0.8.2", checking=True)
    found.show()
    try:
        found.apply_result(_info())
        assert not found.is_checking
        assert "0.9.0" in found.title_label.text()
        assert found.notes_view is not None
        assert not found.install_button.isHidden()
    finally:
        found.close()


def test_auto_check_notifies_tray_and_notification_opens_dialog(controller):
    from PySide6.QtCore import QObject

    info = _info()
    notified = []
    controller.tray.notify_update = lambda version: notified.append(version)
    checker = QObject()
    controller._on_update_checked(info, False, checker)
    assert notified == ["0.9.0"]
    assert controller._update_info is info
    assert controller._update_dialog is None

    # 点托盘通知 → 打开更新对话框
    controller.tray._pending_update_version = "0.9.0"
    controller.tray._tray.messageClicked.emit()
    assert controller._update_dialog is not None
    assert controller._update_dialog.isVisible()
    controller._update_dialog.close()


def test_auto_check_skipped_when_disabled_or_offline(controller, monkeypatch):
    scheduled = []
    monkeypatch.setattr(
        "pet.app.QTimer.singleShot",
        lambda ms, fn: scheduled.append((ms, fn)),
    )
    # conftest 里 DESKTOP_PET_OFFLINE=1：自动检查不排程
    controller._maybe_auto_check_update()
    assert scheduled == []

    monkeypatch.delenv(updater.OFFLINE_ENV, raising=False)
    controller.settings.check_updates = False
    controller._maybe_auto_check_update()
    assert scheduled == []

    controller.settings.check_updates = True
    controller._maybe_auto_check_update()
    assert len(scheduled) == 1 and scheduled[0][0] == 4_000
