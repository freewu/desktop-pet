"""Pets Codex 链接导入测试（全部离线：网络层用假的 fetch 替换）。"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import pytest
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
from PySide6.QtGui import QColor, QImage, QPainter

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pet import importers  # noqa: E402
from pet.animations import CELL_HEIGHT, CELL_WIDTH, COLUMNS  # noqa: E402
from pet.config import pets_dir  # noqa: E402
from pet.importers import PetImportError, parse_page, petscodex_slug  # noqa: E402
from pet.library import PetLibrary  # noqa: E402

SLUG = "cozy-roco-abu"
PAGE_URL = f"https://petscodex.com/pets/{SLUG}"
SHEET_URL = f"https://petscodex.com/pet-image.php?pet={SLUG}&image=spritesheet.webp"

PAGE_HTML = f"""<!doctype html><html><head>
<title>洛克王国·阿布 Abu Codex Pet - Preview and Install | Pets Codex</title>
<meta property="og:title" content="洛克王国·阿布 Abu Codex Pet - Preview and Install | Pets Codex" />
<meta property="og:description" content="Preview 洛克王国·阿布 Abu Codex pet. 阿布捧住雪花。 Install with npx or download the package for macOS and Windows." />
<meta property="og:image" content="{SHEET_URL.replace('&', '&amp;')}" />
</head><body>
<h1>洛克王国·阿布 Abu</h1>
<p class="description">阿布双爪捧住落下的雪花，轻轻呵气。</p>
<p class="description" style="color:#0a5655">Uploaded by Pets Codex Admin</p>
</body></html>"""


def make_sheet(rows: int = 9) -> bytes:
    """造一张合法的 Codex Pet 图集 PNG（idle 首帧有可见像素）。"""
    image = QImage(CELL_WIDTH * COLUMNS, CELL_HEIGHT * rows, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.fillRect(10, 10, 40, 40, QColor("#3d7cf4"))
    painter.end()
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    return bytes(buffer.data())


def fake_fetch(pages: dict[str, tuple[bytes, str]]):
    def _fetch(url: str, *, timeout: float = 0, **_kwargs):
        if url not in pages:
            raise PetImportError(f"下载失败：404 {url}")
        return pages[url]

    return _fetch


# -- 链接解析 ---------------------------------------------------------
@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("https://petscodex.com/pets/cozy-roco-abu", SLUG),
        ("https://petscodex.com/zh/pets/cozy-roco-abu", SLUG),
        ("https://www.petscodex.com/pets/cozy-roco-abu/", SLUG),
        ("petscodex.com/pets/cozy-roco-abu?from=share", SLUG),
        ("  https://petscodex.com/pets/cozy-roco-abu#pet  ", SLUG),
        (SLUG, SLUG),
    ],
)
def test_petscodex_slug_accepts(text, expected):
    assert petscodex_slug(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "",
        "https://example.com/pets/cozy-roco-abu",
        "https://petscodex.com/zh/pets/",  # 没有 slug
        "https://petscodex.com/",
        "https://petscodex.com/pets/../etc/passwd",
        "https://petscodex.com/pets/Upper_Case",  # slug 只允许小写字母 / 数字 / . _ - 之外的字符
        "ftp://petscodex.com/pets/cozy-roco-abu",
    ],
)
def test_petscodex_slug_rejects(text):
    assert petscodex_slug(text) is None


def test_parse_page_extracts_metadata():
    remote = parse_page(PAGE_HTML, SLUG, PAGE_URL)
    assert remote.name == "洛克王国·阿布 Abu"
    assert remote.description.startswith("阿布双爪捧住")
    assert remote.author == "Pets Codex Admin"
    assert remote.sheet_url == SHEET_URL
    assert remote.page_url == PAGE_URL


def test_parse_page_falls_back_to_sheet_endpoint():
    remote = parse_page("<html><body></body></html>", SLUG)
    assert remote.name == SLUG
    assert remote.sheet_url == importers.sheet_url(SLUG)


# -- 下载与写盘 -------------------------------------------------------
def test_import_from_url_writes_pet_folder(tmp_path):
    sheet = make_sheet(rows=9)
    fetch = fake_fetch({PAGE_URL: (PAGE_HTML.encode(), "text/html"), SHEET_URL: (sheet, "image/webp")})

    folder = importers.import_from_url(PAGE_URL, tmp_path, fetch=fetch)

    assert folder == tmp_path / SLUG
    assert (folder / "spritesheet.png").read_bytes() == sheet
    manifest = json.loads((folder / "pet.json").read_text(encoding="utf-8"))
    assert manifest["id"] == SLUG
    assert manifest["displayName"] == "洛克王国·阿布 Abu"
    assert manifest["spriteVersionNumber"] == 1
    assert manifest["spritesheetPath"] == "spritesheet.png"
    assert manifest["source"] == PAGE_URL


def test_import_from_url_detects_v2_and_zh_links(tmp_path):
    sheet = make_sheet(rows=11)
    fetch = fake_fetch({PAGE_URL: (PAGE_HTML.encode(), "text/html"), SHEET_URL: (sheet, "image/webp")})

    folder = importers.import_from_url(
        f"https://petscodex.com/zh/pets/{SLUG}", tmp_path, fetch=fetch
    )

    manifest = json.loads((folder / "pet.json").read_text(encoding="utf-8"))
    assert manifest["spriteVersionNumber"] == 2


def test_import_from_url_overwrites_previous_sheet(tmp_path):
    folder = tmp_path / SLUG
    folder.mkdir()
    (folder / "spritesheet.webp").write_bytes(b"stale")

    sheet = make_sheet(rows=9)
    fetch = fake_fetch({PAGE_URL: (PAGE_HTML.encode(), "text/html"), SHEET_URL: (sheet, "image/webp")})
    importers.import_from_url(PAGE_URL, tmp_path, fetch=fetch)

    assert not (folder / "spritesheet.webp").exists()
    assert (folder / "spritesheet.png").is_file()


def test_import_from_url_rejects_bad_input(tmp_path):
    with pytest.raises(PetImportError):
        importers.import_from_url("https://example.com/pets/x", tmp_path, fetch=fake_fetch({}))


def test_import_from_url_rejects_non_image(tmp_path):
    fetch = fake_fetch(
        {PAGE_URL: (PAGE_HTML.encode(), "text/html"), SHEET_URL: (b"<html>nope</html>", "text/html")}
    )
    with pytest.raises(PetImportError):
        importers.import_from_url(PAGE_URL, tmp_path, fetch=fetch)


def test_import_from_url_propagates_network_error(tmp_path):
    fetch = fake_fetch({})  # 详情页都取不到
    with pytest.raises(PetImportError):
        importers.import_from_url(PAGE_URL, tmp_path, fetch=fetch)


# -- 宠物库集成 -------------------------------------------------------
def test_library_import_from_url_registers_playable_pet(tmp_path, monkeypatch):
    sheet = make_sheet(rows=9)
    monkeypatch.setattr(
        importers,
        "fetch_bytes",
        fake_fetch({PAGE_URL: (PAGE_HTML.encode(), "text/html"), SHEET_URL: (sheet, "image/webp")}),
    )
    library = PetLibrary()

    entry = library.import_from_url(PAGE_URL, tmp_path)

    assert entry.id == SLUG
    assert entry.name == "洛克王国·阿布 Abu"
    assert entry.package() is not None
    assert entry.package().first_visible_state() is not None
    assert any(e.id == SLUG for e in library.all_entries())


# -- 设置页交互 -------------------------------------------------------
def test_settings_dialog_rejects_non_petscodex_link(controller, monkeypatch):
    from pet import settingsdialog as module

    warnings: list[str] = []
    monkeypatch.setattr(module.QInputDialog, "getText", lambda *a, **k: ("https://example.com/pets/x", True))
    monkeypatch.setattr(module.QMessageBox, "warning", lambda *a, **k: warnings.append(a[2]))

    controller.open_settings()
    controller._dialog._on_import_url()

    assert warnings and "petscodex.com" in warnings[0]
    assert controller._dialog._import_worker is None


def test_settings_dialog_downloads_in_background(controller, monkeypatch):
    from pet import settingsdialog as module

    sheet = make_sheet(rows=9)
    fake = fake_fetch({PAGE_URL: (PAGE_HTML.encode(), "text/html"), SHEET_URL: (sheet, "image/webp")})
    monkeypatch.setattr(importers, "fetch_bytes", fake)
    messages: list[str] = []
    monkeypatch.setattr(module.QMessageBox, "information", lambda *a, **k: messages.append(a[2]))

    controller.open_settings()
    dialog = controller._dialog
    dialog.start_link_import(PAGE_URL)

    worker = dialog._import_worker
    assert worker is not None
    assert worker.wait(15_000)

    deadline = time.monotonic() + 5.0
    while time.monotonic() < deadline and not messages:
        controller.app.processEvents()
        time.sleep(0.02)

    assert messages and "已从链接导入" in messages[0]
    assert (pets_dir() / SLUG / "pet.json").is_file()
    assert any(entry.id == SLUG for entry in controller.library.all_entries())
    assert dialog._import_worker is None
