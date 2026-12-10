"""导入去重测试：同一只宠物重复导入不会多出副本（全部离线）。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
from PySide6.QtGui import QColor, QImage, QPainter

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pet import importers  # noqa: E402
from pet.animations import CELL_HEIGHT, CELL_WIDTH, COLUMNS  # noqa: E402
from pet.config import pets_dir  # noqa: E402
from pet.library import PetLibrary, pet_digest  # noqa: E402
from pet.package import PetError  # noqa: E402
from pet.petzip import pack_pet  # noqa: E402


def _sheet(color: str = "#3d7cf4", rows: int = 9) -> bytes:
    image = QImage(CELL_WIDTH * COLUMNS, CELL_HEIGHT * rows, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.fillRect(10, 10, 40, 40, QColor(color))
    painter.end()
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    return bytes(buffer.data())


def _make_pet(folder: Path, pet_id: str, *, color: str = "#3d7cf4", name: str | None = None) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "spritesheet.png").write_bytes(_sheet(color))
    (folder / "pet.json").write_text(
        json.dumps({"id": pet_id, "displayName": name or pet_id}), encoding="utf-8"
    )
    return folder


def _library(tmp_path: Path) -> PetLibrary:
    library = PetLibrary((tmp_path / "extra",))
    library.scan()
    return library


# -- 内容指纹 ---------------------------------------------------------
def test_pet_digest_tracks_sheet_content(tmp_path):
    a = _make_pet(tmp_path / "a", "a")
    b = _make_pet(tmp_path / "b", "b")  # 同一张图，不同 id → 同一指纹
    c = _make_pet(tmp_path / "c", "c", color="#f59e0b")

    assert pet_digest(a) == pet_digest(b)
    assert pet_digest(a) != pet_digest(c)
    assert pet_digest(tmp_path / "missing") is None


# -- 文件夹导入 -------------------------------------------------------
def test_import_folder_twice_is_idempotent(tmp_path):
    library = _library(tmp_path)
    source = _make_pet(tmp_path / "src" / "mypet", "mypet")

    first = library.import_folder(source, pets_dir())
    assert library.last_import.action == "added"
    assert first.meta.folder == pets_dir() / "mypet"

    second = library.import_folder(source, pets_dir())
    assert library.last_import.action == "existing"
    assert second.meta.folder == first.meta.folder
    assert len(list(pets_dir().iterdir())) == 1
    assert [entry.id for entry in library.entries] == ["mypet"]


def test_import_folder_skips_same_pet_under_other_name(tmp_path):
    """内容相同、目录名不同（例如 deepseek 与 deepseek-hash）也只留一份。"""
    library = _library(tmp_path)
    _make_pet(tmp_path / "one" / "deepseek", "deepseek")
    other = _make_pet(tmp_path / "two" / "deepseek-2e775a8", "deepseek")

    library.import_folder(tmp_path / "one" / "deepseek", pets_dir())
    entry = library.import_folder(other, pets_dir())

    assert library.last_import.action == "existing"
    assert entry.meta.folder == pets_dir() / "deepseek"
    assert sorted(p.name for p in pets_dir().iterdir()) == ["deepseek"]


def test_import_folder_updates_same_pet_with_new_content(tmp_path):
    library = _library(tmp_path)
    library.import_folder(_make_pet(tmp_path / "v1", "mypet", color="#3d7cf4"), pets_dir())
    before = pet_digest(pets_dir() / "mypet")

    updated = _make_pet(tmp_path / "v2" / "mypet", "mypet", color="#ef4444")
    entry = library.import_folder(updated, pets_dir())

    assert library.last_import.action == "updated"
    assert entry.meta.folder == pets_dir() / "mypet"
    assert pet_digest(entry.meta.folder) != before
    assert len(list(pets_dir().iterdir())) == 1


def test_import_folder_refuses_two_pets_that_share_a_folder_name(tmp_path):
    """两个不同的 id 净化后撞到同一个文件夹名时，拒绝覆盖。"""
    library = _library(tmp_path)
    library.import_folder(_make_pet(tmp_path / "a", "pet:a"), pets_dir())
    assert (pets_dir() / "pet-a").is_dir()

    with pytest.raises(PetError):
        library.import_folder(_make_pet(tmp_path / "b", "pet|a", color="#22c55e"), pets_dir())
    assert len(list(pets_dir().iterdir())) == 1  # 原来的宠物还在


# -- zip 导入 ---------------------------------------------------------
def test_import_zip_twice_keeps_one_copy(tmp_path):
    library = _library(tmp_path)
    archive = pack_pet(_make_pet(tmp_path / "src", "zipdup"), tmp_path / "pet.zip")

    first = library.import_zip(archive, pets_dir())
    assert library.last_import.action == "added"
    second = library.import_zip(archive, pets_dir())
    assert library.last_import.action == "existing"
    assert first.meta.folder == second.meta.folder
    assert sorted(p.name for p in pets_dir().iterdir()) == ["zipdup"]


def test_import_zip_with_new_content_updates(tmp_path):
    library = _library(tmp_path)
    library.import_zip(
        pack_pet(_make_pet(tmp_path / "v1", "zipdup"), tmp_path / "v1.zip"), pets_dir()
    )
    library.import_zip(
        pack_pet(_make_pet(tmp_path / "v2", "zipdup", color="#a855f7"), tmp_path / "v2.zip"),
        pets_dir(),
    )

    assert library.last_import.action == "updated"
    assert len(list(pets_dir().iterdir())) == 1


def test_import_zip_leaves_no_staging_directory(tmp_path):
    library = _library(tmp_path)
    archive = pack_pet(_make_pet(tmp_path / "src", "clean"), tmp_path / "clean.zip")
    library.import_zip(archive, pets_dir())

    names = sorted(p.name for p in pets_dir().iterdir())
    assert names == ["clean"]  # 没有 .incoming-* 残留


# -- 链接导入 ---------------------------------------------------------
PETDEX_PAGE = "https://petdex.dev/pets/willy"
PETDEX_SHEET = "https://assets.petdex.dev/pets/willy-abc123/sprite.webp"


def _petdex_page() -> bytes:
    payload = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@id": f"{PETDEX_PAGE}#pet",
                "@type": ["CreativeWork", "ImageObject"],
                "name": "Willy",
                "description": "一只测试宠物",
                "contentUrl": PETDEX_SHEET,
                "creator": {"@type": "Person", "name": "tester"},
            }
        ],
    }
    html = (
        '<html><head><script type="application/ld+json">'
        + json.dumps(payload, ensure_ascii=False)
        + "</script></head><body></body></html>"
    )
    return html.encode("utf-8")


def test_import_from_url_twice_leaves_one_copy(tmp_path, monkeypatch):
    sheet = _sheet()
    pages = {PETDEX_PAGE: (_petdex_page(), "text/html"), PETDEX_SHEET: (sheet, "image/webp")}

    def fake_fetch(url, *, timeout=0, **_kwargs):
        if url not in pages:
            raise AssertionError(f"不该请求 {url}")
        return pages[url]

    monkeypatch.setattr(importers, "fetch_bytes", fake_fetch)

    library = _library(tmp_path)
    first = library.import_from_url(PETDEX_PAGE)
    assert library.last_import.action in {"added", "updated"}

    second = library.import_from_url(PETDEX_PAGE)
    assert library.last_import.action == "existing"
    assert second.meta.folder == first.meta.folder
    # 第二次下载的副本被清掉，目录里只有一份
    assert sorted(p.name for p in pets_dir().iterdir()) == ["willy"]


def test_register_download_reuses_existing_pet(tmp_path):
    """下载回来的内容和库里某只宠物一致时，复用那只并丢掉新副本。"""
    library = _library(tmp_path)
    existing = library.import_folder(_make_pet(tmp_path / "src", "willy"), pets_dir())

    copy = _make_pet(tmp_path / "incoming" / "willy-abc123", "willy")
    entry = library.register_download(copy)

    assert library.last_import.action == "existing"
    assert entry.meta.folder == existing.meta.folder
    assert not copy.exists()


# -- 扫描 -------------------------------------------------------------
def test_scan_keeps_first_entry_per_pet_id(tmp_path, monkeypatch):
    home = tmp_path / "scanhome"
    imported = home / "pets" / "dup"
    _make_pet(imported, "dup", name="已导入的那只")
    codex = home / ".codex" / "pets" / "dup"
    _make_pet(codex, "dup", color="#f59e0b", name="Codex 里的那只")

    monkeypatch.setenv("DESKTOP_PET_HOME", str(home))
    monkeypatch.setenv("CODEX_HOME", str(home / ".codex"))
    monkeypatch.setattr(Path, "home", staticmethod(lambda: home))

    entries = PetLibrary().scan()
    dups = [entry for entry in entries if entry.id == "dup"]
    assert len(dups) == 1
    assert dups[0].meta.folder == imported  # 已导入目录优先级更高


# -- 设置页 -----------------------------------------------------------
def test_settings_zip_reimport_reports_existing(controller, monkeypatch, tmp_path):
    from pet import settingsdialog as module

    archive = pack_pet(_make_pet(tmp_path / "src", "ui-dup"), tmp_path / "ui-dup.zip")
    controller.library.import_zip(archive, pets_dir())

    controller.open_settings()
    dialog = controller._dialog
    monkeypatch.setattr(
        module.QFileDialog, "getOpenFileName", lambda *a, **k: (str(archive), "")
    )
    results: list[tuple[str, str]] = []
    monkeypatch.setattr(
        module.QMessageBox, "information", lambda *a, **k: results.append((a[1], a[2]))
    )
    warnings: list[str] = []
    monkeypatch.setattr(
        module.QMessageBox, "warning", lambda *a, **k: warnings.append(a[2])
    )

    dialog._on_import_zip()

    assert not warnings
    assert results and results[0][0] == "已经在库里了"
    assert "没有重复导入" in results[0][1]
    assert sorted(p.name for p in pets_dir().iterdir()) == ["ui-dup"]
