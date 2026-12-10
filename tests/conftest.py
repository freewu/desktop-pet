"""pytest 公共夹具：使用离屏后端，避免测试时弹出窗口。"""

from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def qapp():
    app = QApplication.instance() or QApplication([])
    app.setApplicationName("DesktopPet")
    app.setOrganizationName("DesktopPet")
    app.setQuitOnLastWindowClosed(False)
    yield app


@pytest.fixture(autouse=True)
def isolated_home(tmp_path, monkeypatch):
    """把配置目录、Codex 宠物目录和 home 全部指向临时目录。

    否则开发机上 ``~/.codex/pets`` 里真实存在的宠物会混进扫描结果，
    让断言依赖运行环境。
    """
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("DESKTOP_PET_HOME", str(home))
    # 测试里一律不联网：市场页的 favicon 抓取会被这个开关挡住（只读缓存）
    monkeypatch.setenv("DESKTOP_PET_OFFLINE", "1")
    monkeypatch.setenv("CODEX_HOME", str(home / ".codex"))
    monkeypatch.setattr(Path, "home", staticmethod(lambda: home))
    return home


@pytest.fixture
def controller(qapp):
    """真实控制器（窗口 / 托盘 / 设置页），测试结束负责收干净。"""
    from pet.app import PetApplication

    controller = PetApplication(qapp)
    controller.start()
    yield controller
    controller.window.hide()
    if controller._dialog is not None:
        controller._dialog.close()
    controller.tray.hide()
