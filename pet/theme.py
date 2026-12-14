"""菜单配色与自绘图标（托盘菜单 / 宠物右键菜单共用）。

两个约定：

* **菜单是深色的**，跟设置页同一个色系（`MENU_STYLE`）。托盘菜单在 macOS 上是
  原生菜单，QSS 会被忽略——不影响功能，只是那边跟随系统外观。
* **图标全部 QPainter 现画**（`menu_icon()`）：不依赖图片资源，也不依赖 emoji 字体
  （offscreen 平台一个字形都没有，emoji 会画成方框）。每个图标 = 彩色圆角方块 +
  深色线条字形，所以菜单里一列图标天然有颜色。
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF

from .animations import FALLBACK_COLORS

#: 图标边长（逻辑像素）；菜单行高 20 左右，18 刚好不撑高菜单。
ICON_SIZE = 18

#: 每个图标一种颜色，一眼能分出「哪个是设置、哪个是退出」。
ICON_COLORS: dict[str, str] = {
    "eye": "#60a5fa",
    "eye-off": "#94a3b8",
    "gear": "#c084fc",
    "target": "#34d399",
    "power": "#f87171",
    "paw": "#fbbf24",
    "globe": "#38bdf8",
    "check": "#3d7cf4",
    "dot": "#60a5fa",
}

#: 菜单样式：圆角 + 深底 + 选中行淡蓝底（和设置页的 accent 一致）。
MENU_STYLE = """
QMenu {
    background: #262b33; border: 1px solid #333a44; border-radius: 10px;
    padding: 6px; color: #e6e9ef;
}
QMenu::item {
    padding: 6px 22px 6px 8px; border-radius: 7px; margin: 1px 0;
}
QMenu::item:selected { background: rgba(61, 124, 244, 0.28); color: #ffffff; }
QMenu::item:disabled { color: #6b7280; }
QMenu::separator { height: 1px; background: #333a44; margin: 5px 8px; }
QMenu::icon { padding-left: 6px; }
/* 勾选状态用图标表达（彩色圆点 / 蓝底对勾），QSS 下原生勾选框常画不出来，
   就把它彻底收掉，免得有的平台又冒出来一个勾。 */
QMenu::indicator { width: 0px; height: 0px; }
QMenu::right-arrow { width: 8px; height: 8px; margin-right: 8px; }
"""


def dot_color(seed: str) -> str:
    """宠物 / 语言条目前面那个彩色圆点的颜色：按名字稳定取一个。"""
    if not seed:
        return FALLBACK_COLORS[0]
    index = sum(ord(char) for char in seed) % len(FALLBACK_COLORS)
    return FALLBACK_COLORS[index]


def _glyph(painter: QPainter, kind: str, color: QColor) -> None:
    """在 18x18 的方块里画出字形（笔画宽 2，圆头，风格统一）。"""
    center = ICON_SIZE / 2
    pen = QPen(color, 2)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    if kind in ("eye", "eye-off"):
        painter.drawEllipse(QRectF(2.5, 5.0, ICON_SIZE - 5, 8.0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        painter.drawEllipse(QPointF(center, center), 2.1, 2.1)
        if kind == "eye-off":
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawLine(
                QPointF(3.2, ICON_SIZE - 3.2), QPointF(ICON_SIZE - 3.2, 3.2)
            )
        return

    if kind == "gear":
        painter.drawEllipse(QPointF(center, center), 2.5, 2.5)
        for step in range(8):
            angle = math.pi * step / 4
            inner = QPointF(
                center + 4.0 * math.cos(angle), center + 4.0 * math.sin(angle)
            )
            outer = QPointF(
                center + 5.8 * math.cos(angle), center + 5.8 * math.sin(angle)
            )
            painter.drawLine(inner, outer)
        return

    if kind == "target":
        painter.drawEllipse(QPointF(center, center), 3.2, 3.2)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            painter.drawLine(
                QPointF(center + dx * 5.0, center + dy * 5.0),
                QPointF(center + dx * 6.8, center + dy * 6.8),
            )
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        painter.drawEllipse(QPointF(center, center), 1.1, 1.1)
        return

    if kind == "power":
        # 顶部留口的圆 + 竖线：经典电源符号
        painter.drawArc(QRectF(4.0, 4.0, 10.0, 10.0), 120 * 16, 300 * 16)
        painter.drawLine(QPointF(center, 3.2), QPointF(center, 9.5))
        return

    if kind == "check":
        pen.setWidth(3)
        painter.setPen(pen)
        painter.drawPolyline(
            QPolygonF([QPointF(4.4, 9.2), QPointF(7.6, 12.6), QPointF(13.6, 5.6)])
        )
        return

    if kind == "paw":
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        painter.drawEllipse(QRectF(5.4, 8.6, 7.2, 6.0))
        for x, y, r in ((5.3, 6.6, 1.6), (9.0, 5.3, 1.7), (12.7, 6.6, 1.6)):
            painter.drawEllipse(QPointF(x, y), r, r)
        return

    if kind == "globe":
        painter.drawEllipse(QPointF(center, center), 4.3, 4.3)
        painter.drawEllipse(QRectF(center - 2.0, center - 4.3, 4.0, 8.6))
        painter.drawLine(QPointF(4.7, center), QPointF(ICON_SIZE - 4.7, center))
        return

    # dot：宠物列表 / 语言条目前的实心圆点
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(color)
    painter.drawEllipse(QPointF(center, center), 4.2, 4.2)


def menu_icon(kind: str, color: str | None = None) -> QIcon:
    """菜单项的彩色图标：``kind`` 决定字形，``color`` 不给就用 ``ICON_COLORS``。"""
    color = color or ICON_COLORS.get(kind, "#60a5fa")
    pixmap = QPixmap(ICON_SIZE, ICON_SIZE)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    try:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(color))
        size = float(ICON_SIZE)
        painter.drawRoundedRect(QRectF(0, 0, size, size), 5, 5)
        # 彩色底上用深色笔画，比白字对比度更高，也更像 macOS 的菜单图标
        _glyph(painter, kind, QColor("#0f172a"))
    finally:
        painter.end()
    return QIcon(pixmap)
