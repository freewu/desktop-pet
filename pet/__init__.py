"""Desktop Pet - 基于 PySide6 的 Codex Pet 桌面宠物。"""

__version__ = "0.9.6"
APP_NAME = "Desktop Pet"

#: 项目主页 / Issue / 发布页（设置页「信息」tab 与出错提示用）。
PROJECT_URL = "https://github.com/freewu/desktop-pet"
ISSUES_URL = f"{PROJECT_URL}/issues/new"
RELEASES_URL = f"{PROJECT_URL}/releases"
#: GitHub 最新 Release 的 API（更新检测用）。
RELEASES_API_URL = "https://api.github.com/repos/freewu/desktop-pet/releases/latest"
#: GitHub Release 的 Atom 订阅（API 被限流时的备用来源，不计入 API 限额）。
RELEASES_FEED_URL = f"{PROJECT_URL}/releases.atom"
#: 开发者信息（LICENSE 里的作者）。
AUTHOR = "bluefrog"
AUTHOR_EMAIL = "bluefrog.wu@gmail.com"
LICENSE_NAME = "MIT"
