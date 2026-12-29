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
from PySide6.QtGui import (
    QColor,
    QIcon,
    QImage,
    QPainter,
    QPen,
    QPixmap,
    QPolygonF,
)

from .animations import FALLBACK_COLORS

#: 图标边长（逻辑像素）；菜单行高 20 左右，18 刚好不撑高菜单。
ICON_SIZE = 18

#: 宠物列表图标边长：比普通菜单图标大两像素，才看得出是哪只宠物。
PET_ICON_SIZE = 20

#: 图标按 2 倍渲染，高分屏菜单里不糊（QPixmap 设 DPR，笔画按逻辑像素算）。
ICON_SCALE = 2

#: 每个图标一种颜色，一眼能分出「哪个是设置、哪个是退出」。
ICON_COLORS: dict[str, str] = {
    "eye": "#60a5fa",
    "eye-off": "#94a3b8",
    "gear": "#c084fc",
    "target": "#34d399",
    "power": "#f87171",
    "paw": "#fbbf24",
    "globe": "#38bdf8",
    "update": "#f472b6",
    "pin": "#f59e0b",
    "folder": "#fb7185",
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

    if kind == "update":
        # 向下箭头 + 底线：下载 / 检查更新
        painter.drawLine(QPointF(center, 3.6), QPointF(center, 10.2))
        painter.drawPolyline(
            QPolygonF(
                [
                    QPointF(center - 3.2, 7.4),
                    QPointF(center, 10.6),
                    QPointF(center + 3.2, 7.4),
                ]
            )
        )
        painter.drawLine(QPointF(4.8, 13.8), QPointF(ICON_SIZE - 4.8, 13.8))
        return

    if kind == "pin":
        # 图钉：圆头 + 针尖（始终置顶）
        painter.drawEllipse(QRectF(center - 3.1, 2.8, 6.2, 4.8))
        painter.drawLine(QPointF(center - 2.4, 7.4), QPointF(center - 2.4, 10.2))
        painter.drawLine(QPointF(center + 2.4, 7.4), QPointF(center + 2.4, 10.2))
        painter.drawLine(QPointF(center, 10.2), QPointF(center, 15.2))
        return

    if kind == "folder":
        # 文件夹：带标签的轮廓（打开所在目录）
        painter.drawPolyline(
            QPolygonF(
                [
                    QPointF(3.0, 13.4),
                    QPointF(3.0, 5.2),
                    QPointF(7.3, 5.2),
                    QPointF(9.0, 6.9),
                    QPointF(15.0, 6.9),
                    QPointF(15.0, 13.4),
                    QPointF(3.0, 13.4),
                ]
            )
        )
        return

    # dot：宠物列表 / 语言条目前的实心圆点
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(color)
    painter.drawEllipse(QPointF(center, center), 4.2, 4.2)


def menu_icon(kind: str, color: str | None = None) -> QIcon:
    """菜单项的彩色图标：``kind`` 决定字形，``color`` 不给就用 ``ICON_COLORS``。"""
    color = color or ICON_COLORS.get(kind, "#60a5fa")
    pixmap = QPixmap(ICON_SIZE * ICON_SCALE, ICON_SIZE * ICON_SCALE)
    pixmap.setDevicePixelRatio(ICON_SCALE)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    try:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        # 设了 DPR 的 pixmap，QPainter 的坐标已经是逻辑像素：**不要再 scale**，
        # 再乘一次就等于放大一倍，而且只有左上角那一块留在图里
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(color))
        size = float(ICON_SIZE)
        painter.drawRoundedRect(QRectF(0, 0, size, size), 5, 5)
        # 彩色底上用深色笔画，比白字对比度更高，也更像 macOS 的菜单图标
        _glyph(painter, kind, QColor("#0f172a"))
    finally:
        painter.end()
    return QIcon(pixmap)


def _has_pixels(pixmap: QPixmap | None) -> bool:
    """精灵图里有没有可见像素（全透明的行 / 坏图集当没有）。"""
    if pixmap is None or pixmap.isNull():
        return False
    image = pixmap.toImage().convertToFormat(QImage.Format.Format_ARGB32)
    for y in range(image.height()):
        for x in range(image.width()):
            if image.pixelColor(x, y).alpha() > 8:
                return True
    return False


_PET_ICON_CACHE: dict[tuple[str, float, bool], QIcon] = {}


def upgrade_pet_icons(items) -> None:
    """把 ``(action, entry, checked)`` 的图标换成精灵图 idle 首帧。

    菜单先带彩色圆点弹出来，接在子菜单的 ``aboutToShow`` 上：启动时不用把整库
    宠物图集都解码一遍，第一次展开菜单才现算（之后走缓存，不再重算）。
    """
    for action, entry, checked in items:
        action.setIcon(pet_icon(entry, checked=checked))


def pet_icon(entry, checked: bool = False, size: int = PET_ICON_SIZE) -> QIcon:
    """宠物列表图标：用精灵图 **idle 首帧**，当前那只右下角加一个蓝色对勾。

    图集取不出来（坏目录 / 全透明）时回落到彩色圆点，保证菜单里每行都有图标。
    结果按 (id, 图集 mtime, 是否当前) 缓存：菜单每次重建都拿同一张图，不重复解码。
    """
    meta = getattr(entry, "meta", None)
    sheet = getattr(meta, "sheet", None)
    folder = str(getattr(meta, "folder", "") or "")
    try:
        stamp = sheet.stat().st_mtime if sheet else 0.0
    except OSError:
        stamp = 0.0
    # 缓存键带目录：不同宠物库里的同名 id 不能串图
    key = (f"{folder}|{getattr(entry, 'id', '')}", stamp, bool(checked))
    cached = _PET_ICON_CACHE.get(key)
    if cached is not None:
        return cached

    try:
        sprite = entry.thumbnail(size)
    except Exception:  # noqa: BLE001 - 第三方图集不可信，坏了就回落
        sprite = None

    if not _has_pixels(sprite):
        # 色点用宠物 id 取色（跟 settingsdialog / 托盘里保持一致）
        icon = menu_icon(
            "check" if checked else "dot", dot_color(str(getattr(entry, "id", "")))
        )
        _PET_ICON_CACHE[key] = icon
        return icon

    # 2 倍渲染：先把精灵图缩到设备像素，再按设备坐标画（不叠加 QPainter.scale，
    # 否则位图会被二次放大而发虚）
    dev = size * ICON_SCALE
    pixmap = QPixmap(dev, dev)
    pixmap.setDevicePixelRatio(ICON_SCALE)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    try:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        scaled = sprite.scaled(
            dev,
            dev,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        # 源图也按 2 倍渲染并声明 DPR，这样在逻辑坐标里画刚好 1:1 落到设备像素，
        # 既清晰又不会被剪掉
        scaled.setDevicePixelRatio(ICON_SCALE)
        drawn = scaled.deviceIndependentSize()
        painter.drawPixmap(
            int(round((size - drawn.width()) / 2)),
            int(round((size - drawn.height()) / 2)),
            scaled,
        )
        if checked:
            _draw_check_badge(painter, float(size))
    finally:
        painter.end()
    icon = QIcon(pixmap)
    _PET_ICON_CACHE[key] = icon
    return icon


def _draw_check_badge(painter: QPainter, size: float) -> None:
    """右下角的小对勾徽标：白底 + 深蓝勾 + 深色描边。

    底用白的、勾用深蓝、外面再圈一道深色：不管底下是哪只宠物（白色精灵图、
    蓝色精灵图都试过），这个徽标都看得见。
    """
    radius = size * 0.32
    center = QPointF(size - radius - 0.5, size - radius - 0.5)
    painter.setPen(QPen(QColor("#0f172a"), max(1.0, size * 0.07)))
    painter.setBrush(QColor("#ffffff"))
    painter.drawEllipse(center, radius, radius)
    pen = QPen(QColor("#1d4ed8"), max(1.2, size * 0.09))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    ox, oy = center.x(), center.y()
    painter.drawPolyline(
        QPolygonF(
            [
                QPointF(ox - radius * 0.42, oy),
                QPointF(ox - radius * 0.08, oy + radius * 0.38),
                QPointF(ox + radius * 0.46, oy - radius * 0.40),
            ]
        )
    )
