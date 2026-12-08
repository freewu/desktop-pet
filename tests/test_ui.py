"""窗口 / 托盘 / 设置页的交互测试（离屏运行）。"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pet.animations import DEFAULT_STATE  # noqa: E402
from pet.app import PetApplication  # noqa: E402
from pet.config import AppSettings, pets_dir  # noqa: E402
from pet.package import BuiltinPackage, builtin_meta  # noqa: E402
from pet.petwindow import PetWindow  # noqa: E402
from pet.settingsdialog import SettingsDialog  # noqa: E402


@pytest.fixture
def controller(qapp):
    controller = PetApplication(qapp)
    controller.start()
    yield controller
    controller.window.hide()
    if controller._dialog is not None:
        controller._dialog.close()
    controller.tray.hide()


def test_window_plays_states(qapp):
    window = PetWindow(200)
    window.set_package(BuiltinPackage(builtin_meta()))
    assert window.state == DEFAULT_STATE
    assert window.size().height() == 200
    window.play("waving", loop=False)
    assert window.state == "waving"
    window.set_pet_height(120)
    assert window.size().height() == 120
    window.deleteLater()


def test_window_click_reaction(qapp):
    window = PetWindow(160)
    window.set_package(BuiltinPackage(builtin_meta()))
    window.react()
    assert window.state == "waving"
    window.deleteLater()


def test_controller_switches_pet(controller):
    assert controller.current_pet_id in {entry.id for entry in controller.library.all_entries()}
    target = controller.library.builtin.id
    controller.switch_pet(target)
    assert controller.current_pet_id == target
    assert controller.settings.pet_id == target
    assert AppSettings.load().pet_id == target


def test_controller_applies_settings(controller):
    settings = controller.settings.copy()
    settings.pet_height = 240
    settings.wander = True
    settings.always_on_top = False
    settings.click_through = True
    controller.apply_settings(settings)

    assert controller.window.height() == 240
    assert controller.settings.wander is True
    assert AppSettings.load().pet_height == 240
    # 鼠标穿透后窗口不再接收鼠标事件
    from PySide6.QtCore import Qt

    assert controller.window.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)


def test_tray_menu_tracks_current_pet(controller):
    checked = [a.text() for a in controller.tray._pet_group.actions() if a.isChecked()]
    assert len(checked) == 1


def test_settings_dialog_lists_pets(controller):
    dialog = SettingsDialog(controller.library, controller.settings)
    dialog.show()
    assert dialog.list_widget.count() == len(controller.library.all_entries())
    values = dialog.result_settings()
    assert values.pet_id
    dialog.close()


def test_settings_dialog_imports_pet(controller, tmp_path, monkeypatch):
    from PySide6.QtGui import QColor, QImage

    source = tmp_path / "newpet"
    source.mkdir()
    image = QImage(1536, 1872, QImage.Format.Format_ARGB32)
    image.fill(QColor(0, 0, 0, 0))
    assert image.save(str(source / "spritesheet.png"))
    (source / "pet.json").write_text('{"id": "newpet", "displayName": "新宠物"}', encoding="utf-8")

    dialog = SettingsDialog(controller.library, controller.settings)
    monkeypatch.setattr(
        "pet.settingsdialog.QFileDialog.getExistingDirectory", lambda *a, **k: str(source)
    )
    monkeypatch.setattr(
        "pet.settingsdialog.QMessageBox.information", lambda *a, **k: None
    )
    dialog._on_import()
    assert (pets_dir() / "newpet" / "pet.json").is_file()
    assert any(entry.id == "newpet" for entry in controller.library.entries)
    dialog.close()
