"""官网首屏 DeepSeek 桌宠演示与 Pet Hub 图库推广的结构断言。"""

from __future__ import annotations

import json
import re
from pathlib import Path

from PySide6.QtGui import QImageReader

from pet.animations import CELL_HEIGHT, CELL_WIDTH, COLUMNS, ROWS_V1, V1_SPECS

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
HTML = DOCS / "index.html"
I18N_JS = DOCS / "i18n.js"
PET_DIR = DOCS / "pets" / "deepseek"

#: 首屏 8 个可点动作（不含 idle），顺序与图集行号一致
HERO_ACTIONS = tuple(spec.name for spec in V1_SPECS if spec.name != "idle")

#: 官网设置页截图对应的六个 tab 与五种语言
SETTINGS_SHOT_TABS = ("pets", "leaderboard", "market", "basic", "interaction", "info")
SETTINGS_SHOT_LANGS = ("zh_CN", "zh_TW", "en", "ja", "es")


def _html() -> str:
    return HTML.read_text(encoding="utf-8")


def test_hero_pet_widget_has_canvas_and_eight_states():
    html = _html()
    assert 'id="pet-canvas"' in html
    assert "pets/deepseek/spritesheet.webp" in html
    actions = re.findall(r'data-pet-action="([^"]+)"', html)
    assert actions == ["auto", *HERO_ACTIONS]
    assert len(HERO_ACTIONS) == 8
    assert 'data-i18n="hero.pet.cap"' in html


def test_hero_pet_sheet_is_deepseek_v1_and_manifest_is_valid():
    assert (PET_DIR / "spritesheet.webp").is_file()
    manifest = json.loads((PET_DIR / "pet.json").read_text(encoding="utf-8"))
    assert manifest["id"] == "deepseek"
    assert manifest["spritesheetPath"] == "spritesheet.webp"
    size = QImageReader(str(PET_DIR / "spritesheet.webp")).size()
    assert size.width() == COLUMNS * CELL_WIDTH
    assert size.height() == ROWS_V1 * CELL_HEIGHT


def test_hero_pet_i18n_keys_exist_in_all_four_translations():
    html = _html()
    js = I18N_JS.read_text(encoding="utf-8")
    keys = set(re.findall(r'data-i18n(?:-title|-alt|-aria)?="(hero\.pet\.[^"]+)"', html))
    for spec in V1_SPECS:
        keys.add(f"hero.pet.{spec.name}")
    keys.update({"hero.pet.auto.status", "hero.pet.playing"})
    assert len(keys) >= 15
    for key in sorted(keys):
        assert js.count(f"'{key}':") == 4, f"{key} 缺少译文"


def test_pet_hub_promo_is_prominent_on_site_and_in_all_readmes():
    html = _html()
    hub = "https://pet-hub.bluefrog.vip/"
    assert html.count(f'href="{hub}"') >= 2
    assert 'class="hub-banner"' in html
    assert html.index("hub-banner") < html.index('id="features"')
    assert 'href="https://pet-hub.bluefrog.vip/"' in html[html.index('<header'):html.index('</header>')]

    js = I18N_JS.read_text(encoding="utf-8")
    keys = set(re.findall(r'data-i18n(?:-html|-title|-alt|-aria)?="(hub\.[^"]+)"', html))
    assert keys == {"hub.kicker", "hub.body", "hub.cta"}
    for key in sorted(keys):
        assert js.count(f"'{key}':") == 4, f"{key} 缺少译文"

    for name in ("README.md", "README.zh-CN.md", "README.zh-TW.md"):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert hub in text, name
        assert "Desktop Pet Hub" in text, name
        assert text.index(hub) < text.index("shields.io/badge/Python"), name


def test_theme_toggle_uses_two_state_sun_and_moon_icons():
    html = _html()
    css = (DOCS / "style.css").read_text(encoding="utf-8")
    js = I18N_JS.read_text(encoding="utf-8")
    start = html.index('id="theme-toggle"')
    toggle = html[start:html.index("</button>", start)]
    assert "theme-icon-sun" in toggle
    assert "theme-icon-moon" in toggle
    assert "跟随系统" not in toggle
    assert 'data-i18n="theme.' not in toggle
    assert "modes = ['auto'" not in html
    assert "theme.auto" not in html
    assert "theme.auto" not in js
    assert 'data-mode="auto"' not in css
    assert 'html:not([data-theme="light"])' not in css
    for key in ("theme.toLight", "theme.toDark"):
        assert js.count(f"'{key}':") == 4


def test_desktop_pet_skill_link_on_site_and_in_all_readmes():
    repo = "https://github.com/freewu/desktop-pet-skill"
    html = _html()
    assert html.count(f'href="{repo}"') >= 2
    assert 'data-i18n="f.skill.title"' in html
    assert 'data-i18n="f.skill.cta"' in html

    js = I18N_JS.read_text(encoding="utf-8")
    for key in ("f.skill.title", "f.skill.body", "f.skill.cta", "foot.skill"):
        assert js.count(f"'{key}':") == 4, f"{key} 缺少译文"

    for name in ("README.md", "README.zh-CN.md", "README.zh-TW.md"):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert repo in text, name


def test_settings_screenshots_follow_site_language():
    html = _html()
    links = re.findall(
        r'<a href="(images/settings-[^"]+\.png)" data-shot="([^"]+)" data-zoom>', html
    )
    assert [name for _, name in links] == list(SETTINGS_SHOT_TABS)
    for href, tab in links:
        assert href == f"images/settings-{tab}.png"

    images = DOCS / "images"
    for tab in SETTINGS_SHOT_TABS:
        default = images / f"settings-{tab}.png"
        assert default.is_file() and default.stat().st_size > 0
        for code in SETTINGS_SHOT_LANGS[1:]:
            localized = images / f"settings-{tab}-{code}.png"
            assert localized.is_file() and localized.stat().st_size > 0, localized.name
            assert localized.read_bytes() != default.read_bytes(), localized.name

    js = I18N_JS.read_text(encoding="utf-8")
    assert "data-shot" in js
    assert "images/settings-" in js
    for code in SETTINGS_SHOT_LANGS:
        assert f"'{code}'" in js
