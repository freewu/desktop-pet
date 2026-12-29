"""宠物库扫描、导入与配置读写的测试。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from PySide6.QtGui import QColor, QImage

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pet.animations import CELL_HEIGHT, CELL_WIDTH, COLUMNS  # noqa: E402
from pet.config import AppSettings, config_path, pets_dir  # noqa: E402
from pet.library import PetLibrary  # noqa: E402
from pet.package import PetError  # noqa: E402


def _make_pet(folder: Path, pet_id: str, name: str, rows: int = 9) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    image = QImage(CELL_WIDTH * COLUMNS, CELL_HEIGHT * rows, QImage.Format.Format_ARGB32)
    image.fill(QColor(0, 0, 0, 0))
    assert image.save(str(folder / "spritesheet.png"))
    (folder / "pet.json").write_text(
        json.dumps({"id": pet_id, "displayName": name}), encoding="utf-8"
    )
    return folder


def test_scan_and_resolve(tmp_path: Path):
    root = tmp_path / "lib"
    _make_pet(root / "b-pet", "b-pet", "Beta")
    _make_pet(root / "a-pet", "a-pet", "Alpha", rows=11)
    (root / "not-a-pet").mkdir()

    library = PetLibrary((root,))
    entries = library.scan()
    assert [entry.id for entry in entries] == ["a-pet", "b-pet"]
    assert library.resolve("b-pet").name == "Beta"
    # 未知 id 回退到第一只可用宠物，而不是内置宠物
    assert library.resolve("missing").id == "a-pet"
    assert library.resolve("").id == "a-pet"
    assert library.get("__builtin__") is not None


def test_empty_library_falls_back_to_builtin(tmp_path: Path):
    library = PetLibrary((tmp_path / "nothing",))
    assert library.scan() == []
    assert library.resolve("whatever").id == "__builtin__"
    package = library.resolve("whatever").package()
    assert package is not None and not package.frames("idle")[0].isNull()


def test_import_folder(tmp_path: Path):
    source = _make_pet(tmp_path / "src" / "mypet", "mypet", "我的宠物")
    library = PetLibrary((tmp_path / "lib",))
    library.scan()
    dest_root = tmp_path / "imported"

    entry = library.import_folder(source, dest_root)
    assert entry.id == "mypet"
    assert library.last_import is not None and library.last_import.action == "added"
    assert (dest_root / "mypet" / "spritesheet.png").is_file()

    # 再导入一次同样的内容：去重，不复制、不报错
    again = library.import_folder(source, dest_root)
    assert again.id == "mypet"
    assert library.last_import.action == "existing"
    assert list(dest_root.iterdir()) == [dest_root / "mypet"]

    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(PetError):
        library.import_folder(empty, dest_root)


def test_settings_roundtrip(tmp_path: Path):
    settings = AppSettings(pet_id="mochi", pet_height=222, wander=True, pos_x=10, pos_y=20)
    settings.save()
    assert config_path().is_file()

    loaded = AppSettings.load()
    assert loaded.pet_id == "mochi"
    assert loaded.pet_height == 222
    assert loaded.wander is True
    assert (loaded.pos_x, loaded.pos_y) == (10, 20)


def test_settings_clamps_and_ignores_unknown(tmp_path: Path):
    config_path().write_text(
        json.dumps({"pet_height": 9999, "unknown": 1, "wander": "yes"}), encoding="utf-8"
    )
    loaded = AppSettings.load()
    assert loaded.pet_height == 420
    assert loaded.wander is True
    assert not hasattr(loaded, "unknown")


def test_settings_broken_file(tmp_path: Path):
    config_path().write_text("{oops", encoding="utf-8")
    assert AppSettings.load().pet_height == 168


def test_pets_dir_created(tmp_path: Path):
    assert pets_dir().is_dir()


def test_app_data_dir_keeps_app_name(monkeypatch, tmp_path):
    """没有应用名的入口拿到的是基础目录，这里要自己补上应用名。"""
    from pet import config as config_module

    monkeypatch.delenv("DESKTOP_PET_HOME", raising=False)
    monkeypatch.setattr(
        config_module.QStandardPaths,
        "writableLocation",
        staticmethod(lambda *_args: str(tmp_path)),
    )
    assert config_module.app_data_dir().name == "DesktopPet"


def test_update_pet_meta_writes_back_and_updates_entry(tmp_path: Path):
    root = tmp_path / "lib"
    folder = _make_pet(root / "alpha", "alpha", "Alpha")
    (folder / "pet.json").write_text(
        json.dumps(
            {"id": "alpha", "displayName": "Alpha", "author": "甲", "extra": {"x": 1}},
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    library = PetLibrary((root,))
    library.scan()
    entry = library.resolve("alpha")
    updated = library.update_pet_meta("alpha", "  新名字  ", "  新的介绍  ")
    assert updated is entry
    assert entry.name == "新名字"
    assert entry.meta.description == "新的介绍"
    data = json.loads((folder / "pet.json").read_text(encoding="utf-8"))
    assert data["displayName"] == "新名字"
    assert data["description"] == "新的介绍"
    assert data["author"] == "甲" and data["extra"] == {"x": 1}
    # 重新扫描磁盘也读到新名字
    reloaded = PetLibrary((root,))
    reloaded.scan()
    assert reloaded.resolve("alpha").name == "新名字"

    with pytest.raises(PetError):
        library.update_pet_meta("alpha", "   ", "介绍")
    with pytest.raises(PetError):
        library.update_pet_meta("missing", "名字", "介绍")
    with pytest.raises(PetError):
        library.update_pet_meta("__builtin__", "名字", "介绍")
