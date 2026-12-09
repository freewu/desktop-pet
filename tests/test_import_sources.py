"""插件式链接导入测试：域名匹配、codex-pets.net、codexpets.org（全部离线）。"""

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
from pet.importers import PetImportError, find_source, supported_hosts  # noqa: E402
from pet.importers.codexpets_net import CodexPetsNet  # noqa: E402
from pet.importers.codexpets_org import CodexPetsOrg  # noqa: E402

NET_SLUG = "shockwave-tfp-04-worn-metal"
NET_URL = f"https://codex-pets.net/#/pets/{NET_SLUG}"
NET_API = f"https://codex-pets.net/api/pets/{NET_SLUG}"

ORG_SLUG = "otterumells"
ORG_URL = f"https://codexpets.org/pets/{ORG_SLUG}"
ORG_MANIFEST = f"https://codexpets.org/pets/{ORG_SLUG}/pet.json"
ORG_SHEET = f"https://codexpets.org/pets/{ORG_SLUG}/spritesheet.webp"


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


# -- 注册表 -----------------------------------------------------------
def test_supported_hosts_covers_three_sites():
    hosts = supported_hosts()
    assert "petscodex.com" in hosts
    assert "codex-pets.net" in hosts
    assert "codexpets.org" in hosts
    assert not any(host.startswith("www.") for host in hosts)


@pytest.mark.parametrize(
    ("link", "source_name"),
    [
        ("https://petscodex.com/pets/cozy-roco-abu", "Pets Codex"),
        ("https://www.petscodex.com/zh/pets/cozy-roco-abu", "Pets Codex"),
        (NET_URL, "Codex Pets"),
        ("https://www.codex-pets.net/pets/shockwave-tfp-04-worn-metal", "Codex Pets"),
        (ORG_URL, "Codex Pets"),
        ("https://codexpets.org/pets/otterumells/", "Codex Pets"),
    ],
)
def test_find_source_matches_each_site(link, source_name):
    source = find_source(link)
    assert source is not None
    assert source.name == source_name
    assert source.parse(link) is not None


@pytest.mark.parametrize(
    "link",
    [
        "https://example.com/pets/otterumells",
        "https://codexpets.dev/pets/otterumells",
        None,
        "",
    ],
)
def test_find_source_rejects_unknown_host(link):
    assert find_source(link or "") is None


@pytest.mark.parametrize(
    "link",
    [
        "https://codexpets.org/",  # 没有 slug
        "https://codex-pets.net/#/pets/",  # 没有 slug
        "https://codexpets.org/pets/../etc/passwd",
        "https://petscodex.com/pets/Upper_Case",
    ],
)
def test_can_import_false_when_link_has_no_usable_slug(link):
    # 域名认领了但 slug 不合法：find_source 仍能找到插件（便于报错说明），
    # 但 can_import 为 False，设置页会提前拦下来。
    assert find_source(link) is not None
    assert importers.can_import(link) is False


def test_sites_hint_lists_every_domain():
    hint = importers.sites_hint()
    for host in supported_hosts():
        assert host in hint


def test_can_import_bare_slug_only_for_petscodex():
    # 裸 slug 沿用老用法，默认交给 Pets Codex；明显不像 slug 的直接拒掉
    assert importers.can_import("cozy-roco-abu")
    assert not importers.can_import("Otter_Umells")


def test_import_from_url_rejects_unknown_host_with_all_examples(tmp_path):
    with pytest.raises(PetImportError) as excinfo:
        importers.import_from_url("https://example.com/pets/x", tmp_path, fetch=fake_fetch({}))
    message = str(excinfo.value)
    for example in importers.example_links():
        assert example in message


# -- codex-pets.net（hash 路由 + JSON API） ---------------------------
@pytest.mark.parametrize(
    ("link", "slug"),
    [
        (NET_URL, NET_SLUG),
        (f"https://codex-pets.net/#/pets/{NET_SLUG}?from=share", NET_SLUG),
        (f"https://codex-pets.net/pets/{NET_SLUG}", NET_SLUG),
        (f"codex-pets.net/#/pets/{NET_SLUG}", NET_SLUG),
    ],
)
def test_codexpets_net_parse(link, slug):
    target = CodexPetsNet().parse(link)
    assert target is not None
    assert target.slug == slug
    assert target.page_url == f"https://codex-pets.net/#/pets/{slug}"


@pytest.mark.parametrize(
    "link",
    [
        "https://petscodex.com/pets/cozy-roco-abu",
        "https://codex-pets.net/#/pets/",
        "https://codex-pets.net/#/",
        NET_SLUG,  # 裸 slug 留给 Pets Codex
    ],
)
def test_codexpets_net_parse_rejects(link):
    assert CodexPetsNet().parse(link) is None


def test_codexpets_net_fetch_remote_reads_api():
    payload = {
        "pet": {
            "slug": NET_SLUG,
            "displayName": "Shockwave, TFP-04",
            "description": "A worn-metal robot pet.",
            "author": {"name": "Metal Lab"},
            "spritesheetUrl": f"https://cdn.codex-pets.net/{NET_SLUG}/spritesheet.webp",
            "spriteVersionNumber": 2,
            "kind": "robot",
            "downloads": 12,
        }
    }
    fetch = fake_fetch({NET_API: (json.dumps(payload).encode(), "application/json")})

    remote = CodexPetsNet().fetch_remote(CodexPetsNet().parse(NET_URL), fetch)

    assert remote.slug == NET_SLUG
    assert remote.name == "Shockwave, TFP-04"
    assert remote.author == "Metal Lab"
    assert remote.kind == "robot"
    assert remote.sheet_url == f"https://cdn.codex-pets.net/{NET_SLUG}/spritesheet.webp"
    # API 自带的额外标量字段保留，规范字段不重复保留
    assert remote.extra["downloads"] == 12
    assert "displayName" not in remote.extra


def test_codexpets_net_import_writes_pet_folder(tmp_path):
    sheet = make_sheet(rows=11)
    api = json.dumps(
        {
            "pet": {
                "slug": NET_SLUG,
                "displayName": "Shockwave TFP-04",
                "description": "worn metal",
                "spritesheetUrl": f"/pets/{NET_SLUG}/spritesheet.webp",
            }
        }
    ).encode()
    fetch = fake_fetch(
        {
            NET_API: (api, "application/json"),
            f"https://codex-pets.net/pets/{NET_SLUG}/spritesheet.webp": (sheet, "image/webp"),
        }
    )

    folder = importers.import_from_url(NET_URL, tmp_path, fetch=fetch)

    manifest = json.loads((folder / "pet.json").read_text(encoding="utf-8"))
    assert folder == tmp_path / NET_SLUG
    assert manifest["id"] == NET_SLUG
    assert manifest["displayName"] == "Shockwave TFP-04"
    assert manifest["spriteVersionNumber"] == 2  # 11 行
    assert manifest["spritesheetPath"] == "spritesheet.png"
    assert manifest["source"] == NET_URL
    assert (folder / "spritesheet.png").read_bytes() == sheet


def test_codexpets_net_rejects_broken_api(tmp_path):
    with pytest.raises(PetImportError):
        importers.import_from_url(
            NET_URL, tmp_path, fetch=fake_fetch({NET_API: (b"<html>oops</html>", "text/html")})
        )
    with pytest.raises(PetImportError):
        importers.import_from_url(
            NET_URL, tmp_path, fetch=fake_fetch({NET_API: (b'{"pet": null}', "application/json")})
        )
    with pytest.raises(PetImportError):
        importers.import_from_url(
            NET_URL,
            tmp_path,
            fetch=fake_fetch({NET_API: (b'{"pet": {"displayName": "x"}}', "application/json")}),
        )


# -- codexpets.org（标准 pet.json + spritesheet） ---------------------
@pytest.mark.parametrize(
    ("link", "slug"),
    [
        (ORG_URL, ORG_SLUG),
        (f"https://www.codexpets.org/pets/{ORG_SLUG}/", ORG_SLUG),
        (f"codexpets.org/pets/{ORG_SLUG}/spritesheet.webp", ORG_SLUG),
    ],
)
def test_codexpets_org_parse(link, slug):
    target = CodexPetsOrg().parse(link)
    assert target is not None
    assert target.slug == slug
    assert target.page_url == f"https://codexpets.org/pets/{slug}"


@pytest.mark.parametrize("link", ["https://codexpets.org/", "https://codexpets.org/pets/", ORG_SLUG])
def test_codexpets_org_parse_rejects(link):
    assert CodexPetsOrg().parse(link) is None


def test_codexpets_org_fetch_remote_reads_manifest():
    manifest = {
        "id": ORG_SLUG,
        "displayName": "Otterumells",
        "description": "A mellow otter pet.",
        "spritesheetPath": "spritesheet.webp",
        "author": "otter fan",
    }
    fetch = fake_fetch({ORG_MANIFEST: (json.dumps(manifest).encode(), "application/json")})

    remote = CodexPetsOrg().fetch_remote(CodexPetsOrg().parse(ORG_URL), fetch)

    assert remote.name == "Otterumells"
    assert remote.author == "otter fan"
    assert remote.sheet_url == ORG_SHEET


def test_codexpets_org_manifest_without_sheet_name_uses_default():
    fetch = fake_fetch({ORG_MANIFEST: (b'{"displayName": "Otter"}', "application/json")})

    remote = CodexPetsOrg().fetch_remote(CodexPetsOrg().parse(ORG_URL), fetch)

    assert remote.sheet_url == ORG_SHEET


def test_codexpets_org_import_keeps_extra_manifest_fields(tmp_path):
    sheet = make_sheet(rows=9)
    manifest = {
        "id": ORG_SLUG,
        "displayName": "Otterumells",
        "description": "A mellow otter pet.",
        "spritesheetPath": "sheet.webp",
        "kind": "animal",
        "author": "otter fan",
    }
    fetch = fake_fetch(
        {
            ORG_MANIFEST: (json.dumps(manifest).encode(), "application/json"),
            f"https://codexpets.org/pets/{ORG_SLUG}/sheet.webp": (sheet, "image/webp"),
        }
    )

    folder = importers.import_from_url(ORG_URL, tmp_path, fetch=fetch)

    written = json.loads((folder / "pet.json").read_text(encoding="utf-8"))
    assert written["id"] == ORG_SLUG
    assert written["displayName"] == "Otterumells"
    assert written["author"] == "otter fan"
    assert written["kind"] == "animal"
    assert written["spriteVersionNumber"] == 1
    assert written["spritesheetPath"] == "spritesheet.png"


def test_codexpets_org_rejects_broken_manifest(tmp_path):
    with pytest.raises(PetImportError):
        importers.import_from_url(
            ORG_URL, tmp_path, fetch=fake_fetch({ORG_MANIFEST: (b"not json", "text/html")})
        )


def test_codexpets_org_rejects_non_image_sheet(tmp_path):
    manifest = {"displayName": "Otter", "spritesheetPath": "spritesheet.webp"}
    fetch = fake_fetch(
        {
            ORG_MANIFEST: (json.dumps(manifest).encode(), "application/json"),
            ORG_SHEET: (b"<html>nope</html>", "text/html"),
        }
    )
    with pytest.raises(PetImportError):
        importers.import_from_url(ORG_URL, tmp_path, fetch=fetch)


# -- 设置页 -----------------------------------------------------------
@pytest.mark.parametrize("link", [NET_URL, ORG_URL])
def test_settings_dialog_accepts_new_sites(controller, monkeypatch, link):
    controller.open_settings()
    dialog = controller._dialog
    started: list[str] = []
    monkeypatch.setattr(dialog, "start_link_import", started.append)
    monkeypatch.setattr("pet.settingsdialog.QInputDialog.getText", lambda *a, **k: (link, True))

    dialog._on_import_url()

    assert started == [link]
    assert dialog._import_worker is None


def test_settings_dialog_rejects_unknown_site(controller, monkeypatch):
    from pet import settingsdialog as module

    warnings: list[str] = []
    monkeypatch.setattr(module.QInputDialog, "getText", lambda *a, **k: ("https://example.com/pets/x", True))
    monkeypatch.setattr(module.QMessageBox, "warning", lambda *a, **k: warnings.append(a[2]))

    controller.open_settings()
    controller._dialog._on_import_url()

    assert warnings and "codexpets.org" in warnings[0]
    assert controller._dialog._import_worker is None
