"""插件式链接导入测试：域名匹配、codex-pets.net、codexpets.net、codexpets.org、petdex.dev（全部离线）。"""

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
from pet.importers.codexpets_net_gallery import CodexPetsNetGallery  # noqa: E402
from pet.importers.codexpets_org import CodexPetsOrg  # noqa: E402
from pet.importers.petdex import PetDex, parse_page  # noqa: E402

NET_SLUG = "shockwave-tfp-04-worn-metal"
NET_URL = f"https://codex-pets.net/#/pets/{NET_SLUG}"
NET_API = f"https://codex-pets.net/api/pets/{NET_SLUG}"

ORG_SLUG = "otterumells"
ORG_URL = f"https://codexpets.org/pets/{ORG_SLUG}"
ORG_MANIFEST = f"https://codexpets.org/pets/{ORG_SLUG}/pet.json"
ORG_SHEET = f"https://codexpets.org/pets/{ORG_SLUG}/spritesheet.webp"

DEX_SLUG = "deepseek"
DEX_URL = f"https://petdex.dev/pets/{DEX_SLUG}"
DEX_ASSET = f"https://assets.petdex.dev/pets/{DEX_SLUG}-2e775a8fd69b/sprite.webp"

CNET_SLUG = "bankr"
CNET_URL = f"https://codexpets.net/gallery/{CNET_SLUG}"
CNET_PETS_SLUG = "dad-coder"
CNET_PETS_URL = f"https://codexpets.net/pets/{CNET_PETS_SLUG}"
CNET_SHEET = (
    "https://pub-4976a79db284484f8d370de741d18cf9.r2.dev/"
    f"codex-pets/imported/petdex/{CNET_SLUG}/spritesheet.webp"
)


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
def test_supported_hosts_covers_every_site():
    hosts = supported_hosts()
    assert "petscodex.com" in hosts
    assert "codex-pets.net" in hosts
    assert "codexpets.net" in hosts
    assert "codexpets.org" in hosts
    assert "petdex.dev" in hosts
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
        (CNET_URL, "CodexPets.net"),
        ("https://www.codexpets.net/gallery/bankr/", "CodexPets.net"),
        (DEX_URL, "Petdex"),
        ("https://www.petdex.dev/pets/deepseek-2/", "Petdex"),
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
        "https://codexpets.net/gallery",
        "https://codexpets.net/gallery/",
        "https://petdex.dev/pets/",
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


# -- petdex.dev（宠物页 JSON-LD + CDN 图集） --------------------------
def dex_page(
    slug: str = DEX_SLUG,
    *,
    sheet: str = DEX_ASSET,
    name: str = "deepseek酱",
    description: str = "蓝发鲸尾 Q 版女仆动态宠物",
    author: str = "fightingshine",
) -> bytes:
    """造一个和真实宠物页同构的页面（JSON-LD 里带 #pet 节点）。"""
    payload = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "Organization", "name": "crafter.run"},
            {"@type": "WebSite", "name": "petdex.dev"},
            {
                "@id": f"https://petdex.dev/pets/{slug}#pet",
                "@type": ["CreativeWork", "ImageObject"],
                "name": name,
                "description": description,
                "url": f"https://petdex.dev/pets/{slug}",
                "image": sheet,
                "contentUrl": sheet,
                "keywords": "deepseek, blue-hair, maid",
                "genre": "character",
                "datePublished": "2026-07-13T07:59:24.976Z",
                "creator": {
                    "@type": "Person",
                    "name": author,
                    "url": "https://github.com/fightingshine",
                },
            },
        ],
    }
    html = (
        "<!doctype html><html><head>"
        '<script type="application/ld+json">'
        + json.dumps(payload, ensure_ascii=False)
        + "</script></head><body><div>pet</div></body></html>"
    )
    return html.encode("utf-8")


@pytest.mark.parametrize(
    ("link", "slug"),
    [
        (DEX_URL, DEX_SLUG),
        (f"https://www.petdex.dev/pets/{DEX_SLUG}/", DEX_SLUG),
        ("petdex.dev/pets/deepseek-2", "deepseek-2"),
    ],
)
def test_petdex_parse(link, slug):
    target = PetDex().parse(link)
    assert target is not None
    assert target.slug == slug
    assert target.page_url == f"https://petdex.dev/pets/{slug}"


@pytest.mark.parametrize(
    "link",
    [
        "https://petdex.dev/",
        "https://petdex.dev/pets/",
        "https://example.com/pets/deepseek",
        DEX_SLUG,  # 裸 slug 留给 Pets Codex
    ],
)
def test_petdex_parse_rejects(link):
    assert PetDex().parse(link) is None


def test_petdex_parse_page_reads_pet_node():
    node = parse_page(dex_page().decode(), DEX_SLUG)

    assert node["name"] == "deepseek酱"
    assert node["contentUrl"] == DEX_ASSET


def test_petdex_parse_page_skips_broken_json_ld():
    html = (
        '<script type="application/ld+json">{oops</script>'
        + dex_page().decode()
    )
    assert parse_page(html, DEX_SLUG)["name"] == "deepseek酱"


def test_petdex_parse_page_raises_without_pet_node():
    with pytest.raises(PetImportError):
        parse_page("<html><body>404</body></html>", DEX_SLUG)


def test_petdex_fetch_remote_reads_json_ld():
    fetch = fake_fetch({DEX_URL: (dex_page(), "text/html; charset=utf-8")})

    remote = PetDex().fetch_remote(PetDex().parse(DEX_URL), fetch)

    # 目录名带内容哈希，但宠物 id 必须是页面 slug
    assert remote.slug == DEX_SLUG
    assert remote.name == "deepseek酱"
    assert remote.description.startswith("蓝发鲸尾")
    assert remote.author == "fightingshine"
    assert remote.kind == "character"
    assert remote.sheet_url == DEX_ASSET
    assert remote.extra["keywords"].startswith("deepseek")


def test_petdex_fetch_remote_resolves_relative_sheet():
    fetch = fake_fetch({DEX_URL: (dex_page(sheet="/img/sprite.webp"), "text/html")})

    remote = PetDex().fetch_remote(PetDex().parse(DEX_URL), fetch)

    assert remote.sheet_url == "https://petdex.dev/img/sprite.webp"


def test_petdex_import_writes_pet_folder(tmp_path):
    sheet = make_sheet(rows=9)
    fetch = fake_fetch(
        {
            DEX_URL: (dex_page(), "text/html"),
            DEX_ASSET: (sheet, "image/webp"),
        }
    )

    folder = importers.import_from_url(DEX_URL, tmp_path, fetch=fetch)

    manifest = json.loads((folder / "pet.json").read_text(encoding="utf-8"))
    assert folder == tmp_path / DEX_SLUG
    assert manifest["id"] == DEX_SLUG
    assert manifest["displayName"] == "deepseek酱"
    assert manifest["author"] == "fightingshine"
    assert manifest["spriteVersionNumber"] == 1  # 9 行
    assert manifest["spritesheetPath"] == "spritesheet.png"
    assert manifest["source"] == DEX_URL
    assert manifest["keywords"].startswith("deepseek")
    assert (folder / "spritesheet.png").read_bytes() == sheet


def test_petdex_rejects_page_without_sheet(tmp_path):
    fetch = fake_fetch({DEX_URL: (dex_page(sheet=""), "text/html")})
    with pytest.raises(PetImportError):
        importers.import_from_url(DEX_URL, tmp_path, fetch=fetch)


# -- codexpets.net（图库 / 自有宠物页 JSON-LD + R2 图集） ---------------
def cnet_page(
    slug: str = CNET_SLUG,
    *,
    section: str = "gallery",
    sheet: str = CNET_SHEET,
    name: str = "Bankr",
    description: str = "A small cream-colored terminal pet.",
    author: str = "Mission S.",
    keywords: str = "object",
    preview_only: bool = False,
) -> bytes:
    """造一个和 codexpets.net 详情页同构的页面。"""
    preview = sheet.replace("/spritesheet.", "/preview.")
    payload = [
        {
            "@context": "https://schema.org",
            "@type": "CreativeWork",
            "@id": f"https://codexpets.net/{section}/{slug}#pet",
            "name": f"{name} Codex Pet",
            "description": description,
            "url": f"https://codexpets.net/{section}/{slug}",
            "image": preview,
            "keywords": keywords,
            "creator": {
                "@type": "Person",
                "name": author,
                "url": "https://petdex.crafter.run/pets/bankr",
            },
            "isBasedOn": "https://petdex.crafter.run/pets/bankr",
        },
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [{"@type": "ListItem", "name": "Gallery"}],
        },
    ]
    sprite = (
        ""
        if preview_only
        else f'<div style="--sprite-url:url(&quot;{sheet}&quot;);--sprite-y:0%"></div>'
    )
    html = (
        "<!doctype html><html><head>"
        '<script type="application/ld+json">'
        + json.dumps(payload, ensure_ascii=False)
        + "</script></head><body>"
        + sprite
        + "</body></html>"
    )
    return html.encode("utf-8")


@pytest.mark.parametrize(
    ("link", "slug", "section"),
    [
        (CNET_URL, CNET_SLUG, "gallery"),
        (f"https://www.codexpets.net/gallery/{CNET_SLUG}/", CNET_SLUG, "gallery"),
        (f"https://codexpets.net/gallery/{CNET_SLUG}?from=share", CNET_SLUG, "gallery"),
        (CNET_PETS_URL, CNET_PETS_SLUG, "pets"),
    ],
)
def test_codexpets_net_gallery_parse(link, slug, section):
    target = CodexPetsNetGallery().parse(link)
    assert target is not None
    assert target.slug == slug
    assert target.page_url == f"https://codexpets.net/{section}/{slug}"


@pytest.mark.parametrize(
    "link",
    [
        "https://codexpets.net/",
        "https://codexpets.net/gallery",
        "https://codexpets.net/gallery/",
        "https://codexpets.net/gallery/bankr/download",
        "https://codexpets.net/pets/Upper%20Case",
        "https://example.com/gallery/bankr",
        CNET_SLUG,
    ],
)
def test_codexpets_net_gallery_parse_rejects(link):
    assert CodexPetsNetGallery().parse(link) is None


def test_codexpets_net_gallery_parse_page_reads_pet_node():
    from pet.importers.codexpets_net_gallery import parse_page as read_page

    node = read_page(cnet_page().decode(), CNET_SLUG)
    assert node["name"] == "Bankr Codex Pet"
    assert node["creator"]["name"] == "Mission S."


def test_codexpets_net_gallery_fetch_remote_reads_page():
    fetch = fake_fetch({CNET_URL: (cnet_page(), "text/html; charset=utf-8")})

    remote = CodexPetsNetGallery().fetch_remote(
        CodexPetsNetGallery().parse(CNET_URL), fetch
    )

    assert remote.slug == CNET_SLUG
    assert remote.name == "Bankr"
    assert remote.description == "A small cream-colored terminal pet."
    assert remote.author == "Mission S."
    assert remote.sheet_url == CNET_SHEET
    assert remote.extra["keywords"] == "object"
    assert remote.extra["isBasedOn"] == "https://petdex.crafter.run/pets/bankr"


def test_codexpets_net_gallery_sheet_falls_back_to_preview_sibling():
    sheet = (
        "https://pub-4976a79db284484f8d370de741d18cf9.r2.dev/"
        f"codex-pets/pets/{CNET_PETS_SLUG}/spritesheet.png"
    )
    page = cnet_page(
        section="pets", slug=CNET_PETS_SLUG, sheet=sheet, preview_only=True
    )
    fetch = fake_fetch({CNET_PETS_URL: (page, "text/html")})

    remote = CodexPetsNetGallery().fetch_remote(
        CodexPetsNetGallery().parse(CNET_PETS_URL), fetch
    )

    assert remote.sheet_url == sheet


def test_codexpets_net_gallery_import_writes_pet_folder(tmp_path):
    sheet = make_sheet(rows=9)
    fetch = fake_fetch(
        {
            CNET_URL: (cnet_page(), "text/html"),
            CNET_SHEET: (sheet, "image/webp"),
        }
    )

    folder = importers.import_from_url(CNET_URL, tmp_path, fetch=fetch)

    manifest = json.loads((folder / "pet.json").read_text(encoding="utf-8"))
    assert folder == tmp_path / CNET_SLUG
    assert manifest["id"] == CNET_SLUG
    assert manifest["displayName"] == "Bankr"
    assert manifest["author"] == "Mission S."
    assert manifest["spriteVersionNumber"] == 1  # 9 行
    assert manifest["spritesheetPath"] == "spritesheet.png"
    assert manifest["source"] == CNET_URL
    assert manifest["keywords"] == "object"
    assert (folder / "spritesheet.png").read_bytes() == sheet


def test_codexpets_net_gallery_rejects_broken_page(tmp_path):
    fetch = fake_fetch({CNET_URL: (b"<html>oops</html>", "text/html")})
    with pytest.raises(PetImportError):
        importers.import_from_url(CNET_URL, tmp_path, fetch=fetch)


# -- 设置页 -----------------------------------------------------------
@pytest.mark.parametrize("link", [NET_URL, ORG_URL, CNET_URL, DEX_URL])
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
