"""应用图标资源（logo.png / logo.ico）的加载测试。"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pet import resources  # noqa: E402


@pytest.fixture(autouse=True)
def _reset_icon_cache(monkeypatch):
    """``app_icon`` 有模块级缓存，每个用例都从干净状态开始。"""
    monkeypatch.setattr(resources, "_icon", None)
    return None


def test_resource_path_finds_logo():
    path = resources.resource_path(resources.APP_ICON_FILE)
    assert path is not None
    assert path.is_file()


def test_resource_path_prefers_pyinstaller_bundle(monkeypatch, tmp_path):
    bundled = tmp_path / resources.APP_ICON_FILE
    bundled.write_bytes(b"not a real png, only the lookup order matters")
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    assert resources.resource_path(resources.APP_ICON_FILE) == bundled


def test_app_icon_is_loadable(qapp):
    icon = resources.app_icon()
    assert not icon.isNull()
    assert not icon.pixmap(32, 32).isNull()


def test_app_icon_degrades_when_missing(monkeypatch):
    monkeypatch.setattr(resources, "resource_path", lambda name: None)
    assert resources.app_icon().isNull()
