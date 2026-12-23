"""官网首屏的 DeepSeek 桌宠演示：图集资源与页面控件的结构断言。"""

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
