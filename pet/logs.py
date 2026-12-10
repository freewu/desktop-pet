"""本地日志：把异常与关键事件写到 ``logs/<yyyy-mm-dd>.log``。

日志目录的确定顺序：

1. 环境变量 ``DESKTOP_PET_LOG_DIR``（测试 / 排障时最方便）；
2. 打包后（``sys.frozen``）用可执行文件所在目录下的 ``logs/``；
3. 源码运行时用当前工作目录下的 ``logs/``（即仓库根目录，已被 ``.gitignore`` 忽略）。

写完日志后还要保证「程序不因为写日志失败而崩」：目录不可写时静默跳过，
异常照样由默认的 ``sys.excepthook`` 打到 stderr。
"""

from __future__ import annotations

import logging
import os
import sys
import threading
from datetime import date
from pathlib import Path

LOGGER_NAME = "desktop_pet"
LOG_FORMAT = "%(asctime)s %(levelname)-7s %(name)s: %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

_handler: logging.Handler | None = None
_hooks_installed = False
_qt_handler_installed = False


def log_dir() -> Path:
    """日志目录（见模块说明里的优先级）。"""
    env = os.environ.get("DESKTOP_PET_LOG_DIR")
    if env:
        return Path(env).expanduser()
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "logs"
    return Path.cwd() / "logs"


def log_file(day: date | None = None) -> Path:
    """某一天的日志文件路径（默认今天）。"""
    return log_dir() / f"{(day or date.today()).isoformat()}.log"


def get_logger(name: str = "") -> logging.Logger:
    """取带统一前缀的 logger：``get_logger("import")`` → ``desktop_pet.import``。"""
    return logging.getLogger(f"{LOGGER_NAME}.{name}" if name else LOGGER_NAME)


def setup_logging(level: int = logging.INFO) -> Path:
    """安装文件日志 + 全局异常钩子，返回当天的日志文件路径。

    可以重复调用（测试里会反复调），只会保留一个文件 handler。
    """
    global _handler, _hooks_installed, _qt_handler_installed
    logger = get_logger()
    path = log_file()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        if _handler is not None:
            logger.removeHandler(_handler)
            _handler.close()
            _handler = None
        handler = logging.FileHandler(path, encoding="utf-8")
        handler.setFormatter(logging.Formatter(LOG_FORMAT, DATE_FORMAT))
        logger.addHandler(handler)
        logger.setLevel(level)
        logger.propagate = False
        _handler = handler
    except OSError:
        # 只读目录之类的场景：宁可不写日志，也不要因此起不来
        _handler = None

    if not _hooks_installed:
        sys.excepthook = _make_excepthook(sys.excepthook)
        threading.excepthook = _make_thread_excepthook(threading.excepthook)
        _hooks_installed = True
    if not _qt_handler_installed:
        _qt_handler_installed = _install_qt_message_handler()

    logger.info("========== DesktopPet %s 启动 ==========", _version())
    return path


def log_exception(message: str, exc: BaseException | None = None, *, name: str = "") -> None:
    """记一条带堆栈的错误（调用方已经处理过、但想留痕的异常）。"""
    get_logger(name).error(message, exc_info=exc if exc is not None else True)


def _version() -> str:
    try:
        from . import __version__

        return __version__
    except Exception:  # noqa: BLE001 - 日志本身不该再抛
        return "?"


def _make_excepthook(previous):
    def hook(exc_type, exc_value, exc_tb) -> None:
        try:
            get_logger("crash").error(
                "未捕获的异常", exc_info=(exc_type, exc_value, exc_tb)
            )
        finally:
            if previous is not None:
                previous(exc_type, exc_value, exc_tb)

    return hook


def _make_thread_excepthook(previous):
    def hook(args) -> None:
        thread = getattr(args, "thread", None)
        name = getattr(thread, "name", "?")
        try:
            get_logger("crash").error(
                "线程 %s 里的未捕获异常",
                name,
                exc_info=(args.exc_type, args.exc_value, args.exc_traceback),
            )
        finally:
            if previous is not None:
                previous(args)

    return hook


def _install_qt_message_handler() -> bool:
    """把 Qt 自己的警告 / 错误也收进日志（失败就算了）。"""
    try:
        from PySide6.QtCore import QtMsgType, qInstallMessageHandler
    except Exception:  # noqa: BLE001 - 没装 Qt 时用不到
        return False

    levels = {
        QtMsgType.QtDebugMsg: logging.DEBUG,
        QtMsgType.QtInfoMsg: logging.INFO,
        QtMsgType.QtWarningMsg: logging.WARNING,
        QtMsgType.QtCriticalMsg: logging.ERROR,
        QtMsgType.QtFatalMsg: logging.CRITICAL,
    }
    logger = get_logger("qt")

    def handler(mode, _context, message) -> None:
        logger.log(levels.get(mode, logging.INFO), message)

    try:
        qInstallMessageHandler(handler)
    except Exception:  # noqa: BLE001 - 仅影响日志完整度
        return False
    return True
