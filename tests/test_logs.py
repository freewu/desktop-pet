"""本地日志的测试：目录选择、文件名、异常落盘、钩子安装。"""

from __future__ import annotations

import logging
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pet import logs  # noqa: E402


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def test_log_dir_honours_env(tmp_path, monkeypatch):
    monkeypatch.setenv("DESKTOP_PET_LOG_DIR", str(tmp_path / "mylogs"))
    assert logs.log_dir() == tmp_path / "mylogs"
    assert logs.log_file().name == f"{date.today().isoformat()}.log"


def test_log_dir_defaults_to_cwd_logs(tmp_path, monkeypatch):
    monkeypatch.delenv("DESKTOP_PET_LOG_DIR", raising=False)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "frozen", False, raising=False)
    assert logs.log_dir() == tmp_path / "logs"
    assert logs.log_file(date(2024, 5, 6)).name == "2024-05-06.log"


def test_setup_logging_writes_file_and_is_idempotent(tmp_path, monkeypatch):
    monkeypatch.setenv("DESKTOP_PET_LOG_DIR", str(tmp_path / "logs"))
    path = logs.setup_logging()
    assert path.parent.is_dir()

    logs.get_logger("test").warning("一条测试日志 %s", 42)
    for handler in logs.get_logger().handlers:
        handler.flush()

    text = _read(path)
    assert "一条测试日志 42" in text
    assert "DesktopPet" in text  # 启动标记

    # 反复调用不会叠加 handler
    logs.setup_logging()
    logs.setup_logging()
    assert len(logs.get_logger().handlers) == 1


def test_uncaught_exception_is_logged(tmp_path, monkeypatch):
    monkeypatch.setenv("DESKTOP_PET_LOG_DIR", str(tmp_path / "logs"))
    path = logs.setup_logging()

    try:
        raise RuntimeError("炸了")
    except RuntimeError:
        sys.excepthook(*sys.exc_info())

    for handler in logs.get_logger().handlers:
        handler.flush()
    text = _read(path)
    assert "未捕获的异常" in text
    assert "RuntimeError: 炸了" in text
    assert "Traceback" in text


def test_thread_exception_is_logged(tmp_path, monkeypatch):
    """直接调 hook，不真起线程（否则 pytest 会报未处理的线程异常）。"""
    import threading
    import types

    monkeypatch.setenv("DESKTOP_PET_LOG_DIR", str(tmp_path / "logs"))
    path = logs.setup_logging()

    try:
        raise ValueError("线程里炸了")
    except ValueError:
        exc_type, exc_value, exc_tb = sys.exc_info()

    seen = []
    hook = logs._make_thread_excepthook(seen.append)
    thread = types.SimpleNamespace(name="boom-thread")
    hook(threading.ExceptHookArgs((exc_type, exc_value, exc_tb, thread)))

    for handler in logs.get_logger().handlers:
        handler.flush()
    text = _read(path)
    assert "线程 boom-thread 里的未捕获异常" in text
    assert "ValueError: 线程里炸了" in text
    assert seen  # 原来的钩子依然会被调用


def test_setup_logging_survives_unwritable_dir(tmp_path, monkeypatch):
    """日志目录不可写时不能把程序拖崩。"""
    blocker = tmp_path / "blocked"
    blocker.write_text("我是文件不是目录", encoding="utf-8")
    monkeypatch.setenv("DESKTOP_PET_LOG_DIR", str(blocker / "logs"))

    logs.setup_logging()
    assert not isinstance(getattr(logs, "_handler", None), logging.FileHandler)


def test_logger_names_are_prefixed():
    assert logs.get_logger().name == "desktop_pet"
    assert logs.get_logger("import").name == "desktop_pet.import"
