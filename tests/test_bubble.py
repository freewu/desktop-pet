"""宠物头顶的卡通对话气泡测试（offscreen，不弹真实窗口）。"""

from __future__ import annotations

from PySide6.QtCore import QRect
from PySide6.QtTest import QTest

from pet.bubble import MAX_TEXT_WIDTH, PADDING_X, SpeechBubble


def _anchor(x: int = 400, y: int = 500, w: int = 168, h: int = 168) -> QRect:
    return QRect(x, y, w, h)


def test_bubble_shows_text(qapp):
    bubble = SpeechBubble()
    bubble.show_message("你好", 5, _anchor())
    assert bubble.isVisible()
    assert bubble.text == "你好"
    bubble.hide_now()
    assert not bubble.isVisible()


def test_bubble_ignores_empty_text(qapp):
    bubble = SpeechBubble()
    bubble.show_message("   ", 5, _anchor())
    assert not bubble.isVisible()
    assert bubble.text == ""


def test_bubble_sits_above_anchor(qapp):
    bubble = SpeechBubble()
    anchor = _anchor(400, 500)
    bubble.show_message("hi", 5, anchor)
    geometry = bubble.geometry()
    # 整体在宠物上沿之上（尾巴贴着宠物头顶，允许少量重叠）
    assert geometry.bottom() <= anchor.top() + 4
    # 水平居中对齐宠物
    assert abs(geometry.center().x() - anchor.center().x()) <= 2
    bubble.hide_now()


def test_bubble_wraps_long_text(qapp):
    bubble = SpeechBubble()
    bubble.show_message("这是一段很长很长的消息，" * 6, 5, _anchor())
    assert bubble.width() <= MAX_TEXT_WIDTH + PADDING_X * 2
    # 换行后高度明显高于单行
    bubble.show_message("短", 5, _anchor())
    single = bubble.height()
    bubble.show_message("这是一段很长很长的消息，" * 6, 5, _anchor())
    assert bubble.height() > single
    bubble.hide_now()


def test_bubble_follows_anchor(qapp):
    bubble = SpeechBubble()
    bubble.show_message("follow", 10, _anchor(100, 300))
    first = bubble.geometry().topLeft()
    bubble.follow(_anchor(400, 300))
    assert bubble.geometry().topLeft() != first
    assert abs(bubble.geometry().center().x() - 484) <= 2
    bubble.hide_now()


def test_bubble_auto_hides(qapp):
    bubble = SpeechBubble()
    bubble.show_message("bye", 1, _anchor())
    assert bubble.isVisible()
    QTest.qWait(1600)  # 1 秒驻留 + 淡出动画
    assert not bubble.isVisible()


def test_bubble_is_click_through(qapp):
    from PySide6.QtCore import Qt

    bubble = SpeechBubble()
    assert bubble.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    assert bubble.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
    assert bubble.focusPolicy() == Qt.FocusPolicy.NoFocus
    bubble.hide_now()


def test_bubble_clamped_on_screen(qapp):
    from PySide6.QtGui import QGuiApplication

    area = QGuiApplication.primaryScreen().availableGeometry()
    bubble = SpeechBubble()
    # 贴着屏幕左上角的宠物：气泡不能跑到屏幕外
    bubble.show_message("clamp", 5, QRect(area.left(), area.top(), 40, 40))
    assert bubble.geometry().left() >= area.left()
    assert bubble.geometry().top() >= area.top()
    bubble.hide_now()
