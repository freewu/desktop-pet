"""气泡提示音播放入口测试（离屏下不真的发声）。"""

from __future__ import annotations

from pet import sound


def test_sound_is_skipped_on_offscreen(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    calls = []
    monkeypatch.setattr(sound, "_beep", lambda: calls.append("beep") or True)
    monkeypatch.setattr(sound, "_play_windows", lambda: calls.append("win") or True)
    assert sound.play_notification_sound() is False
    assert calls == []


def test_sound_can_be_silenced_by_env(monkeypatch):
    monkeypatch.delenv("QT_QPA_PLATFORM", raising=False)
    monkeypatch.setenv("DESKTOP_PET_SILENT", "1")
    calls = []
    monkeypatch.setattr(sound, "_beep", lambda: calls.append("beep") or True)
    assert sound.play_notification_sound() is False
    assert calls == []


def test_sound_dispatches_to_platform_backend(monkeypatch):
    monkeypatch.delenv("QT_QPA_PLATFORM", raising=False)
    monkeypatch.delenv("DESKTOP_PET_SILENT", raising=False)
    calls = []
    monkeypatch.setattr(sound, "_play_windows", lambda: calls.append("win") or True)
    monkeypatch.setattr(sound, "_play_macos", lambda: calls.append("mac") or True)
    monkeypatch.setattr(sound, "_play_linux", lambda: calls.append("linux") or True)
    monkeypatch.setattr(sound, "_beep", lambda: calls.append("beep") or True)

    for platform, expected in (
        ("win32", "win"),
        ("darwin", "mac"),
        ("linux", "linux"),
    ):
        monkeypatch.setattr(sound.sys, "platform", platform)
        calls.clear()
        assert sound.play_notification_sound() is True
        assert calls == [expected]


def test_sound_falls_back_to_qt_beep(monkeypatch):
    monkeypatch.delenv("QT_QPA_PLATFORM", raising=False)
    monkeypatch.delenv("DESKTOP_PET_SILENT", raising=False)
    monkeypatch.setattr(sound.sys, "platform", "linux")
    calls = []
    monkeypatch.setattr(sound, "_play_linux", lambda: False)
    monkeypatch.setattr(sound, "_beep", lambda: calls.append("beep") or True)
    assert sound.play_notification_sound() is True
    assert calls == ["beep"]

    calls.clear()
    monkeypatch.setattr(sound, "_beep", lambda: calls.append("beep") or False)
    assert sound.play_notification_sound() is False


def test_sound_backend_error_falls_back_to_beep(monkeypatch):
    monkeypatch.delenv("QT_QPA_PLATFORM", raising=False)
    monkeypatch.delenv("DESKTOP_PET_SILENT", raising=False)
    monkeypatch.setattr(sound.sys, "platform", "win32")

    def boom():
        raise RuntimeError("no audio device")

    calls = []
    monkeypatch.setattr(sound, "_play_windows", boom)
    monkeypatch.setattr(sound, "_beep", lambda: calls.append("beep") or True)
    assert sound.play_notification_sound() is True
    assert calls == ["beep"]
