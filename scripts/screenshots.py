"""生成官网截图：``docs/images/*.png``。

这是开发工具（不在运行时用到），离屏渲染设置页各 tab、宠物 + 气泡的合成图，
以及社交分享用的封面图。用法：

    just shots
    # 或
    .venv/Scripts/python.exe scripts/screenshots.py

因为要读本机的宠物库，测试环境不一样：脚本自己设 ``DESKTOP_PET_OFFLINE=1``，
不联网抓 favicon；市场页图标会退化成字母徽标（官网截图用离线版即可）。
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "images"

TABS = ("pets", "market", "basic", "interaction", "info")

# 页面上要展示的标语（对应设置页各 tab 的实际用途）
BUBBLE_TEXT = "构建完成 ✅  用时 3.2s"
BUBBLE_COLOR = "#1E90FF"
BUBBLE_OPACITY = 92

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")


def _qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ.setdefault("DESKTOP_PET_OFFLINE", "1")
    sys.path.insert(0, str(ROOT))
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    app.setApplicationName("DesktopPet")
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


def shoot_settings(payload) -> list[Path]:
    """设置页五个 tab 各截一张。"""
    saved: list[Path] = []
    dialog = payload["dialog"]
    dialog.show()
    for index, name in enumerate(TABS):
        dialog.tabs.setCurrentIndex(index)
        payload["app"].processEvents()
        payload["app"].processEvents()
        target = OUT / f"settings-{name}.png"
        pixmap = dialog.grab()
        pixmap.save(str(target), "PNG")
        saved.append(target)
        print(f"  ✓ {target.relative_to(ROOT)}  {pixmap.width()}×{pixmap.height()}")
    dialog.close()
    return saved


def shoot_pet_and_bubble(payload) -> list[Path]:
    """桌面场景图：渐变底 + 宠物窗口截图 + 头顶气泡截图（官网首屏用的就是它）。"""
    from PySide6.QtCore import QPoint, QRect
    from PySide6.QtGui import QPainter

    window = payload["window"]
    bubble = payload["bubble"]
    window.set_pet_height(260)
    window.show()
    payload["app"].processEvents()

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
    pet = window.grab()

    width, height = 1200, 630
    canvas = _desktop_background(width, height)
    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
    painter.drawPixmap(
        QPoint(width - pet.width() - 90, height - pet.height() - 60), pet
    )
    font = QFont()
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

    controller = PetApplication(app)
    controller.start()
    try:
        controller.open_settings()
        dialog = controller._dialog
        assert dialog is not None, "设置页没打开"
        payload = {
            "app": app,
            "window": controller.window,
            "bubble": controller.bubble,
            "dialog": dialog,
        }
        saved += shoot_settings(payload)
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
