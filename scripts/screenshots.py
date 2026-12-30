"""生成官网截图：``docs/images/*.png``。

这是开发工具（不在运行时用到），离屏渲染五种语言的设置页各 tab、宠物 + 气泡的
合成图，以及社交分享用的封面图。用法：

    just shots
    # 或
    .venv/Scripts/python.exe scripts/screenshots.py

因为要读本机的宠物库，测试环境不一样：脚本自己设 ``DESKTOP_PET_OFFLINE=1``，
不联网抓 favicon；市场页图标会退化成字母徽标（官网截图用离线版即可）。

**字体坑**：``QT_QPA_PLATFORM=offscreen`` 下 Qt 用的是「没有字体目录」的基础字体库，
``QFontDatabase.families() == 0`` —— 什么字（中文 / 英文都一样）都画成一排方框。
所以这里必须用 ``QFontDatabase.addApplicationFont()`` 把系统字体文件显式喂进去，
再把应用默认字体设成它（见 ``_load_fonts()``）；否则截图看着就是一堆「□□□」。
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "images"

TABS = ("pets", "leaderboard", "market", "basic", "interaction", "info")
#: 官网支持的五种语言（与 pet.i18n.LANGUAGES 一致）；zh_CN 用默认文件名
#: ``settings-<tab>.png``，其余语言用 ``settings-<tab>-<lang>.png``
SHOT_LANGUAGES = ("zh_CN", "zh_TW", "en", "ja", "es")
# 每切一次 tab 处理多少轮事件：太少会抓到还没布局完的上一页
_PUMP = 30

#: 设置页截图的超采样倍数（1 倍在高分屏上发糊，网页上按逻辑尺寸显示 2 倍图更清楚）
SCALE = 2

#: 优先级从高到低的字体文件（含中文字形的优先）；找不到的自动跳过
FONT_FILES = (
    # Windows
    "C:/Windows/Fonts/msyh.ttc",  # Microsoft YaHei
    "C:/Windows/Fonts/msyhbd.ttc",  # Microsoft YaHei Bold
    "C:/Windows/Fonts/msyhl.ttc",
    "C:/Windows/Fonts/msjh.ttc",  # Microsoft JhengHei（繁體）
    "C:/Windows/Fonts/msjhbd.ttc",
    "C:/Windows/Fonts/msjhl.ttc",
    "C:/Windows/Fonts/YuGothR.ttc",  # Yu Gothic（日本語）
    "C:/Windows/Fonts/YuGothM.ttc",
    "C:/Windows/Fonts/YuGothB.ttc",
    "C:/Windows/Fonts/segoeui.ttf",
    "C:/Windows/Fonts/segoeuib.ttf",
    "C:/Windows/Fonts/seguiemj.ttf",  # Segoe UI Emoji（气泡里的 ✅ 靠它，否则是方框）
    "C:/Windows/Fonts/seguisym.ttf",  # Segoe UI Symbol
    # macOS
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/Helvetica.ttc",
    "/System/Library/Fonts/SFNS.ttf",
    "/System/Library/Fonts/Apple Color Emoji.ttc",
    "/Library/Fonts/Arial Unicode.ttf",
    # Linux
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJKsc-Regular.otf",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
)

#: 加载后按这个顺序挑界面字体（先英文友好、再纯中文字体）
FONT_FAMILIES = (
    "Microsoft YaHei UI",
    "Microsoft YaHei",
    "PingFang SC",
    "PingFang TC",
    "Hiragino Sans",
    "Hiragino Sans GB",
    "Noto Sans CJK SC",
    "Noto Sans CJK JP",
    "Source Han Sans SC",
    "WenQuanYi Zen Hei",
    "WenQuanYi Micro Hei",
    "Segoe UI",
    "DejaVu Sans",
)

#: 各语言优先使用的界面字体（加载 FONT_FILES 后从可用字体里挑第一个；缺字时 Qt 会回退）
LANGUAGE_FONT_FAMILIES = {
    "zh_CN": FONT_FAMILIES,
    "zh_TW": ("Microsoft JhengHei UI", "Microsoft JhengHei", *FONT_FAMILIES),
    "en": ("Segoe UI", *FONT_FAMILIES),
    "es": ("Segoe UI", *FONT_FAMILIES),
    "ja": ("Yu Gothic UI", "Yu Gothic", "Meiryo", "MS Gothic", *FONT_FAMILIES),
}

# 页面上要展示的标语（对应设置页各 tab 的实际用途）
BUBBLE_TEXT = "构建完成 ✅  用时 3.2s"
BUBBLE_COLOR = "#1E90FF"
BUBBLE_OPACITY = 92

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")


def _apply_font(app, language: str = "zh_CN") -> str:
    """按语言挑一个已加载的字体并应用到 QApplication，返回实际用的字体名。"""
    from PySide6.QtGui import QFont, QFontDatabase

    available = set(QFontDatabase.families())
    candidates = LANGUAGE_FONT_FAMILIES.get(language, FONT_FAMILIES)
    family = next((name for name in candidates if name in available), "")
    if not family:
        return ""
    font = QFont(family)
    font.setPointSizeF(9.0)
    app.setFont(font)
    return family


def _load_fonts(app) -> str:
    """把系统字体文件注册进 Qt 并设为默认字体，返回实际用的字体名。

    离屏平台自带的字体库里一个字体都没有（families() == 0），不显式加载的话
    截图里的中文 / 英文全是方框。
    """
    from PySide6.QtGui import QFontDatabase

    loaded: list[str] = []
    for path in FONT_FILES:
        if not Path(path).is_file():
            continue
        font_id = QFontDatabase.addApplicationFont(path)
        if font_id < 0:
            continue
        families = QFontDatabase.applicationFontFamilies(font_id)
        if families:
            loaded.append(families[0])

    family = _apply_font(app, "zh_CN")
    if not family:
        print("  ! 没找到可用的系统字体，截图里的文字会变成方框")
        print(f"    （试过：{', '.join(FONT_FILES[:3])} …）")
        return ""

    print(f"==> 字体：{family}（已加载 {len(loaded)} 个：{', '.join(loaded)}）")
    return family


def _glyphs_render(app, chars: str = "桌面宠物") -> bool:
    """真渲一遍这几个字：字形都一样 = 都在画方框（tofu），说明字体没生效。"""
    from PySide6.QtCore import QRect
    from PySide6.QtGui import QColor, QFont, QImage, QPainter

    hashes = set()
    font = QFont(app.font())
    font.setPointSize(20)
    for char in chars:
        image = QImage(48, 48, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(QColor("white"))
        painter = QPainter(image)
        painter.setFont(font)
        painter.setPen(QColor("black"))
        painter.drawText(QRect(0, 0, 48, 48), int(0x84), char)  # AlignCenter
        painter.end()
        hashes.add(bytes(image.constBits()))
    return len(hashes) == len(set(chars))


def _qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ.setdefault("DESKTOP_PET_OFFLINE", "1")
    sys.path.insert(0, str(ROOT))
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    app.setApplicationName("DesktopPet")
    _load_fonts(app)
    if not _glyphs_render(app):
        print("  ! 自检失败：汉字字形全都一样，截图里的文字会是方框")
        print("    换个字体文件放进来，或用真实平台跑：")
        print("    QT_QPA_PLATFORM=windows python scripts/screenshots.py")
    return app


def _desktop_background(width: int, height: int):
    """一块「桌面」底色，让透明窗口的截图不至于白到看不见宠物。"""
    from PySide6.QtCore import QRect, Qt
    from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter

    image = QImage(width, height, QImage.Format_ARGB32_Premultiplied)
    image.fill(QColor("#EEF2F7"))
    painter = QPainter(image)
    gradient = QLinearGradient(0, 0, width, height)
    gradient.setColorAt(0.0, QColor("#DCE9F7"))
    gradient.setColorAt(0.55, QColor("#EEF2F7"))
    gradient.setColorAt(1.0, QColor("#E6E9F5"))
    painter.fillRect(QRect(0, 0, width, height), gradient)
    painter.end()
    return image


def _grab_scaled(widget, scale: int = SCALE):
    """把 widget 渲染成 `scale` 倍图（文字按逻辑尺寸重画一遍，不是放大模糊）。

    不要给 QPixmap 设 devicePixelRatio：设成 2 会再叠一层 2 倍缩放，
    结果只把窗口左上角放大 4 倍画进图里（截出来就不是完整窗口了）。
    """
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtGui import QPainter, QPixmap

    pixmap = QPixmap(widget.size() * scale)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    painter.scale(scale, scale)
    widget.render(painter, QPoint(0, 0))
    painter.end()
    return pixmap


def shoot_settings(payload, language: str = "zh_CN") -> list[Path]:
    """设置页六个 tab 各截一张；``zh_CN`` 写默认文件名，其余语言带 ``-<lang>`` 后缀。"""
    saved: list[Path] = []
    suffix = "" if language == "zh_CN" else f"-{language}"
    dialog = payload["dialog"]
    # 名称 / 介绍现在可编辑，文本光标闪烁会让截图每次不一样：关掉闪烁并且不聚焦输入框
    payload["app"].setCursorFlashTime(0)
    # 列表缩略图是 1ms 定时器逐个解码的，不一次补完会因机器速度少几张图标
    while getattr(dialog, "_icon_queue", None):
        dialog._load_next_icon()
    if hasattr(dialog, "_icon_timer"):
        dialog._icon_timer.stop()
    # 预览卡片的动画定时器也会让「宠物」页截图每次停在不同帧：钉在第一帧 idle
    preview = getattr(dialog, "preview", None)
    if preview is not None:
        preview._timer.stop()
        preview._index = 0
        preview._render()
    dialog.show()
    for index, name in enumerate(TABS):
        if name == "leaderboard":
            # 排行榜截图用固定的示例时长，避免每次跑都因为本机累计时长不同而变图
            sample_times = [
                189720,  # 52 小时 42 分
                10020,   # 2 小时 47 分
                3900,    # 1 小时 5 分
                2238,    # 37 分 18 秒
                725,     # 12 分 5 秒
                282,     # 4 分 42 秒
                58,
                15,
            ]
            mapping = {
                entry.id: sample_times[min(i, len(sample_times) - 1)]
                for i, entry in enumerate(dialog._library.all_entries())
            }
            dialog._usage_provider = lambda mapping=mapping: dict(mapping)
            dialog._rebuild_leaderboard()
        dialog.tabs.setCurrentIndex(index)
        # 切完 tab 要等布局真正落地，否则抓到的是上一页（还会悄悄改变「哪张图对应哪个 tab」）
        for _ in range(_PUMP):
            payload["app"].processEvents()
        page = dialog.tabs.currentWidget()
        if page is not None:
            page.update()
            for _ in range(_PUMP):
                payload["app"].processEvents()
        focused = payload["app"].focusWidget()
        if focused is not None:
            focused.clearFocus()
            for _ in range(_PUMP):
                payload["app"].processEvents()
        target = OUT / f"settings-{name}{suffix}.png"
        pixmap = _grab_scaled(dialog)
        pixmap.save(str(target), "PNG")
        saved.append(target)
        print(f"  ✓ {target.relative_to(ROOT)}  {pixmap.width()}×{pixmap.height()}")
    dialog.close()
    return saved


def _freeze_pet(window) -> None:
    """把宠物定在 idle 第一帧，让每次跑出来的图完全一样（否则散步 / 随机小动作 / 帧定时器
    会让 bubble.png、cover.png 每次都不一样）。

    这里故意碰了 PetWindow 的私有 ``_timer``：截图是开发工具，不想为了它给运行时代码
    加一个「定格」API。
    """
    window._stop_walk()
    window.play("idle", loop=True)
    window._timer.stop()
    window._index = 0
    window._render_frame()
    window.update()


def shoot_pet_and_bubble(payload) -> list[Path]:
    """桌面场景图：渐变底 + 宠物窗口截图 + 头顶气泡截图（官网首屏用的就是它）。"""
    from PySide6.QtCore import QPoint, QRect
    from PySide6.QtGui import QPainter

    window = payload["window"]
    bubble = payload["bubble"]
    window.set_pet_height(260)
    window.show()
    payload["app"].processEvents()
    _freeze_pet(window)

    pet = window.grab()
    anchor = QRect(0, 0, pet.width(), pet.height())
    bubble.set_style("#FFFFFF", 96)
    bubble.show_message(
        BUBBLE_TEXT, 60, anchor, background=BUBBLE_COLOR, opacity=BUBBLE_OPACITY
    )
    payload["app"].processEvents()
    tip = bubble.grab()
    bubble.hide_now()

    width, height = 960, 520
    canvas = _desktop_background(width, height)
    pet_x = width - pet.width() - 150
    pet_y = height - pet.height() - 50
    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
    painter.drawPixmap(QPoint(pet_x + (pet.width() - tip.width()) // 2, pet_y - tip.height() + 14), tip)
    painter.drawPixmap(QPoint(pet_x, pet_y), pet)
    painter.end()

    target = OUT / "bubble.png"
    canvas.save(str(target), "PNG")
    print(f"  ✓ {target.relative_to(ROOT)}  {canvas.width()}×{canvas.height()}")
    window.hide()
    return [target]


def shoot_cover(payload) -> list[Path]:
    """社交分享封面（1200×630），一只宠物站在渐变色块上。"""
    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QColor, QFont, QPainter

    window = payload["window"]
    window.set_pet_height(300)
    window.show()
    payload["app"].processEvents()
    _freeze_pet(window)
    pet = window.grab()

    width, height = 1200, 630
    canvas = _desktop_background(width, height)
    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
    painter.drawPixmap(
        QPoint(width - pet.width() - 90, height - pet.height() - 60), pet
    )
    font = QFont(payload["app"].font())
    font.setPointSize(44)
    font.setBold(True)
    painter.setFont(font)
    painter.setPen(QColor("#1F2A37"))
    painter.drawText(
        80,
        190,
        "桌面宠物 Desktop Pet",
    )
    font.setPointSize(20)
    font.setBold(False)
    painter.setFont(font)
    painter.setPen(QColor("#4B5563"))
    painter.drawText(82, 250, "Codex Pet 图集 · 托盘切换 · 本地接口说话")
    painter.drawText(82, 292, "Windows / macOS / Linux 单文件，双击即用")
    painter.end()

    target = OUT / "cover.png"
    canvas.save(str(target), "PNG")
    print(f"  ✓ {target.relative_to(ROOT)}  {canvas.width()}×{canvas.height()}")
    window.hide()
    return [target]


def shoot_logo() -> list[Path]:
    """把仓库根目录的 logo.png 拷到 docs/images，官网自包含。"""
    source = ROOT / "logo.png"
    target = OUT / "logo.png"
    target.write_bytes(source.read_bytes())
    print(f"  ✓ {target.relative_to(ROOT)}  （来自 logo.png）")
    return [target]


def main() -> int:
    app = _qapp()
    from pet.app import PetApplication

    OUT.mkdir(parents=True, exist_ok=True)
    print("==> 生成官网截图")
    saved = shoot_logo()

    # 其他截图固定用简体中文：语言跟着系统走的话，在别的机器上重跑会换语言、md5 也跟着变
    from pet.i18n import set_language

    set_language("zh_CN")
    controller = PetApplication(app)
    controller.start()
    # 截图是开发工具，不改本机真实累计的展示时长
    controller._display_timer.stop()
    controller._display_pet_id = None
    controller._display_started = None
    try:
        # 设置页六个 tab 按官网五种语言各拍一套，官网切语言时替换截图
        for code in SHOT_LANGUAGES:
            _apply_font(app, code)
            set_language(code)
            controller.open_settings()
            dialog = controller._dialog
            assert dialog is not None, "设置页没打开"
            dialog.sync_language(code)
            payload = {
                "app": app,
                "window": controller.window,
                "bubble": controller.bubble,
                "dialog": dialog,
            }
            saved += shoot_settings(payload, language=code)
            app.processEvents()
        # bubble / cover 维持简体中文
        _apply_font(app, "zh_CN")
        set_language("zh_CN")
        payload = {
            "app": app,
            "window": controller.window,
            "bubble": controller.bubble,
        }
        saved += shoot_pet_and_bubble(payload)
        saved += shoot_cover(payload)
    finally:
        controller.window.hide()
        controller.bubble.hide_now()
        if controller.tray is not None:
            controller.tray.hide()
        controller.quit()

    print(f"==> 完成：{len(saved)} 张图片写入 {OUT.relative_to(ROOT)}/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
