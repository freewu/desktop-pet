"""动画规范与宠物包解析的测试。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from PySide6.QtGui import QImage, QPainter, QColor

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pet.animations import (  # noqa: E402
    CELL_HEIGHT,
    CELL_WIDTH,
    COLUMNS,
    DEFAULT_STATE,
    V1_SPECS,
    specs_for_version,
)
from pet.package import (  # noqa: E402
    BUILTIN_PET_ID,
    BuiltinPackage,
    PetError,
    build_meta,
    builtin_meta,
    find_sheet,
    load_package,
    manifest_path,
    read_manifest,
    write_manifest_meta,
)


def _write_sheet(path: Path, rows: int) -> None:
    image = QImage(CELL_WIDTH * COLUMNS, CELL_HEIGHT * rows, QImage.Format.Format_ARGB32)
    image.fill(QColor(0, 0, 0, 0))
    painter = QPainter(image)
    painter.fillRect(0, 0, CELL_WIDTH, CELL_HEIGHT, QColor("#ff0000"))
    painter.end()
    assert image.save(str(path))


def test_v1_specs_match_codex_contract():
    assert len(V1_SPECS) == 9
    names = [spec.name for spec in V1_SPECS]
    assert names == [
        "idle",
        "running-right",
        "running-left",
        "waving",
        "jumping",
        "failed",
        "waiting",
        "running",
        "review",
    ]
    idle = V1_SPECS[0]
    assert idle.row == 0
    assert idle.frames == 6
    assert [idle.duration(i) for i in range(6)] == [280, 110, 110, 140, 140, 320]
    waving = V1_SPECS[3]
    assert waving.frames == 4
    assert waving.duration(3) == 280


def test_specs_for_version_filters_missing_rows():
    assert "look-a" not in specs_for_version(1)
    v2 = specs_for_version(2, available_rows=11)
    assert "look-a" in v2 and v2["look-a"].row == 9
    partial = specs_for_version(2, available_rows=10)
    assert "look-a" in partial
    assert "look-b" not in partial


def test_manifest_with_bom(tmp_path: Path):
    folder = tmp_path / "bompet"
    folder.mkdir()
    (folder / "pet.json").write_text(
        '\ufeff{"id": "bompet", "displayName": "带 BOM", "description": "x"}', encoding="utf-8"
    )
    assert read_manifest(folder)["displayName"] == "带 BOM"
    meta = build_meta(folder)
    assert meta.id == "bompet"
    assert meta.name == "带 BOM"


def test_manifest_broken_json(tmp_path: Path):
    folder = tmp_path / "broken"
    folder.mkdir()
    (folder / "pet.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(PetError):
        read_manifest(folder)


def test_find_sheet_prefers_manifest_and_ignores_preview(tmp_path: Path):
    folder = tmp_path / "p"
    folder.mkdir()
    _write_sheet(folder / "preview.png", 1)
    _write_sheet(folder / "spritesheet.png", 9)
    assert find_sheet(folder, {}).name == "spritesheet.png"
    _write_sheet(folder / "custom.png", 9)
    assert find_sheet(folder, {"spritesheetPath": "custom.png"}).name == "custom.png"


def test_atlas_loads_v1_frames(tmp_path: Path):
    folder = tmp_path / "mochi"
    folder.mkdir()
    _write_sheet(folder / "spritesheet.png", 9)
    (folder / "pet.json").write_text(
        json.dumps({"id": "mochi", "displayName": "Mochi"}), encoding="utf-8"
    )
    package = load_package(build_meta(folder))
    assert package.meta.version == 1
    assert len(package.state_names) == 9
    assert package.frame(DEFAULT_STATE, 0).size().width() == CELL_WIDTH
    assert package.frame(DEFAULT_STATE, 0).size().height() == CELL_HEIGHT
    assert package.has_state("running-left")
    assert not package.has_state("look-a")


def test_atlas_detects_v2_rows(tmp_path: Path):
    folder = tmp_path / "v2"
    folder.mkdir()
    _write_sheet(folder / "spritesheet.webp", 11)
    (folder / "pet.json").write_text(json.dumps({"id": "v2"}), encoding="utf-8")
    package = load_package(build_meta(folder))
    assert package.meta.version == 2
    assert package.has_state("look-b")
    assert len(package.frames("look-b")) == 8


def test_atlas_handles_scaled_sheet(tmp_path: Path):
    """有些宠物把图集整体缩小过，行列仍应正确切分。"""
    folder = tmp_path / "small"
    folder.mkdir()
    image = QImage(CELL_WIDTH * COLUMNS // 2, CELL_HEIGHT * 9 // 2, QImage.Format.Format_ARGB32)
    image.fill(QColor(0, 0, 0, 0))
    assert image.save(str(folder / "spritesheet.png"))
    (folder / "pet.json").write_text(json.dumps({"id": "small"}), encoding="utf-8")
    package = load_package(build_meta(folder))
    frame = package.frame(DEFAULT_STATE, 0)
    assert frame.width() == CELL_WIDTH // 2
    assert frame.height() == CELL_HEIGHT // 2


def test_missing_sheet_raises(tmp_path: Path):
    folder = tmp_path / "empty"
    folder.mkdir()
    (folder / "pet.json").write_text(json.dumps({"id": "empty"}), encoding="utf-8")
    with pytest.raises(PetError):
        load_package(build_meta(folder))


def test_builtin_package_is_playable():
    meta = builtin_meta()
    assert meta.id == BUILTIN_PET_ID
    package = BuiltinPackage(meta)
    assert set(package.state_names) == {spec.name for spec in V1_SPECS}
    for state in package.state_names:
        frames = package.frames(state)
        assert len(frames) == package.spec(state).frames
        assert not frames[0].isNull()
    thumb = package.thumbnail(64)
    assert thumb.height() == 64


def test_package_flags_blank_sheet(tmp_path: Path):
    """全透明的图集不能当作可显示的宠物。"""
    folder = tmp_path / "blank"
    folder.mkdir()
    image = QImage(CELL_WIDTH * COLUMNS, CELL_HEIGHT * 9, QImage.Format.Format_ARGB32)
    image.fill(QColor(0, 0, 0, 0))
    assert image.save(str(folder / "spritesheet.png"))
    (folder / "pet.json").write_text(json.dumps({"id": "blank"}), encoding="utf-8")

    package = load_package(build_meta(folder))
    assert package.first_visible_state() is None
    assert package.is_blank(DEFAULT_STATE)


def test_package_skips_blank_rows(tmp_path: Path):
    """idle 行为空时，选第一个有画面的状态，而不是显示一片空气。"""
    folder = tmp_path / "partial"
    folder.mkdir()
    _write_sheet(folder / "spritesheet.png", rows=9)  # 只有第一行有像素
    (folder / "pet.json").write_text(json.dumps({"id": "partial"}), encoding="utf-8")

    package = load_package(build_meta(folder))
    assert package.is_blank(DEFAULT_STATE) is False
    assert package.first_visible_state() == DEFAULT_STATE
    # 其余行为空
    assert package.is_blank("waving")


def test_write_manifest_meta_keeps_other_fields_and_updates_name_key(tmp_path: Path):
    folder = tmp_path / "editme"
    folder.mkdir()
    (folder / "pet.json").write_text(
        json.dumps(
            {
                "id": "editme",
                "name": "旧名",
                "displayName": "旧名",
                "description": "旧介绍",
                "author": "A",
                "version": 2,
                "spritesheetPath": "spritesheet.png",
                "extra": {"k": [1, 2]},
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    write_manifest_meta(folder, name="新名", description="新介绍")
    data = json.loads((folder / "pet.json").read_text(encoding="utf-8"))
    assert data == {
        "id": "editme",
        "name": "新名",
        "displayName": "新名",
        "description": "新介绍",
        "author": "A",
        "version": 2,
        "spritesheetPath": "spritesheet.png",
        "extra": {"k": [1, 2]},
    }
    assert not (folder / ".pet.json.tmp").exists()
    meta = build_meta(folder)
    assert meta.name == "新名" and meta.description == "新介绍"


def test_write_manifest_meta_creates_manifest_or_uses_fallback(tmp_path: Path):
    fresh = tmp_path / "fresh"
    fresh.mkdir()
    path = write_manifest_meta(fresh, name="新宠物", description="")
    assert path == fresh / "pet.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    # 原本没有 name 键就不额外加；只写显示名与介绍
    assert data == {"displayName": "新宠物", "description": ""}
    assert manifest_path(fresh) == fresh / "pet.json"

    legacy = tmp_path / "legacy"
    legacy.mkdir()
    (legacy / "manifest.json").write_text(
        json.dumps({"id": "legacy", "name": "老格式"}), encoding="utf-8"
    )
    assert manifest_path(legacy) == legacy / "manifest.json"
    write_manifest_meta(legacy, name="改了", description="介绍")
    assert not (legacy / "pet.json").exists()
    data = json.loads((legacy / "manifest.json").read_text(encoding="utf-8"))
    assert data == {
        "id": "legacy",
        "name": "改了",
        "displayName": "改了",
        "description": "介绍",
    }


def test_write_manifest_meta_rejects_broken_manifest(tmp_path: Path):
    folder = tmp_path / "bad"
    folder.mkdir()
    (folder / "pet.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(PetError):
        write_manifest_meta(folder, name="x", description="y")
    # 坏文件原样保留，不会被默默覆盖
    assert (folder / "pet.json").read_text(encoding="utf-8") == "{not json"
