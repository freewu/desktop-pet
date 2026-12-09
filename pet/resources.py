"""随程序一起分发的静态资源（目前是应用图标 logo.png）。"""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtGui import QIcon

APP_ICON_FILE = "logo.png"


def project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def resource_path(name: str) -> Path | None:
    """按「PyInstaller 解包目录 → 仓库根目录」的顺序查找资源。

    PyInstaller ``--onefile`` 运行时会把 ``--add-data`` 的内容解包到
    ``sys._MEIPASS``；开发态直接读仓库根目录。找不到返回 ``None``，
    调用方需要容忍资源缺失（不能因为少了图标就跑不起来）。
    """
    candidates: list[Path] = []
    bundle = getattr(sys, "_MEIPASS", None)
    if bundle:
        candidates.append(Path(bundle) / name)
    candidates.append(project_root() / name)
    for path in candidates:
        if path.is_file():
            return path
    return None


_icon: QIcon | None = None


def app_icon() -> QIcon:
    """应用图标（窗口 / 托盘共用）。资源缺失时返回空图标，不影响运行。"""
    global _icon
    if _icon is None:
        path = resource_path(APP_ICON_FILE)
        _icon = QIcon(str(path)) if path is not None else QIcon()
    return _icon
