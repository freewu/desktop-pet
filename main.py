"""桌面宠物 · 启动入口。

用 PySide6 加载 Codex Pet（8x9 / 8x11 精灵图集）并显示在桌面上，
通过系统托盘打开设置页面、切换宠物。
"""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pet import APP_NAME, __version__  # noqa: E402
from pet.app import PetApplication  # noqa: E402
from pet.singleinstance import SingleInstance  # noqa: E402


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("DesktopPet")
    app.setApplicationDisplayName(APP_NAME)
    app.setOrganizationName("DesktopPet")
    app.setApplicationVersion(__version__)
    app.setQuitOnLastWindowClosed(False)

    guard = SingleInstance(app)
    if not guard.try_acquire():
        return 0

    controller = PetApplication(app)
    controller.start()
    guard.activated.connect(controller.show_settings_and_pet)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
