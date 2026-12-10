"""宠物头顶的卡通对话气泡：圆角白底 + 小尾巴，自动淡出。

窗口本身无边框、透明、不抢焦点、**鼠标穿透**（点了就落到桌面上，
不会挡住宠物或别的窗口）。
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
from PySide6.QtWidgets import QGraphicsDropShadowEffect, QWidget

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

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(24)
        shadow.setOffset(0, 4)
        shadow.setColor(QColor(0, 0, 0, 120))
        self.setGraphicsEffect(shadow)

        self._text = ""
        self._lines: list[str] = []
        self._anchor: QRect | None = None

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.fade_out)

        self._fade = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade.setDuration(180)
        self._fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._fade.finished.connect(self._on_fade_finished)

        self._font = QFont()
        self._font.setPointSizeF(max(9.0, self._font.pointSizeF()))

    # -- 对外接口 -----------------------------------------------------
    @property
    def text(self) -> str:
        return self._text

    @property
    def lines(self) -> list[str]:
        return list(self._lines)

    def show_message(self, text: str, seconds: float = 6.0, anchor: QRect | None = None) -> None:
        """显示气泡；``anchor`` 是宠物窗口的几何（气泡会摆在它正上方）。"""
        message = (text or "").strip()
        if not message:
            return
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

    # -- 内部 ---------------------------------------------------------
    def _on_fade_finished(self) -> None:
        if self.windowOpacity() <= 0.01:
            self.hide()
            self.setWindowOpacity(1.0)

    def _layout_text(self) -> None:
        metrics = QFontMetrics(self._font)
        max_width = min(MAX_TEXT_WIDTH, metrics.horizontalAdvance("字") * 26)
        rect = metrics.boundingRect(
            QRect(0, 0, max_width, 10_000),
            int(Qt.TextFlag.TextWordWrap) | int(Qt.AlignmentFlag.AlignLeft),
            self._text,
        )
        text_width = max(MIN_TEXT_WIDTH, min(max_width, rect.width()))
        # 用固定宽度再排一次，拿到实际行数与高度（中英文混排都稳妥）
        final = metrics.boundingRect(
            QRect(0, 0, text_width, 10_000),
            int(Qt.TextFlag.TextWordWrap) | int(Qt.AlignmentFlag.AlignLeft),
            self._text,
        )
        self._lines = []
        line_height = metrics.lineSpacing()
        self.resize(
            text_width + PADDING_X * 2,
            max(line_height, final.height()) + PADDING_Y * 2 + TAIL_HEIGHT,
        )
        self.update()

    def _target_pos(self, anchor: QRect) -> QPoint:
        screen = QGuiApplication.screenAt(anchor.center()) or QGuiApplication.primaryScreen()
        area = screen.availableGeometry() if screen is not None else QRect(0, 0, 1920, 1080)
        x = anchor.center().x() - self.width() // 2
        y = anchor.top() - self.height() + 2
        # 上方放不下就落到宠物脚下
        if y < area.top():
            y = anchor.bottom() - 2
        x = max(area.left(), min(x, area.right() - self.width()))
        y = max(area.top(), min(y, area.bottom() - self.height()))
        return QPoint(x, y)

    # -- 绘制 ---------------------------------------------------------
    def paintEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        body = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -(TAIL_HEIGHT + 1.5))
        path = QPainterPath()
        path.addRoundedRect(body, 14, 14)
        # 尾巴：底边中间向下的小三角，圆角用不到，直接连线
        center = body.center().x()
        tail = QPainterPath()
        tail.moveTo(center - TAIL_WIDTH / 2, body.bottom() - 1)
        tail.lineTo(center, body.bottom() + TAIL_HEIGHT)
        tail.lineTo(center + TAIL_WIDTH / 2, body.bottom() - 1)
        tail.closeSubpath()
        path = path.united(tail)

        painter.setPen(QPen(QColor(196, 204, 216), 1.4))
        painter.setBrush(QColor(255, 255, 255, 246))
        painter.drawPath(path)

        painter.setPen(QColor(32, 38, 48))
        painter.setFont(self._font)
        painter.drawText(
            body.adjusted(PADDING_X, PADDING_Y, -PADDING_X, -PADDING_Y),
            int(Qt.TextFlag.TextWordWrap) | int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            self._text,
        )
        painter.end()
