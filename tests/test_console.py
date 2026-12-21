"""控制台窗口隐藏（Windows 开机自启不弹终端窗口）。"""

from __future__ import annotations

import pet.console as console


def _fake_console(monkeypatch, *, hwnd=1234, pids=(100, 200), names=None, raises=None):
    shown: list[int] = []
    names = names if names is not None else {
        100: "pythonw.exe",
        200: "python.exe",
    }
    monkeypatch.setattr(console, "_console_window", lambda: hwnd)
    monkeypatch.setattr(console, "_console_process_pids", lambda: list(pids))

    def fake_name(pid: int) -> str:
        if raises:
            raise raises
        return names.get(pid, "").lower()

    monkeypatch.setattr(console, "_process_base_name", fake_name)
    monkeypatch.setattr(console, "_show_window", lambda h: shown.append(h))
    return shown


def test_hides_console_when_only_own_processes(monkeypatch):
    shown = _fake_console(monkeypatch)
    assert console.hide_private_console() is True
    assert shown == [1234]


def test_keeps_console_when_user_terminal_attached(monkeypatch):
    names = {100: "python.exe", 200: "cmd.exe"}
    shown = _fake_console(monkeypatch, names=names)
    assert console.hide_private_console() is False
    assert shown == []


def test_no_window_or_no_processes_does_nothing(monkeypatch):
    shown = _fake_console(monkeypatch, hwnd=0)
    assert console.hide_private_console() is False
    shown = _fake_console(monkeypatch, pids=())
    assert console.hide_private_console() is False
    assert shown == []


def test_unknown_process_name_does_not_hide(monkeypatch):
    names = {100: "python.exe", 200: ""}
    shown = _fake_console(monkeypatch, names=names)
    assert console.hide_private_console() is False
    assert shown == []


def test_failure_is_swallowed(monkeypatch):
    _fake_console(monkeypatch, raises=OSError("boom"))
    assert console.hide_private_console() is False


def test_frozen_exe_name_is_recognized(monkeypatch):
    names = {100: "DesktopPet.exe", 200: "python.exe"}
    shown = _fake_console(monkeypatch, names=names)
    assert console.hide_private_console() is True
    assert shown == [1234]
