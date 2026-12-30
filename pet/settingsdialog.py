"""设置窗口：浏览宠物、切换宠物、调整显示参数。"""

from __future__ import annotations

import os
import secrets
import shlex
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import (
    QObject,
    QProcess,
    QPoint,
    QRect,
    QSize,
    Qt,
    QThread,
    QTimer,
    QUrl,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QDesktopServices,
    QGuiApplication,
    QIcon,
    QPainter,
    QPixmap,
)
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLayout,
    QLineEdit,
    QLayoutItem,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QProgressDialog,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QStyledItemDelegate,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from . import (
    AUTHOR,
    AUTHOR_EMAIL,
    ISSUES_URL,
    LICENSE_NAME,
    PROJECT_URL,
    RELEASES_URL,
    __version__,
)
from .animations import DEFAULT_STATE, state_color, state_label
from .bridge import ACTIONS as BRIDGE_ACTIONS
from .i18n import AUTO_CODE, LANGUAGES, tr
from .config import (
    BUBBLE_SOUND_CHOICES,
    BUBBLE_SOUND_DEFAULT,
    BUBBLE_SOUND_OFF,
    DEFAULT_BRIDGE_PORT,
    DEFAULT_BUBBLE_BG,
    DEFAULT_BUBBLE_OPACITY,
    DEFAULT_BUBBLE_SECONDS,
    MAX_BRIDGE_PORT,
    MAX_BUBBLE_OPACITY,
    MAX_BUBBLE_SECONDS,
    MAX_PET_HEIGHT,
    MIN_BRIDGE_PORT,
    MIN_BUBBLE_OPACITY,
    MIN_BUBBLE_SECONDS,
    MIN_PET_HEIGHT,
    AppSettings,
    is_autostart_enabled,
    normalize_proxy,
    pets_dir,
    set_autostart,
)
from .importers import can_import, example_links, market_sites, sites_hint
from .bubble import normalize_color
from .favicons import PAGE_BYTES, cached_icon, fetch_icon
from .library import PetLibrary
from .logs import get_logger, log_file
from .package import PetError, PetPackage
from .resources import app_icon
from .theme import menu_icon

PET_ROLE = Qt.ItemDataRole.UserRole
#: 宠物列表每行是否置顶（由右侧图钉图标显示，不写进标签文字）
PIN_ROLE = Qt.ItemDataRole.UserRole + 1
#: 列表行最右侧图钉的可点击宽度
PIN_HIT_WIDTH = 34
#: 图钉图标边长（逻辑像素）
PIN_ICON_SIZE = 18


def _pin_icon_rect(item_rect: QRect) -> QRect:
    """列表行最右侧图钉图标的绘制区域。"""
    rect = QRect(0, 0, PIN_ICON_SIZE, PIN_ICON_SIZE)
    rect.moveCenter(item_rect.center())
    rect.moveRight(item_rect.right() - (PIN_HIT_WIDTH - PIN_ICON_SIZE) // 2)
    return rect


class _PetItemDelegate(QStyledItemDelegate):
    """在每行最右侧画置顶图钉：已置顶橙色，未置顶灰色。"""

    def __init__(self, icons: dict[bool, QIcon], parent=None) -> None:
        super().__init__(parent)
        self._icons = icons

    def paint(self, painter, option, index) -> None:
        super().paint(painter, option, index)
        pinned = bool(index.data(PIN_ROLE))
        painter.save()
        self._icons[pinned].paint(painter, _pin_icon_rect(option.rect))
        painter.restore()


class _PetListWidget(QListWidget):
    """宠物列表：最右侧图钉点一下置顶 / 取消置顶，不影响预览与当前宠物。"""

    pinClicked = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setMouseTracking(True)

    def _pin_item_at(self, pos: QPoint) -> QListWidgetItem | None:
        item = self.itemAt(pos)
        if item is None:
            return None
        rect = self.visualItemRect(item)
        hit = QRect(
            rect.right() - PIN_HIT_WIDTH + 1, rect.top(), PIN_HIT_WIDTH, rect.height()
        )
        return item if hit.contains(pos) else None

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            item = self._pin_item_at(event.position().toPoint())
            if item is not None:
                pet_id = item.data(PET_ROLE)
                if pet_id:
                    self.pinClicked.emit(str(pet_id))
                    event.accept()
                    return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._pin_item_at(event.position().toPoint()) is not None:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        else:
            self.unsetCursor()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:
        self.unsetCursor()
        super().leaveEvent(event)

#: 「大小」两侧 − / + 按钮每次调整的像素数（滑块键盘方向键也是这个步长）。
#: 一次只走 1 px，方便精细微调；按住按钮可以连续调。
SIZE_STEP = 1

#: 滑块翻页（PageUp / PageDown、点空白处）的跨度，比微调大一些。
PAGE_STEP = 10

#: 「交互 → 命令」下拉里的示例分类：(翻译键, 内部标识)。
#: 选哪一条就只显示那一条 curl，换分类不占额外高度。
COMMAND_EXAMPLES: tuple[tuple[str, str], ...] = (
    ("说一句话（文本）", "say"),
    ("说一句话（链接）", "link"),
    ("查健康状态", "health"),
)

#: 「执行」按钮跑 curl 的超时时间（毫秒）；只打本地接口，超时只是防 curl 卡住。
COMMAND_TIMEOUT_MS = 5000

#: 执行结果最多显示的字符数，避免接口回一大段 JSON 把页面撞开。
COMMAND_RESULT_MAX = 300

#: 代理地址输入框里的示例（各语言都用同一串地址，不翻译）。
PROXY_PLACEHOLDER = "http://127.0.0.1:7890"

#: 设置页里的静态文案表：(翻译键, 控件属性名, 赋值方法)。
#: 切换语言时 ``_apply_texts()`` 照这张表原地重设文字 / 提示 / 占位符，
#: 不重建窗口，也不会碰输入框里的内容与当前选中的 tab。
SETTINGS_TEXTS: tuple[tuple[str, str, str], ...] = (
    # 宠物页
    ("刷新", "refresh_button", "setText"),
    ("导入…", "import_button", "setText"),
    ("从文件夹 / .zip 文件 / 链接导入宠物", "import_button", "setToolTip"),
    ("从文件夹…", "folder_action", "setText"),
    ("从 .zip 文件…", "zip_action", "setText"),
    ("从链接导入…", "link_action", "setText"),
    ("导出 .zip…", "export_button", "setText"),
    ("把当前选中的宠物打包成一个 .zip，方便发给别人", "export_button", "setToolTip"),
    ("打开所在目录", "open_folder_button", "setText"),
    ("在文件管理器中打开选中宠物所在的文件夹（内置宠物不可用）", "open_folder_button", "setToolTip"),
    (
        "单击预览，双击切换桌面上的宠物；点右侧图钉置顶",
        "list_widget",
        "setToolTip",
    ),
    ("预览状态", "state_hint", "setText"),
    ("宠物名称", "name_edit", "setPlaceholderText"),
    ("还没有填写介绍", "desc_edit", "setPlaceholderText"),
    # 市场页
    ("宠物市场", "market_title_label", "setText"),
    (
        "点下面的卡片会在浏览器里打开对应站点；找到喜欢的宠物后复制宠物页链接，"
        "回到「宠物 → 导入… → 从链接导入…」粘贴即可安装。",
        "market_hint_label",
        "setText",
    ),
    ("从链接导入…", "market_import_button", "setText"),
    # 排行榜
    ("宠物展示时长排行榜", "leaderboard_title_label", "setText"),
    (
        "统计每只宠物在桌面上实际展示的时长（隐藏宠物时暂停计时），"
        "按累计时长从高到低排列。",
        "leaderboard_hint_label",
        "setText",
    ),
    # 基本页
    ("外观", "look_group", "setTitle"),
    ("大小", "size_label", "setText"),
    ("拖动即可实时缩放桌面上的宠物", "size_slider", "setToolTip"),
    (
        "拖动滑块或点 − / + 微调，桌面宠物会立即缩放并保存",
        "size_hint",
        "setText",
    ),
    ("行为", "behavior_group", "setTitle"),
    ("始终显示在最前面", "top_check", "setText"),
    (
        "也可在宠物右键菜单或托盘菜单里切换置顶",
        "top_check",
        "setToolTip",
    ),
    ("空闲时在桌面上散步", "wander_check", "setText"),
    ("鼠标穿透（开启后只能通过托盘操作）", "through_check", "setText"),
    ("启动", "startup_group", "setTitle"),
    ("启动时自动检查更新", "update_check", "setText"),
    (
        "发现新版本时托盘会弹一条通知，点通知就能下载并安装；也可以在「信息」里手动检查。"
        "更新代理留空则直连（或跟随系统环境变量），支持 http / https / socks4 / socks5 代理。",
        "update_hint",
        "setText",
    ),
    ("更新代理", "proxy_label", "setText"),
    (
        "检查更新和下载 GitHub Release 时使用的代理，例如 http://127.0.0.1:7890 或 socks5://127.0.0.1:1080",
        "proxy_edit",
        "setToolTip",
    ),
    (
        "代理地址格式不正确，请填写 http://主机:端口 或 socks5://主机:端口（也支持 https:// / socks4://）",
        "proxy_error",
        "setText",
    ),
    ("界面语言", "language_group", "setTitle"),
    ("语言", "language_label", "setText"),
    ("界面文字用哪种语言；选完立刻生效", "language_combo", "setToolTip"),
    (
        "选完立刻生效：托盘菜单、宠物右键菜单、悬停提示和这个设置页马上换语言。",
        "language_hint",
        "setText",
    ),
    ("打开宠物目录", "open_button", "setText"),
    ("打开日志目录", "log_button", "setText"),
    # 交互页
    ("让别的程序跟宠物说话", "interaction_title_label", "setText"),
    (
        "开启本地接口后，本机任何程序都能往宠物头顶的气泡里推消息（构建完成、下载结束…）。"
        "只监听 127.0.0.1，外部机器连不上；再配一个 access token 更安全。",
        "interaction_intro_label",
        "setText",
    ),
    ("本地接口（HTTP）", "server_box", "setTitle"),
    ("启用本地接口", "bridge_check", "setText"),
    ("监听端口", "port_label", "setText"),
    ("改完立刻生效（会重启接口）", "bridge_port", "setToolTip"),
    ("留空则不做校验（仅本机可访问）", "bridge_token", "setPlaceholderText"),
    (
        "请求需要带 X-Access-Token 头，或 Authorization: Bearer <token>",
        "bridge_token",
        "setToolTip",
    ),
    ("随机生成", "generate_button", "setText"),
    ("复制", "copy_button", "setText"),
    ("命令", "command_label", "setText"),
    ("选一条现成命令，下面只显示这一条", "command_combo", "setToolTip"),
    ("复制", "copy_command_button", "setText"),
    ("复制这条 curl 命令", "copy_command_button", "setToolTip"),
    ("执行", "run_command_button", "setText"),
    ("直接运行这条 curl 命令，结果显示在下面", "run_command_button", "setToolTip"),
    ("对话气泡", "bubble_box", "setTitle"),
    ("驻留时长", "seconds_label", "setText"),
    (" 秒", "bubble_seconds", "setSuffix"),
    ("一条消息在气泡里停留多久，到时间自动淡出", "bubble_seconds", "setToolTip"),
    ("预览气泡", "preview_button", "setText"),
    (
        "启用消息队列（逐条显示，不互相覆盖）",
        "message_queue_check",
        "setText",
    ),
    (
        "开启后接口收到的消息先排队，等上一条气泡消失再显示下一条；关闭则直接显示",
        "message_queue_check",
        "setToolTip",
    ),
    ("提示音", "sound_label", "setText"),
    (
        "气泡弹出时播放的声音（预览气泡也会响一声），选择「不播放」可关闭",
        "bubble_sound_combo",
        "setToolTip",
    ),
    ("背景色", "bubble_bg_label", "setText"),
    ("选择气泡底色", "bubble_color", "setToolTip"),
    ("不透明度", "bubble_opacity_label", "setText"),
    ("30% 很透（像玻璃），100% 完全不透明", "bubble_opacity", "setToolTip"),
    ("恢复默认", "reset_button", "setText"),
    (
        "气泡在宠物正上方，不抢焦点也不挡鼠标（带链接的消息除外，那一行能点）；宠物走动时会跟着走。",
        "bubble_hint",
        "setText",
    ),
    ("动作", "action_box", "setTitle"),
    ("动作", "action_label", "setText"),
    ("只列当前宠物图集里有的动作", "action_combo", "setToolTip"),
    ("循环", "action_loop", "setText"),
    ("勾上就一直播，直到下一次动作或点一下宠物", "action_loop", "setToolTip"),
    ("让它做这个动作", "action_button", "setText"),
    ("立刻让桌面上的宠物做一次（不改配置）", "action_button", "setToolTip"),
    ("复制", "copy_action_button", "setText"),
    ("复制这条 curl 命令", "copy_action_button", "setToolTip"),
    ("执行", "run_action_button", "setText"),
    ("直接运行这条 curl 命令，结果显示在下面", "run_action_button", "setToolTip"),
    (
        "点按钮立刻生效，不写配置；curl 跟着动作 / 循环 / 端口 / token 变。",
        "action_note",
        "setText",
    ),
    # 信息页
    (
        "在桌面上养一只 Codex Pet 小宠物：读取 8 列 × 9/11 行的精灵图集播放动画，"
        "窗口无边框、透明、可拖拽，支持文件夹 / .zip / 站点链接三种导入方式。"
        "宠物与行为在托盘菜单和设置页里切换，配置自动保存。",
        "info_intro_label",
        "setText",
    ),
    ("项目主页", "home_button", "setText"),
    ("检查更新…", "check_update_button", "setText"),
    ("向 GitHub Release 查询有没有新版本", "check_update_button", "setToolTip"),
    ("反馈问题…", "issue_button", "setText"),
    ("在浏览器里打开 GitHub Issue 新建页面", "issue_button", "setToolTip"),
)

#: 信息页左侧的标签顺序（`_info_key_labels` 与之一一对应）。
INFO_ROW_KEYS: tuple[str, ...] = (
    "项目地址",
    "提交 Issue",
    "下载最新版",
    "开发者",
    "开源协议",
    "日志文件",
)

#: 六个 tab 的标题（顺序与 ``_build_ui`` 里 addTab 的顺序一致）。
TAB_TITLES: tuple[str, ...] = ("宠物", "排行榜", "市场", "基本", "交互", "信息")


def _sound_options() -> list[tuple[str, str]]:
    """提示音下拉的 ``(配置值, 显示文案)`` 列表（文案随当前语言翻译）。"""
    return [
        (BUBBLE_SOUND_OFF, tr("不播放")),
        ("chime", tr("清脆提示音")),
        ("alert", tr("警示提示音")),
        ("success", tr("完成提示音")),
        ("beep", tr("系统蜂鸣")),
        ("wind_chime", tr("风铃声")),
        ("bell", tr("铃铛声")),
        ("phone", tr("电话音")),
        ("pop", tr("气泡音")),
        ("marimba", tr("木琴音")),
    ]


def split_curl(text: str) -> list[str]:
    """把提示里的 curl 命令拆成参数列表：跳过 `#` 注释行，按 shell 规则去引号。"""
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            return shlex.split(line, posix=True)
        except ValueError:
            return []
    return []


def run_curl(text: str, timeout_ms: int = COMMAND_TIMEOUT_MS) -> tuple[bool, str]:
    """执行一条 curl 命令并返回 ``(是否成功, 输出文本)``；不弹窗也不抛异常。"""
    tokens = split_curl(text)
    if not tokens or tokens[0].lower() not in ("curl", "curl.exe"):
        return False, tr("不是一条 curl 命令")
    process = QProcess()
    process.start(tokens[0], tokens[1:])
    if not process.waitForStarted(1000):
        return False, tr("找不到 curl：{error}", error=process.errorString())
    if not process.waitForFinished(timeout_ms):
        process.kill()
        process.waitForFinished(500)
        return False, tr(
            "执行超时（{seconds} 秒）", seconds=timeout_ms // 1000
        )
    stdout = bytes(process.readAllStandardOutput()).decode("utf-8", "replace").strip()
    stderr = bytes(process.readAllStandardError()).decode("utf-8", "replace").strip()
    if (
        process.exitStatus() != QProcess.ExitStatus.NormalExit
        or process.exitCode() != 0
    ):
        detail = stderr or stdout or tr("退出码 {code}", code=process.exitCode())
        return False, detail
    return True, stdout or stderr


logger = get_logger("settings")

#: 信息页里链接的颜色：QLabel 的链接色不归 QSS 管（默认是刺眼的 `#0000ff`），只能内联写死。
LINK_COLOR = "#6aa2ff"


def _link(url: str, text: str = "") -> str:
    """深色主题下可读的链接 HTML；``text`` 不给就显示地址本身。"""
    label = text or url
    return (
        f'<a href="{url}" style="color:{LINK_COLOR}; text-decoration:none">{label}</a>'
    )

def format_display_duration(seconds: int) -> str:
    """把累计展示秒数格式化成当前语言的「几小时几分 / 几分几秒」。"""
    total = max(0, int(seconds))
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        if minutes:
            return tr("{hours} 小时 {minutes} 分", hours=hours, minutes=minutes)
        return tr("{hours} 小时", hours=hours)
    if minutes:
        return tr("{minutes} 分 {seconds} 秒", minutes=minutes, seconds=secs)
    return tr("{seconds} 秒", seconds=secs)


STYLE = """
QDialog { background: #1e2228; }
QWidget { color: #e6e9ef; font-size: 13px; }
QListWidget {
    background: #262b33; border: 1px solid #333a44; border-radius: 10px; padding: 6px;
}
/* 选中行只用淡底色标出，不画边框 / 焦点虚线框，名字本身不高亮 */
QListWidget { outline: 0; }
/* 交互页套了滚动区：跟对话框同底色，不要默认的灰底板 */
QScrollArea#tabScroll, QScrollArea#tabScroll > QWidget > QWidget { background: transparent; }
QListWidget::item { padding: 6px 36px 6px 4px; border-radius: 8px; border: none; outline: 0; }
QListWidget::item:selected {
    background: #333c48; color: #e6e9ef; border: none; outline: 0;
}
QListWidget::item:selected:active { border: none; outline: 0; }
QListWidget::item:hover { background: #2f3742; }
QFrame#previewCard {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #2c333c, stop:1 #222831);
    border: 1px solid #333a44; border-radius: 12px;
}
QLabel#petMeta { color: #8b95a5; }
QLineEdit#petName {
    background: #262b33; border: 1px solid #333a44; border-radius: 8px;
    padding: 5px 8px; font-size: 20px; font-weight: 600; color: #e6e9ef;
}
QLineEdit#petName:focus { border-color: #4d7fe0; }
QLineEdit#petName:disabled { color: #8b95a5; background: #23272e; }
QLineEdit#petName::placeholder { color: #6b7280; }
QPlainTextEdit#petDesc {
    background: #262b33; border: 1px solid #333a44; border-radius: 8px;
    padding: 6px 8px; color: #b9c2d0;
}
QPlainTextEdit#petDesc:focus { border-color: #4d7fe0; }
QPlainTextEdit#petDesc:disabled { color: #6b7280; background: #23272e; }
QToolButton {
    background: #2c3543; border: 1px solid #3e4a5c; border-radius: 8px;
    padding: 6px 12px; color: #e6e9ef;
}
QToolButton:hover { background: #37475c; border-color: #4d5f78; }
QToolButton:pressed { background: #263141; }
QToolButton:disabled { color: #6b7280; background: #2a3038; border-color: #333a44; }
QToolButton::menu-indicator { image: none; }
QMenu {
    background: #262b33; border: 1px solid #333a44; border-radius: 8px;
    padding: 4px; color: #e6e9ef;
}
QMenu::item { padding: 6px 18px; border-radius: 6px; }
QMenu::item:selected { background: #3a4453; }
QPushButton {
    background: #2c3543; border: 1px solid #3e4a5c; border-radius: 8px;
    padding: 6px 14px; color: #e6e9ef;
}
QPushButton:hover { background: #37475c; border-color: #4d5f78; }
QPushButton:pressed { background: #263141; }
QPushButton:disabled { color: #6b7280; background: #2a3038; border-color: #333a44; }
/* 「动手做点什么」的按钮：淡蓝底 + 蓝字，跟主操作同一个色系但不抢主色 */
QPushButton#accent {
    background: rgba(61, 124, 244, 0.20);
    border: 1px solid rgba(61, 124, 244, 0.55);
    color: #c3d8ff;
}
QPushButton#accent:hover {
    background: rgba(61, 124, 244, 0.32); border-color: rgba(106, 162, 255, 0.85);
    color: #dbe8ff;
}
QPushButton#accent:pressed { background: rgba(61, 124, 244, 0.44); }
QPushButton#accent:disabled {
    background: rgba(61, 124, 244, 0.08);
    border-color: rgba(61, 124, 244, 0.25); color: #6b7280;
}
QToolButton#accent {
    background: rgba(61, 124, 244, 0.20);
    border: 1px solid rgba(61, 124, 244, 0.55);
    color: #c3d8ff;
}
QToolButton#accent:hover {
    background: rgba(61, 124, 244, 0.32); border-color: rgba(106, 162, 255, 0.85);
    color: #dbe8ff;
}
QToolButton#accent:pressed { background: rgba(61, 124, 244, 0.44); }
QToolButton#accent:disabled {
    background: rgba(61, 124, 244, 0.08);
    border-color: rgba(61, 124, 244, 0.25); color: #6b7280;
}
QPushButton#colorSwatch { padding: 0; }
QPushButton#step {
    padding: 0px; font-size: 15px; font-weight: 700; border-radius: 9px;
    min-height: 22px; color: #cfd6e2;
}
QPushButton#step:hover { background: rgba(61, 124, 244, 0.28); border-color: rgba(106, 162, 255, 0.75); color: #ffffff; }
QPushButton#step:pressed { background: rgba(61, 124, 244, 0.44); }
QFrame#leaderCard {
    background: #232830; border: 1px solid #333a44; border-radius: 12px;
}
QFrame#leaderRow {
    background: #2a3039; border: 1px solid #343d49; border-radius: 10px;
}
QFrame#leaderRow:hover { background: #2f3742; border-color: #465367; }
QLabel#leaderName { font-size: 14px; font-weight: 600; }
QLabel#leaderTime { font-size: 14px; font-weight: 600; color: #c3d8ff; }
QLabel#leaderEmpty { color: #8b95a5; padding: 22px 8px; }
QLabel#version { color: #6b7280; font-size: 12px; }
QFrame#siteCard {
    background: #262b33; border: 1px solid #333a44; border-radius: 12px;
}
QFrame#siteCard:hover { background: #2c3541; border-color: #4a5666; }
QLabel#siteTitle { font-size: 15px; font-weight: 600; }
QLabel#siteHost { color: #8b95a5; font-size: 12px; }
QLabel#siteBlurb { color: #b9c2d0; }
QLabel#siteLink { font-size: 12px; }
QLabel#hint { color: #6b7280; font-size: 12px; }
QPlainTextEdit {
    background: #262b33; border: 1px solid #333a44; border-radius: 8px;
    padding: 6px; color: #b9c2d0;
}
QProgressBar {
    background: #262b33; border: 1px solid #333a44; border-radius: 7px;
    height: 14px; text-align: center; color: #e6e9ef; font-size: 11px;
}
QProgressBar::chunk { background: #3d7cf4; border-radius: 6px; }
QLabel#infoTitle { font-size: 17px; font-weight: 600; }
QLabel#infoText { color: #b9c2d0; }
QLabel#infoKey { color: #8b95a5; }
QTabWidget::pane {
    border: 1px solid #333a44; border-radius: 10px; background: #23272e; top: -1px;
}
QTabBar::tab {
    background: transparent; color: #8b95a5; padding: 7px 18px;
    border-radius: 8px; margin-right: 6px; margin-bottom: 6px;
}
QTabBar::tab:hover { color: #e6e9ef; background: #2a3038; }
QTabBar::tab:selected { background: #333c48; color: #e6e9ef; font-weight: 600; }
QGroupBox {
    border: 1px solid #333a44; border-radius: 10px;
    margin-top: 14px; padding: 14px 12px 10px 12px;
}
QGroupBox::title {
    subcontrol-origin: margin; subcontrol-position: top left;
    left: 12px; padding: 0 6px; color: #8b95a5;
}
QPushButton#primary { background: #3d7cf4; border-color: #3d7cf4; color: #ffffff; font-weight: 600; }
QPushButton#primary:hover { background: #4b88ff; }
QPushButton#primary:pressed { background: #3670dd; }
QCheckBox { spacing: 8px; }
QSlider::groove:horizontal { height: 4px; background: #3a4453; border-radius: 2px; }
QSlider::handle:horizontal {
    width: 14px; margin: -6px 0; border-radius: 7px; background: #6aa2ff;
}
QSlider::sub-page:horizontal { background: #3d7cf4; border-radius: 2px; }
"""


def _rgb(color: str) -> tuple[int, int, int]:
    """``#rrggbb`` → ``(r, g, b)``，给标签的 rgba 底色用。"""
    value = color.lstrip("#")
    if len(value) != 6:
        return (61, 124, 244)
    return (int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16))


def _tag_style(color: str, checked: bool) -> str:
    """状态标签样式：选中时用该状态的颜色填充，未选中时只用同色描边。"""
    r, g, b = _rgb(color)
    if checked:
        return (
            f"QPushButton {{ background: {color}; border: 1px solid {color};"
            " border-radius: 9px; padding: 2px 12px; color: #10141a; font-weight: 600; }"
        )
    return (
        f"QPushButton {{ background: rgba({r}, {g}, {b}, 26);"
        f" border: 1px solid rgba({r}, {g}, {b}, 120); border-radius: 9px;"
        f" padding: 2px 12px; color: {color}; }}"
        f"QPushButton:hover {{ background: rgba({r}, {g}, {b}, 60); }}"
    )


class FlowLayout(QLayout):
    """从左到右铺开、放不下就自动换行的布局（状态标签用）。"""

    def __init__(self, parent: QWidget | None = None, spacing: int = 6) -> None:
        super().__init__(parent)
        self._items: list[QLayoutItem] = []
        self._spacing = spacing
        self.setContentsMargins(0, 0, 0, 0)

    # -- QLayout 必需接口 --------------------------------------------
    def addItem(self, item: QLayoutItem) -> None:  # noqa: N802
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int) -> QLayoutItem | None:  # noqa: N802
        if 0 <= index < len(self._items):
            return self._items[index]
        return None

    def takeAt(self, index: int) -> QLayoutItem | None:  # noqa: N802
        if 0 <= index < len(self._items):
            return self._items.pop(index)
        return None

    def expandingDirections(self):  # noqa: N802
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802
        return self._arrange(QRect(0, 0, width, 0), apply=False)

    def setGeometry(self, rect: QRect) -> None:  # noqa: N802
        super().setGeometry(rect)
        self._arrange(rect, apply=True)

    def sizeHint(self) -> QSize:  # noqa: N802
        return self.minimumSize()

    def minimumSize(self) -> QSize:  # noqa: N802
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        margins = self.contentsMargins()
        return size + QSize(
            margins.left() + margins.right(), margins.top() + margins.bottom()
        )

    # -- 内部 ---------------------------------------------------------
    def _arrange(self, rect: QRect, apply: bool) -> int:
        margins = self.contentsMargins()
        area = rect.adjusted(
            margins.left(), margins.top(), -margins.right(), -margins.bottom()
        )
        x, y, line_height = area.x(), area.y(), 0
        for item in self._items:
            hint = item.sizeHint()
            if x + hint.width() > area.right() + 1 and line_height > 0:
                x = area.x()
                y += line_height + self._spacing
                line_height = 0
            if apply:
                item.setGeometry(QRect(QPoint(x, y), hint))
            x += hint.width() + self._spacing
            line_height = max(line_height, hint.height())
        return y + line_height - rect.y() + margins.bottom()


def site_icon(letter: str, color: str, size: int = 40) -> QPixmap:
    """画站点图标：圆角方块 + 首字母（不联网，也不依赖站点 favicon）。"""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setPen(Qt.PenStyle.NoPen)
    r, g, b = _rgb(color)
    painter.setBrush(QColor(r, g, b, 46))
    painter.drawRoundedRect(0, 0, size, size, size * 0.3, size * 0.3)
    painter.setBrush(QColor(color))
    painter.drawRoundedRect(size * 0.06, size * 0.06, size * 0.88, size * 0.88, size * 0.26, size * 0.26)
    font = painter.font()
    font.setBold(True)
    font.setPixelSize(int(size * 0.52))
    painter.setFont(font)
    painter.setPen(QColor("#10141a"))
    painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, letter.upper()[:1])
    painter.end()
    return pixmap


class SiteCard(QFrame):
    """「市场」里的一个站点卡片：图标 + 名字 + 域名，点一下就打开站点。"""

    def __init__(self, source, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("siteCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(tr("在浏览器里打开 {site}", site=source.market_home()))
        self.url = source.market_home()
        self.source = source

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(6)

        head = QHBoxLayout()
        head.setSpacing(10)
        self.icon_label = QLabel()
        self._placeholder_icon = site_icon(source.market_title(), source.accent, 38)
        self.icon_label.setPixmap(self._placeholder_icon)
        self.icon_label.setFixedSize(38, 38)
        head.addWidget(self.icon_label)

        text = QVBoxLayout()
        text.setSpacing(2)
        self.title_label = QLabel(source.market_title())
        self.title_label.setObjectName("siteTitle")
        text.addWidget(self.title_label)
        self.host_label = QLabel(source.market_host())
        self.host_label.setObjectName("siteHost")
        text.addWidget(self.host_label)
        head.addLayout(text, 1)
        layout.addLayout(head)

        self.blurb_label = QLabel(tr(source.blurb))
        self.blurb_label.setObjectName("siteBlurb")
        self.blurb_label.setWordWrap(True)
        self.blurb_label.setMinimumHeight(34)
        layout.addWidget(self.blurb_label)

        self.hint_label = QLabel(tr("打开站点 ↗"))
        self.hint_label.setObjectName("siteLink")
        self.hint_label.setStyleSheet(f"color: {source.accent};")
        layout.addWidget(self.hint_label)

    def retranslate(self) -> None:
        """切换语言时就地重译卡片文字（不重抓 favicon、不重置图标）。"""
        self.title_label.setText(self.source.market_title())
        self.blurb_label.setText(tr(self.source.blurb))
        self.hint_label.setText(tr("打开站点 ↗"))
        self.setToolTip(tr("在浏览器里打开 {site}", site=self.source.market_home()))

    def set_icon_bytes(self, data: bytes) -> bool:
        """用 favicon 的原始字节换掉占位图标；解码失败就保留占位图。"""
        pixmap = QPixmap()
        if not data or not pixmap.loadFromData(data):
            logger.warning("favicon 解码失败（%s，%d B）", self.host_label.text(), len(data or b""))
            return False
        if pixmap.isNull():
            return False
        self.icon_label.setPixmap(
            pixmap.scaled(
                38,
                38,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )
        return True

    def open_site(self) -> None:
        if self.url:
            QDesktopServices.openUrl(QUrl(self.url))

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.open_site()
        super().mouseReleaseEvent(event)


class PetPreview(QWidget):
    """在设置窗口里循环播放宠物动画（可切换要预览的状态）。"""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setMinimumSize(QSize(220, 150))
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._package: PetPackage | None = None
        self._state = DEFAULT_STATE
        self._index = 0
        self._pixmap: QPixmap | None = None
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._advance)

    def set_package(self, package: PetPackage | None) -> None:
        self._package = package
        self._index = 0
        self._state = DEFAULT_STATE
        self._timer.stop()
        if package is None:
            self._pixmap = None
            self.update()
            return
        self._render()
        self._timer.start(max(60, package.spec(self._state).duration(0)))

    @property
    def state(self) -> str:
        """当前正在预览的动画状态。"""
        return self._state

    def set_state(self, state: str) -> None:
        """切换预览的状态；图集里没有这个状态就保持原样。"""
        if self._package is None or state == self._state:
            return
        if not self._package.has_state(state):
            return
        self._state = state
        self._index = 0
        self._timer.stop()
        self._render()
        self._timer.start(max(60, self._package.spec(state).duration(0)))

    def _render(self) -> None:
        if self._package is None:
            return
        self._pixmap = self._package.frame(self._state, self._index)
        self.update()

    def _advance(self) -> None:
        if self._package is None:
            return
        spec = self._package.spec(self._state)
        self._index = (self._index + 1) % spec.frames
        self._render()
        self._timer.start(max(60, spec.duration(self._index)))

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        if self._pixmap is None or self._pixmap.isNull():
            return
        target_h = min(self.height() - 20, 320)
        target_w = int(target_h * self._pixmap.width() / self._pixmap.height())
        if target_w > self.width() - 20:
            target_w = self.width() - 20
            target_h = int(target_w * self._pixmap.height() / self._pixmap.width())
        x = (self.width() - target_w) // 2
        y = (self.height() - target_h) // 2
        painter.drawPixmap(x, y, target_w, target_h, self._pixmap)


class _FaviconWorker(QThread):
    """后台抓站点 favicon（网络 + 写缓存），拿到字节后回主线程解码。"""

    loaded = Signal(str, bytes)

    def __init__(self, home: str, parent: QObject | None = None):
        super().__init__(parent)
        self._home = home

    def run(self) -> None:  # noqa: D102 - QThread 入口
        try:
            got = fetch_icon(self._home)
        except Exception as exc:  # noqa: BLE001 - 图标拿不到不该影响设置页
            logger.warning("抓取 favicon 失败（%s）：%s", self._home, exc, exc_info=exc)
            return
        if got is not None:
            data, _suffix = got
            self.loaded.emit(self._home, data)


class _UrlImportWorker(QThread):
    """后台下载链接里的宠物（不碰 QPixmap，可以在子线程里跑）。"""

    downloaded = Signal(object)  # Path：已写盘但还没注册的宠物目录
    failed = Signal(str)

    def __init__(self, library: PetLibrary, url: str, dest_root: Path, parent=None):
        super().__init__(parent)
        self._library = library
        self._url = url
        self._dest_root = dest_root

    def run(self) -> None:  # noqa: D102 - QThread 入口
        try:
            folder = self._library.download_pet(self._url, self._dest_root)
        except PetError as exc:
            logger.warning("下载宠物失败（%s）：%s", self._url, exc, exc_info=exc)
            self.failed.emit(str(exc))
        except Exception as exc:  # noqa: BLE001 - 线程里必须兜住，否则没人处理异常
            logger.exception("下载宠物时出现意外错误（%s）", self._url)
            self.failed.emit(tr("导入失败：{error}", error=exc))
        else:
            self.downloaded.emit(folder)


def _system_name() -> str:
    """「跟随系统」后面括号里显示的那门语言（跟随系统的实际结果）。"""
    from .i18n import language_name, system_language

    return language_name(system_language())


class SettingsDialog(QDialog):
    """托盘菜单弹出的设置页面。"""

    petChanged = Signal(str)
    # 任意设置项改动后立刻发出（参数是完整 AppSettings 快照，由控制器立即应用并写盘）
    settingsChanged = Signal(object)
    # 「预览气泡」按钮：让桌面上的宠物说一句
    bubblePreview = Signal(str)
    # 「让它做这个动作」：动作名（图集状态名）+ 是否循环，立刻让桌面上的宠物做一次
    actionPreviewed = Signal(str, bool)
    # 点「检查更新…」：由控制器去后台查 GitHub Release
    checkUpdateRequested = Signal()
    # 改了宠物名称 / 介绍并写回 pet.json：参数是宠物 id（控制器刷新托盘 / 悬停提示）
    petMetaChanged = Signal(str)

    def __init__(
        self,
        library: PetLibrary,
        settings: AppSettings,
        parent: QWidget | None = None,
        bridge_status: str = "",
        usage_provider: Callable[[], dict[str, int]] | None = None,
    ):
        super().__init__(parent)
        self.setWindowTitle(tr("桌面宠物 · 设置"))
        self.setModal(False)
        self.setMinimumSize(QSize(900, 720))
        self.setStyleSheet(STYLE)
        self.setWindowIcon(app_icon())

        self._library = library
        self._settings = settings.copy()
        self._pin_icons: dict[bool, QIcon] = {
            False: menu_icon("pin", "#64748b"),
            True: menu_icon("pin"),
        }
        # 初始化 / 程序内回填控件时不要触发即时生效信号
        self._initializing = True
        # 名称 / 介绍的输入用单次定时器合并，避免每敲一个字就写一次 pet.json
        self._meta_timer = QTimer(self)
        self._meta_timer.setSingleShot(True)
        self._meta_timer.setInterval(400)
        self._meta_timer.timeout.connect(self._flush_meta_edit)
        self._meta_entry_id = ""
        # 本地接口的现状（启动失败原因 / 正在监听的地址），显示在「交互」tab。
        # 这里存的是语言无关的状态（"" / "running:<port>" / "error:<详情>"），
        # 切语言时再由 _bridge_status_text() 重新翻译。
        self._bridge_status = bridge_status
        # 临时提示：复制 token 后显示一秒，切语言不丢
        self._bridge_notice = ""
        self._info_key_labels: list[QLabel] = []
        # 排行榜的实时展示时长来源（不给就用配置快照；控制器会给带当前会话的实时值）
        self._usage_provider = usage_provider
        self._leaderboard_labels: dict[str, QLabel] = {}
        self._leaderboard_order: list[str] = []
        self._leaderboard_timer = QTimer(self)
        self._leaderboard_timer.setInterval(1000)
        self._leaderboard_timer.timeout.connect(self._update_leaderboard_times)
        self._current_package: PetPackage | None = None
        self._previous_entry = None
        self._icon_queue: list[QListWidgetItem] = []
        self._icon_timer = QTimer(self)
        self._icon_timer.setInterval(1)
        self._icon_timer.timeout.connect(self._load_next_icon)
        # 从链接导入时在后台线程里下载，避免卡住界面
        self._import_worker: _UrlImportWorker | None = None
        self._import_progress: QProgressDialog | None = None
        # 市场页的 favicon：先读缓存，没有才开线程去抓
        self._favicon_workers: list[_FaviconWorker] = []

        self._build_ui()
        self._reload_pets(select_id=self._settings.pet_id)
        self._initializing = False
        self._connect_live_settings()

    # -- UI -----------------------------------------------------------
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 14)
        root.setSpacing(12)

        self.tabs = QTabWidget()
        self.pets_page = self._build_pets_tab()
        self.leaderboard_page = self._scrollable(self._build_leaderboard_tab())
        self.market_page = self._build_market_tab()
        self.basic_page = self._scrollable(self._build_basic_tab())
        self.interaction_page = self._build_interaction_tab()
        self.info_page = self._build_info_tab()
        self.tabs.addTab(self.pets_page, tr("宠物"))
        self.tabs.addTab(self.leaderboard_page, tr("排行榜"))
        self.tabs.addTab(self.market_page, tr("市场"))
        self.tabs.addTab(self.basic_page, tr("基本"))
        self.tabs.addTab(self.interaction_page, tr("交互"))
        self.tabs.addTab(self.info_page, tr("信息"))
        self.tabs.currentChanged.connect(self._on_tab_changed)
        root.addWidget(self.tabs, 1)

        # 底部：版本号（改动即时生效，不再需要确定 / 取消按钮）
        bottom = QHBoxLayout()
        bottom.setContentsMargins(0, 0, 0, 0)
        self.version_label = QLabel(tr("桌面宠物 v{version}", version=__version__))
        self.version_label.setObjectName("version")
        self.version_label.setToolTip(log_file().as_posix())
        bottom.addWidget(self.version_label)
        bottom.addStretch(1)
        root.addLayout(bottom)

    # -- tab：宠物 -----------------------------------------------------
    def _build_pets_tab(self) -> QWidget:
        page = QWidget()
        body = QHBoxLayout(page)
        body.setContentsMargins(14, 14, 14, 14)
        body.setSpacing(16)

        # 左：宠物列表 + 导入 / 导出
        left = QVBoxLayout()
        left.setSpacing(8)

        self.list_widget = _PetListWidget()
        self.list_widget.setIconSize(QSize(40, 44))
        self.list_widget.setToolTip(
            tr("单击预览，双击切换桌面上的宠物；点右侧图钉置顶")
        )
        self.list_widget.setItemDelegate(
            _PetItemDelegate(self._pin_icons, self.list_widget)
        )
        self.list_widget.pinClicked.connect(self._on_pin_clicked)
        self.list_widget.currentItemChanged.connect(self._on_item_changed)
        self.list_widget.itemDoubleClicked.connect(self._on_item_double_clicked)
        left.addWidget(self.list_widget, 1)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self.refresh_button = QPushButton(tr("刷新"))
        self.refresh_button.clicked.connect(self._on_refresh)
        buttons.addWidget(self.refresh_button)

        self.import_button = QToolButton()
        self.import_button.setText(tr("导入…"))
        self.import_button.setObjectName("accent")
        self.import_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.import_button.setToolTip(tr("从文件夹 / .zip 文件 / 链接导入宠物"))
        import_menu = QMenu(self.import_button)
        self.folder_action = import_menu.addAction(tr("从文件夹…"))
        self.folder_action.triggered.connect(self._on_import)
        self.zip_action = import_menu.addAction(tr("从 .zip 文件…"))
        self.zip_action.triggered.connect(self._on_import_zip)
        self.link_action = import_menu.addAction(tr("从链接导入…"))
        self.link_action.setToolTip(tr("粘贴宠物站点上的链接，例如\n") + "\n".join(example_links()))
        self.link_action.triggered.connect(self._on_import_url)
        self.import_button.setMenu(import_menu)
        buttons.addWidget(self.import_button)

        self.export_button = QPushButton(tr("导出 .zip…"))
        self.export_button.setToolTip(tr("把当前选中的宠物打包成一个 .zip，方便发给别人"))
        self.export_button.clicked.connect(self._on_export_zip)
        buttons.addWidget(self.export_button)

        self.open_folder_button = QPushButton(tr("打开所在目录"))
        self.open_folder_button.setToolTip(
            tr("在文件管理器中打开选中宠物所在的文件夹（内置宠物不可用）")
        )
        self.open_folder_button.clicked.connect(self._on_open_pet_folder)
        buttons.addWidget(self.open_folder_button)
        buttons.addStretch(1)
        left.addLayout(buttons)
        body.addLayout(left, 3)

        # 右：预览卡片 + 名称 / 介绍
        right = QVBoxLayout()
        right.setSpacing(12)
        body.addLayout(right, 4)

        card = QFrame()
        card.setObjectName("previewCard")
        card.setMinimumHeight(300)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(10, 10, 10, 10)
        self.preview = PetPreview()
        card_layout.addWidget(self.preview)
        state_row = QHBoxLayout()
        state_row.setSpacing(8)
        self.state_hint = QLabel(tr("预览状态"))
        self.state_hint.setStyleSheet("color: #8b95a5;")
        state_row.addWidget(self.state_hint)
        state_row.addStretch(1)
        card_layout.addLayout(state_row)
        tags_host = QWidget()
        tags_host.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        self._tags_layout = FlowLayout(tags_host, spacing=6)
        self.state_tags: dict[str, QPushButton] = {}
        self._tag_group = QButtonGroup(self)
        self._tag_group.setExclusive(True)
        card_layout.addWidget(tags_host)
        right.addWidget(card, 1)

        self.name_edit = QLineEdit("")
        self.name_edit.setObjectName("petName")
        self.name_edit.setPlaceholderText(tr("宠物名称"))
        self.name_edit.setClearButtonEnabled(True)
        right.addWidget(self.name_edit)

        self.meta_label = QLabel("")
        self.meta_label.setObjectName("petMeta")
        self.meta_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.meta_label.setWordWrap(True)
        right.addWidget(self.meta_label)

        self.desc_edit = QPlainTextEdit("")
        self.desc_edit.setObjectName("petDesc")
        self.desc_edit.setPlaceholderText(tr("还没有填写介绍"))
        self.desc_edit.setTabChangesFocus(True)
        self.desc_edit.setFixedHeight(self.fontMetrics().lineSpacing() * 3 + 18)
        right.addWidget(self.desc_edit)

        self.meta_hint = QLabel("")
        self.meta_hint.setObjectName("hint")
        self.meta_hint.setWordWrap(True)
        right.addWidget(self.meta_hint)
        return page

    # -- tab：市场 -----------------------------------------------------
    def _build_market_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        self.market_title_label = QLabel(tr("宠物市场"))
        self.market_title_label.setObjectName("infoTitle")
        layout.addWidget(self.market_title_label)

        self.market_hint_label = QLabel(
            tr(
                "点下面的卡片会在浏览器里打开对应站点；找到喜欢的宠物后复制宠物页链接，"
                "回到「宠物 → 导入… → 从链接导入…」粘贴即可安装。"
            )
        )
        self.market_hint_label.setObjectName("infoText")
        self.market_hint_label.setWordWrap(True)
        layout.addWidget(self.market_hint_label)
        layout.addSpacing(4)

        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(12)
        self.site_cards: list[SiteCard] = []
        for index, source in enumerate(market_sites()):
            card = SiteCard(source, page)
            self.site_cards.append(card)
            grid.addWidget(card, index // 2, index % 2)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        layout.addLayout(grid)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.market_import_button = QPushButton(tr("从链接导入…"))
        self.market_import_button.setObjectName("primary")
        self.market_import_button.clicked.connect(self._on_import_url)
        actions.addWidget(self.market_import_button)
        actions.addStretch(1)
        layout.addLayout(actions)
        layout.addStretch(1)
        self._load_site_icons()
        return page

    def _load_site_icons(self) -> None:
        """市场卡片图标：有缓存直接解码，没有就开后台线程抓 favicon。"""
        for card in self.site_cards:
            home = card.url
            if not home:
                continue
            data = cached_icon(home)
            if data is not None:
                if card.set_icon_bytes(data):
                    continue
            worker = _FaviconWorker(home, self)
            worker.loaded.connect(self._on_favicon_loaded)
            worker.finished.connect(lambda w=worker: self._forget_favicon_worker(w))
            self._favicon_workers.append(worker)
            worker.start()

    def _on_favicon_loaded(self, home: str, data: bytes) -> None:
        for card in self.site_cards:
            if card.url == home and card.set_icon_bytes(data):
                logger.debug("市场：%s 用上了真实 favicon", home)
                return

    def _forget_favicon_worker(self, worker: _FaviconWorker) -> None:
        if worker in self._favicon_workers:
            self._favicon_workers.remove(worker)
        worker.deleteLater()

    # -- tab：排行榜 ---------------------------------------------------
    def _build_leaderboard_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        self.leaderboard_title_label = QLabel(tr("宠物展示时长排行榜"))
        self.leaderboard_title_label.setObjectName("infoTitle")
        layout.addWidget(self.leaderboard_title_label)

        self.leaderboard_hint_label = QLabel(
            tr(
                "统计每只宠物在桌面上实际展示的时长（隐藏宠物时暂停计时），"
                "按累计时长从高到低排列。"
            )
        )
        self.leaderboard_hint_label.setObjectName("infoText")
        self.leaderboard_hint_label.setWordWrap(True)
        layout.addWidget(self.leaderboard_hint_label)
        layout.addSpacing(4)

        card = QFrame(page)
        card.setObjectName("leaderCard")
        self._leaderboard_layout = QVBoxLayout(card)
        self._leaderboard_layout.setContentsMargins(10, 10, 10, 10)
        self._leaderboard_layout.setSpacing(6)
        layout.addWidget(card)
        layout.addStretch(1)
        return page

    def _leaderboard_usage(self) -> dict[str, int]:
        """当前展示时长（秒）：优先用控制器的实时快照，否则用设置快照。"""
        raw: object = self._settings.pet_display_seconds
        if self._usage_provider is not None:
            try:
                raw = self._usage_provider()
            except Exception as exc:  # noqa: BLE001 - 统计出错只该降级显示，不该拖垮设置页
                logger.warning("读取展示时长失败：%s", exc, exc_info=exc)
                raw = self._settings.pet_display_seconds
        usage: dict[str, int] = {}
        if not isinstance(raw, dict):
            return usage
        for pet_id, seconds in raw.items():
            if isinstance(seconds, bool):
                continue
            try:
                value = int(seconds)
            except (TypeError, ValueError):
                continue
            if value > 0:
                usage[str(pet_id)] = value
        return usage

    def _leaderboard_rows(self) -> list[tuple[int, PetEntry]]:
        """按累计时长从高到低排（时长相同时按名字稳定排序）。"""
        usage = self._leaderboard_usage()
        rows = [(usage.get(entry.id, 0), entry) for entry in self._library.all_entries()]
        rows.sort(key=lambda item: (-item[0], item[1].name.lower(), item[1].id))
        return rows

    def _rebuild_leaderboard(self, rows: list[tuple[int, PetEntry]] | None = None) -> None:
        """重建排行榜行（切到这一页 / 宠物列表变化时调用）。"""
        layout = self._leaderboard_layout
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self._leaderboard_labels = {}
        self._leaderboard_order = []
        if rows is None:
            rows = self._leaderboard_rows()
        if not rows:
            empty = QLabel(tr("还没有宠物，导入一只后就会开始统计展示时长。"))
            empty.setObjectName("leaderEmpty")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setWordWrap(True)
            layout.addWidget(empty)
            return
        for rank, (seconds, entry) in enumerate(rows, 1):
            row = QFrame()
            row.setObjectName("leaderRow")
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(12, 8, 12, 8)
            row_layout.setSpacing(12)

            palette = {
                1: ("#f6c453", "rgba(246, 196, 83, 0.18)"),
                2: ("#c7d2e0", "rgba(199, 210, 224, 0.16)"),
                3: ("#d79a6b", "rgba(215, 154, 107, 0.18)"),
            }
            fg, bg = palette.get(rank, ("#8b95a5", "rgba(139, 149, 165, 0.12)"))
            rank_label = QLabel(str(rank))
            rank_label.setObjectName("leaderRank")
            rank_label.setFixedSize(26, 26)
            rank_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            rank_label.setStyleSheet(
                f"QLabel#leaderRank {{ background: {bg}; color: {fg};"
                f" border: 1px solid {fg}; border-radius: 13px; font-weight: 700; }}"
            )
            row_layout.addWidget(rank_label)

            icon_label = QLabel()
            icon_label.setFixedSize(36, 40)
            icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            thumb = entry.thumbnail(40)
            if thumb is not None and not thumb.isNull():
                icon_label.setPixmap(thumb)
            else:
                icon_label.setPixmap(site_icon(entry.name, "#3d7cf4", 36))
            row_layout.addWidget(icon_label)

            name_label = QLabel(entry.name)
            name_label.setObjectName("leaderName")
            name_label.setToolTip(str(entry.meta.folder or tr("内置宠物")))
            row_layout.addWidget(name_label, 1)

            time_label = QLabel(format_display_duration(seconds))
            time_label.setObjectName("leaderTime")
            time_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            time_label.setMinimumWidth(110)
            row_layout.addWidget(time_label)
            layout.addWidget(row)
            self._leaderboard_labels[entry.id] = time_label
            self._leaderboard_order.append(entry.id)

    def _update_leaderboard_times(self) -> None:
        """每秒刷新时长数字；排名变了就重排整页。"""
        rows = self._leaderboard_rows()
        order = [entry.id for _seconds, entry in rows]
        if order != self._leaderboard_order:
            self._rebuild_leaderboard(rows)
            return
        for seconds, entry in rows:
            label = self._leaderboard_labels.get(entry.id)
            if label is not None:
                label.setText(format_display_duration(seconds))

    def _on_tab_changed(self, index: int) -> None:
        if self.tabs.widget(index) is self.leaderboard_page:
            self._rebuild_leaderboard()
            self._leaderboard_timer.start()
        else:
            self._leaderboard_timer.stop()

    # -- tab：基本 -----------------------------------------------------
    def _build_basic_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)

        # 外观：大小 + − / + 微调
        self.look_group = QGroupBox(tr("外观"))
        look_layout = QVBoxLayout(self.look_group)
        look_layout.setSpacing(8)
        size_row = QHBoxLayout()
        self.size_label = QLabel(tr("大小"))
        size_row.addWidget(self.size_label)
        self.size_slider = QSlider(Qt.Orientation.Horizontal)
        self.size_slider.setRange(MIN_PET_HEIGHT, MAX_PET_HEIGHT)
        self.size_slider.setValue(self._settings.pet_height)
        self.size_slider.setToolTip(tr("拖动即可实时缩放桌面上的宠物"))
        self.size_slider.setSingleStep(SIZE_STEP)
        self.size_slider.setPageStep(PAGE_STEP)
        self.size_slider.valueChanged.connect(self._on_size_changed)

        # 两侧的 − / + 用于逐档微调（长按可连续调整）
        self.size_minus = self._make_step_button("−", -1, tr("调小一点"))
        size_row.addWidget(self.size_minus)
        size_row.addWidget(self.size_slider, 1)
        self.size_value = QLabel(f"{self._settings.pet_height} px")
        self.size_plus = self._make_step_button("+", 1, tr("调大一点"))
        size_row.addWidget(self.size_plus)
        self._sync_step_buttons(self.size_slider.value())
        self.size_value.setMinimumWidth(58)
        size_row.addWidget(self.size_value)
        look_layout.addLayout(size_row)

        self.size_hint = QLabel(tr("拖动滑块或点 − / + 微调，桌面宠物会立即缩放并保存"))
        self.size_hint.setObjectName("hint")
        self.size_hint.setWordWrap(True)
        look_layout.addWidget(self.size_hint)
        layout.addWidget(self.look_group)

        # 行为
        self.behavior_group = QGroupBox(tr("行为"))
        behavior_layout = QVBoxLayout(self.behavior_group)
        behavior_layout.setSpacing(8)
        self.top_check = QCheckBox(tr("始终显示在最前面"))
        self.top_check.setChecked(self._settings.always_on_top)
        self.top_check.setToolTip(
            tr("也可在宠物右键菜单或托盘菜单里切换置顶")
        )
        behavior_layout.addWidget(self.top_check)
        self.wander_check = QCheckBox(tr("空闲时在桌面上散步"))
        self.wander_check.setChecked(self._settings.wander)
        behavior_layout.addWidget(self.wander_check)

        self.through_check = QCheckBox(tr("鼠标穿透（开启后只能通过托盘操作）"))
        self.through_check.setChecked(self._settings.click_through)
        behavior_layout.addWidget(self.through_check)
        layout.addWidget(self.behavior_group)

        # 启动
        self.startup_group = QGroupBox(tr("启动"))
        startup_layout = QVBoxLayout(self.startup_group)
        startup_layout.setSpacing(8)
        self.autostart_check = QCheckBox(tr("开机自动启动"))
        self.autostart_check.setChecked(
            self._settings.autostart or is_autostart_enabled()
        )
        self.autostart_check.setEnabled(os.name == "nt")
        if os.name != "nt":
            self.autostart_check.setText(tr("开机自动启动（仅 Windows）"))
        startup_layout.addWidget(self.autostart_check)
        self.update_check = QCheckBox(tr("启动时自动检查更新"))
        self.update_check.setChecked(self._settings.check_updates)
        startup_layout.addWidget(self.update_check)
        self.update_hint = QLabel(
            tr(
                "发现新版本时托盘会弹一条通知，点通知就能下载并安装；也可以在「信息」里手动检查。"
                "更新代理留空则直连（或跟随系统环境变量），支持 http / https / socks4 / socks5 代理。"
            )
        )
        self.update_hint.setObjectName("hint")
        self.update_hint.setWordWrap(True)
        startup_layout.addWidget(self.update_hint)
        proxy_row = QHBoxLayout()
        proxy_row.setSpacing(8)
        self.proxy_label = QLabel(tr("更新代理"))
        proxy_row.addWidget(self.proxy_label)
        self.proxy_edit = QLineEdit(self._settings.proxy)
        self.proxy_edit.setPlaceholderText(PROXY_PLACEHOLDER)
        self.proxy_edit.setClearButtonEnabled(True)
        self.proxy_edit.setToolTip(
            tr("检查更新和下载 GitHub Release 时使用的代理，例如 http://127.0.0.1:7890 或 socks5://127.0.0.1:1080")
        )
        self.proxy_edit.textChanged.connect(self._on_proxy_changed)
        proxy_row.addWidget(self.proxy_edit, 1)
        startup_layout.addLayout(proxy_row)
        self.proxy_error = QLabel(
            tr("代理地址格式不正确，请填写 http://主机:端口 或 socks5://主机:端口（也支持 https:// / socks4://）")
        )
        self.proxy_error.setStyleSheet("color: #f87171; font-size: 12px;")
        self.proxy_error.setWordWrap(True)
        self.proxy_error.setVisible(False)
        startup_layout.addWidget(self.proxy_error)
        layout.addWidget(self.startup_group)

        # 语言
        self.language_group = QGroupBox(tr("界面语言"))
        language_layout = QVBoxLayout(self.language_group)
        language_layout.setSpacing(8)
        language_row = QHBoxLayout()
        language_row.setSpacing(8)
        self.language_label = QLabel(tr("语言"))
        language_row.addWidget(self.language_label)
        self.language_combo = QComboBox()
        self.language_combo.setMinimumWidth(180)
        self.language_combo.addItem(tr("跟随系统（{name}）", name=_system_name()), AUTO_CODE)
        for code, name in LANGUAGES:
            self.language_combo.addItem(name, code)
        current = self.language_combo.findData(self._settings.language)
        self.language_combo.setCurrentIndex(current if current >= 0 else 0)
        self.language_combo.setToolTip(
            tr("界面文字用哪种语言；选完立刻生效")
        )
        language_row.addWidget(self.language_combo)
        language_row.addStretch(1)
        language_layout.addLayout(language_row)
        self.language_hint = QLabel(
            tr("选完立刻生效：托盘菜单、宠物右键菜单、悬停提示和这个设置页马上换语言。")
        )
        self.language_hint.setObjectName("hint")
        self.language_hint.setWordWrap(True)
        language_layout.addWidget(self.language_hint)
        layout.addWidget(self.language_group)

        # 目录快捷入口
        extra_row = QHBoxLayout()
        extra_row.setSpacing(8)
        self.open_button = QPushButton(tr("打开宠物目录"))
        self.open_button.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(pets_dir())))
        )
        extra_row.addWidget(self.open_button)
        self.log_button = QPushButton(tr("打开日志目录"))
        self.log_button.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(log_file().parent)))
        )
        extra_row.addWidget(self.log_button)
        extra_row.addStretch(1)
        layout.addLayout(extra_row)
        layout.addStretch(1)
        return page

    def _proxy_valid(self) -> bool:
        """检查代理输入框：合法返回 True 并收起错误提示，非法则显示提示。"""
        try:
            normalize_proxy(self.proxy_edit.text())
        except ValueError:
            self.proxy_error.setVisible(True)
            return False
        self.proxy_error.setVisible(False)
        return True

    def _on_proxy_changed(self, _text: str) -> None:
        if self._proxy_valid():
            self._emit_settings()

    # -- tab：交互 -----------------------------------------------------
    def _build_interaction_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 12, 16, 10)
        layout.setSpacing(8)

        self.interaction_title_label = QLabel(tr("让别的程序跟宠物说话"))
        self.interaction_title_label.setObjectName("infoTitle")
        layout.addWidget(self.interaction_title_label)

        self.interaction_intro_label = QLabel(
            tr(
                "开启本地接口后，本机任何程序都能往宠物头顶的气泡里推消息（构建完成、下载结束…）。"
                "只监听 127.0.0.1，外部机器连不上；再配一个 access token 更安全。"
            )
        )
        self.interaction_intro_label.setObjectName("infoText")
        self.interaction_intro_label.setWordWrap(True)
        layout.addWidget(self.interaction_intro_label)
        layout.addSpacing(4)

        # 接口
        self.server_box = QGroupBox(tr("本地接口（HTTP）"))
        server_layout = QVBoxLayout(self.server_box)
        server_layout.setSpacing(6)

        self.bridge_check = QCheckBox(tr("启用本地接口"))
        self.bridge_check.setChecked(self._settings.bridge_port > 0)
        self.bridge_check.toggled.connect(self._on_bridge_toggled)
        server_layout.addWidget(self.bridge_check)

        port_row = QHBoxLayout()
        port_row.setSpacing(8)
        self.port_label = QLabel(tr("监听端口"))
        port_row.addWidget(self.port_label)
        self.bridge_port = QSpinBox()
        self.bridge_port.setRange(MIN_BRIDGE_PORT, MAX_BRIDGE_PORT)
        self.bridge_port.setValue(self._settings.bridge_port or DEFAULT_BRIDGE_PORT)
        self.bridge_port.setFixedWidth(110)
        self.bridge_port.setToolTip(tr("改完立刻生效（会重启接口）"))
        port_row.addWidget(self.bridge_port)
        self.bridge_state = QLabel()
        self.bridge_state.setObjectName("hint")
        port_row.addWidget(self.bridge_state, 1)
        server_layout.addLayout(port_row)

        token_row = QHBoxLayout()
        token_row.setSpacing(8)
        token_row.addWidget(QLabel("Access token"))
        self.bridge_token = QLineEdit(self._settings.bridge_token)
        self.bridge_token.setPlaceholderText(tr("留空则不做校验（仅本机可访问）"))
        self.bridge_token.setToolTip(tr("请求需要带 X-Access-Token 头，或 Authorization: Bearer <token>"))
        token_row.addWidget(self.bridge_token, 1)
        self.generate_button = QPushButton(tr("随机生成"))
        self.generate_button.setObjectName("accent")
        self.generate_button.clicked.connect(self._generate_token)
        token_row.addWidget(self.generate_button)
        self.copy_button = QPushButton(tr("复制"))
        self.copy_button.clicked.connect(self._copy_token)
        token_row.addWidget(self.copy_button)
        server_layout.addLayout(token_row)

        command_row = QHBoxLayout()
        command_row.setSpacing(8)
        self.command_label = QLabel(tr("命令"))
        command_row.addWidget(self.command_label)
        self.command_combo = QComboBox()
        self.command_combo.setMinimumWidth(190)
        self.command_combo.setToolTip(tr("选一条现成命令，下面只显示这一条"))
        for label, value in COMMAND_EXAMPLES:
            self.command_combo.addItem(tr(label), value)
        self.command_combo.currentIndexChanged.connect(
            lambda _index: self._refresh_bridge_hint()
        )
        command_row.addWidget(self.command_combo)
        command_row.addStretch(1)
        self.copy_command_button = QPushButton(tr("复制"))
        self.copy_command_button.setToolTip(tr("复制这条 curl 命令"))
        self.copy_command_button.clicked.connect(
            lambda: self._copy_hint(self.bridge_hint, self.copy_command_button)
        )
        command_row.addWidget(self.copy_command_button)
        self.run_command_button = QPushButton(tr("执行"))
        self.run_command_button.setToolTip(tr("直接运行这条 curl 命令，结果显示在下面"))
        self.run_command_button.clicked.connect(
            lambda: self._run_hint(self.bridge_hint, self.command_result)
        )
        command_row.addWidget(self.run_command_button)
        server_layout.addLayout(command_row)

        self.bridge_hint = QLabel()
        self.bridge_hint.setObjectName("hint")
        self.bridge_hint.setWordWrap(True)
        self.bridge_hint.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        server_layout.addWidget(self.bridge_hint)
        self.command_result = self._make_result_label()
        server_layout.addWidget(self.command_result)
        layout.addWidget(self.server_box)

        # 气泡
        self.bubble_box = QGroupBox(tr("对话气泡"))
        bubble_layout = QVBoxLayout(self.bubble_box)
        bubble_layout.setSpacing(6)
        seconds_row = QHBoxLayout()
        seconds_row.setSpacing(8)
        self.seconds_label = QLabel(tr("驻留时长"))
        seconds_row.addWidget(self.seconds_label)
        self.bubble_seconds = QSpinBox()
        self.bubble_seconds.setRange(MIN_BUBBLE_SECONDS, MAX_BUBBLE_SECONDS)
        self.bubble_seconds.setValue(self._settings.bubble_seconds or DEFAULT_BUBBLE_SECONDS)
        self.bubble_seconds.setSuffix(tr(" 秒"))
        self.bubble_seconds.setFixedWidth(110)
        self.bubble_seconds.setToolTip(tr("一条消息在气泡里停留多久，到时间自动淡出"))
        seconds_row.addWidget(self.bubble_seconds)
        self.preview_button = QPushButton(tr("预览气泡"))
        self.preview_button.setObjectName("accent")
        self.preview_button.clicked.connect(self._on_preview_bubble)
        seconds_row.addWidget(self.preview_button)
        seconds_row.addStretch(1)
        bubble_layout.addLayout(seconds_row)

        self.message_queue_check = QCheckBox(tr("启用消息队列（逐条显示，不互相覆盖）"))
        self.message_queue_check.setChecked(self._settings.message_queue)
        self.message_queue_check.setToolTip(
            tr("开启后接口收到的消息先排队，等上一条气泡消失再显示下一条；关闭则直接显示")
        )
        bubble_layout.addWidget(self.message_queue_check)

        sound_row = QHBoxLayout()
        sound_row.setSpacing(8)
        self.sound_label = QLabel(tr("提示音"))
        sound_row.addWidget(self.sound_label)
        self.bubble_sound_combo = QComboBox()
        for key, label in _sound_options():
            self.bubble_sound_combo.addItem(label, key)
        current_sound = self._settings.bubble_sound
        if current_sound not in (*BUBBLE_SOUND_CHOICES, BUBBLE_SOUND_OFF):
            current_sound = BUBBLE_SOUND_DEFAULT
        self.bubble_sound_combo.setCurrentIndex(
            max(0, self.bubble_sound_combo.findData(current_sound))
        )
        self.bubble_sound_combo.setToolTip(
            tr("气泡弹出时播放的声音（预览气泡也会响一声），选择「不播放」可关闭")
        )
        sound_row.addWidget(self.bubble_sound_combo)
        sound_row.addStretch(1)
        bubble_layout.addLayout(sound_row)

        style_row = QHBoxLayout()
        style_row.setSpacing(8)
        self.bubble_bg_label = QLabel(tr("背景色"))
        style_row.addWidget(self.bubble_bg_label)
        self.bubble_color = QPushButton()
        self.bubble_color.setObjectName("colorSwatch")
        self.bubble_color.setFixedSize(64, 26)
        self.bubble_color.setToolTip(tr("选择气泡底色"))
        self.bubble_color.clicked.connect(self._pick_bubble_color)
        style_row.addWidget(self.bubble_color)
        style_row.addSpacing(8)
        self.bubble_opacity_label = QLabel(tr("不透明度"))
        style_row.addWidget(self.bubble_opacity_label)
        self.bubble_opacity = QSpinBox()
        self.bubble_opacity.setRange(MIN_BUBBLE_OPACITY, MAX_BUBBLE_OPACITY)
        self.bubble_opacity.setValue(
            self._settings.bubble_opacity or DEFAULT_BUBBLE_OPACITY
        )
        self.bubble_opacity.setSuffix(" %")
        self.bubble_opacity.setFixedWidth(110)
        self.bubble_opacity.setToolTip(tr("30% 很透（像玻璃），100% 完全不透明"))
        style_row.addWidget(self.bubble_opacity)
        self.reset_button = QPushButton(tr("恢复默认"))
        self.reset_button.clicked.connect(self._reset_bubble_style)
        style_row.addWidget(self.reset_button)
        style_row.addStretch(1)
        bubble_layout.addLayout(style_row)

        self.bubble_hint = QLabel(
            tr("气泡在宠物正上方，不抢焦点也不挡鼠标（带链接的消息除外，那一行能点）；宠物走动时会跟着走。")
        )
        self.bubble_hint.setObjectName("hint")
        self.bubble_hint.setWordWrap(True)
        bubble_layout.addWidget(self.bubble_hint)
        layout.addWidget(self.bubble_box)

        # 动作：选一个让桌面上的宠物立刻做（同时给出对应的 curl）
        self.action_box = QGroupBox(tr("动作"))
        action_layout = QVBoxLayout(self.action_box)
        action_layout.setSpacing(6)

        action_row = QHBoxLayout()
        action_row.setSpacing(8)
        self.action_label = QLabel(tr("动作"))
        action_row.addWidget(self.action_label)
        self.action_combo = QComboBox()
        self.action_combo.setMinimumWidth(190)
        self.action_combo.setToolTip(tr("只列当前宠物图集里有的动作"))
        self.action_combo.currentIndexChanged.connect(lambda _index: self._refresh_action_hint())
        action_row.addWidget(self.action_combo)
        self.action_loop = QCheckBox(tr("循环"))
        self.action_loop.setChecked(True)
        self.action_loop.setToolTip(tr("勾上就一直播，直到下一次动作或点一下宠物"))
        self.action_loop.toggled.connect(lambda _checked: self._refresh_action_hint())
        action_row.addWidget(self.action_loop)
        self.action_button = QPushButton(tr("让它做这个动作"))
        self.action_button.setObjectName("accent")
        self.action_button.setToolTip(tr("立刻让桌面上的宠物做一次（不改配置）"))
        self.action_button.clicked.connect(self._on_do_action)
        action_row.addWidget(self.action_button)
        action_row.addStretch(1)
        action_layout.addLayout(action_row)

        self.action_hint = QLabel()
        self.action_hint.setObjectName("hint")
        self.action_hint.setWordWrap(True)
        self.action_hint.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        action_hint_row = QHBoxLayout()
        action_hint_row.setSpacing(8)
        action_hint_row.addWidget(self.action_hint, 1)
        self.copy_action_button = QPushButton(tr("复制"))
        self.copy_action_button.setToolTip(tr("复制这条 curl 命令"))
        self.copy_action_button.clicked.connect(
            lambda: self._copy_hint(self.action_hint, self.copy_action_button)
        )
        action_hint_row.addWidget(
            self.copy_action_button, 0, Qt.AlignmentFlag.AlignTop
        )
        self.run_action_button = QPushButton(tr("执行"))
        self.run_action_button.setToolTip(tr("直接运行这条 curl 命令，结果显示在下面"))
        self.run_action_button.clicked.connect(
            lambda: self._run_hint(self.action_hint, self.action_result)
        )
        action_hint_row.addWidget(
            self.run_action_button, 0, Qt.AlignmentFlag.AlignTop
        )
        action_layout.addLayout(action_hint_row)
        self.action_result = self._make_result_label()
        action_layout.addWidget(self.action_result)

        self.action_note = QLabel(tr("点按钮立刻生效，不写配置；curl 跟着动作 / 循环 / 端口 / token 变。"))
        self.action_note.setObjectName("hint")
        self.action_note.setWordWrap(True)
        action_layout.addWidget(self.action_note)
        layout.addWidget(self.action_box)
        layout.addStretch(1)
        # 控件都建好之后再同步一遍启用状态与命令提示
        self._paint_bubble_color(normalize_color(self._settings.bubble_bg or DEFAULT_BUBBLE_BG))
        self.bubble_opacity.valueChanged.connect(lambda _value: self._preview_style())
        self._fill_action_combo()
        self._on_bridge_toggled(self.bridge_check.isChecked())
        self.bridge_token.textChanged.connect(self._refresh_bridge_hint)
        self.bubble_seconds.valueChanged.connect(self._refresh_bridge_hint)
        self.bridge_port.valueChanged.connect(self._refresh_bridge_hint)

        return self._scrollable(page)

    def _scrollable(self, page: QWidget) -> QScrollArea:
        """把一页内容套进滚动区：内容比一屏高时宁出滚动条，也不要把控件裁掉。"""
        scroll = QScrollArea()
        scroll.setObjectName("tabScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(page)
        return scroll

    def _bubble_bg(self) -> str:
        """当前选择的底色（存在按钮的 property 里，避免再多一个成员变量）。"""
        value = self.bubble_color.property("color")
        return normalize_color(value if isinstance(value, str) else DEFAULT_BUBBLE_BG)

    def _paint_bubble_color(self, color: str) -> None:
        self.bubble_color.setProperty("color", color)
        # 按钮里画个色块 + 十六进制值，深色主题下也看得清
        text_color = "#10141a" if QColor(color).lightness() > 140 else "#f4f6fa"
        self.bubble_color.setText(color.upper())
        self.bubble_color.setStyleSheet(
            f"QPushButton#colorSwatch {{ background: {color}; color: {text_color};"
            f" border: 1px solid #4a5666; border-radius: 6px; font-size: 11px; }}"
        )

    def _pick_bubble_color(self) -> None:
        color = QColorDialog.getColor(QColor(self._bubble_bg()), self, tr("气泡背景色"))
        if color.isValid():
            self._paint_bubble_color(normalize_color(color.name(QColor.NameFormat.HexRgb)))
            self._preview_style()

    def _reset_bubble_style(self) -> None:
        self._paint_bubble_color(DEFAULT_BUBBLE_BG)
        self.bubble_opacity.setValue(DEFAULT_BUBBLE_OPACITY)
        self._preview_style()

    def _preview_style(self) -> None:
        """改颜色 / 透明度时立刻应用到配置与桌面气泡。"""
        self._emit_settings()

    def _on_bridge_toggled(self, enabled: bool) -> None:
        self.bridge_port.setEnabled(enabled)
        self.bridge_token.setEnabled(enabled)
        if enabled and not self.bridge_token.text().strip():
            self._generate_token()
        self._bridge_notice = ""
        self._refresh_bridge_hint()

    def _bridge_status_text(self) -> str:
        """把语言无关的接口状态翻译成当前语言的提示语。"""
        if not self.bridge_check.isChecked():
            return tr("接口未开启")
        if self._bridge_notice == "token_copied":
            return tr("token 已复制到剪贴板")
        status = self._bridge_status or ""
        if status.startswith("running:"):
            return tr("运行中：127.0.0.1:{port}", port=status.split(":", 1)[1])
        if status.startswith("error:"):
            return tr("启动失败：{error}", error=status.split(":", 1)[1])
        port = self.bridge_port.value() or DEFAULT_BRIDGE_PORT
        return tr("运行中：127.0.0.1:{port}", port=port)

    def _update_bridge_state(self) -> None:
        self.bridge_state.setText(self._bridge_status_text())

    def _refresh_bridge_hint(self) -> None:
        """按「命令」下拉里选的那条生成 curl（端口 / token / 时长一变就跟着变）。"""
        port = self.bridge_port.value() or DEFAULT_BRIDGE_PORT
        token = self.bridge_token.text().strip() or "<token>"
        base = f"http://127.0.0.1:{port}"
        which = self.command_combo.currentData() or "say"
        if which == "link":
            text = (
                f'curl -X POST {base}/say -H "X-Access-Token: {token}" '
                f'-H "Content-Type: application/json" '
                f'-d \'{{"type": "link", "text": "构建 #42 失败了", '
                f'"url": "https://example.com/build/42", '
                f'"link_text": "查看日志", "link_color": "#0B5FFF"}}\''
            )
        elif which == "health":
            text = f"curl {base}/health"
        else:
            text = (
                f'curl -X POST {base}/say -H "X-Access-Token: {token}" '
                f'-H "Content-Type: application/json" '
                f'-d \'{{"text": "构建完成 ✅", "seconds": {self.bubble_seconds.value()}}}\''
            )
        self.bridge_hint.setText(text)
        self._hide_result(getattr(self, "command_result", None))
        self._update_bridge_state()
        self._refresh_action_hint()

    # -- 动作 ---------------------------------------------------------
    def _fill_action_combo(self) -> None:
        """按当前宠物的图集填动作下拉；宠物加载失败时才退回全部动作。"""
        package = self._current_package
        names = list(package.state_names) if package is not None and package.state_names else []
        if not names:
            names = list(BRIDGE_ACTIONS)
        keep = self.action_combo.currentData()
        self.action_combo.blockSignals(True)
        self.action_combo.clear()
        for name in names:
            self.action_combo.addItem(f"{state_label(name)}（{name}）", name)
        index = self.action_combo.findData(keep) if keep else -1
        self.action_combo.setCurrentIndex(index if index >= 0 else 0)
        self.action_combo.blockSignals(False)
        self._refresh_action_hint()

    def _current_action(self) -> str:
        data = self.action_combo.currentData()
        return str(data) if data else ""

    def _on_do_action(self) -> None:
        action = self._current_action()
        if not action:
            return
        self.actionPreviewed.emit(action, self.action_loop.isChecked())

    def _refresh_action_hint(self) -> None:
        """按选中的动作 / 循环 / 端口 / token 现拼一条能直接贴的 curl。"""
        port = self.bridge_port.value() or DEFAULT_BRIDGE_PORT
        token = self.bridge_token.text().strip() or "<token>"
        action = self._current_action() or DEFAULT_STATE
        loop = self.action_loop.isChecked()
        body = f'{{"action": "{action}"' + (', "loop": true}' if loop else "}")
        mode = tr("循环播放") if loop else tr("播一遍回待机")
        self.action_hint.setText(
            f"# {state_label(action)}（{mode}）\n"
            f"curl -X POST http://127.0.0.1:{port}/action "
            f'-H "X-Access-Token: {token}" '
            f'-H "Content-Type: application/json" '
            f"-d '{body}'"
        )
        self._hide_result(getattr(self, "action_result", None))

    def _generate_token(self) -> None:
        self.bridge_token.setText(secrets.token_hex(16))
        self._refresh_bridge_hint()

    def _copy_token(self) -> None:
        token = self.bridge_token.text().strip()
        if not token:
            return
        QGuiApplication.clipboard().setText(token)
        self._bridge_notice = "token_copied"
        self._update_bridge_state()

    def _make_result_label(self) -> QLabel:
        """curl 执行结果的标签：默认隐藏，点「执行」后才出现。"""
        label = QLabel()
        label.setObjectName("hint")
        label.setWordWrap(True)
        label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        label.setVisible(False)
        return label

    def _copy_hint(self, label: QLabel, button: QPushButton) -> None:
        """把某个提示里的 curl 命令复制到剪贴板，并在按钮上闪一下「已复制」。"""
        text = label.text().strip()
        if not text:
            return
        QGuiApplication.clipboard().setText(text)
        button.setText(tr("已复制"))
        QTimer.singleShot(1200, lambda: button.setText(tr("复制")))

    def _run_hint(self, label: QLabel, result: QLabel) -> None:
        """执行提示里的 curl，把结果写到下面的结果标签里。"""
        text = label.text().strip()
        if not text:
            return
        ok, output = run_curl(text)
        if ok:
            shown = output or tr("执行成功（没有输出）")
        else:
            shown = tr("执行失败：{error}", error=output)
        if len(shown) > COMMAND_RESULT_MAX:
            shown = shown[: COMMAND_RESULT_MAX - 1] + "…"
        result.setText(shown)
        result.setVisible(True)

    def _hide_result(self, result: QLabel | None) -> None:
        """命令变了就把上一次的执行结果收起来（旧结果已经对不上了）。"""
        if result is not None:
            result.setVisible(False)
            result.clear()

    def _on_preview_bubble(self) -> None:
        self._preview_style()
        self.bubblePreview.emit(
            tr("你好，我是桌面宠物！气泡会停留 {seconds} 秒～", seconds=self.bubble_seconds.value())
        )

    # -- tab：信息 -----------------------------------------------------
    def _build_info_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        self.info_title_label = QLabel(tr("桌面宠物 DesktopPet v{version}", version=__version__))
        self.info_title_label.setObjectName("infoTitle")
        layout.addWidget(self.info_title_label)

        self.info_intro_label = QLabel(
            tr(
                "在桌面上养一只 Codex Pet 小宠物：读取 8 列 × 9/11 行的精灵图集播放动画，"
                "窗口无边框、透明、可拖拽，支持文件夹 / .zip / 站点链接三种导入方式。"
                "宠物与行为在托盘菜单和设置页里切换，配置自动保存。"
            )
        )
        self.info_intro_label.setObjectName("infoText")
        self.info_intro_label.setWordWrap(True)
        layout.addWidget(self.info_intro_label)
        layout.addSpacing(4)

        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(8)
        grid.setColumnStretch(1, 1)

        self._info_key_labels = []

        def add_row(row: int, key: str, value: str) -> QLabel:
            key_label = QLabel(key)
            self._info_key_labels.append(key_label)
            key_label.setObjectName("infoKey")
            key_label.setAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop
            )
            value_label = QLabel(value)
            value_label.setObjectName("infoText")
            value_label.setWordWrap(True)
            value_label.setOpenExternalLinks(True)
            value_label.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextBrowserInteraction
            )
            grid.addWidget(key_label, row, 0)
            grid.addWidget(value_label, row, 1)
            return value_label

        add_row(0, tr("项目地址"), _link(PROJECT_URL))
        add_row(1, tr("提交 Issue"), _link(ISSUES_URL))
        add_row(2, tr("下载最新版"), _link(RELEASES_URL))
        add_row(
            3,
            tr("开发者"),
            f"{AUTHOR} &lt;{_link(f'mailto:{AUTHOR_EMAIL}', AUTHOR_EMAIL)}&gt;",
        )
        add_row(4, tr("开源协议"), f"{LICENSE_NAME} License")
        add_row(5, tr("日志文件"), f'<span style="color:#8b95a5">{log_file().as_posix()}</span>')
        layout.addLayout(grid)
        layout.addSpacing(6)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.home_button = QPushButton(tr("项目主页"))
        self.home_button.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(PROJECT_URL)))
        actions.addWidget(self.home_button)
        self.check_update_button = QPushButton(tr("检查更新…"))
        self.check_update_button.setObjectName("accent")
        self.check_update_button.setToolTip(tr("向 GitHub Release 查询有没有新版本"))
        self.check_update_button.clicked.connect(self.checkUpdateRequested.emit)
        actions.addWidget(self.check_update_button)
        self.issue_button = QPushButton(tr("反馈问题…"))
        self.issue_button.setObjectName("primary")
        self.issue_button.setToolTip(tr("在浏览器里打开 GitHub Issue 新建页面"))
        self.issue_button.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(ISSUES_URL)))
        actions.addWidget(self.issue_button)
        actions.addStretch(1)
        layout.addLayout(actions)
        layout.addStretch(1)
        return page

    def _make_step_button(self, text: str, direction: int, tip: str) -> QPushButton:
        """构建 `−` / `+` 微调按钮：点一下走一档，按住可以连续调。"""
        button = QPushButton(text)
        button.setObjectName("step")
        button.setToolTip(tr("{tip}（每次 {step} px）", tip=tip, step=SIZE_STEP))
        button.setFixedWidth(30)
        button.setAutoRepeat(True)
        button.setAutoRepeatDelay(400)
        button.setAutoRepeatInterval(90)
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        button.clicked.connect(lambda: self._step_size(direction))
        return button

    def _step_size(self, direction: int) -> None:
        self.size_slider.setValue(self.size_slider.value() + direction * SIZE_STEP)

    def _sync_step_buttons(self, value: int) -> None:
        self.size_minus.setEnabled(value > self.size_slider.minimum())
        self.size_plus.setEnabled(value < self.size_slider.maximum())

    # -- 列表 ---------------------------------------------------------
    def _reload_pets(self, select_id: str = "") -> None:
        self._library.scan()
        self.list_widget.blockSignals(True)
        self.list_widget.clear()
        self._icon_queue = []
        target: QListWidgetItem | None = None
        for entry in self._ordered_entries():
            item = QListWidgetItem(self._entry_label(entry, self._settings.pet_id))
            item.setData(PET_ROLE, entry.id)
            item.setData(PIN_ROLE, entry.id in self._settings.pinned_pets)
            item.setToolTip(str(entry.meta.folder or tr("内置宠物")))
            self.list_widget.addItem(item)
            self._icon_queue.append(item)
            if entry.id == select_id:
                target = item
        if target is None:
            fallback_id = self._library.resolve(select_id).id
            for row in range(self.list_widget.count()):
                if self.list_widget.item(row).data(PET_ROLE) == fallback_id:
                    target = self.list_widget.item(row)
                    break
        self.list_widget.setCurrentItem(target or self.list_widget.item(0))
        self.list_widget.blockSignals(False)
        if self.list_widget.currentItem() is not None:
            self._on_item_changed(self.list_widget.currentItem(), None)
        self._rebuild_leaderboard()
        if self._icon_queue:
            self._icon_timer.start()

    def _load_next_icon(self) -> None:
        """逐个补齐缩略图，避免一次性解码几百张精灵图卡住界面。"""
        if not self._icon_queue:
            self._icon_timer.stop()
            return
        item = self._icon_queue.pop(0)
        entry = self._library.get(item.data(PET_ROLE))
        if entry is not None:
            thumb = entry.thumbnail(44)
            if thumb is not None:
                item.setIcon(QIcon(thumb))
        if not self._icon_queue:
            self._icon_timer.stop()

    def _selected_id(self) -> str:
        item = self.list_widget.currentItem()
        return item.data(PET_ROLE) if item else ""

    def _ordered_entries(self):
        """宠物列表顺序：置顶的宠物按置顶顺序排最前，其余保持扫描顺序。"""
        entries = self._library.all_entries()
        pinned = self._settings.pinned_pets
        if not pinned:
            return entries
        order = {pet_id: index for index, pet_id in enumerate(pinned)}
        return sorted(entries, key=lambda entry: order.get(entry.id, len(order)))

    def _entry_label(self, entry, current_id: str = "") -> str:
        if entry.id == current_id:
            return tr("{label}（当前）", label=entry.name)
        return entry.name

    def _on_pin_clicked(self, pet_id: str) -> None:
        """点列表行最右侧的图钉：置顶 / 取消置顶，立即重排并写盘。"""
        if not pet_id:
            return
        pinned = [pid for pid in self._settings.pinned_pets if pid != pet_id]
        if pet_id not in self._settings.pinned_pets:
            pinned.append(pet_id)
        self._settings.pinned_pets = pinned
        keep_id = self._selected_id() or pet_id
        self._reload_pets(select_id=keep_id)
        if not self._initializing:
            self._emit_settings()

    def _fill_meta_editor(self, entry) -> None:
        """把选中宠物的名称 / 介绍填进编辑框；内置宠物没有 pet.json，设为只读。"""
        editable = not entry.meta.builtin and entry.meta.folder is not None
        self._meta_entry_id = entry.id
        self.name_edit.blockSignals(True)
        self.name_edit.setText(entry.meta.name)
        self.name_edit.blockSignals(False)
        self.desc_edit.blockSignals(True)
        self.desc_edit.setPlainText(entry.meta.description)
        self.desc_edit.blockSignals(False)
        self.name_edit.setEnabled(editable)
        self.desc_edit.setEnabled(editable)
        self._refresh_meta_hint(entry)

    def _refresh_meta_hint(self, entry=None) -> None:
        """名称 / 介绍编辑框下面的提示语（按当前宠物是否可编辑）。"""
        if entry is None:
            entry = self._library.get(self._selected_id())
        if entry is None:
            return
        if entry.meta.builtin:
            self.meta_hint.setText(tr("内置宠物没有 pet.json，无法修改名称与介绍"))
        else:
            self.meta_hint.setText(
                tr("修改名称 / 介绍会立刻写回宠物目录里的 pet.json。")
            )

    def _refresh_meta_info(self, entry, package) -> None:
        """预览卡片下方的宠物元信息（版本号 / 动画段数 / 安装位置）。"""
        if package is None:
            self.meta_label.setText(f"⚠️ {entry.error}")
            self.meta_label.setToolTip("")
            return
        meta = package.meta
        version = meta.version_label
        location = tr("内置（无需安装）") if meta.builtin else str(meta.folder)
        states = "、".join(package.state_names)
        self.meta_label.setText(tr("{version} · {count} 段动画\n{location}", version=version, count=len(package.state_names), location=location))
        self.meta_label.setToolTip(tr("动画状态：{states}", states=states))

    def _on_open_pet_folder(self) -> None:
        """在系统文件管理器里打开当前选中的宠物所在目录。"""
        entry = self._library.get(self._selected_id())
        if entry is None or entry.meta.builtin or entry.meta.folder is None:
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(entry.meta.folder)))

    def sync_always_on_top(self, enabled: bool) -> None:
        """托盘 / 右键菜单改了置顶时，把设置页的复选框拨过去（不覆盖别处改动）。"""
        self.top_check.blockSignals(True)
        self.top_check.setChecked(bool(enabled))
        self.top_check.blockSignals(False)

    def _refresh_entry_label(self, entry) -> None:
        """保存名称后同步列表里那一行的文字（保持「（当前）」后缀）。"""
        for row in range(self.list_widget.count()):
            item = self.list_widget.item(row)
            if item.data(PET_ROLE) != entry.id:
                continue
            item.setText(self._entry_label(entry, self._settings.pet_id))

    def _refresh_list_labels(self) -> None:
        """按当前宠物 id 刷新所有列表行的名字与「（当前）」后缀。"""
        for row in range(self.list_widget.count()):
            item = self.list_widget.item(row)
            entry = self._library.get(item.data(PET_ROLE))
            if entry is None:
                continue
            item.setText(self._entry_label(entry, self._settings.pet_id))
            item.setToolTip(str(entry.meta.folder or tr("内置宠物")))

    def _on_item_double_clicked(self, item: QListWidgetItem) -> None:
        """双击列表里的宠物才切换桌面上的宠物（单击只预览）。"""
        if item is None:
            return
        pet_id = item.data(PET_ROLE)
        if not pet_id or pet_id == self._settings.pet_id:
            return
        self._settings.pet_id = pet_id
        self._refresh_list_labels()
        if not self._initializing:
            self.petChanged.emit(pet_id)
        self._emit_settings()

    def _on_item_changed(self, current: QListWidgetItem, _previous) -> None:
        if current is None:
            return
        new_id = current.data(PET_ROLE)
        # 首次打开设置页时若还没有当前宠物，就用选中的那只作为默认值
        if self._initializing and not self._settings.pet_id:
            self._settings.pet_id = new_id
            self._refresh_list_labels()
        # 换宠前先把上一只还没落盘的名称 / 介绍写回去
        if self._meta_entry_id and self._meta_entry_id != new_id:
            self._meta_timer.stop()
            edited = self._save_meta_edit(entry_id=self._meta_entry_id)
            if edited:
                self.petMetaChanged.emit(edited)
        entry = self._library.get(new_id)
        if entry is None:
            return
        package = entry.package()
        self._current_package = package
        self.preview.set_package(package)
        self._fill_state_tags(package)
        self._fill_action_combo()
        exportable = not entry.meta.builtin and entry.meta.folder is not None
        self.export_button.setEnabled(exportable)
        self.open_folder_button.setEnabled(exportable)
        self._fill_meta_editor(entry)
        # 列表里其他宠物的精灵图不再占用内存
        if self._previous_entry is not None and self._previous_entry is not entry:
            self._previous_entry.dispose()
        self._previous_entry = entry
        self._refresh_meta_info(entry, package)

    # -- 交互 ---------------------------------------------------------
    def _fill_state_tags(self, package: PetPackage | None) -> None:
        """用当前宠物的动画状态铺一排彩色标签，点哪个就预览哪个。"""
        while self._tags_layout.count():
            item = self._tags_layout.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                if isinstance(widget, QPushButton):
                    self._tag_group.removeButton(widget)
                widget.setParent(None)
                widget.deleteLater()
        self.state_tags = {}
        if package is None:
            return
        names = package.state_names
        if self.preview.state not in names and names:
            # 图集里没有 idle（例如首行全透明）：预览直接看第一个状态
            self.preview.set_state(names[0])
        for name in names:
            color = state_color(name)
            button = QPushButton(state_label(name))
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setToolTip(tr("预览「{label}」（{name}）动画，不影响桌面上的宠物", label=state_label(name), name=name))
            button.setChecked(name == self.preview.state)
            button.setStyleSheet(_tag_style(color, button.isChecked()))
            button.toggled.connect(
                lambda checked, state=name: self._on_state_tag_toggled(state, checked)
            )
            self._tag_group.addButton(button)
            self._tags_layout.addWidget(button)
            self.state_tags[name] = button
        self._tags_layout.update()

    def _on_state_tag_toggled(self, state: str, checked: bool) -> None:
        if not checked:
            return
        self.preview.set_state(state)
        self._refresh_tag_styles()

    def _refresh_tag_styles(self) -> None:
        for name, button in self.state_tags.items():
            button.setStyleSheet(_tag_style(state_color(name), button.isChecked()))

    def _on_size_changed(self, value: int) -> None:
        self._sync_step_buttons(value)
        self.size_value.setText(f"{value} px")
        self._emit_settings()

    def _on_refresh(self) -> None:
        self._reload_pets(self._selected_id())

    def _on_import(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, tr("选择宠物目录（包含 pet.json 与 spritesheet）"))
        if not folder:
            return
        try:
            self._library.import_folder(Path(folder), pets_dir())
        except PetError as exc:
            logger.warning("导入文件夹失败（%s）：%s", folder, exc, exc_info=exc)
            QMessageBox.warning(self, tr("导入失败"), str(exc))
            return
        self._report_import()

    def _on_import_zip(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(
            self, tr("选择宠物 .zip"), "", tr("Zip 压缩包 (*.zip)")
        )
        if not path:
            return
        try:
            self._library.import_zip(Path(path), pets_dir())
        except PetError as exc:
            logger.warning("导入 zip 失败（%s）：%s", path, exc, exc_info=exc)
            QMessageBox.warning(self, tr("导入失败"), str(exc))
            return
        self._report_import()

    def _report_import(self) -> None:
        """导入结束：把这只宠物标记成「当前」并提示结果（新增 / 更新 / 已存在）。"""
        outcome = self._library.last_import
        if outcome is None:
            return
        titles = {
            "added": tr("导入成功"),
            "updated": tr("已更新"),
            "existing": tr("已经在库里了"),
        }
        self._mark_current(outcome.entry.id)
        title = titles.get(outcome.action, tr("导入完成"))
        QMessageBox.information(self, title, outcome.message)

    def _mark_current(self, pet_id: str) -> None:
        """把刚导入的宠物设为「当前」：列表加（当前）后缀、预览切过去、桌面也换。"""
        self._settings.pet_id = pet_id
        self._reload_pets(pet_id)
        self.petChanged.emit(pet_id)

    def _on_export_zip(self) -> None:
        entry = self._library.get(self._selected_id())
        if entry is None or entry.meta.builtin or entry.meta.folder is None:
            QMessageBox.information(
                self,
                tr("无法导出"),
                tr("内置宠物没有对应的文件夹，没法导出 .zip。\n请先选一只自己安装的宠物。"),
            )
            return
        suggested = Path.home() / f"{entry.id}.zip"
        path, _filter = QFileDialog.getSaveFileName(
            self, tr("导出宠物 .zip"), str(suggested), tr("Zip 压缩包 (*.zip)")
        )
        if not path:
            return
        try:
            target = self._library.export_pet(entry, Path(path))
        except (PetError, OSError) as exc:
            logger.warning("导出 zip 失败（%s）：%s", path, exc, exc_info=exc)
            QMessageBox.warning(self, tr("导出失败"), str(exc))
            return
        size = target.stat().st_size / 1024 if target.exists() else 0
        QMessageBox.information(
            self,
            tr("导出成功"),
            tr("已导出「{name}」\n{path}\n（{size} KB）", name=entry.name, path=target, size=f"{size:.0f}"),
        )

    # -- 从链接导入 ---------------------------------------------------
    def _on_import_url(self) -> None:
        links = example_links()
        url, ok = QInputDialog.getText(
            self,
            tr("从链接导入"),
            tr("粘贴宠物链接，例如：\n") + "\n".join(links) + "\n",
            text=links[0] if links else "",
        )
        if not ok:
            return
        url = (url or "").strip()
        if not url:
            return
        if not can_import(url):
            QMessageBox.warning(
                self,
                tr("链接无法识别"),
                tr("只支持这些站点的宠物链接：\n")
                + "\n".join(links)
                + f"\n\n（{sites_hint()}）",
            )
            return
        self.start_link_import(url)

    def start_link_import(self, url: str) -> None:
        """在后台线程下载，下载完回到主线程校验并刷新列表。"""
        if self._import_worker is not None:
            return
        progress = QProgressDialog(tr("正在下载宠物…"), "", 0, 0, self)
        progress.setWindowTitle(tr("从链接导入"))
        progress.setCancelButton(None)
        progress.setWindowModality(Qt.WindowModality.WindowModal)
        progress.setMinimumDuration(0)
        progress.setMinimumWidth(280)

        worker = _UrlImportWorker(self._library, url, pets_dir(), self)
        worker.downloaded.connect(self._on_link_downloaded)
        worker.failed.connect(self._on_link_failed)
        worker.finished.connect(self._on_link_finished)
        self._import_worker = worker
        self._import_progress = progress
        progress.show()
        worker.start()

    def _on_link_downloaded(self, folder: Path) -> None:
        self._close_progress()
        if not self.isVisible():
            return
        try:
            self._library.register_download(folder)
        except PetError as exc:
            logger.warning("链接导入后校验失败（%s）：%s", folder, exc, exc_info=exc)
            QMessageBox.warning(self, tr("导入失败"), str(exc))
            return
        self._report_import()

    def _on_link_failed(self, message: str) -> None:
        logger.warning("链接导入失败：%s", message)
        self._close_progress()
        if not self.isVisible():
            return
        QMessageBox.warning(self, tr("导入失败"), message)

    def _on_link_finished(self) -> None:
        worker, self._import_worker = self._import_worker, None
        if worker is not None:
            worker.deleteLater()
        self._close_progress()

    def _close_progress(self) -> None:
        progress, self._import_progress = self._import_progress, None
        if progress is not None:
            progress.close()
            progress.deleteLater()

    def _wait_for_import(self) -> None:
        """关闭设置页前等下载 / favicon 线程结束，避免 QThread 被销毁时还在跑。"""
        worker = self._import_worker
        if worker is not None and worker.isRunning():
            worker.wait(15_000)
        for icon_worker in list(self._favicon_workers):
            if icon_worker.isRunning():
                icon_worker.wait(5_000)

    def done(self, result: int) -> None:
        self._leaderboard_timer.stop()
        self._flush_meta_edit()
        self._wait_for_import()
        super().done(result)

    # -- 即时生效 -----------------------------------------------------
    def _connect_live_settings(self) -> None:
        """控件一变就通知控制器应用并落盘（不再有「确定」按钮）。"""
        for check in (
            self.top_check,
            self.wander_check,
            self.through_check,
            self.update_check,
            self.bridge_check,
            self.message_queue_check,
        ):
            check.toggled.connect(lambda _checked: self._emit_settings())
        self.bubble_sound_combo.currentIndexChanged.connect(
            lambda _index: self._emit_settings()
        )
        self.autostart_check.toggled.connect(self._on_autostart_toggled)
        self.language_combo.currentIndexChanged.connect(
            lambda _index: self._emit_settings()
        )
        self.bridge_port.valueChanged.connect(lambda _value: self._emit_settings())
        self.bridge_token.textChanged.connect(lambda _text: self._emit_settings())
        self.bubble_seconds.valueChanged.connect(lambda _value: self._emit_settings())
        self.name_edit.textChanged.connect(lambda _text: self._meta_timer.start())
        self.desc_edit.textChanged.connect(self._meta_timer.start)

    def _emit_settings(self) -> None:
        if self._initializing:
            return
        target = self.result_settings()
        self._settings = target
        self.settingsChanged.emit(target)

    def _on_autostart_toggled(self, checked: bool) -> None:
        if checked != is_autostart_enabled():
            set_autostart(checked)
        self._emit_settings()

    def _flush_meta_edit(self) -> None:
        """把防抖定时器里还没落盘的名称 / 介绍立刻写回 pet.json。"""
        if self._meta_timer.isActive():
            self._meta_timer.stop()
        edited = self._save_meta_edit(show_warning=False)
        if edited:
            self.petMetaChanged.emit(edited)

    def sync_bridge_status(self, status: str) -> None:
        """控制器起停接口后把最新状态写到设置页（状态本身语言无关）。"""
        self._bridge_status = status
        self._bridge_notice = ""
        self._update_bridge_state()

    # -- 结果 ---------------------------------------------------------
    def result_settings(self) -> AppSettings:
        settings = self._settings.copy()
        settings.pet_id = self._settings.pet_id or self._selected_id()
        settings.bridge_port = self.bridge_port.value() if self.bridge_check.isChecked() else 0
        settings.bridge_token = self.bridge_token.text().strip()
        settings.bubble_seconds = self.bubble_seconds.value()
        settings.bubble_bg = self._bubble_bg()
        settings.bubble_opacity = self.bubble_opacity.value()
        settings.bubble_sound = (
            self.bubble_sound_combo.currentData() or BUBBLE_SOUND_DEFAULT
        )
        settings.message_queue = self.message_queue_check.isChecked()
        settings.pet_height = self.size_slider.value()
        settings.always_on_top = self.top_check.isChecked()
        settings.wander = self.wander_check.isChecked()
        settings.click_through = self.through_check.isChecked()
        settings.autostart = self.autostart_check.isChecked()
        settings.check_updates = self.update_check.isChecked()
        try:
            settings.proxy = normalize_proxy(self.proxy_edit.text())
        except ValueError:
            settings.proxy = self._settings.proxy
        settings.language = self.language_combo.currentData() or AUTO_CODE
        return settings

    def _apply_texts(self) -> None:
        """照 ``SETTINGS_TEXTS`` 表把静态文案原地重设成当前语言。"""
        for key, attr, method in SETTINGS_TEXTS:
            widget = getattr(self, attr, None)
            if widget is None:
                continue
            getattr(widget, method)(tr(key))
        # 依平台变化的文案 / 带参数的提示语
        self.autostart_check.setText(
            tr("开机自动启动")
            if os.name == "nt"
            else tr("开机自动启动（仅 Windows）")
        )
        self.size_minus.setToolTip(
            tr("{tip}（每次 {step} px）", tip=tr("调小一点"), step=SIZE_STEP)
        )
        self.size_plus.setToolTip(
            tr("{tip}（每次 {step} px）", tip=tr("调大一点"), step=SIZE_STEP)
        )

    def _refresh_language_combo(self) -> None:
        """重写语言下拉里「跟随系统（…）」的文字，保持当前选中项。"""
        current = self.language_combo.currentData() or AUTO_CODE
        self.language_combo.blockSignals(True)
        for index in range(self.language_combo.count()):
            code = self.language_combo.itemData(index)
            if code == AUTO_CODE:
                self.language_combo.setItemText(
                    index, tr("跟随系统（{name}）", name=_system_name())
                )
            else:
                from .i18n import language_name

                self.language_combo.setItemText(index, language_name(code))
        target = self.language_combo.findData(current)
        self.language_combo.setCurrentIndex(target if target >= 0 else 0)
        self.language_combo.blockSignals(False)

    def _refresh_sound_combo(self) -> None:
        """重写提示音下拉的文案，保持当前选中的音色。"""
        current = self.bubble_sound_combo.currentData() or self._settings.bubble_sound
        self.bubble_sound_combo.blockSignals(True)
        self.bubble_sound_combo.clear()
        for key, label in _sound_options():
            self.bubble_sound_combo.addItem(label, key)
        index = self.bubble_sound_combo.findData(current)
        self.bubble_sound_combo.setCurrentIndex(index if index >= 0 else 0)
        self.bubble_sound_combo.blockSignals(False)

    def retranslate(self) -> None:
        """切换语言后原地重译整个设置页（不重建窗口，保留状态与输入）。"""
        scrolls = self.findChildren(QScrollArea)
        scroll_values = [scroll.verticalScrollBar().value() for scroll in scrolls]

        self.setWindowTitle(tr("桌面宠物 · 设置"))
        for index, key in enumerate(TAB_TITLES):
            if index < self.tabs.count():
                self.tabs.setTabText(index, tr(key))
        self._apply_texts()
        self.version_label.setText(tr("桌面宠物 v{version}", version=__version__))
        self.info_title_label.setText(
            tr("桌面宠物 DesktopPet v{version}", version=__version__)
        )
        for label, key in zip(self._info_key_labels, INFO_ROW_KEYS):
            label.setText(tr(key))

        self._refresh_language_combo()
        self._refresh_sound_combo()
        if self._proxy_valid():
            self.proxy_error.setVisible(False)

        # 动态区域：curl 提示 / 动作下拉 / 状态标签 / 列表 / 元信息 / 排行榜
        self._refresh_bridge_hint()
        self._update_bridge_state()
        self._fill_action_combo()
        self._fill_state_tags(self._current_package)
        self._refresh_list_labels()
        entry = self._library.get(self._selected_id())
        if entry is not None:
            self._refresh_meta_hint(entry)
            self._refresh_meta_info(entry, self._current_package)
        self._rebuild_leaderboard()
        for site_card in self.site_cards:
            site_card.retranslate()

        for scroll, value in zip(scrolls, scroll_values):
            scroll.verticalScrollBar().setValue(value)

    def sync_language(self, code: str) -> None:
        """语言变了（托盘菜单或本页下拉）：把下拉拨过去并原地重译页面。

        不重建窗口（用户正站在里面），当前 tab、输入框内容与选中的宠物都保持不变。
        """
        index = self.language_combo.findData(code)
        if index >= 0:
            self.language_combo.blockSignals(True)
            self.language_combo.setCurrentIndex(index)
            self.language_combo.blockSignals(False)
            self._settings.language = self.language_combo.currentData() or AUTO_CODE
        self.retranslate()

    def _save_meta_edit(self, entry_id: str = "", show_warning: bool = False) -> str:
        """把改过的名称 / 介绍写回 pet.json；返回被修改的 id，出错 / 未改返回空串。"""
        target_id = entry_id or self._meta_entry_id or self._selected_id()
        entry = self._library.get(target_id)
        if entry is None or entry.meta.builtin or entry.meta.folder is None:
            return ""
        new_name = self.name_edit.text().strip()
        new_desc = self.desc_edit.toPlainText().strip()
        if not new_name:
            if show_warning:
                QMessageBox.warning(self, tr("保存失败"), tr("宠物名称不能为空"))
                self.name_edit.setFocus()
            else:
                self.meta_hint.setText(tr("宠物名称不能为空"))
            return ""
        if new_name == entry.meta.name and new_desc == entry.meta.description:
            return ""
        try:
            self._library.update_pet_meta(entry.id, new_name, new_desc)
        except PetError as exc:
            logger.warning("保存宠物信息失败（%s）：%s", entry.id, exc, exc_info=exc)
            if show_warning:
                QMessageBox.warning(self, tr("保存失败"), str(exc))
            else:
                self.meta_hint.setText(f"{tr('保存失败')}：{exc}")
            return ""
        self.meta_hint.setText(tr("修改名称 / 介绍会立刻写回宠物目录里的 pet.json。"))
        self._refresh_entry_label(entry)
        self._rebuild_leaderboard()
        return entry.id
