"""宠物头顶的卡通对话气泡：圆角底色 + 小尾巴，自动淡出。

窗口本身无边框、透明、不抢焦点、**鼠标穿透**（点了就落到桌面上，
不会挡住宠物或别的窗口）。底色与不透明度可在设置页「交互」里调整。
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
)
from PySide6.QtGui import (
    QColor,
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
        self._anchor: QRect | None = None
        # _style_* 是配置里的默认样式（set_style 设置），_bg/_opacity 是当前这条消息用的
        self._style_bg = QColor(DEFAULT_BG)
        self._style_opacity = DEFAULT_OPACITY
        self._bg = QColor(self._style_bg)
        self._opacity = self._style_opacity
        self._text_flags = int(Qt.TextFlag.TextWordWrap) | int(Qt.AlignmentFlag.AlignLeft)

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

    def show_message(
        self,
        text: str,
        seconds: float = 6.0,
        anchor: QRect | None = None,
        *,
        background: str | None = None,
        opacity: int | None = None,
    ) -> None:
        """显示气泡；``anchor`` 是宠物窗口的几何（气泡会摆在它正上方）。

        ``background`` / ``opacity`` 只对**这一条**消息生效（外部接口临时指定的
        颜色与不透明度），不传就回到 ``set_style()`` 设置的默认样式。
        """
        message = (text or "").strip()
        if not message:
            return
        self._bg = QColor(normalize_color(background or self._style_bg.name()))
        self._opacity = (
            self._style_opacity if opacity is None else clamp_opacity(opacity)
        )
        self._text = message
        self._anchor = anchor
        self._layout_text()
        self._fade.stop()
        self.setWindowOpacity(1.0)
        if anchor is not None:
            self.follow(anchor)
        self.show()
        self.raise_()
        self._hide_timer.start(max(1.0, float(seconds)) * 1000)
        logger.debug("气泡显示：%s（%s 秒）", message[:30], seconds)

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
        return QRectF(self.rect()).adjusted(
            SHADOW + BORDER, SHADOW + BORDER, -(SHADOW + BORDER), -(TAIL_HEIGHT + SHADOW + BORDER)
        )

    def text_area(self) -> QRect:
        """真正画文字的矩形（去掉边框、留白和尾巴）。"""
        body = self.body_rect()
        return body.adjusted(PADDING_X, PADDING_Y, -PADDING_X, -PADDING_Y).toAlignedRect()

    def _measure(self, width: int) -> tuple[int, int]:
        """按给定文字区宽度算出（需要的宽度, 需要的高度）。"""
        metrics = QFontMetrics(self._font)
        rect = metrics.boundingRect(
            QRect(0, 0, width, 100_000), self._text_flags, self._text
        )
        return rect.width(), max(metrics.lineSpacing(), rect.height())

    def _layout_text(self) -> None:
        metrics = QFontMetrics(self._font)
        max_width = max(MIN_TEXT_WIDTH, min(MAX_TEXT_WIDTH, metrics.horizontalAdvance("字") * 26))
        # 先按「词换行」量一遍；单个超长单词（URL、英文长串）会把宽度撑爆，
        # 这时改用「任意字符换行」，否则文字会被裁掉。
        # 注意每次都从 WordWrap 开始判断（不能沿用上一次的 flags，否则会漏判）。
        align = int(Qt.AlignmentFlag.AlignLeft)
        self._text_flags = int(Qt.TextFlag.TextWordWrap) | align
        need_width, _need_height = self._measure(max_width)
        if need_width > max_width:
            self._text_flags = int(Qt.TextFlag.TextWrapAnywhere) | align
            need_width, _need_height = self._measure(max_width)
        text_width = max(MIN_TEXT_WIDTH, min(max_width, need_width))
        # 宽度定下来后重量一次高度，保证最后一行的行距也算进去
        _width, need_height = self._measure(text_width)
        # +2 给边框和字体抗锯齿留一点余量，避免最后一行被切掉一像素
        self.resize(
            text_width + PADDING_X * 2 + int(BORDER * 2) + SHADOW * 2,
            need_height + PADDING_Y * 2 + TAIL_HEIGHT + int(BORDER * 2) + SHADOW * 2 + 2,
        )
        self.update()

    def _target_pos(self, anchor: QRect) -> QPoint:
        screen = QGuiApplication.screenAt(anchor.center()) or QGuiApplication.primaryScreen()
        area = screen.availableGeometry() if screen is not None else QRect(0, 0, 1920, 1080)
        # 窗口比气泡大一圈（阴影边距），贴到宠物头顶时要减掉那圈，尾巴才刚好碰到
        x = anchor.center().x() - self.width() // 2
        y = anchor.top() - self.height() + SHADOW + 2
        # 上方放不下就落到宠物脚下
        if y < area.top():
            y = anchor.bottom() - SHADOW - 2
        x = max(area.left(), min(x, area.right() - self.width()))
        y = max(area.top(), min(y, area.bottom() - self.height()))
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

    def _on_fade_finished(self) -> None:
        if self.windowOpacity() <= 0.01:
            self.hide()
            self.setWindowOpacity(1.0)

    def _bubble_path(self) -> QPainterPath:
        """圆角主体 + 底边中间的三角尾巴，合成一条路径。"""
        body = self.body_rect()
        path = QPainterPath()
        path.addRoundedRect(body, 14, 14)
        center = body.center().x()
        tail = QPainterPath()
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

        painter.setPen(self._text_color())
        painter.setFont(self._font)
        area = self.text_area()
        painter.drawText(
            area,
            self._text_flags | int(Qt.AlignmentFlag.AlignVCenter),
            self._text,
        )
        painter.end()
