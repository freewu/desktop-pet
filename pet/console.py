"""Windows 控制台窗口辅助。

uv 等工具创建的 venv 里，``pythonw.exe`` 仍然是控制台子系统（PE subsystem = 3），
从注册表 Run 项开机自启时会弹出一个终端窗口，关掉它宠物也跟着退出。

这里的做法：启动时检查当前控制台里挂着的进程——如果全是本程序自己的进程
（``python.exe`` / ``pythonw.exe`` / ``DesktopPet.exe``），说明这个控制台是
专为本程序创建的，直接把窗口隐藏；如果里面还有 ``cmd.exe`` / ``powershell.exe`` /
``bash.exe`` 之类用户自己的终端，则什么也不做。
"""

from __future__ import annotations

import ctypes
import os
from pathlib import Path

from pet.logs import get_logger

OWN_CONSOLE_IMAGES = frozenset({"python.exe", "pythonw.exe", "desktoppet.exe"})
SW_HIDE = 0
_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


def _console_window() -> int:
    if os.name != "nt":
        return 0
    try:
        return int(ctypes.windll.kernel32.GetConsoleWindow() or 0)
    except Exception:  # noqa: BLE001 - 只是外观优化
        return 0


def _console_process_pids() -> list[int]:
    if os.name != "nt":
        return []
    try:
        kernel32 = ctypes.windll.kernel32
        capacity = 256
        buf = (ctypes.c_uint32 * capacity)()
        count = int(kernel32.GetConsoleProcessList(buf, capacity))
        if count <= 0:
            return []
        count = min(count, capacity)
        return [int(buf[i]) for i in range(count)]
    except Exception:  # noqa: BLE001
        return []


def _process_base_name(pid: int) -> str:
    if os.name != "nt":
        return ""
    try:
        kernel32 = ctypes.windll.kernel32
        kernel32.OpenProcess.restype = ctypes.c_void_p
        kernel32.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
        handle = kernel32.OpenProcess(_PROCESS_QUERY_LIMITED_INFORMATION, 0, pid)
        if not handle:
            return ""
        try:
            size = ctypes.c_uint32(1024)
            buf = ctypes.create_unicode_buffer(size.value)
            if not kernel32.QueryFullProcessImageNameW(
                handle, 0, buf, ctypes.byref(size)
            ):
                return ""
            return Path(buf.value).name.lower()
        finally:
            kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
            kernel32.CloseHandle(handle)
    except Exception:  # noqa: BLE001
        return ""


def _show_window(hwnd: int) -> None:
    if os.name != "nt":
        return
    ctypes.windll.user32.ShowWindow(ctypes.c_void_p(hwnd), SW_HIDE)


def hide_private_console() -> bool:
    """隐藏专为本程序创建的控制台窗口（返回是否隐藏了）。"""
    try:
        hwnd = _console_window()
        if not hwnd:
            return False
        pids = _console_process_pids()
        if not pids:
            return False
        names = [_process_base_name(pid) for pid in pids]
        if not names or any(name not in OWN_CONSOLE_IMAGES for name in names):
            return False
        _show_window(hwnd)
        get_logger("console").info("已隐藏自启动带出的控制台窗口（pid=%s）", pids)
        return True
    except Exception as exc:  # noqa: BLE001 - 绝不能因此影响启动
        get_logger("console").debug("隐藏控制台窗口失败：%s", exc, exc_info=exc)
        return False
