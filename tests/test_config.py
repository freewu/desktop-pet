"""配置文件损坏时的回退与提示标记。"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from pet.config import AppSettings, _pe_subsystem, config_path, last_load_error


def test_corrupt_json_falls_back_to_defaults():
    config_path().write_text("{not valid json", encoding="utf-8")
    settings = AppSettings.load()
    assert settings.pet_height == 168
    assert settings.bridge_port == 8765
    assert last_load_error()


def test_non_object_json_is_treated_as_corrupt():
    config_path().write_text("[1, 2, 3]", encoding="utf-8")
    settings = AppSettings.load()
    assert settings.pet_height == 168
    assert "list" in last_load_error()


def test_empty_config_file_falls_back_silently():
    # 空文件（被外部工具截断 / 清空）当作还没写过配置，不要弹「损坏」提示
    config_path().write_text("", encoding="utf-8")
    settings = AppSettings.load()
    assert settings.pet_height == 168
    assert last_load_error() == ""
    config_path().write_text("  \n\t", encoding="utf-8")
    AppSettings.load()
    assert last_load_error() == ""


def test_valid_config_clears_load_error():
    config_path().write_text("{broken", encoding="utf-8")
    AppSettings.load()
    assert last_load_error()
    AppSettings(pet_height=200).save()
    loaded = AppSettings.load()
    assert loaded.pet_height == 200
    assert last_load_error() == ""


def _fake_pe(subsystem: int) -> bytes:
    data = bytearray(0x100)
    data[:2] = b"MZ"
    data[0x3C:0x40] = (0x40).to_bytes(4, "little")
    data[0x40:0x44] = b"PE\0\0"
    data[0x40 + 24 + 68 : 0x40 + 24 + 70] = subsystem.to_bytes(2, "little")
    return bytes(data)


def test_pe_subsystem_reads_header_and_rejects_non_pe(tmp_path):
    gui = tmp_path / "gui.exe"
    gui.write_bytes(_fake_pe(2))
    console = tmp_path / "console.exe"
    console.write_bytes(_fake_pe(3))
    bogus = tmp_path / "bogus.exe"
    bogus.write_bytes(b"not a pe file")
    assert _pe_subsystem(gui) == 2
    assert _pe_subsystem(console) == 3
    assert _pe_subsystem(bogus) is None
    assert _pe_subsystem(tmp_path / "missing.exe") is None


@pytest.mark.skipif(sys.platform != "win32", reason="开机自启只在 Windows 实现")
def test_launch_command_uses_gui_pythonw_and_launcher():
    from pet import config

    gui_python = config._gui_pythonw()
    if gui_python is None:
        pytest.skip("当前环境没有 GUI 子系统的 pythonw.exe")
    command = config._launch_command()
    assert f'"{gui_python}"' in command
    launcher = config.app_data_dir() / config._LAUNCHER_NAME
    assert f'"{launcher}"' in command
    text = launcher.read_text(encoding="utf-8")
    assert "site.addsitedir" in text
    assert "runpy.run_path" in text
    assert "main.py" in text
    # 命令里的解释器必须是 GUI 子系统（不会创建控制台窗口）
    assert config._pe_subsystem(gui_python) == 2


def test_launch_command_frozen_uses_executable(monkeypatch):
    from pet import config

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", "C:/Apps/DesktopPet.exe")
    assert config._launch_command() == f'"{Path(sys.executable)}"'


@pytest.mark.skipif(sys.platform != "win32", reason="开机自启只在 Windows 实现")
def test_sync_autostart_command_updates_old_entry(monkeypatch):
    from pet import config

    saved: dict[str, str] = {}

    class _Key:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    fake = type("FakeWinReg", (), {})()
    fake.HKEY_CURRENT_USER = object()
    fake.KEY_READ = 1
    fake.KEY_SET_VALUE = 2
    fake.REG_SZ = 1
    fake.OpenKey = staticmethod(lambda *a, **k: _Key())

    def query(key, name):
        if "value" not in saved:
            raise FileNotFoundError(name)
        return saved["value"], 1

    def set_value(key, name, reserved, kind, value):
        saved["value"] = value

    fake.QueryValueEx = staticmethod(query)
    fake.SetValueEx = staticmethod(set_value)
    monkeypatch.setitem(sys.modules, "winreg", fake)

    assert config.sync_autostart_command() is False  # 本来没有自启项：不创建
    saved["value"] = '"C:\\old\\.venv\\Scripts\\pythonw.exe" "C:\\old\\main.py"'
    assert config.sync_autostart_command() is True
    assert saved["value"] == config._launch_command()
    assert config.sync_autostart_command() is False  # 已是最新：不重复写


def test_pinned_pets_roundtrip_and_sanitizes_values():
    settings = AppSettings()
    settings.pinned_pets = ["alpha", "beta"]
    settings.save()
    assert AppSettings.load().pinned_pets == ["alpha", "beta"]

    config_path().write_text(
        '{"pinned_pets": [" alpha ", "beta", "", 3, null, "alpha"]}',
        encoding="utf-8",
    )
    assert AppSettings.load().pinned_pets == ["alpha", "beta"]

    config_path().write_text('{"pinned_pets": "oops"}', encoding="utf-8")
    assert AppSettings.load().pinned_pets == []


def test_bubble_sound_roundtrip_migrates_bool_and_sanitizes_values():
    from pet.config import BUBBLE_SOUND_DEFAULT, BUBBLE_SOUND_OFF

    settings = AppSettings()
    settings.bubble_sound = BUBBLE_SOUND_OFF
    settings.save()
    assert AppSettings.load().bubble_sound == BUBBLE_SOUND_OFF

    # 旧版本配置里的布尔值自动迁移：true = 默认音色，false = 不播放
    config_path().write_text('{"bubble_sound": true}', encoding="utf-8")
    assert AppSettings.load().bubble_sound == BUBBLE_SOUND_DEFAULT
    config_path().write_text('{"bubble_sound": false}', encoding="utf-8")
    assert AppSettings.load().bubble_sound == BUBBLE_SOUND_OFF

    # 非法音名回退默认音色
    config_path().write_text('{"bubble_sound": "nope"}', encoding="utf-8")
    assert AppSettings.load().bubble_sound == BUBBLE_SOUND_DEFAULT


def test_display_seconds_roundtrip_and_sanitizes_values():
    settings = AppSettings()
    settings.pet_display_seconds = {"alpha": 3725, "beta": 42}
    settings.save()
    assert AppSettings.load().pet_display_seconds == {"alpha": 3725, "beta": 42}

    config_path().write_text(
        '{"pet_display_seconds": {"alpha": 120, "beta": -5, "gamma": "oops",'
        ' "delta": true, "alpha2": "30", "": 9}}',
        encoding="utf-8",
    )
    loaded = AppSettings.load().pet_display_seconds
    assert loaded == {"alpha": 120, "alpha2": 30}
