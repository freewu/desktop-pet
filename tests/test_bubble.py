"""宠物头顶的卡通对话气泡测试（offscreen，不弹真实窗口）。"""

from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtTest import QTest

from pet.bubble import BORDER, MAX_TEXT_WIDTH, PADDING_X, SHADOW, SpeechBubble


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
    assert bubble.show_message("   ", 5, _anchor()) is False
    assert not bubble.isVisible()
    assert bubble.text == ""
    assert bubble.show_message("hi", 5, _anchor()) is True


def test_bubble_sits_above_anchor(qapp):
    bubble = SpeechBubble()
    anchor = _anchor(400, 500)
    bubble.show_message("hi", 5, anchor)
    geometry = bubble.geometry()
    # 整体在宠物上沿之上（尾巴贴着宠物头顶，允许少量重叠）
    # 窗口四周有阴影边距，尾巴下沿会落到宠物头顶附近
    assert geometry.bottom() <= anchor.top() + SHADOW + 4
    # 水平居中对齐宠物
    assert abs(geometry.center().x() - anchor.center().x()) <= 2
    bubble.hide_now()


def test_bubble_wraps_long_text(qapp):
    bubble = SpeechBubble()
    bubble.show_message("这是一段很长很长的消息，" * 6, 5, _anchor())
    assert bubble.width() <= MAX_TEXT_WIDTH + PADDING_X * 2 + int(BORDER * 2) + SHADOW * 2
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


def test_bubble_text_is_not_clipped(qapp):
    """各种长度的文字都要完整放进文字区（曾经因为少算一次行距被切掉一行）。"""
    from PySide6.QtGui import QFontMetrics

    bubble = SpeechBubble()
    samples = [
        "你好",
        "构建完成 ✅",
        "这是一段很长很长的消息，" * 6,
        "长" * 500,
        "a" * 200,  # 单个超长单词：必须按任意字符换行，否则横向被裁
        "https://example.com/" + "x" * 120,
        "第一行\n第二行\n第三行",
    ]
    for text in samples:
        bubble.show_message(text, 5)
        area = bubble.text_area()
        needed = QFontMetrics(bubble._font).boundingRect(
            0, 0, area.width(), 100_000, bubble._text_flags, text
        )
        assert needed.width() <= area.width(), text[:16]
        assert needed.height() <= area.height(), text[:16]
    bubble.hide_now()


def test_bubble_background_and_opacity_are_adjustable(qapp):
    bubble = SpeechBubble()
    bubble.set_style("#1e90ff", 40)
    assert bubble.background == "#1E90FF"
    assert bubble.opacity_percent == 40
    assert bubble._body_color().alpha() == 102  # 40% → 102

    # 深色底自动换成浅色文字，保证可读
    assert bubble._text_color().lightness() > 200
    bubble.set_style("#ffffff", 100)
    assert bubble._text_color().lightness() < 80
    bubble.hide_now()


def test_bubble_style_values_are_sanitized(qapp):
    from pet.bubble import DEFAULT_OPACITY, MAX_OPACITY, MIN_OPACITY

    bubble = SpeechBubble()
    bubble.set_style("not-a-color", 500)
    assert bubble.background == "#FFFFFF"
    assert bubble.opacity_percent == MAX_OPACITY
    bubble.set_style(None, 1)
    assert bubble.opacity_percent == MIN_OPACITY
    bubble.set_style(None, None)
    assert bubble.opacity_percent == MIN_OPACITY
    bubble.set_style("#ABC", DEFAULT_OPACITY)
    assert bubble.background == "#AABBCC"  # Qt 的 #ABC 简写补全
    bubble.hide_now()


def test_bubble_paints_selected_background(qapp):
    from PySide6.QtGui import QColor

    bubble = SpeechBubble()
    bubble.set_style("#1e90ff", 100)
    bubble.show_message("颜色", 5, _anchor(200, 300))
    image = bubble.grab().toImage()
    # 取气泡主体内部靠左上的背景区（避开文字与四周阴影）
    body = bubble.body_rect()
    # 取主体顶部中间（远离四角抗锯齿、文字与阴影）
    sample = image.pixelColor(int(body.center().x()), int(body.top() + 5))
    assert abs(sample.blue() - 0xFF) <= 24
    assert sample.blue() > sample.red()
    assert sample.alpha() > 200
    bubble.hide_now()


def test_bubble_has_no_graphics_effect(qapp):
    """阴影必须自绘：QGraphicsEffect 会缓存源图，显示中改底色/不透明度刷不动屏幕。"""
    bubble = SpeechBubble()
    assert bubble.graphicsEffect() is None
    bubble.hide_now()


def test_style_change_repaints_while_visible(qapp):
    def body_pixel(bubble):
        from PySide6.QtGui import QColor

        image = bubble.grab().toImage()
        body = bubble.body_rect()
        return image.pixelColor(int(body.center().x()), int(body.top() + 5)), QColor

    bubble = SpeechBubble()
    bubble.set_style("#FFFFFF", 96)
    bubble.show_message("显示中改样式", 10, _anchor())
    white, _ = body_pixel(bubble)

    bubble.set_style("#FF0000", 40)
    qapp.processEvents()
    red, _ = body_pixel(bubble)

    assert red.green() < white.green() - 100  # 白 → 红：绿/蓝掉下去
    assert red.blue() < white.blue() - 100
    assert red.alpha() < white.alpha()  # 40% 比 96% 更透
    # 文字区不受影响：还是完整显示
    assert bubble.text_area().height() > 0
    bubble.hide_now()


def test_message_can_override_style_for_one_message(qapp):
    """接口传的颜色 / 不透明度只对这一条消息生效，下一条回到默认。"""
    bubble = SpeechBubble()
    bubble.set_style("#FFFFFF", 90)

    bubble.show_message("临时蓝色", 5, _anchor(), background="#1e90ff", opacity=50)
    assert bubble.background == "#1E90FF"
    assert bubble.opacity_percent == 50

    bubble.show_message("回到默认", 5, _anchor())
    assert bubble.background == "#FFFFFF"
    assert bubble.opacity_percent == 90
    bubble.hide_now()


# -- 链接消息 -----------------------------------------------------------
LINK = "https://ci.example.com/42"


def test_link_message_shows_a_clickable_line(qapp):
    bubble = SpeechBubble()
    bubble.show_message("构建 #42 失败了", 5, _anchor(), link=LINK, link_text="查看日志")
    assert bubble.link == LINK
    assert bubble.link_text == "查看日志"
    rect = bubble.link_rect()
    assert rect is not None and rect.height() > 0
    # 链接行在正文下面，且完整落在文字区里
    assert rect.top() > bubble.text_area().top()
    assert rect.bottom() <= bubble.text_area().bottom()
    # 有链接才取消鼠标穿透，否则点不到
    assert not bubble.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    bubble.hide_now()


def test_link_text_defaults_to_the_url(qapp):
    bubble = SpeechBubble()
    bubble.show_message("点我", 5, _anchor(), link=LINK)
    assert bubble.link_text == LINK
    bubble.hide_now()


def test_link_only_message_is_allowed(qapp):
    """没有正文、只有链接也要能显示（接口里 {"url": ...} 就是这么用的）。"""
    bubble = SpeechBubble()
    bubble.show_message("", 5, _anchor(), link=LINK)
    assert bubble.isVisible()
    rect = bubble.link_rect()
    assert rect is not None and rect.top() == bubble.text_area().top()
    bubble.hide_now()


def test_invalid_link_falls_back_to_plain_text(qapp):
    bubble = SpeechBubble()
    bubble.show_message("x", 5, _anchor(), link="javascript:alert(1)")
    assert bubble.link == ""
    assert bubble.link_rect() is None
    # 普通文本消息照旧鼠标穿透
    assert bubble.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    bubble.hide_now()


def test_clicking_the_link_opens_it(qapp, monkeypatch):
    import pet.bubble as bubble_module

    opened: list[str] = []
    monkeypatch.setattr(bubble_module, "open_url", lambda url: opened.append(url) or True)

    bubble = SpeechBubble()
    bubble.show_message("构建 #42 失败了", 5, _anchor(), link=LINK, link_text="查看日志")
    rect = bubble.link_rect()
    # 点在正文上：不该打开链接
    QTest.mouseClick(bubble, Qt.MouseButton.LeftButton, pos=rect.center() - QPoint(0, rect.height() + 6))
    assert opened == []
    QTest.mouseClick(bubble, Qt.MouseButton.LeftButton, pos=rect.center())
    assert opened == [LINK]
    bubble.hide_now()


def test_link_message_goes_back_to_click_through(qapp):
    bubble = SpeechBubble()
    bubble.show_message("带链接", 5, _anchor(), link=LINK)
    assert not bubble.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    bubble.show_message("普通消息", 5, _anchor())
    assert bubble.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    assert bubble.link_rect() is None
    bubble.hide_now()


def test_link_color_defaults_by_background_and_can_be_overridden(qapp):
    """链接颜色默认跟底色走（浅底深蓝 / 深底浅蓝），传了 link_color 就只对这条生效。"""
    from pet.bubble import LINK_COLOR_DARK, LINK_COLOR_LIGHT

    bubble = SpeechBubble()
    bubble.set_style("#FFFFFF", 100)
    bubble.show_message("看这里", 5, _anchor(), link=LINK)
    assert bubble.link_color == LINK_COLOR_LIGHT

    bubble.show_message("看这里", 5, _anchor(), link=LINK, link_color="#ff0000")
    assert bubble.link_color == "#FF0000"

    # 下一条没传 link_color：回到默认，深底用浅蓝
    bubble.set_style("#111111", 100)
    bubble.show_message("看这里", 5, _anchor(), link=LINK)
    assert bubble.link_color == LINK_COLOR_DARK

    # 坏颜色不报错，回落默认
    bubble.show_message("看这里", 5, _anchor(), link=LINK, link_color="not-a-color")
    assert bubble.link_color == LINK_COLOR_DARK
    bubble.hide_now()


# -- 气泡方位：上方放不下就转右侧，右侧也不够转左侧（尾巴跟着转） ----------
def _area():
    from PySide6.QtGui import QGuiApplication

    return QGuiApplication.primaryScreen().availableGeometry()


def test_bubble_moves_to_right_when_no_room_above(qapp):
    from pet.bubble import TAIL_HEIGHT

    area = _area()
    anchor = _anchor(area.left() + 80, area.top() + 20, 160, 160)
    bubble = SpeechBubble()
    bubble.show_message("你好", 5, anchor)
    assert bubble.placement == "right"
    # 气泡整体在宠物右沿之外（允许阴影边距那点重叠）
    assert bubble.geometry().left() >= anchor.right() - SHADOW - 4
    assert bubble.geometry().left() > anchor.center().x()
    # 尾巴长在左边、指向宠物
    body = bubble.body_rect()
    path = bubble._bubble_path().boundingRect()
    assert path.left() <= body.left() - TAIL_HEIGHT + 1
    assert path.right() <= body.right() + 1
    bubble.hide_now()


def test_bubble_moves_to_left_when_right_side_also_does_not_fit(qapp):
    from pet.bubble import TAIL_HEIGHT

    area = _area()
    anchor = _anchor(area.right() - 180, area.top() + 10, 160, 160)
    bubble = SpeechBubble()
    bubble.show_message("你好", 5, anchor)
    assert bubble.placement == "left"
    assert bubble.geometry().right() <= anchor.left() + SHADOW + 4
    assert bubble.geometry().right() < anchor.center().x()
    # 尾巴长在右边、指向宠物
    body = bubble.body_rect()
    path = bubble._bubble_path().boundingRect()
    assert path.right() >= body.right() + TAIL_HEIGHT - 1
    assert path.left() >= body.left() - 1
    bubble.hide_now()


def test_bubble_placement_and_tail_follow_the_pet(qapp):
    from pet.bubble import TAIL_HEIGHT

    area = _area()
    bubble = SpeechBubble()
    # 先在屏内够高的位置（上方放得下）
    bubble.show_message("跟着走", 10, _anchor(area.center().x() - 80, area.center().y(), 160, 160))
    assert bubble.placement == "top"
    assert bubble._bubble_path().boundingRect().bottom() >= bubble.body_rect().bottom() + TAIL_HEIGHT - 1

    # 宠物走到屏幕左上角：改到右侧，窗口变宽、尾巴转到左边
    bubble.follow(_anchor(area.left() + 20, area.top() + 20, 120, 120))
    assert bubble.placement == "right"
    assert bubble._bubble_path().boundingRect().left() <= bubble.body_rect().left() - TAIL_HEIGHT + 1

    # 再走到右上角：改到左侧，尾巴转到右边
    bubble.follow(_anchor(area.right() - 140, area.top() + 20, 120, 120))
    assert bubble.placement == "left"
    assert bubble._bubble_path().boundingRect().right() >= bubble.body_rect().right() + TAIL_HEIGHT - 1
    bubble.hide_now()
