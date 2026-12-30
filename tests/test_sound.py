"""气泡提示音播放入口测试（离屏下不真的发声）。"""

from __future__ import annotations

from pet import sound
from pet.config import (
    BUBBLE_SOUND_DEFAULT,
    BUBBLE_SOUND_OFF,
    BUBBLE_SOUND_VALUES,
)


def _clear_silent_env(monkeypatch):
    monkeypatch.delenv("QT_QPA_PLATFORM", raising=False)
    monkeypatch.delenv("DESKTOP_PET_SILENT", raising=False)


def test_sound_is_skipped_on_offscreen(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    calls = []
    monkeypatch.setattr(sound, "_beep", lambda: calls.append("beep") or True)
    monkeypatch.setattr(sound, "_play_windows", lambda _c: calls.append("win") or True)
    assert sound.play_notification_sound() is False
    assert calls == []


def test_sound_can_be_silenced_by_env(monkeypatch):
    monkeypatch.delenv("QT_QPA_PLATFORM", raising=False)
    monkeypatch.setenv("DESKTOP_PET_SILENT", "1")
    calls = []
    monkeypatch.setattr(sound, "_beep", lambda: calls.append("beep") or True)
    assert sound.play_notification_sound() is False
    assert calls == []


def test_sound_off_never_plays(monkeypatch):
    _clear_silent_env(monkeypatch)
    calls = []
    monkeypatch.setattr(sound, "_beep", lambda: calls.append("beep") or True)
    monkeypatch.setattr(sound, "_play_linux", lambda _c: calls.append("linux") or True)
    assert sound.play_notification_sound(BUBBLE_SOUND_OFF) is False
    assert calls == []


def test_sound_dispatches_to_platform_backend(monkeypatch):
    _clear_silent_env(monkeypatch)
    calls = []
    monkeypatch.setattr(sound, "_play_windows", lambda c: calls.append(("win", c)) or True)
    monkeypatch.setattr(sound, "_play_macos", lambda c: calls.append(("mac", c)) or True)
    monkeypatch.setattr(sound, "_play_linux", lambda c: calls.append(("linux", c)) or True)
    monkeypatch.setattr(sound, "_beep", lambda: calls.append(("beep", None)) or True)

    for platform, expected in (
        ("win32", "win"),
        ("darwin", "mac"),
        ("linux", "linux"),
    ):
        monkeypatch.setattr(sound.sys, "platform", platform)
        calls.clear()
        assert sound.play_notification_sound("alert") is True
        assert calls == [(expected, "alert")]


def test_sound_beep_uses_qt_beep_only(monkeypatch):
    _clear_silent_env(monkeypatch)
    calls = []
    monkeypatch.setattr(sound, "_beep", lambda: calls.append("beep") or True)
    monkeypatch.setattr(sound, "_play_windows", lambda _c: calls.append("win") or True)
    monkeypatch.setattr(sound.sys, "platform", "win32")
    assert sound.play_notification_sound("beep") is True
    assert calls == ["beep"]


def test_sound_invalid_choice_falls_back_to_default(monkeypatch):
    _clear_silent_env(monkeypatch)
    monkeypatch.setattr(sound.sys, "platform", "linux")
    calls = []
    monkeypatch.setattr(
        sound, "_play_linux", lambda c: calls.append(c) or True
    )
    assert sound.play_notification_sound("not-a-sound") is True
    assert calls == [BUBBLE_SOUND_DEFAULT]


def test_sound_options_are_all_known(monkeypatch):
    _clear_silent_env(monkeypatch)
    monkeypatch.setattr(sound.sys, "platform", "linux")
    calls = []
    monkeypatch.setattr(sound, "_play_linux", lambda c: calls.append(c) or True)
    for choice in BUBBLE_SOUND_VALUES:
        if choice in (BUBBLE_SOUND_OFF, "beep"):
            continue
        calls.clear()
        assert sound.play_notification_sound(choice) is True
        assert calls == [choice]


def test_sound_falls_back_to_qt_beep(monkeypatch):
    _clear_silent_env(monkeypatch)
    monkeypatch.setattr(sound.sys, "platform", "linux")
    calls = []
    monkeypatch.setattr(sound, "_play_linux", lambda _c: False)
    monkeypatch.setattr(sound, "_beep", lambda: calls.append("beep") or True)
    assert sound.play_notification_sound() is True
    assert calls == ["beep"]

    calls.clear()
    monkeypatch.setattr(sound, "_beep", lambda: calls.append("beep") or False)
    assert sound.play_notification_sound() is False


def test_sound_backend_error_falls_back_to_beep(monkeypatch):
    _clear_silent_env(monkeypatch)
    monkeypatch.setattr(sound.sys, "platform", "win32")

    def boom(_choice):
        raise RuntimeError("no audio device")

    calls = []
    monkeypatch.setattr(sound, "_play_windows", boom)
    monkeypatch.setattr(sound, "_beep", lambda: calls.append("beep") or True)
    assert sound.play_notification_sound() is True
    assert calls == ["beep"]
