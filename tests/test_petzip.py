"""宠物包 .zip 导入 / 导出的测试（不联网，全部在临时目录里跑）。"""

from __future__ import annotations

import json
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pet.config import pets_dir  # noqa: E402
from pet.package import PetError  # noqa: E402
from pet.petzip import pack_pet, unpack_pet  # noqa: E402


def _make_pet(folder: Path, pet_id: str = "zip-pet", rows: int = 9) -> Path:
    """造一只最小可用的宠物目录（真实 PNG 图集 + pet.json）。"""
    from PySide6.QtGui import QColor, QImage

    from pet.animations import CELL_HEIGHT, CELL_WIDTH, COLUMNS

    folder.mkdir(parents=True, exist_ok=True)
    image = QImage(CELL_WIDTH * COLUMNS, CELL_HEIGHT * rows, QImage.Format.Format_ARGB32)
    image.fill(QColor("#3d7cf4"))
    assert image.save(str(folder / "spritesheet.png"))
    (folder / "pet.json").write_text(
        json.dumps({"id": pet_id, "displayName": pet_id, "description": "zip 测试"}),
        encoding="utf-8",
    )
    return folder


def test_pack_then_unpack_roundtrip(tmp_path):
    source = _make_pet(tmp_path / "src", "roundtrip-pet")
    (source / "README.txt").write_text("附带说明", encoding="utf-8")
    (source / ".DS_Store").write_bytes(b"junk")
    archive = pack_pet(source, tmp_path / "out.zip")

    assert archive.suffix == ".zip" and archive.is_file()
    with zipfile.ZipFile(archive) as zipped:
        names = set(zipped.namelist())
    assert names == {"pet.json", "spritesheet.png", "README.txt"}  # 系统垃圾不进包

    folder = unpack_pet(archive, tmp_path / "restored")
    assert folder.name == "roundtrip-pet"
    assert (folder / "pet.json").is_file()
    assert (folder / "spritesheet.png").read_bytes() == (
        source / "spritesheet.png"
    ).read_bytes()
    assert (folder / "README.txt").is_file()


def test_pack_appends_zip_suffix_and_rejects_non_pet_folder(tmp_path):
    source = _make_pet(tmp_path / "src", "suffix-pet")
    archive = pack_pet(source, tmp_path / "noext")
    assert archive.name == "noext.zip"

    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(PetError):
        pack_pet(empty, tmp_path / "x.zip")

    no_sheet = tmp_path / "no-sheet"
    no_sheet.mkdir()
    (no_sheet / "pet.json").write_text('{"id": "no-sheet"}', encoding="utf-8")
    with pytest.raises(PetError):
        pack_pet(no_sheet, tmp_path / "y.zip")


def test_unpack_zip_with_single_top_level_folder(tmp_path):
    """别人打包时常常套一层目录（pet/pet.json），也要能导入。"""
    archive = tmp_path / "nested.zip"
    with zipfile.ZipFile(archive, "w") as zipped:
        zipped.writestr("mypet/pet.json", json.dumps({"id": "nested-pet"}))
        zipped.writestr("mypet/spritesheet.png", b"\x89PNG\r\n\x1a\nfake")

    folder = unpack_pet(archive, tmp_path / "dest")
    assert folder.name == "nested-pet"
    assert (folder / "spritesheet.png").is_file()


def test_unpack_rejects_path_traversal(tmp_path):
    archive = tmp_path / "evil.zip"
    with zipfile.ZipFile(archive, "w") as zipped:
        zipped.writestr("../evil.txt", "boom")
        zipped.writestr("pet.json", json.dumps({"id": "evil"}))

    with pytest.raises(PetError):
        unpack_pet(archive, tmp_path / "dest")
    assert not (tmp_path / "evil.txt").exists()


def test_unpack_rejects_bad_zip_and_empty_pack(tmp_path):
    broken = tmp_path / "broken.zip"
    broken.write_bytes(b"this is not a zip")
    with pytest.raises(PetError):
        unpack_pet(broken, tmp_path / "dest")

    empty = tmp_path / "empty.zip"
    with zipfile.ZipFile(empty, "w") as zipped:
        zipped.writestr("readme.txt", "nothing here")
    with pytest.raises(PetError):
        unpack_pet(empty, tmp_path / "dest")

    with pytest.raises(PetError):
        unpack_pet(tmp_path / "missing.zip", tmp_path / "dest")


def test_unpack_overwrites_existing_pet_folder(tmp_path):
    archive = tmp_path / "again.zip"
    with zipfile.ZipFile(archive, "w") as zipped:
        zipped.writestr("pet.json", json.dumps({"id": "again-pet"}))
        zipped.writestr("spritesheet.png", b"new")

    dest = tmp_path / "dest"
    stale = dest / "again-pet"
    stale.mkdir(parents=True)
    (stale / "old.txt").write_text("旧文件", encoding="utf-8")

    folder = unpack_pet(archive, dest)
    assert (folder / "spritesheet.png").read_bytes() == b"new"
    assert not (folder / "old.txt").exists()


def test_library_import_and_export_zip(controller, tmp_path):
    entry = controller.library.import_folder(
        _make_pet(tmp_path / "src", "lib-zip-pet"), pets_dir()
    )

    archive = controller.library.export_pet(entry, tmp_path / "exported.zip")
    assert archive.is_file()

    imported = controller.library.import_zip(archive, pets_dir())
    assert imported.id == "lib-zip-pet"
    # 解包后按 pet.json 的 id 建目录
    assert imported.meta.folder.name == "lib-zip-pet"
    assert imported.package() is not None
    assert (imported.meta.folder / "spritesheet.png").read_bytes() == (
        entry.meta.folder / "spritesheet.png"
    ).read_bytes()


def test_library_export_rejects_builtin_pet(controller, tmp_path):
    with pytest.raises(PetError):
        controller.library.export_pet(controller.library.builtin, tmp_path / "builtin.zip")


# -- 设置页 -----------------------------------------------------------
def test_settings_import_menu_offers_folder_zip_and_link(controller):
    controller.open_settings()
    dialog = controller._dialog

    labels = [action.text() for action in dialog.import_button.menu().actions()]
    assert labels == ["从文件夹…", "从 .zip 文件…", "从链接导入…"]


def test_settings_export_button_follows_selection(controller, tmp_path):
    controller.open_settings()
    dialog = controller._dialog

    entry = controller.library.import_folder(
        _make_pet(tmp_path / "src", "ui-zip-pet"), pets_dir()
    )
    dialog._reload_pets(entry.id)

    assert dialog.export_button.isEnabled()
    assert dialog._selected_id() == "ui-zip-pet"


def test_settings_import_zip_from_dialog(controller, monkeypatch, tmp_path):
    controller.open_settings()
    dialog = controller._dialog
    archive = pack_pet(_make_pet(tmp_path / "src", "dialog-zip-pet"), tmp_path / "in.zip")

    messages: list[str] = []
    monkeypatch.setattr(
        "pet.settingsdialog.QFileDialog.getOpenFileName",
        lambda *a, **k: (str(archive), "Zip 压缩包 (*.zip)"),
    )
    monkeypatch.setattr(
        "pet.settingsdialog.QMessageBox.information",
        lambda *a, **k: messages.append(a[2]),
    )

    dialog._on_import_zip()

    assert dialog._selected_id() == "dialog-zip-pet"
    assert messages and "已导入" in messages[0]


def test_settings_import_zip_reports_broken_archive(controller, monkeypatch, tmp_path):
    controller.open_settings()
    dialog = controller._dialog
    broken = tmp_path / "broken.zip"
    broken.write_bytes(b"not a zip")

    warnings: list[str] = []
    monkeypatch.setattr(
        "pet.settingsdialog.QFileDialog.getOpenFileName",
        lambda *a, **k: (str(broken), "Zip 压缩包 (*.zip)"),
    )
    monkeypatch.setattr(
        "pet.settingsdialog.QMessageBox.warning",
        lambda *a, **k: warnings.append(a[2]),
    )

    dialog._on_import_zip()

    assert warnings  # 不弹模态框（offscreen 会挂死），只记一条


def test_settings_export_zip_from_dialog(controller, monkeypatch, tmp_path):
    controller.open_settings()
    dialog = controller._dialog
    entry = controller.library.import_folder(
        _make_pet(tmp_path / "src", "ui-export-pet"), pets_dir()
    )
    dialog._reload_pets(entry.id)
    target = tmp_path / "exported.zip"

    messages: list[str] = []
    monkeypatch.setattr(
        "pet.settingsdialog.QFileDialog.getSaveFileName",
        lambda *a, **k: (str(target), "Zip 压缩包 (*.zip)"),
    )
    monkeypatch.setattr(
        "pet.settingsdialog.QMessageBox.information",
        lambda *a, **k: messages.append(a[2]),
    )

    dialog._on_export_zip()

    assert target.is_file()
    assert messages and "已导出" in messages[0]
