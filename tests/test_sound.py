"""气泡提示音播放入口测试（离屏下不真的发声）。"""

from __future__ import annotations

import sys
import types
import wave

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


def test_synth_sounds_generate_valid_cached_wav():
    for choice in sound.SYNTH_SOUND_CHOICES:
        path = sound._synth_wav_path(choice)
        assert path is not None and path.is_file()
        with wave.open(str(path), "rb") as handle:
            assert handle.getnchannels() == 1
            assert handle.getsampwidth() == 2
            assert handle.getframerate() == sound.SAMPLE_RATE
            assert handle.getnframes() > 1000
        # 第二次直接复用缓存文件，不重复生成
        assert sound._synth_wav_path(choice) == path
    assert sound._synth_wav_path("chime") is None


def test_windows_synth_sound_uses_playsound(monkeypatch):
    fake = types.ModuleType("winsound")
    fake.SND_FILENAME = 0x20000
    fake.SND_ASYNC = 0x0001
    fake.MB_ICONASTERISK = 0x40
    fake.MB_ICONEXCLAMATION = 0x30
    fake.MB_OK = 0x00
    calls = []
    fake.PlaySound = lambda snd, flags: calls.append((snd, flags))
    fake.MessageBeep = lambda flags: calls.append(("beep", flags))
    monkeypatch.setitem(sys.modules, "winsound", fake)

    assert sound._play_windows("bell") is True
    assert len(calls) == 1
    snd, flags = calls[0]
    assert snd.endswith("bell.wav")
    assert flags & fake.SND_FILENAME
    assert flags & fake.SND_ASYNC

    calls.clear()
    assert sound._play_windows("alert") is True
    assert calls == [("beep", fake.MB_ICONEXCLAMATION)]


def test_macos_synth_sound_uses_afplay_wav(monkeypatch):
    monkeypatch.setattr(
        sound.shutil,
        "which",
        lambda name: "/usr/bin/afplay" if name == "afplay" else None,
    )
    calls = []
    monkeypatch.setattr(
        sound.subprocess, "Popen", lambda args, **kwargs: calls.append(args)
    )
    assert sound._play_macos("wind_chime") is True
    assert len(calls) == 1
    assert calls[0][0] == "/usr/bin/afplay"
    assert calls[0][1].endswith("wind_chime.wav")


def test_linux_synth_sound_uses_available_wav_player(monkeypatch):
    monkeypatch.setattr(
        sound.shutil,
        "which",
        lambda name: "/usr/bin/paplay" if name == "paplay" else None,
    )
    calls = []
    monkeypatch.setattr(
        sound.subprocess, "Popen", lambda args, **kwargs: calls.append(args)
    )
    assert sound._play_linux("phone") is True
    assert len(calls) == 1
    assert calls[0][0] == "/usr/bin/paplay"
    assert calls[0][1].endswith("phone.wav")

    # 一个播放器都找不到时返回 False（上层会回退 Qt beep）
    monkeypatch.setattr(sound.shutil, "which", lambda name: None)
    assert sound._play_linux("phone") is False
