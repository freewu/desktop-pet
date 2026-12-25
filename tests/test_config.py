"""配置文件损坏时的回退与提示标记。"""

from __future__ import annotations

from pet.config import AppSettings, config_path, last_load_error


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
