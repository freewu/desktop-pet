"""气泡提示音：按设置页选中的音色播放各平台自带的系统提示音。

不依赖 QtMultimedia（PySide6-Essentials 没带它）也不打包音频文件：
Windows 用 ``winsound.MessageBeep`` 的不同系统音，macOS 用系统自带的
``afplay`` 播不同提示音文件，Linux 用 ``canberra-gtk-play`` 播不同事件，
``beep`` 音色和所有后端失败时退回 ``QApplication.beep()``。
``off`` = 不播放。所有失败只写日志、不抛异常——提示音只是锦上添花，不能影响气泡显示。
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys

from .config import BUBBLE_SOUND_DEFAULT, BUBBLE_SOUND_OFF, BUBBLE_SOUND_VALUES
from .logs import get_logger

logger = get_logger("sound")

#: 各平台音色映射（缺省回退到 chime）。
_WINDOWS_FLAGS = {
    "chime": "MB_ICONASTERISK",
    "alert": "MB_ICONEXCLAMATION",
    "success": "MB_OK",
}
_MACOS_FILES = {
    "chime": "Glass.aiff",
    "alert": "Ping.aiff",
    "success": "Hero.aiff",
}
_LINUX_EVENTS = {
    "chime": "message",
    "alert": "dialog-warning",
    "success": "complete",
}
MACOS_SOUND_DIR = "/System/Library/Sounds"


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


def _play_windows(choice: str) -> bool:
    """Windows：播放系统提示音（异步，不卡界面）。"""
    import winsound

    flag = getattr(winsound, _WINDOWS_FLAGS.get(choice, "MB_ICONASTERISK"))
    winsound.MessageBeep(flag)
    return True


def _play_macos(choice: str) -> bool:
    """macOS：用系统自带的 afplay 播放选中的提示音。"""
    filename = _MACOS_FILES.get(choice, "Glass.aiff")
    path = os.path.join(MACOS_SOUND_DIR, filename)
    if not os.path.isfile(path) or not shutil.which("afplay"):
        return False
    subprocess.Popen(  # noqa: S603 - 固定路径，不接用户输入
        ["/usr/bin/afplay", path],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return True


def _play_linux(choice: str) -> bool:
    """Linux：有 canberra-gtk-play 就播对应的桌面通知音。"""
    program = shutil.which("canberra-gtk-play")
    if not program:
        return False
    event = _LINUX_EVENTS.get(choice, "message")
    subprocess.Popen(  # noqa: S603 - 固定参数，不接用户输入
        [program, "-i", event],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return True


def play_notification_sound(choice: str = BUBBLE_SOUND_DEFAULT) -> bool:
    """按 ``choice`` 播放一声提示音；返回是否成功触发了某种播放方式。

    - ``off``（或其他空值）直接不播放；
    - ``beep`` 直接用 ``QApplication.beep()``；
    - 其余音色走平台系统提示音，后端不可用 / 失败时退回 ``QApplication.beep()``。
    离屏平台（测试）或显式设置 ``DESKTOP_PET_SILENT=1`` 时直接跳过，
    避免批量测试时响成一片。
    """
    if not choice or choice == BUBBLE_SOUND_OFF:
        return False
    if choice not in BUBBLE_SOUND_VALUES:
        choice = BUBBLE_SOUND_DEFAULT
    if os.environ.get("DESKTOP_PET_SILENT") == "1":
        return False
    if os.environ.get("QT_QPA_PLATFORM", "").lower() == "offscreen":
        return False
    if choice == "beep":
        played = _beep()
        if played:
            logger.debug("气泡提示音已播放（系统蜂鸣）")
        return played
    try:
        if sys.platform.startswith("win"):
            played = _play_windows(choice)
        elif sys.platform == "darwin":
            played = _play_macos(choice)
        else:
            played = _play_linux(choice)
    except Exception as exc:  # noqa: BLE001 - 缺少后端 / 播放失败都退回 beep
        logger.warning("播放系统提示音失败，改用 Qt beep：%s", exc, exc_info=exc)
        played = False
    if played:
        logger.debug("气泡提示音已播放（%s）", choice)
        return True
    if _beep():
        logger.debug("气泡提示音已播放（Qt beep）")
        return True
    return False
