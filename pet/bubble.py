"""宠物头顶的卡通对话气泡：圆角底色 + 小尾巴，自动淡出。

窗口本身无边框、透明、不抢焦点、**鼠标穿透**（点了就落到桌面上，
不会挡住宠物或别的窗口）。底色与不透明度可在设置页「交互」里调整。

例外是**链接消息**（``show_message(..., link=...)``）：这时气泡下方会多一行
带下划线的链接，为了让那行点得动，整条气泡临时取消鼠标穿透（点空白处不做事）。
"""

from __future__ import annotations

from PySide6.QtCore import (
    QEasingCurve,
    QPoint,
    QPropertyAnimation,
    QRect,
    QRectF,
    Qt,
    QTimer,
    QUrl,
)
from PySide6.QtGui import (
    QColor,
    QDesktopServices,
    QFont,
    QFontMetrics,
    QGuiApplication,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import QWidget

from .logs import get_logger

logger = get_logger("bubble")

#: 气泡尾巴高度（画在气泡下方，指到宠物头顶）。
TAIL_HEIGHT = 12

#: 气泡左右的留白。
PADDING_X = 16
PADDING_Y = 12

#: 文本最大宽度 / 最小宽度。
MAX_TEXT_WIDTH = 300
MIN_TEXT_WIDTH = 60

#: 气泡尾巴的宽度。
TAIL_WIDTH = 22

#: 边框宽度（自绘用）。
BORDER = 1.5

#: 阴影外扩像素（自绘阴影，留给窗口四周的边距）。
SHADOW = 8

#: 默认底色与不透明度（百分比）。
DEFAULT_BG = "#FFFFFF"
DEFAULT_OPACITY = 96

#: 底色不透明度可调范围（百分比）。
MIN_OPACITY = 30
MAX_OPACITY = 100

#: 链接行与正文之间的间距。
LINK_GAP = 6

#: 允许打开的链接协议（``javascript:`` 之类一律不认）。
LINK_SCHEMES = ("http", "https", "mailto")

#: 链接颜色：浅底用深蓝，深底用浅蓝（保证两种底色下都看得清）。
LINK_COLOR_LIGHT = "#1D4ED8"
LINK_COLOR_DARK = "#8CB4FF"


def normalize_color(value: str, fallback: str = DEFAULT_BG) -> str:
    """把任意字符串收敛成 ``#RRGGBB``（认不出来就用 fallback）。"""
    color = QColor(str(value or "").strip())
    if not color.isValid():
        return fallback
    return color.name(QColor.NameFormat.HexRgb).upper()


def clamp_opacity(value: int) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return DEFAULT_OPACITY
    return max(MIN_OPACITY, min(MAX_OPACITY, number))


def normalize_link(value: str) -> str:
    """把任意字符串收敛成能打开的链接；不合法（空、没协议、不是 http/https/mailto）返回空串。"""
    text = str(value or "").strip()
    if not text:
        return ""
    url = QUrl(text, QUrl.ParsingMode.TolerantMode)
    scheme = url.scheme().lower()
    if not url.isValid() or scheme not in LINK_SCHEMES:
        return ""
    if scheme in ("http", "https") and not url.host():
        return ""
    return url.toString()


def open_url(url: str) -> bool:
    """用系统默认程序打开链接（抽成模块级函数，测试里可以替换）。"""
    return QDesktopServices.openUrl(QUrl(url))


def _luminance(color: QColor) -> float:
    return 0.299 * color.red() + 0.587 * color.green() + 0.114 * color.blue()


class SpeechBubble(QWidget):
    """显示一行 / 多行文字的卡通气泡，``show_message()`` 后自动消失。"""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        # 阴影不用 QGraphicsEffect：它会把源图缓存住，气泡显示中改底色 / 不透明度
        # 时 update() 不会真正刷新到屏幕上（Windows 上实测改不动），所以自己画。

        self._text = ""
        # 链接消息：_link 是可打开的目标（空 = 普通文本消息）
        self._link = ""
        self._link_text = ""
        # 只对这一条生效的链接颜色（None = 按底色自动选浅蓝 / 深蓝）
        self._custom_link_color: QColor | None = None
        self._link_pressed = False
        self._interactive = False
        self._text_rect = QRect()
        self._link_rect: QRect | None = None
        self._anchor: QRect | None = None
        # 气泡相对宠物的方位：top（上方）/ right（右侧）/ left（左侧）/ bottom（下方）
        self._placement = "top"
        self._content_width = MIN_TEXT_WIDTH
        self._content_height = 0
        self._text_height = 0
        self._link_height = 0
        self._gap = 0
        # _style_* 是配置里的默认样式（set_style 设置），_bg/_opacity 是当前这条消息用的
        self._style_bg = QColor(DEFAULT_BG)
        self._style_opacity = DEFAULT_OPACITY
        self._bg = QColor(self._style_bg)
        self._opacity = self._style_opacity
        self._text_flags = int(Qt.TextFlag.TextWordWrap) | int(Qt.AlignmentFlag.AlignLeft)
        self._link_flags = int(Qt.TextFlag.TextWordWrap) | int(Qt.AlignmentFlag.AlignLeft)
        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.fade_out)

        self._fade = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade.setDuration(180)
        self._fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._fade.finished.connect(self._on_fade_finished)

        self._font = QFont()
        self._font.setPointSizeF(max(9.0, self._font.pointSizeF()))

    # -- 外观 ---------------------------------------------------------
    @property
    def background(self) -> str:
        return self._bg.name(QColor.NameFormat.HexRgb).upper()

    @property
    def opacity_percent(self) -> int:
        return self._opacity

    def set_style(self, background: str | None = None, opacity: int | None = None) -> None:
        """设置默认底色与不透明度（百分比）；正在显示的气泡会立刻重绘。"""
        if background is not None:
            self._style_bg = QColor(normalize_color(background))
        if opacity is not None:
            self._style_opacity = clamp_opacity(opacity)
        self._bg = QColor(self._style_bg)
        self._opacity = self._style_opacity
        self.update()

    # -- 对外接口 -----------------------------------------------------
    @property
    def text(self) -> str:
        return self._text

    @property
    def link(self) -> str:
        """当前这条消息的链接目标（普通文本消息为空串）。"""
        return self._link

    @property
    def link_text(self) -> str:
        """链接行显示的文字。"""
        return self._link_text

    @property
    def placement(self) -> str:
        """气泡当前摆在宠物哪一侧：``top`` / ``right`` / ``left`` / ``bottom``。"""
        return self._placement

    @property
    def link_color(self) -> str:
        """当前这条消息链接行实际用的颜色（``#RRGGBB``）。"""
        return self._link_color().name(QColor.NameFormat.HexRgb).upper()

    def link_rect(self) -> QRect | None:
        """链接行的矩形（窗口坐标）；没有链接返回 ``None``。"""
        return self._link_rect if self._link else None

    def show_message(
        self,
        text: str,
        seconds: float = 6.0,
        anchor: QRect | None = None,
        *,
        background: str | None = None,
        opacity: int | None = None,
        link: str | None = None,
        link_text: str = "",
        link_color: str | None = None,
    ) -> bool:
        """显示气泡；``anchor`` 是宠物窗口的几何（气泡会摆在它正上方）。

        返回是否真的显示了（没有任何正文与链接时返回 ``False``）。

        ``background`` / ``opacity`` 只对**这一条**消息生效（外部接口临时指定的
        颜色与不透明度），不传就回到 ``set_style()`` 设置的默认样式。

        ``link`` 是可选的可点击链接（协议只认 http / https / mailto）：给了就在正文
        下面多一行带下划线的链接，``link_text`` 不传就用链接本身当文字，
        ``link_color`` 不传就按底色自动选深蓝 / 浅蓝。
        只有链接消息会取消鼠标穿透，否则气泡照旧点不动。
        """
        message = (text or "").strip()
        target = normalize_link(link or "")
        caption = (link_text or "").strip() if target else ""
        custom_color = normalize_color(link_color, fallback="") if (target and link_color) else ""
        if not message and not target:
            return False
        self._bg = QColor(normalize_color(background or self._style_bg.name()))
        self._opacity = (
            self._style_opacity if opacity is None else clamp_opacity(opacity)
        )
        self._text = message
        self._link = target
        self._link_text = caption or target
        self._custom_link_color = QColor(custom_color) if custom_color else None
        self._link_pressed = False
        self._anchor = anchor
        self._placement = "top"
        self._set_interactive(bool(target))
        self._layout_text()
        self._fade.stop()
        self.setWindowOpacity(1.0)
        if anchor is not None:
            self.follow(anchor)
        self.show()
        self.raise_()
        self._hide_timer.start(max(1.0, float(seconds)) * 1000)
        logger.debug("气泡显示：%s（%s 秒）", message[:30], seconds)
        return True

    def follow(self, anchor: QRect) -> None:
        """按宠物窗口的位置重新摆放（拖拽 / 散步时跟着走）。"""
        self._anchor = anchor
        self.move(self._target_pos(anchor))

    def fade_out(self) -> None:
        if not self.isVisible():
            return
        self._hide_timer.stop()
        self._fade.stop()
        self._fade.setStartValue(max(0.0, self.windowOpacity()))
        self._fade.setEndValue(0.0)
        self._fade.start()

    def hide_now(self) -> None:
        self._hide_timer.stop()
        self._fade.stop()
        self.hide()

    # -- 排版 ---------------------------------------------------------
    def body_rect(self) -> QRectF:
        """气泡主体的圆角矩形（窗口里去掉阴影边距、边框与尾巴）。"""
        inset = SHADOW + BORDER
        rect = QRectF(self.rect())
        if self._placement == "bottom":
            return rect.adjusted(inset, TAIL_HEIGHT + inset, -inset, -inset)
        if self._placement == "right":
            return rect.adjusted(TAIL_HEIGHT + inset, inset, -inset, -inset)
        if self._placement == "left":
            return rect.adjusted(inset, inset, -(TAIL_HEIGHT + inset), -inset)
        return rect.adjusted(inset, inset, -inset, -(TAIL_HEIGHT + inset))

    def text_area(self) -> QRect:
        """真正画文字的矩形（去掉边框、留白和尾巴）。"""
        body = self.body_rect()
        return body.adjusted(PADDING_X, PADDING_Y, -PADDING_X, -PADDING_Y).toAlignedRect()

    def _measure(self, width: int, flags: int, text: str) -> tuple[int, int]:
        """按给定文字区宽度算出（需要的宽度, 需要的高度）。"""
        if not text:
            return 0, 0
        metrics = QFontMetrics(self._font)
        rect = metrics.boundingRect(QRect(0, 0, width, 100_000), flags, text)
        return rect.width(), max(metrics.lineSpacing(), rect.height())

    def _wrap(self, text: str, max_width: int) -> tuple[int, int]:
        """量一段文字的（实际需要的宽度, 该用的 flags）。

        先按「词换行」量一遍；单个超长单词（URL、英文长串）会把宽度撑爆，
        这时改用「任意字符换行」，否则文字会被裁掉。
        注意每次都从 WordWrap 开始判断（不能沿用上一次的 flags，否则会漏判）。
        """
        align = int(Qt.AlignmentFlag.AlignLeft)
        flags = int(Qt.TextFlag.TextWordWrap) | align
        need_width, _need_height = self._measure(max_width, flags, text)
        if text and need_width > max_width:
            flags = int(Qt.TextFlag.TextWrapAnywhere) | align
            need_width, _need_height = self._measure(max_width, flags, text)
        return (need_width if text else 0), flags

    def _layout_text(self) -> None:
        metrics = QFontMetrics(self._font)
        max_width = max(MIN_TEXT_WIDTH, min(MAX_TEXT_WIDTH, metrics.horizontalAdvance("字") * 26))
        text_width, self._text_flags = self._wrap(self._text, max_width)
        link_width, self._link_flags = self._wrap(self._link_text, max_width)
        content_width = max(MIN_TEXT_WIDTH, min(max_width, max(text_width, link_width)))
        # 宽度定下来后重量一次高度，保证最后一行的行距也算进去
        _width, text_height = self._measure(content_width, self._text_flags, self._text)
        _width, link_height = self._measure(
            content_width, self._link_flags, self._link_text
        )
        gap = LINK_GAP if (text_height and link_height) else 0
        self._content_width = content_width
        self._text_height = text_height
        self._link_height = link_height
        self._gap = gap
        self._content_height = text_height + gap + link_height
        self._apply_geometry()

    def _window_size(self, placement: str) -> tuple[int, int]:
        """按尾巴朝向算窗口尺寸（尾巴占的那一条边要额外留出 TAIL_HEIGHT）。"""
        width = self._content_width + PADDING_X * 2 + int(BORDER * 2) + SHADOW * 2
        # +2 给边框和字体抗锯齿留一点余量，避免最后一行被切掉一像素
        height = self._content_height + PADDING_Y * 2 + int(BORDER * 2) + SHADOW * 2 + 2
        if placement in ("top", "bottom"):
            return width, height + TAIL_HEIGHT
        return width + TAIL_HEIGHT, height

    def _apply_geometry(self) -> None:
        """按当前方位设置窗口大小，并重新算文字 / 链接行的矩形（链接命中判定也靠它）。"""
        width, height = self._window_size(self._placement)
        self.resize(width, height)
        area = self.text_area()
        self._text_rect = QRect(area.left(), area.top(), area.width(), self._text_height)
        self._link_rect = (
            QRect(area.left(), self._text_rect.bottom() + 1 + self._gap, area.width(), self._link_height)
            if self._link_height
            else None
        )
        self.update()

    def _choose_placement(self, anchor: QRect, area: QRect) -> str:
        """按可用空间选气泡方位：先上方，不够放右侧，右侧也不够放左侧，最后才落下方。"""
        _width, top_h = self._window_size("top")
        if anchor.top() - top_h + SHADOW + 2 >= area.top():
            return "top"
        right_w, right_h = self._window_size("right")
        right_x = anchor.right() - SHADOW - 2
        # 侧边摆放时允许纵向夹到屏幕里，只要整块横向放得下
        if right_x + right_w <= area.right() + 1 and right_h <= area.height():
            return "right"
        left_w, _left_h = self._window_size("left")
        left_x = anchor.left() - left_w + SHADOW + 2
        if left_x >= area.left() and _left_h <= area.height():
            return "left"
        _width, bottom_h = self._window_size("bottom")
        if anchor.bottom() - SHADOW - 2 + bottom_h - SHADOW <= area.bottom() + 1:
            return "bottom"
        # 四个方向都放不下（屏幕太小）：挑左右缝隙大的一边，后面再 clamp 进屏幕
        right_space = area.right() - anchor.right()
        left_space = anchor.left() - area.left()
        return "right" if right_space >= left_space else "left"

    def _target_pos(self, anchor: QRect) -> QPoint:
        screen = QGuiApplication.screenAt(anchor.center()) or QGuiApplication.primaryScreen()
        area = screen.availableGeometry() if screen is not None else QRect(0, 0, 1920, 1080)
        placement = self._choose_placement(anchor, area)
        if placement != self._placement:
            self._placement = placement
            self._apply_geometry()
        width, height = self.width(), self.height()
        if placement == "top":
            # 窗口比气泡大一圈（阴影边距），贴到宠物头顶时要减掉那圈，尾巴才刚好碰到
            x = anchor.center().x() - width // 2
            y = anchor.top() - height + SHADOW + 2
        elif placement == "bottom":
            x = anchor.center().x() - width // 2
            y = anchor.bottom() - SHADOW - 2
        elif placement == "right":
            # 尾巴在气泡左边，尾尖贴着宠物右沿
            x = anchor.right() - SHADOW - 2
            y = anchor.center().y() - height // 2
        else:
            # 尾巴在气泡右边，尾尖贴着宠物左沿
            x = anchor.left() - width + SHADOW + 2
            y = anchor.center().y() - height // 2
        x = max(area.left(), min(x, area.right() - width + 1))
        y = max(area.top(), min(y, area.bottom() - height + 1))
        return QPoint(x, y)

    # -- 绘制 ---------------------------------------------------------
    def _body_color(self) -> QColor:
        color = QColor(self._bg)
        color.setAlpha(int(round(255 * self._opacity / 100)))
        return color

    def _border_color(self) -> QColor:
        dark = _luminance(self._bg) < 128
        color = QColor(255, 255, 255) if dark else QColor(0, 0, 0)
        color.setAlpha(52 if dark else 56)
        return color

    def _text_color(self) -> QColor:
        return QColor(24, 28, 36) if _luminance(self._bg) >= 140 else QColor(246, 248, 252)

    def _link_color(self) -> QColor:
        if self._custom_link_color is not None:
            return QColor(self._custom_link_color)
        return QColor(LINK_COLOR_DARK if _luminance(self._bg) < 140 else LINK_COLOR_LIGHT)

    def _link_font(self) -> QFont:
        font = QFont(self._font)
        font.setUnderline(True)
        return font

    def _on_fade_finished(self) -> None:
        if self.windowOpacity() <= 0.01:
            self.hide()
            self.setWindowOpacity(1.0)

    def _bubble_path(self) -> QPainterPath:
        """圆角主体 + 朝向宠物那一侧的三角尾巴，合成一条路径。"""
        body = self.body_rect()
        path = QPainterPath()
        path.addRoundedRect(body, 14, 14)
        tail = QPainterPath()
        if self._placement == "bottom":
            center = body.center().x()
            tail.moveTo(center - TAIL_WIDTH / 2, body.top() + 1)
            tail.lineTo(center, body.top() - TAIL_HEIGHT)
            tail.lineTo(center + TAIL_WIDTH / 2, body.top() + 1)
        elif self._placement == "right":
            center = body.center().y()
            tail.moveTo(body.left() + 1, center - TAIL_WIDTH / 2)
            tail.lineTo(body.left() - TAIL_HEIGHT, center)
            tail.lineTo(body.left() + 1, center + TAIL_WIDTH / 2)
        elif self._placement == "left":
            center = body.center().y()
            tail.moveTo(body.right() - 1, center - TAIL_WIDTH / 2)
            tail.lineTo(body.right() + TAIL_HEIGHT, center)
            tail.lineTo(body.right() - 1, center + TAIL_WIDTH / 2)
        else:
            center = body.center().x()
            tail.moveTo(center - TAIL_WIDTH / 2, body.bottom() - 1)
            tail.lineTo(center, body.bottom() + TAIL_HEIGHT)
            tail.lineTo(center + TAIL_WIDTH / 2, body.bottom() - 1)
        tail.closeSubpath()
        return path.united(tail)

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        path = self._bubble_path()

        # 阴影：沿路径一圈圈描边，越往外越淡（不用 QGraphicsEffect，见 __init__ 注释）
        if SHADOW > 0:
            painter.save()
            painter.translate(0, 3)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            for step in range(SHADOW, 0, -1):
                alpha = int(46 * (1 - (step / (SHADOW + 1))) ** 2)
                if alpha <= 0:
                    continue
                painter.setPen(QPen(QColor(0, 0, 0, alpha), step * 2))
                painter.drawPath(path)
            painter.restore()

        painter.setPen(QPen(self._border_color(), BORDER))
        painter.setBrush(self._body_color())
        painter.drawPath(path)

        vcenter = int(Qt.AlignmentFlag.AlignVCenter)
        painter.setPen(self._text_color())
        painter.setFont(self._font)
        if self._text:
            painter.drawText(self._text_rect, self._text_flags | vcenter, self._text)
        if self._link_rect is not None:
            painter.setPen(self._link_color())
            painter.setFont(self._link_font())
            painter.drawText(self._link_rect, self._link_flags | vcenter, self._link_text)
        painter.end()

    # -- 链接交互 -----------------------------------------------------
    def _set_interactive(self, interactive: bool) -> None:
        """带链接时才让鼠标点得到（其余情况保持鼠标穿透，不挡桌面）。"""
        if interactive == self._interactive:
            return
        self._interactive = interactive
        self.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents, not interactive
        )
        # setWindowFlag 会把原生窗口收起来，show_message 随后会 show()，不用额外处理
        self.setWindowFlag(Qt.WindowType.WindowTransparentForInput, not interactive)
        self.setMouseTracking(interactive)
        self.unsetCursor()

    def open_link(self) -> bool:
        """用系统默认程序打开当前链接；没有链接或打不开返回 False。"""
        if not self._link:
            return False
        opened = bool(open_url(self._link))
        if opened:
            logger.info("打开气泡链接：%s", self._link)
        else:
            logger.warning("打开气泡链接失败：%s", self._link)
        return opened

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        rect = self.link_rect()
        self._link_pressed = rect is not None and rect.contains(event.position().toPoint())
        if not self._link_pressed:
            # 点在气泡别的地方什么也不做（气泡到点会自己淡出）
            event.ignore()
            return
        event.accept()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        pressed, self._link_pressed = self._link_pressed, False
        rect = self.link_rect()
        if not pressed or rect is None or not rect.contains(event.position().toPoint()):
            event.ignore()
            return
        self.open_link()
        event.accept()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        rect = self.link_rect()
        if rect is not None and rect.contains(event.position().toPoint()):
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        else:
            self.unsetCursor()
