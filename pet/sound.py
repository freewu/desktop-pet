"""气泡提示音：优先用各平台自带的系统提示音，失败时退回 Qt beep。

不依赖 QtMultimedia（PySide6-Essentials 没带它）也不打包音频文件：
Windows 用 ``winsound.MessageBeep``，macOS 用系统自带的 ``afplay``，
Linux 有 ``canberra-gtk-play`` 就播通知音，否则一律退回 ``QApplication.beep()``。
所有失败只写日志、不抛异常——提示音只是锦上添花，不能影响气泡显示。
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys

from .logs import get_logger

logger = get_logger("sound")

#: macOS 自带的提示音文件。
MACOS_SOUND = "/System/Library/Sounds/Glass.aiff"


def _beep() -> bool:
    """Qt 自带的系统 beep（没有 QApplication 时什么也不做）。"""
    try:
        from PySide6.QtGui import QGuiApplication
        from PySide6.QtWidgets import QApplication

        if QGuiApplication.instance() is None:
            return False
        QApplication.beep()
        return True
    except Exception as exc:  # noqa: BLE001 - 提示音失败不能影响主流程
        logger.warning("Qt beep 失败：%s", exc, exc_info=exc)
        return False


def _play_windows() -> bool:
    """Windows：播放系统通知音（异步，不卡界面）。"""
    import winsound

    winsound.MessageBeep(winsound.MB_ICONASTERISK)
    return True


def _play_macos() -> bool:
    """macOS：用系统自带的 afplay 播放一声提示音。"""
    if not os.path.isfile(MACOS_SOUND) or not shutil.which("afplay"):
        return False
    subprocess.Popen(  # noqa: S603 - 固定路径，不接用户输入
        ["/usr/bin/afplay", MACOS_SOUND],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return True


def _play_linux() -> bool:
    """Linux：有 canberra-gtk-play 就播桌面通知音。"""
    program = shutil.which("canberra-gtk-play")
    if not program:
        return False
    subprocess.Popen(  # noqa: S603 - 固定参数，不接用户输入
        [program, "-i", "message"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return True


def play_notification_sound() -> bool:
    """播放一声气泡提示音；返回是否成功触发了某种播放方式。

    离屏平台（测试）或显式设置 ``DESKTOP_PET_SILENT=1`` 时直接跳过，
    避免批量测试时响成一片。
    """
    if os.environ.get("DESKTOP_PET_SILENT") == "1":
        return False
    if os.environ.get("QT_QPA_PLATFORM", "").lower() == "offscreen":
        return False
    try:
        if sys.platform.startswith("win"):
            played = _play_windows()
        elif sys.platform == "darwin":
            played = _play_macos()
        else:
            played = _play_linux()
    except Exception as exc:  # noqa: BLE001 - 缺少后端 / 播放失败都退回 beep
        logger.warning("播放系统提示音失败，改用 Qt beep：%s", exc, exc_info=exc)
        played = False
    if played:
        logger.debug("气泡提示音已播放")
        return True
    if _beep():
        logger.debug("气泡提示音已播放（Qt beep）")
        return True
    return False
