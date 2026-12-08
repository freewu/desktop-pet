"""内置备用宠物：一个用 QPainter 程序化绘制的小团子。

当用户机器上还没有安装任何 Codex Pet 时，程序依然可以开箱即用。
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
)

from .animations import CELL_HEIGHT, CELL_WIDTH

BODY_TOP = QColor("#b6f4cd")
BODY_BOTTOM = QColor("#5fcc8d")
OUTLINE = QColor("#2c7350")
EYE_WHITE = QColor("#ffffff")
EYE_DARK = QColor("#1d2b33")
BLUSH = QColor(255, 122, 158, 130)
MOUTH = QColor("#2c7350")


def _params(state: str, i: int, n: int) -> dict:
    """根据状态与帧序号计算绘制参数。"""
    phase = (i / max(n, 1)) * math.tau
    prm = {
        "dy": 0.0,
        "squash": 0.05 * math.sin(phase),
        "lean": 0.0,
        "pupil": (0.0, 0.0),
        "eyes": "open",
        "mouth": "smile",
        "arm": False,
    }

    if state == "idle":
        prm["eyes"] = "closed" if i == n - 1 else "open"
    elif state in ("running-left", "running-right"):
        sign = 1 if state == "running-right" else -1
        prm["lean"] = 7 * sign
        prm["squash"] = 0.06 * math.sin(phase * 2)
        prm["dy"] = -4 * abs(math.sin(phase * 2))
        prm["pupil"] = (4.0 * sign, 0.0)
    elif state == "waving":
        prm["arm"] = i in (1, 2)
        prm["mouth"] = "open"
    elif state == "jumping":
        prm["dy"] = [7.0, -8.0, -36.0, -12.0, 5.0][min(i, 4)]
        prm["squash"] = [0.14, -0.06, -0.03, 0.04, 0.13][min(i, 4)]
        prm["mouth"] = "open"
    elif state == "failed":
        prm["eyes"] = "sad"
        prm["mouth"] = "sad"
        prm["squash"] = -0.07
        prm["dy"] = 6.0
    elif state == "waiting":
        prm["pupil"] = (0.0, -4.0)
        prm["mouth"] = "small"
    elif state == "running":
        prm["squash"] = 0.08 * math.sin(phase * 2)
        prm["dy"] = -3 * abs(math.sin(phase * 2))
        prm["mouth"] = "small"
    elif state == "review":
        prm["eyes"] = "narrow"
        prm["pupil"] = (4.5, 1.0)
        prm["mouth"] = "flat"
    elif state in ("look-a", "look-b"):
        base = 0 if state == "look-a" else 8
        angle = math.radians(((base + i) % 16) * 22.5)
        prm["pupil"] = (7.0 * math.sin(angle), -7.0 * math.cos(angle))
        prm["squash"] = 0.02

    return prm


def _draw_eye(painter: QPainter, center: QPointF, mode: str, pupil: tuple[float, float], side: int):
    x, y = center.x(), center.y()
    if mode == "closed":
        pen = QPen(OUTLINE, 4.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawArc(
            int(x - 9), int(y - 7), 18, 14, 200 * 16, 140 * 16
        )
        return
    if mode == "sad":
        pen = QPen(OUTLINE, 4.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        # 眉毛下垂：外高内低的斜线
        painter.drawLine(
            QPointF(x - 8 * side, y - 7), QPointF(x + 8 * side, y + 2)
        )
        return

    height = 9.0 if mode == "narrow" else 13.0
    painter.setPen(QPen(OUTLINE, 3.0))
    painter.setBrush(QBrush(EYE_WHITE))
    painter.drawEllipse(center, 10.0, height)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(EYE_DARK))
    painter.drawEllipse(
        QPointF(x + pupil[0] * 0.7, y + pupil[1] * 0.5),
        5.0,
        min(5.5, height - 3.0),
    )
    painter.setBrush(QBrush(QColor(255, 255, 255, 200)))
    painter.drawEllipse(QPointF(x + pupil[0] * 0.7 - 2, y + pupil[1] * 0.5 - 3), 1.8, 1.8)


def render_frame(state: str, index: int, count: int) -> QImage:
    """绘制内置宠物的一帧（192x208）。"""
    image = QImage(CELL_WIDTH, CELL_HEIGHT, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)

    prm = _params(state, index, count)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    cx = CELL_WIDTH / 2 + prm["lean"]
    base_y = CELL_HEIGHT - 30
    rx = 66 * (1 + prm["squash"])
    ry = 58 * (1 - prm["squash"])
    cy = base_y - ry + prm["dy"]

    # 地面阴影
    lift = max(0.0, -prm["dy"])
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(QColor(20, 40, 30, max(10, int(60 - lift * 1.4)))))
    shadow_w = rx * 1.45 * (1 - lift / 160.0)
    painter.drawEllipse(QPointF(cx, CELL_HEIGHT - 16), max(18.0, shadow_w / 2), 9.0)

    # 耳朵
    painter.setPen(QPen(OUTLINE, 4.0))
    painter.setBrush(QBrush(BODY_BOTTOM))
    for sign in (-1, 1):
        ear = QPainterPath()
        tip = QPointF(cx + sign * rx * 0.62, cy - ry * 1.05)
        ear.moveTo(cx + sign * rx * 0.28, cy - ry * 0.82)
        ear.lineTo(tip)
        ear.lineTo(cx + sign * rx * 0.86, cy - ry * 0.52)
        ear.closeSubpath()
        painter.drawPath(ear)

    # 身体
    gradient = QLinearGradient(cx, cy - ry, cx, cy + ry)
    gradient.setColorAt(0.0, BODY_TOP)
    gradient.setColorAt(1.0, BODY_BOTTOM)
    body = QPainterPath()
    body.addEllipse(QPointF(cx, cy), rx, ry)
    painter.setBrush(QBrush(gradient))
    painter.setPen(QPen(OUTLINE, 4.0))
    painter.drawPath(body)

    # 挥手的小手臂
    if prm["arm"]:
        painter.setBrush(QBrush(BODY_BOTTOM))
        painter.setPen(QPen(OUTLINE, 4.0))
        painter.drawEllipse(QPointF(cx + rx * 0.95, cy - ry * 0.42), 12.0, 16.0)

    # 腮红
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(BLUSH))
    painter.drawEllipse(QPointF(cx - rx * 0.62, cy + ry * 0.18), 11.0, 7.0)
    painter.drawEllipse(QPointF(cx + rx * 0.62, cy + ry * 0.18), 11.0, 7.0)

    # 眼睛
    eye_y = cy - ry * 0.18
    _draw_eye(painter, QPointF(cx - rx * 0.34, eye_y), prm["eyes"], prm["pupil"], -1)
    _draw_eye(painter, QPointF(cx + rx * 0.34, eye_y), prm["eyes"], prm["pupil"], 1)

    # 嘴巴
    painter.setPen(QPen(MOUTH, 3.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    my = cy + ry * 0.34
    mouth = prm["mouth"]
    if mouth == "open":
        painter.setBrush(QBrush(QColor("#e2688a")))
        painter.drawEllipse(QPointF(cx, my + 3), 7.0, 8.0)
    elif mouth == "sad":
        painter.drawArc(int(cx - 12), int(my + 1), 24, 16, 20 * 16, 140 * 16)
    elif mouth == "flat":
        painter.drawLine(QPointF(cx - 8, my + 3), QPointF(cx + 8, my + 3))
    elif mouth == "small":
        painter.drawEllipse(QPointF(cx, my + 2), 3.5, 4.0)
    else:
        painter.drawArc(int(cx - 13), int(my - 6), 26, 18, 200 * 16, 140 * 16)

    painter.end()
    return image
