"""窗口 / 托盘 / 设置页的交互测试（离屏运行）。"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from PySide6.QtWidgets import QLabel

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pet.animations import DEFAULT_STATE, state_label  # noqa: E402
from pet.app import PetApplication  # noqa: E402
from pet.config import AppSettings, pets_dir  # noqa: E402
from pet.package import BuiltinPackage, builtin_meta  # noqa: E402
from pet.petwindow import PetWindow  # noqa: E402
from pet.settingsdialog import PET_ROLE, SettingsDialog  # noqa: E402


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


def test_window_tooltip_shows_pet_name_only(qapp):
    window = PetWindow(160)
    package = BuiltinPackage(builtin_meta())
    window.set_package(package)
    assert window.toolTip() == package.meta.name
    window.retranslate()
    assert window.toolTip() == package.meta.name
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


def test_settings_checkboxes_default_checked(controller):
    """设置页里所有 checkbox 选项默认都选上。"""
    from PySide6.QtWidgets import QCheckBox

    dialog = SettingsDialog(controller.library, controller.settings)
    boxes = dialog.findChildren(QCheckBox)
    assert len(boxes) >= 8
    assert all(box.isChecked() for box in boxes), [
        b.text() for b in boxes if not b.isChecked()
    ]
    dialog.close()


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


def _make_pet_dir(
    folder: Path, pet_id: str, blank: bool = False, color: str = "#ff8800"
) -> Path:
    """造一只宠物目录；blank=True 时精灵图全透明。"""
    import json

    from PySide6.QtGui import QColor, QImage

    from pet.animations import CELL_HEIGHT, CELL_WIDTH, COLUMNS

    folder.mkdir(parents=True, exist_ok=True)
    image = QImage(CELL_WIDTH * COLUMNS, CELL_HEIGHT * 9, QImage.Format.Format_ARGB32)
    image.fill(QColor(0, 0, 0, 0) if blank else QColor(color))
    assert image.save(str(folder / "spritesheet.png"))
    (folder / "pet.json").write_text(
        json.dumps({"id": pet_id, "displayName": pet_id}), encoding="utf-8"
    )
    return folder


def test_switch_pet_keeps_window_on_screen(controller, tmp_path):
    """切换宠物后，宠物窗口必须仍然可见、在屏幕内并画着新宠物。"""
    entry = controller.library.import_folder(_make_pet_dir(tmp_path / "other", "other-pet"), pets_dir())

    assert controller.switch_pet(entry.id) is True
    assert controller.current_pet_id == entry.id
    assert controller.window.isVisible()
    assert controller.window.pixmap_valid()
    screen = controller.window.screen()
    if screen is not None:
        assert screen.availableGeometry().intersects(controller.window.frameGeometry())


def test_switch_to_blank_pet_keeps_current(controller, tmp_path):
    """图集全透明的宠物不能把桌面上的宠物“换没了”。"""
    source = _make_pet_dir(tmp_path / "ghost", "ghost", blank=True)
    controller.library.import_folder(source, pets_dir())
    before = controller.current_pet_id

    assert controller.switch_pet("ghost") is False
    assert controller.current_pet_id == before
    assert controller.window.isVisible()
    assert controller.window.pixmap_valid()


def test_switch_to_broken_pet_keeps_current(controller, tmp_path):
    """精灵图无法解码时同样保留当前宠物。"""
    folder = tmp_path / "broken"
    folder.mkdir()
    (folder / "spritesheet.png").write_text("not an image", encoding="utf-8")
    (folder / "pet.json").write_text('{"id": "broken"}', encoding="utf-8")
    controller.library.import_folder(folder, pets_dir())
    before = controller.current_pet_id

    assert controller.switch_pet("broken") is False
    assert controller.current_pet_id == before
    assert controller.window.isVisible()
    assert controller.window.pixmap_valid()


def test_switch_pet_keeps_user_hidden_state(controller, tmp_path):
    """用户主动隐藏宠物后切换宠物，不应该把窗口强行弹出来。"""
    entry = controller.library.import_folder(_make_pet_dir(tmp_path / "other", "other-pet"), pets_dir())
    controller.toggle_pet_visibility()
    assert not controller.window.isVisible()

    assert controller.switch_pet(entry.id) is True
    assert not controller.window.isVisible()

    controller.toggle_pet_visibility()
    assert controller.window.isVisible()


def test_size_slider_applies_live_and_survives_close(controller):
    controller.open_settings()
    dialog = controller._dialog
    dialog.size_slider.setValue(300)
    assert controller.window.pet_height() == 300
    assert controller.settings.pet_height == 300  # 改完立刻写配置
    assert AppSettings.load().pet_height == 300
    dialog.close()
    assert controller.window.pet_height() == 300


def test_size_slider_accept_keeps_size(controller):
    controller.open_settings()
    dialog = controller._dialog
    dialog.size_slider.setValue(220)
    assert controller.window.pet_height() == 220
    assert AppSettings.load().pet_height == 220
    dialog.close()
    assert controller.window.pet_height() == 220


def test_size_step_buttons_fine_tune_live(controller):
    from pet.settingsdialog import SIZE_STEP

    assert SIZE_STEP == 1  # 一次只走 1 px

    controller.open_settings()
    dialog = controller._dialog
    dialog.size_slider.setValue(168)

    dialog.size_plus.click()
    assert dialog.size_slider.value() == 168 + SIZE_STEP
    assert controller.window.pet_height() == 168 + SIZE_STEP  # 仍然实时预览

    dialog.size_minus.click()
    dialog.size_minus.click()
    assert dialog.size_slider.value() == 168 - SIZE_STEP
    assert dialog.size_value.text() == f"{168 - SIZE_STEP} px"
    assert controller.settings.pet_height == 168 - SIZE_STEP
    assert AppSettings.load().pet_height == 168 - SIZE_STEP


def test_size_step_buttons_stop_at_bounds(controller):
    from pet.config import MAX_PET_HEIGHT, MIN_PET_HEIGHT

    controller.open_settings()
    dialog = controller._dialog

    dialog.size_slider.setValue(MAX_PET_HEIGHT)
    assert not dialog.size_plus.isEnabled()
    assert dialog.size_minus.isEnabled()

    dialog.size_slider.setValue(MIN_PET_HEIGHT)
    assert not dialog.size_minus.isEnabled()
    assert dialog.size_plus.isEnabled()


def test_settings_split_into_tabs(controller):
    from PySide6.QtWidgets import QPushButton

    controller.open_settings()
    dialog = controller._dialog

    assert [dialog.tabs.tabText(i) for i in range(dialog.tabs.count())] == [
        "宠物",
        "排行榜",
        "市场",
        "基本",
        "交互",
        "信息",
    ]
    # 宠物：列表 + 预览 + 导入导出 + 列表操作（打开目录）
    for widget in (
        dialog.list_widget,
        dialog.import_button,
        dialog.export_button,
        dialog.open_folder_button,
        dialog.preview,
        dialog.name_edit,
        dialog.desc_edit,
    ):
        assert dialog.pets_page.isAncestorOf(widget), widget
    # 基本：大小与其余开关都在这里（窗口置顶仍属于行为）
    for widget in (
        dialog.size_slider,
        dialog.size_minus,
        dialog.size_plus,
        dialog.top_check,
        dialog.wander_check,
        dialog.through_check,
        dialog.autostart_check,
    ):
        assert dialog.basic_page.isAncestorOf(widget), widget
    # 窗口置顶属于「基本」页，不在「宠物」页
    assert not dialog.pets_page.isAncestorOf(dialog.top_check)
    # 信息页只有说明与按钮
    buttons = [b.text() for b in dialog.info_page.findChildren(QPushButton)]
    assert "项目主页" in buttons and "反馈问题…" in buttons


def test_market_tab_lists_supported_sites(controller):
    from pet.importers import market_sites

    controller.open_settings()
    dialog = controller._dialog

    sites = market_sites()
    assert len(sites) == 8
    assert len(dialog.site_cards) == len(sites)
    for card, source in zip(dialog.site_cards, sites):
        assert card.title_label.text() == source.market_title()
        assert card.host_label.text() == source.market_host()
        assert card.url == source.market_home()
        assert card.blurb_label.text() == source.blurb
        # 图标不是空的（本地画的字母徽标）
        assert not card.icon_label.pixmap().isNull()

    hosts = {card.host_label.text() for card in dialog.site_cards}
    assert hosts == {
        "petscodex.com",
        "codex-pets.net",
        "codexpets.org",
        "codexpets.net",
        "codex-pets.org",
        "codexpets.app",
        "codingpets.com",
        "petdex.dev",
    }


def test_market_cards_open_site(controller):
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QDesktopServices
    from PySide6.QtTest import QTest
    from PySide6.QtCore import Qt

    controller.open_settings()
    dialog = controller._dialog

    opened: list[str] = []
    original = QDesktopServices.openUrl
    QDesktopServices.openUrl = lambda url: opened.append(url.toString()) or True
    try:
        for card in dialog.site_cards:
            QTest.mouseClick(card, Qt.MouseButton.LeftButton)
    finally:
        QDesktopServices.openUrl = original

    assert opened == [card.url for card in dialog.site_cards]


def test_market_tab_can_start_link_import(controller):
    controller.open_settings()
    dialog = controller._dialog
    from PySide6.QtWidgets import QPushButton

    buttons = [b.text() for b in dialog.market_page.findChildren(QPushButton)]
    assert "从链接导入…" in buttons


def test_info_tab_lists_project_author_and_issue(controller):
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QDesktopServices
    from PySide6.QtWidgets import QLabel

    from pet import AUTHOR, ISSUES_URL, LICENSE_NAME, PROJECT_URL

    controller.open_settings()
    dialog = controller._dialog
    texts = [label.text() for label in dialog.info_page.findChildren(QLabel)]
    joined = "\n".join(texts)

    assert PROJECT_URL in joined
    assert ISSUES_URL in joined
    assert AUTHOR in joined
    assert LICENSE_NAME in joined

    opened: list[QUrl] = []
    monkeypatched = QDesktopServices.openUrl
    QDesktopServices.openUrl = lambda url: opened.append(url) or True
    try:
        from PySide6.QtWidgets import QPushButton

        issue = next(
            b for b in dialog.info_page.findChildren(QPushButton)
            if b.text() == "反馈问题…"
        )
        issue.click()
    finally:
        QDesktopServices.openUrl = monkeypatched
    assert [url.toString() for url in opened] == [ISSUES_URL]


def test_version_shown_in_settings_and_tray(controller):
    from pet import __version__

    controller.open_settings()
    label = controller._dialog.findChild(
        type(controller._dialog.size_value), "version"
    )
    assert label is not None
    assert label.text() == f"桌面宠物 v{__version__}"

    assert controller.tray._tray.toolTip().endswith(f"v{__version__}")
    texts = [action.text() for action in controller.tray._menu.actions()]
    assert f"桌面宠物 v{__version__}" in texts


def test_state_label_maps_known_states():
    from pet.animations import state_label

    assert state_label("waving") == "挥手"
    assert state_label("look-b") == "注视（右半圈）"
    assert state_label("some-new-state") == "some-new-state"


def test_state_colors_are_distinct():
    from pet.animations import STATE_COLORS, state_color

    colors = [state_color(name) for name in STATE_COLORS]
    assert len(set(colors)) == len(colors)  # 每个状态一个颜色
    assert state_color("waving") == STATE_COLORS["waving"]
    # 未知状态也要给颜色，且稳定
    assert state_color("brand-new-state") == state_color("brand-new-state")


def test_settings_preview_tags_switch_states(controller):
    """右侧预览可以点状态标签切换查看不同的动画。"""
    from pet.animations import state_color, state_label

    controller.open_settings()
    dialog = controller._dialog
    package = dialog._current_package
    assert package is not None

    assert list(dialog.state_tags) == package.state_names
    assert dialog.preview.state == DEFAULT_STATE
    assert dialog.state_tags[DEFAULT_STATE].isChecked()

    other = package.state_names[3] if len(package.state_names) > 3 else package.state_names[-1]
    dialog.state_tags[other].click()

    assert dialog.preview.state == other
    checked = [name for name, button in dialog.state_tags.items() if button.isChecked()]
    assert checked == [other]  # 标签是单选
    # 标签显示中文名，选中项用该状态自己的颜色高亮
    assert dialog.state_tags[other].text() == state_label(other)
    assert state_color(other) in dialog.state_tags[other].styleSheet()
    assert "font-weight: 600" in dialog.state_tags[other].styleSheet()
    assert "font-weight: 600" not in dialog.state_tags[DEFAULT_STATE].styleSheet()


def test_settings_preview_resets_state_when_switching_pet(controller, tmp_path):
    entry = controller.library.import_folder(_make_pet_dir(tmp_path / "other", "other-pet"), pets_dir())
    controller.open_settings()
    dialog = controller._dialog
    dialog.state_tags[dialog._current_package.state_names[-1]].click()
    assert dialog.preview.state != DEFAULT_STATE

    for row in range(dialog.list_widget.count()):
        if dialog.list_widget.item(row).data(PET_ROLE) == entry.id:
            dialog.list_widget.setCurrentRow(row)
            break

    assert dialog.preview.state == DEFAULT_STATE
    assert dialog.state_tags[DEFAULT_STATE].isChecked()


def test_settings_preview_has_no_tags_for_broken_pet(controller, tmp_path):
    folder = tmp_path / "broken-combo"
    folder.mkdir()
    (folder / "spritesheet.png").write_text("not an image", encoding="utf-8")
    (folder / "pet.json").write_text('{"id": "broken-combo"}', encoding="utf-8")
    controller.library.import_folder(folder, pets_dir())

    controller.open_settings()
    dialog = controller._dialog
    for row in range(dialog.list_widget.count()):
        if dialog.list_widget.item(row).data(PET_ROLE) == "broken-combo":
            dialog.list_widget.setCurrentRow(row)
            break

    assert dialog._current_package is None
    assert dialog.state_tags == {}


def _png_bytes(color: str, size: int = 32) -> bytes:
    """纯色 PNG（favicon 用，中心像素颜色等于 color）。"""
    from PySide6.QtCore import QBuffer, QIODevice
    from PySide6.QtGui import QColor, QImage

    image = QImage(size, size, QImage.Format.Format_ARGB32)
    image.fill(QColor(color))
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    return bytes(buffer.data())


def _center_color(card):
    from PySide6.QtGui import QColor

    pixmap = card.icon_label.pixmap()
    center = pixmap.toImage().pixelColor(pixmap.width() // 2, pixmap.height() // 2)
    return QColor(center).name()


def test_market_uses_favicon_from_cache(controller):
    from pet.favicons import save_icon

    save_icon("https://petdex.dev", _png_bytes("#f59e0b"), ".png")

    controller.open_settings()
    dialog = controller._dialog
    card = next(c for c in dialog.site_cards if c.url == "https://petdex.dev")
    # 缓存命中：直接就是缓存里那张图的颜色，不是占位字母徽标的底色
    assert _center_color(card) == "#f59e0b"


def test_market_fetches_favicon_when_cache_missing(controller, monkeypatch):
    from pet import favicons

    icon = _png_bytes("#22c55e")
    home_html = b'<html><head><link rel="icon" href="/static/icon.png"></head></html>'
    calls: list[str] = []

    def fake_fetch(url, *, timeout=0, max_bytes=0):
        calls.append(url)
        if url.endswith("/static/icon.png"):
            return icon, "image/png"
        if url == "https://codexpets.org":
            return home_html, "text/html"
        raise AssertionError(f"不该请求 {url}")

    monkeypatch.delenv(favicons.OFFLINE_ENV, raising=False)
    monkeypatch.setattr(favicons, "fetch_bytes", fake_fetch)

    controller.open_settings()
    dialog = controller._dialog
    for worker in list(dialog._favicon_workers):
        worker.wait(5_000)
    from PySide6.QtWidgets import QApplication

    QApplication.processEvents()

    card = next(c for c in dialog.site_cards if c.url == "https://codexpets.org")
    assert _center_color(card) == "#22c55e"
    # 抓过一次后写进缓存，下次不再联网
    assert (favicons.favicon_dir() / "codexpets.org.png").is_file()

    def forbid(url, **_kwargs):
        raise AssertionError("不应该再联网")

    monkeypatch.setattr(favicons, "fetch_bytes", forbid)
    assert favicons.fetch_icon("https://codexpets.org") is not None


def _quick_pet(tmp_path, pet_id: str):
    from pet.package import CELL_HEIGHT, CELL_WIDTH, COLUMNS

    from PySide6.QtCore import QBuffer, QIODevice, Qt
    from PySide6.QtGui import QColor, QImage, QPainter

    folder = tmp_path / "src" / pet_id
    folder.mkdir(parents=True)
    image = QImage(
        CELL_WIDTH * COLUMNS, CELL_HEIGHT * 9, QImage.Format.Format_ARGB32
    )
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.fillRect(20, 20, 60, 60, QColor("#3d7cf4"))
    painter.end()
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    (folder / "spritesheet.png").write_bytes(bytes(buffer.data()))
    (folder / "pet.json").write_text(f'{{"id": "{pet_id}", "displayName": "{pet_id}"}}', encoding="utf-8")
    return folder


def test_import_marks_new_pet_as_current(controller, monkeypatch, tmp_path):
    from pet import settingsdialog as module
    from pet.config import AppSettings
    from pet.petzip import pack_pet

    controller.open_settings()
    dialog = controller._dialog
    before = controller.current_pet_id

    archive = pack_pet(_quick_pet(tmp_path, "brand-new"), tmp_path / "brand-new.zip")
    monkeypatch.setattr(
        module.QFileDialog, "getOpenFileName", lambda *a, **k: (str(archive), "")
    )
    monkeypatch.setattr(module.QMessageBox, "information", lambda *a, **k: None)

    dialog._on_import_zip()

    # 列表选中它、带（当前）后缀
    assert dialog._selected_id() == "brand-new"
    current = dialog.list_widget.currentItem()
    assert current.text().endswith("（当前）")
    # 设置页里的待保存配置、桌面上的宠物、持久化配置都是它
    assert dialog._settings.pet_id == "brand-new"
    assert controller.current_pet_id == "brand-new" != before
    assert AppSettings.load().pet_id == "brand-new"
    assert dialog.name_edit.text() == "brand-new"


def test_import_existing_pet_also_becomes_current(controller, monkeypatch, tmp_path):
    from pet import settingsdialog as module
    from pet.petzip import pack_pet

    folder = _quick_pet(tmp_path, "again")
    archive = pack_pet(folder, tmp_path / "again.zip")

    controller.open_settings()
    dialog = controller._dialog
    monkeypatch.setattr(
        module.QFileDialog, "getOpenFileName", lambda *a, **k: (str(archive), "")
    )
    messages: list[str] = []
    monkeypatch.setattr(module.QMessageBox, "information", lambda *a, **k: messages.append(a[1]))

    dialog._on_import_zip()
    dialog._on_import_zip()  # 第二次：已存在，仍然标成当前

    assert messages[-1] == "已经在库里了"
    assert dialog._selected_id() == "again"
    assert controller.current_pet_id == "again"


def _free_port() -> int:
    import socket

    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


def test_interaction_tab_has_port_token_and_dwell(controller):
    controller.open_settings()
    dialog = controller._dialog

    assert dialog.tabs.tabText(dialog.tabs.indexOf(dialog.interaction_page)) == "交互"
    assert dialog.bridge_port.value() >= 1024
    assert dialog.bubble_seconds.value() >= 2
    # 默认就开启本地接口，端口 / token 控件可用
    assert dialog.bridge_check.isChecked() is True
    assert dialog.bridge_port.isEnabled() is True
    # 命令提示里带端口和 token 占位
    assert "127.0.0.1" in dialog.bridge_hint.text()
    assert "/say" in dialog.bridge_hint.text()


def test_interaction_tab_generates_token_when_enabled(controller):
    controller.open_settings()
    dialog = controller._dialog

    dialog.bridge_check.setChecked(True)
    token = dialog.bridge_token.text()
    assert len(token) == 32
    assert dialog.bridge_port.isEnabled() is True
    assert token in dialog.bridge_hint.text()

    # 再点一次「随机生成」会换一个
    dialog._generate_token()
    assert dialog.bridge_token.text() != token


def test_interaction_settings_roundtrip(controller):
    controller.open_settings()
    dialog = controller._dialog

    dialog.bridge_check.setChecked(True)
    dialog.bridge_port.setValue(9527)
    dialog.bridge_token.setText("abc123")
    dialog.bubble_seconds.setValue(9)

    settings = dialog.result_settings()
    assert settings.bridge_port == 9527
    assert settings.bridge_token == "abc123"
    assert settings.bubble_seconds == 9

    # 关掉接口后端口回到 0（不监听），其余设置保留
    dialog.bridge_check.setChecked(False)
    settings = dialog.result_settings()
    assert settings.bridge_port == 0
    assert settings.bubble_seconds == 9


def test_message_queue_setting_roundtrip(controller):
    controller.open_settings()
    dialog = controller._dialog

    assert dialog.message_queue_check.isChecked() is True
    dialog.message_queue_check.setChecked(False)
    assert dialog.result_settings().message_queue is False
    assert controller.settings.message_queue is False
    assert AppSettings.load().message_queue is False

    settings = AppSettings.load()
    settings.message_queue = False
    settings.save()
    assert AppSettings.load().message_queue is False


def test_bubble_sound_setting_roundtrip(controller):
    from pet.config import BUBBLE_SOUND_DEFAULT, BUBBLE_SOUND_OFF

    controller.open_settings()
    dialog = controller._dialog
    combo = dialog.bubble_sound_combo

    assert combo.currentData() == BUBBLE_SOUND_DEFAULT
    assert [combo.itemData(i) for i in range(combo.count())] == [
        BUBBLE_SOUND_OFF,
        "chime",
        "alert",
        "success",
        "beep",
        "wind_chime",
        "bell",
        "phone",
        "pop",
        "marimba",
    ]
    combo.setCurrentIndex(combo.findData(BUBBLE_SOUND_OFF))
    assert dialog.result_settings().bubble_sound == BUBBLE_SOUND_OFF
    assert controller.settings.bubble_sound == BUBBLE_SOUND_OFF
    assert AppSettings.load().bubble_sound == BUBBLE_SOUND_OFF

    combo.setCurrentIndex(combo.findData("alert"))
    assert dialog.result_settings().bubble_sound == "alert"
    assert controller.settings.bubble_sound == "alert"
    assert AppSettings.load().bubble_sound == "alert"

    settings = AppSettings.load()
    settings.bubble_sound = BUBBLE_SOUND_OFF
    settings.save()
    assert AppSettings.load().bubble_sound == BUBBLE_SOUND_OFF


def test_bubble_sound_plays_when_bubble_shows(controller, monkeypatch):
    import pet.app as app_module

    calls = []
    monkeypatch.setattr(
        app_module,
        "play_notification_sound",
        lambda choice=None: calls.append(choice) or True,
    )
    controller.settings.message_queue = False
    controller.settings.bubble_sound = "chime"

    controller._on_bridge_message("叮咚", 2)
    assert calls == ["chime"]

    # 宠物被隐藏时消息被忽略，也不该响
    controller.window.hide()
    controller._on_bridge_message("隐藏", 2)
    assert calls == ["chime"]
    controller.window.show()

    # 选「不播放」后不再响
    controller.settings.bubble_sound = "off"
    controller._on_bridge_message("静音", 2)
    assert calls == ["chime"]

    # 预览气泡也按当前选中的音色响
    controller.settings.bubble_sound = "alert"
    controller._on_bubble_preview("预览")
    assert calls == ["chime", "alert"]
    controller.bubble.hide_now()


def test_bubble_sound_plays_per_queued_message(controller, monkeypatch):
    import pet.app as app_module

    calls = []
    monkeypatch.setattr(
        app_module,
        "play_notification_sound",
        lambda choice=None: calls.append(choice) or True,
    )
    controller.settings.message_queue = True
    controller.settings.bubble_sound = "chime"

    controller._on_bridge_message("第一条", 2)
    controller._on_bridge_message("第二条", 2)
    # 第二条还在队列里，等它真正展示时才响
    assert calls == ["chime"]
    controller._on_queue_timer()
    assert controller.bubble.text == "第二条"
    assert calls == ["chime", "chime"]
    controller.bubble.hide_now()


def test_message_queue_shows_messages_one_by_one(controller):
    from pet.app import QUEUE_GAP_MS

    controller.settings.message_queue = True
    controller._on_bridge_message("第一条", 2)
    assert controller.bubble.isVisible()
    assert controller.bubble.text == "第一条"
    assert controller._queue_busy is True
    assert controller._queue_timer.isActive()
    assert controller._queue_timer.interval() == 2000 + QUEUE_GAP_MS

    controller._on_bridge_message("第二条", 2)
    controller._on_bridge_message("第三条", 2)
    # 当前这条没结束前，后面的先排队，不覆盖
    assert controller.bubble.text == "第一条"
    assert len(controller._message_queue) == 2

    controller._queue_timer.stop()
    controller._on_queue_timer()
    assert controller.bubble.text == "第二条"
    assert len(controller._message_queue) == 1

    controller._queue_timer.stop()
    controller._on_queue_timer()
    assert controller.bubble.text == "第三条"
    assert len(controller._message_queue) == 0

    controller._queue_timer.stop()
    controller._on_queue_timer()
    assert controller._queue_busy is False


def test_message_queue_disabled_shows_immediately(controller):
    controller.settings.message_queue = False
    controller._on_bridge_message("第一条", 2)
    controller._on_bridge_message("第二条", 2)
    assert controller.bubble.text == "第二条"
    assert len(controller._message_queue) == 0
    assert controller._queue_busy is False


def test_message_queue_cleared_when_disabled_or_hidden(controller):
    controller.settings.message_queue = True
    controller._on_bridge_message("第一条", 2)
    controller._on_bridge_message("第二条", 2)
    assert len(controller._message_queue) == 1

    # 设置页关掉消息队列：待播的旧消息丢掉，不会过一会儿突然冒出来
    new_settings = controller.settings.copy()
    new_settings.message_queue = False
    controller.apply_settings(new_settings)
    assert len(controller._message_queue) == 0
    assert controller._queue_busy is False
    assert not controller._queue_timer.isActive()

    # 宠物隐藏时队列也清空
    controller.settings.message_queue = True
    controller._on_bridge_message("第三条", 2)
    controller._on_bridge_message("第四条", 2)
    controller._on_window_hidden()
    assert len(controller._message_queue) == 0
    assert controller._queue_busy is False
    assert not controller._queue_timer.isActive()


def test_preview_button_shows_bubble(controller):
    controller.open_settings()
    dialog = controller._dialog

    dialog.bubble_seconds.setValue(7)
    dialog._on_preview_bubble()
    assert controller.bubble.isVisible()
    assert "7 秒" in controller.bubble.text
    controller.bubble.hide_now()


def test_bridge_message_shows_bubble_above_pet(controller, qapp):
    import json
    import urllib.request

    from pet.config import AppSettings

    port = _free_port()
    settings = AppSettings.load()
    settings.bridge_port = port
    settings.bridge_token = "tok"
    settings.bubble_seconds = 5
    controller.settings = settings
    controller._sync_bridge()
    try:
        assert controller._bridge is not None and controller._bridge.running
        request = urllib.request.Request(
            f"http://127.0.0.1:{port}/say",
            data=json.dumps({"text": "构建完成 ✅", "seconds": 4}).encode("utf-8"),
            method="POST",
            headers={"X-Access-Token": "tok"},
        )
        assert urllib.request.urlopen(request, timeout=5).status == 200
        for _ in range(50):
            qapp.processEvents()
            if controller.bubble.isVisible():
                break
            qapp.processEvents()
            import time

            time.sleep(0.02)
        assert controller.bubble.isVisible()
        assert controller.bubble.text == "构建完成 ✅"
        geometry, pet = controller.bubble.geometry(), controller.window.frameGeometry()
        from pet.bubble import SHADOW

        assert geometry.bottom() <= pet.top() + SHADOW + 6
    finally:
        controller._stop_bridge()
        controller.bubble.hide_now()


def test_bridge_link_message_shows_link_text_and_color(controller, qapp):
    """接口的 link_text / link_color 一路传到气泡：链接行显示文字且用指定颜色。"""
    import json
    import time
    import urllib.request

    from pet.config import AppSettings

    port = _free_port()
    settings = AppSettings.load()
    settings.bridge_port = port
    settings.bridge_token = "tok"
    controller.settings = settings
    controller._sync_bridge()
    try:
        request = urllib.request.Request(
            f"http://127.0.0.1:{port}/say",
            data=json.dumps(
                {
                    "type": "link",
                    "text": "构建 #42 失败了",
                    "url": "https://ci.example.com/42",
                    "link_text": "查看日志",
                    "link_color": "#ff0000",
                }
            ).encode("utf-8"),
            method="POST",
            headers={"X-Access-Token": "tok"},
        )
        assert urllib.request.urlopen(request, timeout=5).status == 200
        for _ in range(50):
            qapp.processEvents()
            if controller.bubble.isVisible():
                break
            qapp.processEvents()
            time.sleep(0.02)
        assert controller.bubble.isVisible()
        assert controller.bubble.text == "构建 #42 失败了"
        assert controller.bubble.link == "https://ci.example.com/42"
        assert controller.bubble.link_text == "查看日志"
        assert controller.bubble.link_color == "#FF0000"
    finally:
        controller._stop_bridge()
        controller.bubble.hide_now()


def test_bridge_port_conflict_is_reported(controller, qapp):
    import socket

    from pet.config import AppSettings

    blocker = socket.socket()
    blocker.bind(("127.0.0.1", 0))
    blocker.listen(1)
    port = blocker.getsockname()[1]
    try:
        settings = AppSettings.load()
        settings.bridge_port = port
        controller.settings = settings
        controller._sync_bridge()
        assert controller._bridge is None
        assert controller._bridge_status.startswith("error:")
        # 设置页里看到的是翻译过的提示，而不是状态字符串
        from pet.i18n import tr

        controller.open_settings()
        dialog = controller._dialog
        assert dialog.bridge_state.text().startswith(tr("启动失败：").split("{")[0])
    finally:
        blocker.close()
        controller._stop_bridge()


def test_bubble_follows_pet_window(controller, qapp):
    controller.window.move(120, 200)
    controller._on_bubble_preview("跟着我走")
    first = controller.bubble.geometry().topLeft()
    controller.window.move(controller.window.x() + 80, controller.window.y())
    # 窗口每移动一次（拖拽 / 散步的每一步）都会发 moved，气泡据此重新摆放
    qapp.processEvents()
    moved = controller.bubble.geometry().topLeft()
    assert moved != first
    assert moved.x() - first.x() == 80
    controller.bubble.hide_now()


def test_interaction_tab_has_bubble_style_controls(controller):
    from pet.config import DEFAULT_BUBBLE_BG, DEFAULT_BUBBLE_OPACITY

    controller.open_settings()
    dialog = controller._dialog

    assert dialog.bubble_color.property("color") == DEFAULT_BUBBLE_BG
    assert dialog.bubble_opacity.value() == DEFAULT_BUBBLE_OPACITY

    dialog.bubble_opacity.setValue(55)
    settings = dialog.result_settings()
    assert settings.bubble_opacity == 55
    assert settings.bubble_bg == DEFAULT_BUBBLE_BG

    dialog._paint_bubble_color("#1e90ff")
    settings = dialog.result_settings()
    assert settings.bubble_bg == "#1E90FF"


def test_bubble_style_is_live_and_saved(controller):
    controller.open_settings()
    dialog = controller._dialog

    dialog._paint_bubble_color("#123456")
    dialog._preview_style()
    dialog.bubble_opacity.setValue(40)
    # 立刻作用在气泡上，同时写进配置
    assert controller.bubble.background == "#123456"
    assert controller.bubble.opacity_percent == 40
    assert controller.settings.bubble_bg == "#123456"
    assert controller.settings.bubble_opacity == 40
    assert AppSettings.load().bubble_bg == "#123456"
    assert AppSettings.load().bubble_opacity == 40

    # 直接关闭也保留（没有取消回滚）
    dialog.close()
    assert controller.bubble.background == "#123456"
    assert controller.bubble.opacity_percent == 40


def test_bubble_follows_pet_while_walking(controller, qapp):
    """散步时窗口每走一步都发 moved，气泡要一路跟着（不能停在原地）。"""
    from PySide6.QtCore import QRect

    controller.window.show()
    controller.window.move(200, 200)
    qapp.processEvents()
    controller.bubble.show_message("散步中", 10, QRect(200, 200, 168, 168))
    start = controller.bubble.geometry().topLeft()

    for _ in range(8):
        controller.window._walk_direction = 1
        controller.window._walk_remaining = 10
        controller.window._walk_step()
        qapp.processEvents()
        # 每一步都要跟住：气泡中心与宠物中心保持一致
        assert (
            abs(
                controller.bubble.geometry().center().x()
                - controller.window.frameGeometry().center().x()
            )
            <= 2
        )

    assert controller.bubble.geometry().topLeft().x() > start.x()
    controller.bubble.hide_now()


def _bridge_on(controller, port):
    from pet.config import AppSettings

    settings = AppSettings.load()
    settings.bridge_port = port
    settings.bridge_token = "tok"
    settings.bubble_seconds = 5
    controller.settings = settings
    controller._sync_bridge()
    assert controller._bridge is not None and controller._bridge.running


def _post_bridge(port, payload, path="/say", token="tok"):
    import json
    import urllib.request

    request = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}",
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={"X-Access-Token": token, "Content-Type": "application/json"},
    )
    return urllib.request.urlopen(request, timeout=5)


def _pump(qapp, seconds=0.4):
    import time

    end = time.time() + seconds
    while time.time() < end:
        qapp.processEvents()
        time.sleep(0.01)


def test_bridge_action_makes_pet_perform(controller, qapp):
    port = _free_port()
    _bridge_on(controller, port)
    try:
        controller.window.show()
        _pump(qapp, 0.1)
        assert _post_bridge(port, {"action": "jumping"}, path="/action").status == 200
        _pump(qapp)
        assert controller.window.state == "jumping"
    finally:
        controller._stop_bridge()


def test_bridge_action_unknown_is_rejected(controller, qapp):
    import urllib.error

    port = _free_port()
    _bridge_on(controller, port)
    try:
        with pytest.raises(urllib.error.HTTPError) as excinfo:
            _post_bridge(port, {"action": "dancing"}, path="/action")
        assert excinfo.value.code == 400
        assert controller.window.state != "dancing"
    finally:
        controller._stop_bridge()


def test_bridge_say_can_override_bubble_style(controller, qapp):
    from pet.config import DEFAULT_BUBBLE_BG

    port = _free_port()
    _bridge_on(controller, port)
    # 这里测的是「下一条直接显示并回到默认样式」，所以关掉消息队列
    controller.settings.message_queue = False
    try:
        controller.window.show()
        _pump(qapp, 0.1)
        _post_bridge(port, {"text": "蓝色气泡", "color": "#1E90FF", "opacity": 55})
        _pump(qapp, 0.6)
        assert controller.bubble.isVisible()
        assert controller.bubble.background == "#1E90FF"
        assert controller.bubble.opacity_percent == 55
        # 配置里的默认样式没被改掉
        assert controller.settings.bubble_bg == DEFAULT_BUBBLE_BG

        _post_bridge(port, {"text": "默认气泡"})
        _pump(qapp, 0.6)
        assert controller.bubble.background == DEFAULT_BUBBLE_BG
    finally:
        controller._stop_bridge()
        controller.bubble.hide_now()


# -- 交互 tab：「动作」下拉 + curl 示例 ---------------------------------
def test_interaction_tab_has_action_picker(controller):
    """动作下拉只列当前宠物图集里有的动作，并给出一条 /action 的 curl。"""
    controller.open_settings()
    dialog = controller._dialog

    names = list(dialog._current_package.state_names)
    items = [dialog.action_combo.itemData(row) for row in range(dialog.action_combo.count())]
    assert items == names
    # 显示成「中文名（状态名）」
    assert dialog.action_combo.itemText(0) == f"{state_label(names[0])}（{names[0]}）"
    assert dialog.action_combo.currentData() == names[0]
    assert dialog.action_button.isEnabled() is True

    hint = dialog.action_hint.text()
    assert "/action" in hint and "127.0.0.1" in hint
    assert f'"action": "{names[0]}"' in hint
    # 默认就开着本地接口
    assert dialog.bridge_check.isChecked() is True


def test_action_picker_lists_only_current_pet_states(controller, tmp_path):
    """v1 宠物没有注视动作：下拉里不该出现 look-a / look-b。"""
    entry = controller.library.import_folder(
        _make_pet_dir(tmp_path / "v1pet", "v1-pet"), pets_dir()
    )
    controller.switch_pet(entry.id)
    controller.open_settings()
    dialog = controller._dialog

    items = [dialog.action_combo.itemData(row) for row in range(dialog.action_combo.count())]
    assert items == list(dialog._current_package.state_names)
    assert "look-a" not in items and "look-b" not in items


def test_action_picker_makes_desktop_pet_perform(controller):
    controller.open_settings()
    dialog = controller._dialog
    dialog.action_combo.setCurrentIndex(dialog.action_combo.findData("jumping"))
    dialog.action_loop.setChecked(False)

    dialog._on_do_action()
    assert controller.window.state == "jumping"
    # 没勾循环：播一遍就自己回待机
    assert controller.window._loop is False


def test_action_picker_loop_flag_is_passed(controller):
    controller.open_settings()
    dialog = controller._dialog
    dialog.action_combo.setCurrentIndex(dialog.action_combo.findData("running"))
    dialog.action_loop.setChecked(True)

    dialog._on_do_action()
    assert controller.window.state == "running"
    assert controller.window._loop is True


def test_action_picker_shows_hidden_pet(controller):
    """宠物被隐藏时点动作按钮，应该把它请出来，而不是什么都看不见。"""
    controller.window.hide()
    controller._hidden_by_user = True

    controller.open_settings()
    dialog = controller._dialog
    dialog.action_combo.setCurrentIndex(dialog.action_combo.findData("waving"))
    dialog._on_do_action()

    assert controller.window.isVisible() is True
    assert controller.window.state == "waving"


def test_action_curl_example_follows_selection(controller):
    """curl 里的端口 / token / 动作 / loop 都跟着当前选择变。"""
    controller.open_settings()
    dialog = controller._dialog
    dialog.bridge_check.setChecked(True)
    dialog.bridge_token.setText("tkn-123")
    dialog.bridge_port.setValue(9560)

    dialog.action_combo.setCurrentIndex(dialog.action_combo.findData("waving"))
    # 「循环」默认选上，curl 里也带 loop
    assert dialog.action_loop.isChecked() is True
    looped = dialog.action_hint.text()
    assert '"loop": true' in looped
    assert "循环" in looped

    dialog.action_loop.setChecked(False)
    hint = dialog.action_hint.text()
    assert "127.0.0.1:9560/action" in hint
    assert '"action": "waving"' in hint
    assert "X-Access-Token: tkn-123" in hint
    assert "loop" not in hint

    # /say 的示例仍然在接口那块，/action 只保留在「动作」里（不重复两条 curl）
    assert dialog.bridge_hint.text().count("curl") == 1


def test_command_select_shows_one_example_at_a_time(controller):
    """「命令」下拉选哪一条就只显示那一条，不再堆三行注释。"""
    controller.open_settings()
    dialog = controller._dialog
    combo = dialog.command_combo

    assert [combo.itemData(i) for i in range(combo.count())] == ["say", "link", "health"]
    assert combo.currentData() == "say"

    say_hint = dialog.bridge_hint.text()
    assert say_hint.count("curl") == 1
    assert "/say" in say_hint and "type" not in say_hint

    combo.setCurrentIndex(combo.findData("link"))
    link_hint = dialog.bridge_hint.text()
    assert link_hint.count("curl") == 1
    assert '"type": "link"' in link_hint and "link_text" in link_hint

    # 链接示例能直接「执行」：url 必须是合法链接，否则服务端回 400 invalid link
    import json

    from pet import settingsdialog as settings_module
    from pet.bubble import normalize_link

    tokens = settings_module.split_curl(link_hint)
    body = json.loads(tokens[tokens.index("-d") + 1])
    assert body["type"] == "link"
    assert normalize_link(body["url"]) == body["url"]
    assert normalize_link(body["url"])

    combo.setCurrentIndex(combo.findData("health"))
    health_hint = dialog.bridge_hint.text().strip()
    assert health_hint == f"curl http://127.0.0.1:{dialog.bridge_port.value()}/health"
    assert "X-Access-Token" not in health_hint

    # 端口 / token / 时长一变，选中的那条跟着变
    combo.setCurrentIndex(combo.findData("say"))
    dialog.bridge_port.setValue(9560)
    dialog.bridge_token.setText("tkn-9")
    dialog.bubble_seconds.setValue(9)
    updated = dialog.bridge_hint.text()
    assert "127.0.0.1:9560/say" in updated
    assert "X-Access-Token: tkn-9" in updated
    assert '"seconds": 9' in updated


def test_copy_curl_buttons(controller):
    """「交互」里两条 curl 都能一键复制，且跟着当前选项变。"""
    from PySide6.QtGui import QGuiApplication

    controller.open_settings()
    dialog = controller._dialog
    clipboard = QGuiApplication.clipboard()

    assert dialog.copy_command_button.text() == "复制"
    assert dialog.copy_action_button.text() == "复制"

    clipboard.clear()
    dialog.copy_command_button.click()
    assert clipboard.text() == dialog.bridge_hint.text().strip()
    assert "/say" in clipboard.text()
    assert dialog.copy_command_button.text() == "已复制"

    # 切到另一条命令再复制，复制到的是新内容
    dialog.command_combo.setCurrentIndex(dialog.command_combo.findData("health"))
    dialog.copy_command_button.click()
    assert clipboard.text() == dialog.bridge_hint.text().strip()
    assert "/health" in clipboard.text()

    dialog.action_loop.setChecked(True)
    dialog.copy_action_button.click()
    assert clipboard.text() == dialog.action_hint.text().strip()
    assert '"loop": true' in clipboard.text()
    assert dialog.copy_action_button.text() == "已复制"


def test_split_curl_skips_comment_and_handles_quotes():
    """提示里的 curl 按 shell 规则拆参数（# 注释行跳过，引号去掉）。"""
    from pet import settingsdialog

    tokens = settingsdialog.split_curl(
        "# 挥手（播一遍回待机）\n"
        "curl -X POST http://127.0.0.1:8765/action "
        '-H "X-Access-Token: t" -H "Content-Type: application/json" '
        "-d '{\"action\": \"waving\"}'"
    )
    assert tokens == [
        "curl",
        "-X",
        "POST",
        "http://127.0.0.1:8765/action",
        "-H",
        "X-Access-Token: t",
        "-H",
        "Content-Type: application/json",
        "-d",
        '{"action": "waving"}',
    ]
    assert settingsdialog.split_curl("") == []
    # 不是 curl 的命令直接拒绝，不会真的起进程
    ok, message = settingsdialog.run_curl("rm -rf /")
    assert not ok and "curl" in message


def test_run_curl_buttons(controller, monkeypatch):
    """「交互」里两条 curl 都能点「执行」运行，结果显示在提示下面。"""
    from pet import settingsdialog

    calls = []

    def fake_run_curl(text, timeout_ms=None):
        calls.append(text)
        return True, '{"ok": true}'

    monkeypatch.setattr(settingsdialog, "run_curl", fake_run_curl)

    controller.open_settings()
    dialog = controller._dialog

    assert dialog.run_command_button.text() == "执行"
    assert dialog.run_action_button.text() == "执行"
    assert dialog.command_result.isHidden()
    assert dialog.action_result.isHidden()

    dialog.run_command_button.click()
    assert calls[-1] == dialog.bridge_hint.text().strip()
    assert not dialog.command_result.isHidden()
    assert dialog.command_result.text() == '{"ok": true}'

    # 换了命令，上一次的结果收起来
    dialog.command_combo.setCurrentIndex(dialog.command_combo.findData("health"))
    assert dialog.command_result.isHidden()

    dialog.run_action_button.click()
    assert calls[-1] == dialog.action_hint.text().strip()
    assert not dialog.action_result.isHidden()
    assert dialog.action_result.text() == '{"ok": true}'

    # 失败时把错误写出来
    monkeypatch.setattr(
        settingsdialog, "run_curl", lambda text, timeout_ms=None: (False, "Connection refused")
    )
    dialog.run_action_button.click()
    assert dialog.action_result.text() == "执行失败：Connection refused"


def test_primary_action_buttons_are_accent_coloured(controller):
    """「动手做点什么」的按钮（导入 / 随机生成 / 预览气泡 / 让它做这个动作）带淡蓝 accent，
    其余工具按钮（导出、复制、恢复默认）保持中性灰；设置页不再有确定 / 取消按钮。"""
    from PySide6.QtWidgets import QDialogButtonBox

    controller.open_settings()
    dialog = controller._dialog

    assert dialog.import_button.objectName() == "accent"
    assert dialog.action_button.objectName() == "accent"
    for name in ("QPushButton#accent", "QToolButton#accent"):
        assert name in dialog.styleSheet()

    # 工具按钮不涂色，否则满屏都是蓝的
    assert dialog.export_button.objectName() == ""
    assert dialog.refresh_button.objectName() == ""
    # 改动即时生效，底部不再有确定 / 取消
    assert not dialog.findChildren(QDialogButtonBox)
    assert not hasattr(dialog, "ok_button")
    assert not hasattr(dialog, "cancel_button")


def test_info_links_use_theme_colour(controller):
    """信息页的链接不能是 QLabel 默认的 `#0000ff`（深色底上刺眼），要用主题浅蓝。"""
    from pet.settingsdialog import LINK_COLOR

    controller.open_settings()
    dialog = controller._dialog
    dialog.tabs.setCurrentIndex(5)

    page = dialog.tabs.currentWidget()
    links = [
        label.text()
        for label in page.findChildren(QLabel)
        if 'href="' in label.text()
    ]
    assert len(links) == 4  # 项目地址 / Issue / 下载 / 作者邮箱
    for text in links:
        assert f"color:{LINK_COLOR}" in text
        assert "#0000ff" not in text


def test_action_picker_rebuilds_when_switching_pet(controller, tmp_path):
    controller.open_settings()
    dialog = controller._dialog
    dialog.action_combo.setCurrentIndex(dialog.action_combo.findData("jumping"))

    entry = controller.library.import_folder(
        _make_pet_dir(tmp_path / "another", "another-pet"), pets_dir()
    )
    for row in range(dialog.list_widget.count()):
        if dialog.list_widget.item(row).data(PET_ROLE) == entry.id:
            dialog.list_widget.setCurrentRow(row)
            break

    items = [dialog.action_combo.itemData(row) for row in range(dialog.action_combo.count())]
    assert items == list(dialog._current_package.state_names)
    # 新宠物也有这个动作：保留用户原来的选择
    assert dialog.action_combo.currentData() == "jumping"
    assert f'"action": "jumping"' in dialog.action_hint.text()


# -- 界面语言 -------------------------------------------------------------
def test_language_combo_lists_follow_system_and_all_languages(controller):
    """语言下拉：「跟随系统」+ 五种语言，用各自的母语名。"""
    from pet.i18n import AUTO_CODE, LANGUAGES

    controller.open_settings()
    dialog = controller._dialog
    combo = dialog.language_combo

    codes = [combo.itemData(row) for row in range(combo.count())]
    assert codes == [AUTO_CODE] + [code for code, _ in LANGUAGES]
    assert [combo.itemText(row) for row in range(1, combo.count())] == [
        name for _, name in LANGUAGES
    ]
    # 默认跟随系统
    assert combo.currentData() == controller.settings.language


def test_settings_controls_apply_immediately(controller):
    """基本 / 交互页的开关改完立刻作用到窗口并写盘，不用点确定。"""
    from PySide6.QtCore import Qt

    from pet.config import AppSettings

    controller.open_settings()
    dialog = controller._dialog
    assert controller.window.always_on_top is True

    dialog.top_check.setChecked(False)
    assert controller.settings.always_on_top is False
    assert controller.window.always_on_top is False
    assert AppSettings.load().always_on_top is False

    dialog.wander_check.setChecked(False)
    assert controller.settings.wander is False
    assert controller.window._wander is False
    assert AppSettings.load().wander is False

    dialog.through_check.setChecked(False)
    assert controller.settings.click_through is False
    assert not controller.window.testAttribute(
        Qt.WidgetAttribute.WA_TransparentForMouseEvents
    )
    assert AppSettings.load().click_through is False


def test_language_setting_round_trips(controller):
    from pet.config import AppSettings
    from pet.i18n import current_language

    controller.open_settings()
    dialog = controller._dialog
    dialog.language_combo.setCurrentIndex(dialog.language_combo.findData("ja"))

    assert dialog.result_settings().language == "ja"
    assert controller.settings.language == "ja"
    assert current_language() == "ja"
    assert AppSettings.load().language == "ja"


def test_language_switch_retranslates_open_settings_dialog_in_place(controller):
    """在设置页里换语言：页面立刻换成新语言，不重建窗口、保留 tab 与输入。"""
    from pet.i18n import tr

    controller.open_settings()
    dialog = controller._dialog
    dialog.tabs.setCurrentWidget(dialog.interaction_page)
    dialog.bridge_token.setText("keep-me")
    dialog.bubble_sound_combo.setCurrentIndex(
        dialog.bubble_sound_combo.findData("bell")
    )
    original_object = dialog

    dialog.language_combo.setCurrentIndex(dialog.language_combo.findData("en"))

    assert controller._dialog is original_object
    assert dialog.windowTitle() == tr("桌面宠物 · 设置")
    assert dialog.tabs.tabText(dialog.tabs.indexOf(dialog.interaction_page)) == tr("交互")
    assert dialog.bubble_box.title() == tr("对话气泡")
    assert dialog.market_title_label.text() == tr("宠物市场")
    assert dialog.language_hint.text() == tr(
        "选完立刻生效：托盘菜单、宠物右键菜单、悬停提示和这个设置页马上换语言。"
    )
    # 状态保留：当前 tab / 输入内容 / 提示音选择
    assert dialog.tabs.currentWidget() is dialog.interaction_page
    assert dialog.bridge_token.text() == "keep-me"
    assert dialog.bubble_sound_combo.currentData() == "bell"
    assert dialog.bubble_sound_combo.currentText() == tr("铃铛声")
    # 市场卡片也原地换了语言（blurb / 提示 / tooltip）
    card = dialog.site_cards[0]
    assert card.blurb_label.text() == tr(card.source.blurb)
    assert card.hint_label.text() == tr("打开站点 ↗")

    # 换回中文，别影响后面的用例
    dialog.language_combo.setCurrentIndex(dialog.language_combo.findData("zh_CN"))
    assert dialog.tabs.tabText(dialog.tabs.indexOf(dialog.interaction_page)) == "交互"
    assert dialog.bubble_sound_combo.currentText() == "铃铛声"


def test_applying_settings_switches_language(controller):
    """点确定换语言后：托盘菜单 / 宠物悬停提示立刻变，不用重启程序。"""
    from pet.i18n import current_language, tr

    controller.open_settings()
    dialog = controller._dialog
    settings = dialog.result_settings()
    settings.language = "en"
    controller.apply_settings(settings)

    assert current_language() == "en"
    texts = [action.text() for action in controller.tray._menu.actions() if action.text()]
    assert tr("设置…") in texts
    assert "设置…" not in texts
    # 托盘动作 / 版本提示也跟着换
    assert "Desktop Pet" in controller.tray._menu.actions()[-1].text()

    # 换回中文，别影响后面的用例
    back = controller.settings.copy()
    back.language = "zh_CN"
    controller.apply_settings(back)
    assert current_language() == "zh_CN"


def test_language_change_keeps_pet_name_untranslated(controller):
    """宠物名是用户数据，换语言也不翻译。"""
    controller.open_settings()
    dialog = controller._dialog
    name = controller._current_entry.name
    settings = dialog.result_settings()
    settings.language = "en"
    controller.apply_settings(settings)

    assert name in controller.tray._tooltip
    assert "Desktop Pet" in controller.tray._tooltip

    back = controller.settings.copy()
    back.language = "zh_CN"
    controller.apply_settings(back)


def test_unknown_language_in_config_falls_back(controller):
    """配置文件里写了乱码语言也不能崩，归一成受支持的那个。"""
    from pet.config import AppSettings

    settings = AppSettings.load()
    settings.language = "en-US"
    settings.save()
    assert AppSettings.load().language == "en"

    settings.language = "klingon"
    settings.save()
    assert AppSettings.load().language == "zh_CN"


# -- 托盘里直接切语言 ------------------------------------------------------
def _language_actions(tray):
    """托盘「界面语言」子菜单里的动作（按菜单顺序）。"""
    return list(tray._language_group.actions())


def test_tray_language_menu_lists_all_languages(controller):
    """托盘菜单里有一项「界面语言」子菜单：跟随系统 + 五种语言。"""
    from pet.i18n import AUTO_CODE, LANGUAGES, tr

    tray = controller.tray
    titles = [action.text() for action in tray._menu.actions()]
    assert tr("界面语言") in titles

    codes = [action.data() for action in _language_actions(tray)]
    assert codes == [AUTO_CODE] + [code for code, _ in LANGUAGES]
    # 语言名用各自的母语，本身不翻译
    labels = [action.text() for action in _language_actions(tray)][1:]
    assert labels == [name for _, name in LANGUAGES]
    # 每项都能勾选，且只有当前语言是勾上的
    assert all(action.isCheckable() for action in _language_actions(tray))
    checked = [action.data() for action in _language_actions(tray) if action.isChecked()]
    assert checked == [controller.settings.language]


def test_tray_language_selection_applies_immediately(controller):
    """点托盘菜单里的 English：立刻生效并写配置，不用打开设置页。"""
    from pet.config import AppSettings
    from pet.i18n import current_language, tr

    tray = controller.tray
    english = next(a for a in _language_actions(tray) if a.data() == "en")
    tray._language_group.triggered.emit(english)  # 等价于用户点这一项

    assert current_language() == "en"
    assert controller.settings.language == "en"
    assert AppSettings.load().language == "en"
    # 托盘自己的菜单 / 提示立刻换，勾选也跟着走
    texts = [action.text() for action in tray._menu.actions() if action.text()]
    assert tr("设置…") in texts and "设置…" not in texts
    checked = [a.data() for a in _language_actions(tray) if a.isChecked()]
    assert checked == ["en"]

    back = next(a for a in _language_actions(tray) if a.data() == "zh_CN")
    tray._language_group.triggered.emit(back)
    assert current_language() == "zh_CN"
    assert controller.settings.language == "zh_CN"


def test_tray_language_selection_is_idempotent(controller):
    """点已经选中的那一项不重复写配置（避免每次点都刷盘）。"""
    tray = controller.tray
    writes = []
    original_save = controller.settings.save

    def spy():
        writes.append(True)
        original_save()

    controller.settings.save = spy
    current = next(a for a in _language_actions(tray) if a.data() == controller.settings.language)
    tray._language_group.triggered.emit(current)
    assert writes == []
    del controller.settings.save


def test_tray_language_switch_syncs_open_settings_dialog(controller):
    """设置页开着时从托盘换语言：下拉跟着拨过去，关闭设置页也不会改回去。"""
    controller.open_settings()
    dialog = controller._dialog

    tray = controller.tray
    japanese = next(a for a in _language_actions(tray) if a.data() == "ja")
    tray._language_group.triggered.emit(japanese)

    assert dialog.language_combo.currentData() == "ja"
    assert dialog.result_settings().language == "ja"
    assert controller.settings.language == "ja"
    dialog.close()
    assert controller.settings.language == "ja"

    back = controller.settings.copy()
    back.language = "zh_CN"
    controller.apply_settings(back)


def _icon_bytes(icon) -> bytes:
    """把 QIcon 画成 18×18 的图，取原始字节（用来比较两个图标是否不同）。"""
    image = icon.pixmap(18, 18).toImage()
    return bytes(image.constBits())


def test_menu_icons_are_coloured_and_distinct():
    """每个菜单图标都有彩色底 + 字形，而且各字形互不相同。"""
    from pet.theme import ICON_COLORS, menu_icon

    shas = {}
    for kind in ICON_COLORS:
        icon = menu_icon(kind)
        assert icon.isNull() is False
        image = icon.pixmap(18, 18).toImage()
        colors = {
            image.pixelColor(x, y).name()
            for y in range(image.height())
            for x in range(image.width())
        }
        # 彩色底 + 深色字形（+ 抗锯齿过渡色），只有底色说明字形没画出来
        assert len(colors) > 3, kind
        shas[kind] = _icon_bytes(icon)
    assert len(set(shas.values())) == len(shas)  # 没有两张图是一样的


def test_pet_menu_is_styled_with_coloured_icons(controller):
    """宠物右键菜单：深色菜单样式 + 每项都有图标，当前宠物是蓝色对勾。"""
    menu = controller._build_pet_menu()
    assert "QMenu" in menu.styleSheet()

    pets_menu = next(action.menu() for action in menu.actions() if action.menu())
    assert pets_menu.icon().isNull() is False

    items = [action for action in pets_menu.actions() if action.isCheckable()]
    assert items
    assert all(action.icon().isNull() is False for action in items)
    checked = [action for action in items if action.isChecked()]
    assert len(checked) == 1
    others = {_icon_bytes(a.icon()) for a in items if not a.isChecked()}
    assert _icon_bytes(checked[0].icon()) not in others

    labels = [action.text() for action in menu.actions() if action.text()]
    assert "设置…" in labels
    assert "退出" in labels
    for action in menu.actions():
        if action.text() and not action.menu():
            assert action.icon().isNull() is False, action.text()
    menu.close()


def test_tray_menu_is_styled_with_coloured_icons(controller):
    """托盘菜单也套同一套深色样式，条目都有图标；勾选状态用图标表达。"""
    from pet.theme import MENU_STYLE

    tray = controller.tray
    assert tray._menu.styleSheet() == MENU_STYLE
    for action in tray._menu.actions():
        if not action.text() or action.text().startswith("桌面宠物"):
            continue  # 分隔符和版本号不挂图标
        assert action.icon().isNull() is False, action.text()

    actions = _language_actions(tray)
    assert all(action.icon().isNull() is False for action in actions)
    checked = [action for action in actions if action.isChecked()]
    assert len(checked) == 1
    assert _icon_bytes(checked[0].icon()) not in {
        _icon_bytes(a.icon()) for a in actions if not a.isChecked()
    }
    # 原生勾选框在 QSS 下不画，收掉宽度避免有的平台又冒出一个勾
    assert "QMenu::indicator" in MENU_STYLE


def test_pet_menu_icon_uses_idle_sprite(controller):
    """宠物列表图标 = 这只宠物 idle 首帧（不是色块），当前那只还多一个对勾徽标。"""
    from pet.theme import dot_color, menu_icon, pet_icon

    entries = controller.library.all_entries()
    assert entries
    entry = entries[0]

    icon = pet_icon(entry)
    dot = menu_icon("dot", dot_color(entry.id))
    assert _icon_bytes(icon) != _icon_bytes(dot)  # 真画了精灵图，不是圆点
    # 同一只宠物 + 同一状态 → 命中缓存，不会每次重建菜单都重新解码图集
    assert pet_icon(entry) is icon
    # 当前那只多一个对勾徽标，所以图不一样
    assert _icon_bytes(pet_icon(entry, checked=True)) != _icon_bytes(icon)


def test_pet_menu_icon_falls_back_to_dot_for_broken_pet(tmp_path, qapp):
    """图集坏掉 / 全透明的宠物退回彩色圆点，菜单里不会出现空图标。"""
    from pet.package import PetEntry, PetMeta
    from pet.theme import dot_color, menu_icon, pet_icon

    folder = tmp_path / "broken-pet"
    folder.mkdir()
    sheet = folder / "spritesheet.webp"
    sheet.write_bytes(b"not really an image")
    meta = PetMeta(id="broken-pet", name="坏宠物", folder=folder, sheet=sheet)

    icon = pet_icon(PetEntry(meta))
    assert icon.isNull() is False
    assert _icon_bytes(icon) == _icon_bytes(menu_icon("dot", dot_color("broken-pet")))


def test_pet_menus_load_sprite_icons_when_opened(controller):
    """菜单先挂占位圆点弹出来，子菜单展开时才换成 idle 首帧（启动不用解码整库图集）。"""
    from pet.theme import menu_icon, pet_icon

    entry = next(
        e for e in controller.library.all_entries() if e.id == controller.current_pet_id
    )
    expected = _icon_bytes(pet_icon(entry, checked=True))

    tray = controller.tray
    tray.sync_pets(controller.current_pet_id)
    action = next(a for a, e, _ in tray._pet_items if e.id == entry.id)
    assert _icon_bytes(action.icon()) == _icon_bytes(menu_icon("check"))
    tray._pets_menu.aboutToShow.emit()
    assert _icon_bytes(action.icon()) == expected

    menu = controller._build_pet_menu()
    submenu = next(a.menu() for a in menu.actions() if a.menu())
    item = next(a for a in submenu.actions() if a.isCheckable() and a.isChecked())
    assert _icon_bytes(item.icon()) == _icon_bytes(menu_icon("check"))
    submenu.aboutToShow.emit()
    assert _icon_bytes(item.icon()) == expected
    menu.close()


def test_walk_goes_diagonal_and_tilts(qapp):
    """散步不是纯水平平移：能斜着走，身体朝前进方向倾斜并轻微摇摆。"""
    from pet.petwindow import WALK_TILT, WALK_TILT_WOBBLE

    window = PetWindow(120)
    window.set_package(BuiltinPackage(builtin_meta()))
    window.show()
    area = window.screen().availableGeometry()
    start_x = area.center().x()
    start_y = area.center().y()
    window.move(start_x, start_y)
    qapp.processEvents()

    window._walk_direction = 1
    window._walk_angle = 20.0
    window._walk_remaining = 400
    window._walk_accum_x = 0.0
    window._walk_accum_y = 0.0
    window._walk_phase = 0.0
    window.play("running-right", loop=True)

    tilts = []
    for _ in range(20):
        window._walk_step()
        tilts.append(window.tilt)
    # 斜着走：横向与纵向都有位移
    assert window.x() > start_x
    assert window.y() > start_y
    # 一直朝前进方向倾斜（不翻到反方向），并且有左右摇摆
    assert all(0 < t <= WALK_TILT + WALK_TILT_WOBBLE + 1e-6 for t in tilts)
    assert max(tilts) - min(tilts) > 1.0

    window._stop_walk()
    assert window.tilt == 0.0
    assert window.state == DEFAULT_STATE
    window.deleteLater()


def test_start_walk_picks_angle_and_leans_into_direction(qapp):
    """_start_walk 会随机一个斜向角度，倾斜方向跟着前进方向走。"""
    from pet.petwindow import WALK_MAX_ANGLE, WALK_TILT

    window = PetWindow(120)
    window.set_package(BuiltinPackage(builtin_meta()))
    window.show()
    area = window.screen().availableGeometry()
    window.move(area.center().x(), area.center().y())
    qapp.processEvents()

    window._start_walk()
    assert abs(window._walk_angle) <= WALK_MAX_ANGLE
    assert window.tilt == pytest.approx(window._walk_direction * WALK_TILT)
    assert (window.tilt > 0) == (window._walk_direction > 0)
    window._stop_walk()
    window.deleteLater()


def test_walk_stops_at_vertical_edge(qapp):
    """斜向散步撞到屏幕上下边缘也要停下来并回正。"""
    window = PetWindow(120)
    window.set_package(BuiltinPackage(builtin_meta()))
    window.show()
    area = window.screen().availableGeometry()
    window.move(area.center().x(), area.bottom() - window.height() - 1)
    qapp.processEvents()

    window._walk_direction = 1
    window._walk_angle = 20.0
    window._walk_remaining = 400
    window._walk_accum_x = 0.0
    window._walk_accum_y = 0.0
    window._walk_phase = 0.0
    window.play("running-right", loop=True)
    window._set_tilt(6.0)
    for _ in range(50):
        window._walk_step()
        if window.tilt == 0.0:
            break
    assert window.tilt == 0.0
    assert window.state == DEFAULT_STATE
    window.deleteLater()


def test_drag_tilts_with_horizontal_speed_and_resets(qapp):
    """拖拽时按横向速度倾斜（有上限），松手回正。"""
    from PySide6.QtCore import QEvent, QPointF, Qt
    from PySide6.QtGui import QMouseEvent

    from pet.petwindow import DRAG_TILT, DRAG_TILT_PER_PX

    window = PetWindow(120)
    window.set_package(BuiltinPackage(builtin_meta()))
    window.show()
    window.move(200, 200)
    qapp.processEvents()

    def send(kind, local, global_pos, button, buttons):
        event = QMouseEvent(
            kind,
            QPointF(local[0], local[1]),
            QPointF(global_pos[0], global_pos[1]),
            button,
            buttons,
            Qt.KeyboardModifier.NoModifier,
        )
        if kind == QEvent.Type.MouseButtonPress:
            window.mousePressEvent(event)
        elif kind == QEvent.Type.MouseMove:
            window.mouseMoveEvent(event)
        else:
            window.mouseReleaseEvent(event)

    start = window.frameGeometry().topLeft()
    origin = (start.x() + 20, start.y() + 20)
    send(QEvent.Type.MouseButtonPress, (20, 20), origin, Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton)
    # 向右快速拖 6 px → 按比例倾斜（小于 6 px 的抖动不算拖拽）
    send(
        QEvent.Type.MouseMove,
        (26, 20),
        (origin[0] + 6, origin[1]),
        Qt.MouseButton.NoButton,
        Qt.MouseButton.LeftButton,
    )
    assert window.tilt == pytest.approx(6 * DRAG_TILT_PER_PX)
    # 再猛地甩一大段 → 角度被钳在 DRAG_TILT
    send(
        QEvent.Type.MouseMove,
        (200, 20),
        (origin[0] + 180, origin[1]),
        Qt.MouseButton.NoButton,
        Qt.MouseButton.LeftButton,
    )
    assert window.tilt == pytest.approx(DRAG_TILT)
    send(
        QEvent.Type.MouseButtonRelease,
        (200, 20),
        (origin[0] + 180, origin[1]),
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.NoButton,
    )
    assert window.tilt == 0.0
    window.deleteLater()


def test_leaderboard_empty_state_and_provider_fallback(controller, qapp, monkeypatch):
    _wait_settings_loaded(controller, qapp)
    controller.settings.pet_display_seconds = {controller.current_pet_id: 120}
    dialog = SettingsDialog(
        controller.library,
        controller.settings,
        usage_provider=lambda: (_ for _ in ()).throw(RuntimeError("统计坏了")),
    )
    try:
        dialog.tabs.setCurrentWidget(dialog.leaderboard_page)
        qapp.processEvents()
        # 统计来源掉链子时只回落配置快照，不拖垮设置页
        times = [
            label.text()
            for label in dialog.leaderboard_page.findChildren(QLabel)
            if label.objectName() == "leaderTime"
        ]
        assert "2 分 0 秒" in times
        assert not [
            label
            for label in dialog.leaderboard_page.findChildren(QLabel)
            if label.objectName() == "leaderEmpty"
        ]
        monkeypatch.setattr(controller.library, "all_entries", lambda: [])
        dialog._rebuild_leaderboard()
        qapp.processEvents()
        empty = [
            label.text()
            for label in dialog.leaderboard_page.findChildren(QLabel)
            if label.objectName() == "leaderEmpty"
        ]
        assert empty == ["还没有宠物，导入一只后就会开始统计展示时长。"]
    finally:
        dialog.close()


def test_tilt_rotates_rendered_frame(qapp):
    """倾斜角度真的画进了画面里：旋转后截的图像和正立时不同。"""
    window = PetWindow(160)
    window.set_package(BuiltinPackage(builtin_meta()))
    window.show()
    qapp.processEvents()
    upright = window.grab().toImage()
    window._set_tilt(8.0)
    qapp.processEvents()
    tilted = window.grab().toImage()
    assert window.tilt == pytest.approx(8.0)
    assert upright != tilted
    # 角度归零后回到正立的画面
    window._set_tilt(0.0)
    qapp.processEvents()
    assert window.grab().toImage() == upright
    window.deleteLater()


def _wait_settings_loaded(controller, qapp, timeout=2.0):
    import time

    deadline = time.monotonic() + timeout
    while not controller._settings_loaded and time.monotonic() < deadline:
        qapp.processEvents()
        time.sleep(0.005)
    assert controller._settings_loaded


def test_corrupt_config_uses_defaults_and_warns_with_popup(qapp):
    from pet.config import config_path, last_load_error

    path = config_path()
    path.write_text("{broken json", encoding="utf-8")
    controller = PetApplication(qapp)
    try:
        controller.start()
        _wait_settings_loaded(controller, qapp)
        qapp.processEvents()
        box = controller._config_warning
        assert box is not None
        if sys.platform != "darwin":
            # macOS 的 offscreen 平台下 QMessageBox 标题读不回来（setWindowTitle 也不留），
            # 只在其它平台断言；正文与弹窗行为在所有平台都验。
            assert box.windowTitle() == "配置文件损坏"
        assert str(path) in box.text()
        # 异步 + 非模态：弹窗不阻塞主程序，宠物照常跑
        assert box.isModal() is False
        assert controller.settings.pet_height == 168
        assert controller.window.isVisible()
        box.close()
        # 启动时会用默认值把坏配置写回，下次加载不再报错
        qapp.processEvents()
        assert AppSettings.load().pet_height == 168
        assert last_load_error() == ""
    finally:
        if controller._config_warning is not None:
            controller._config_warning.close()
        controller._stop_display_tracking()
        controller._stop_bridge()
        controller.window.hide()
        controller.tray.hide()


def test_config_load_runs_in_background_without_blocking_startup(qapp, monkeypatch):
    import threading
    import time

    from pet.config import config_path

    entered = threading.Event()
    release = threading.Event()

    def slow_load(cls):
        entered.set()
        release.wait(3.0)
        return AppSettings(pet_height=222)

    monkeypatch.setattr(AppSettings, "load", classmethod(slow_load))
    controller = PetApplication(qapp)
    try:
        controller.start()
        assert entered.wait(1.0)
        # 配置还在后台读，主程序已经正常起窗口了
        assert controller._settings_loaded is False
        assert controller.settings.pet_height == 168
        assert controller.window.isVisible()
        # 配置没读完前不能把默认值写盘，免得覆盖真正的用户配置
        assert not config_path().exists()

        release.set()
        deadline = time.monotonic() + 2.0
        while not controller._settings_loaded and time.monotonic() < deadline:
            qapp.processEvents()
            time.sleep(0.005)
        qapp.processEvents()
        assert controller._settings_loaded
        assert controller.settings.pet_height == 222
        assert controller.window.pet_height() == 222
    finally:
        release.set()
        controller._stop_display_tracking()
        controller._stop_bridge()
        controller.window.hide()
        controller.tray.hide()


def test_display_duration_format():
    from pet.settingsdialog import format_display_duration

    assert format_display_duration(0) == "0 秒"
    assert format_display_duration(40) == "40 秒"
    assert format_display_duration(65) == "1 分 5 秒"
    assert format_display_duration(3600) == "1 小时"
    assert format_display_duration(3661) == "1 小时 1 分"


def test_display_time_tracks_visible_pet_and_persists(controller, qapp, tmp_path):
    import time

    _wait_settings_loaded(controller, qapp)
    first = controller.current_pet_id
    entry = controller.library.import_folder(
        _make_pet_dir(tmp_path / "leader", "leader-second"), pets_dir()
    )
    assert controller.switch_pet(entry.id) is True
    controller._sync_display_tracking()
    assert controller._display_pet_id == entry.id

    # 模拟这只宠物已经展示了 125 秒，计时器落盘
    controller._display_started = time.monotonic() - 125
    controller._flush_display_time()
    assert controller.settings.pet_display_seconds[entry.id] >= 125
    assert AppSettings.load().pet_display_seconds[entry.id] >= 125

    # 切回第一只：先结算第二只的 30 秒，再开始给第一只计时
    controller._display_started = time.monotonic() - 30
    assert controller.switch_pet(first) is True
    assert controller.settings.pet_display_seconds[entry.id] >= 155
    assert controller._display_pet_id == first

    # 隐藏宠物时暂停计时并结算
    controller._display_started = time.monotonic() - 12
    controller.toggle_pet_visibility()
    assert not controller.window.isVisible()
    assert controller._display_pet_id is None
    saved_first = controller.settings.pet_display_seconds[first]
    assert saved_first >= 12

    # 重新显示后从 0 继续累计（隐藏期间不会涨）
    controller.toggle_pet_visibility()
    assert controller.window.isVisible()
    assert controller._display_pet_id == first
    assert controller._display_usage_snapshot()[first] >= saved_first
    # 加载完成后的配置应用不会丢掉最新的累计时间
    stale = controller.settings.copy()
    stale.pet_display_seconds = {first: 1}
    controller._display_started = time.monotonic() - 5
    controller.apply_settings(stale)
    assert controller.settings.pet_display_seconds[first] >= saved_first + 5


def test_leaderboard_tab_orders_by_display_time(controller, qapp, tmp_path):
    _wait_settings_loaded(controller, qapp)
    first = controller.current_pet_id
    entry = controller.library.import_folder(
        _make_pet_dir(tmp_path / "leader", "leader-top"), pets_dir()
    )
    assert controller.switch_pet(entry.id) is True
    controller.open_settings()
    dialog = controller._dialog

    dialog._usage_provider = lambda: {first: 65, entry.id: 3725}
    dialog.tabs.setCurrentWidget(dialog.leaderboard_page)
    qapp.processEvents()
    rows = dialog._leaderboard_rows()
    assert [item.id for _seconds, item in rows] == [entry.id, first]
    assert dialog._leaderboard_labels[entry.id].text() == "1 小时 2 分"
    assert dialog._leaderboard_labels[first].text() == "1 分 5 秒"
    assert dialog._leaderboard_timer.isActive()

    # 排名变化后，每秒刷新会重排行顺序
    dialog._usage_provider = lambda: {first: 999999, entry.id: 1}
    dialog._update_leaderboard_times()
    assert dialog._leaderboard_order == [first, entry.id]
    assert dialog._leaderboard_labels[first].text() == "277 小时 46 分"

    # 离开排行榜就停止每秒刷新
    dialog.tabs.setCurrentWidget(dialog.pets_page)
    assert not dialog._leaderboard_timer.isActive()


def test_leaderboard_tab_has_scroll_and_pet_names(controller, qapp):
    _wait_settings_loaded(controller, qapp)
    controller.settings.pet_display_seconds = {controller.current_pet_id: 3725}
    controller.open_settings()
    dialog = controller._dialog
    dialog.tabs.setCurrentWidget(dialog.leaderboard_page)
    qapp.processEvents()
    assert dialog.tabs.tabText(dialog.tabs.indexOf(dialog.leaderboard_page)) == "排行榜"
    names = [
        label.text()
        for label in dialog.leaderboard_page.findChildren(QLabel)
        if label.objectName() == "leaderName"
    ]
    times = [
        label.text()
        for label in dialog.leaderboard_page.findChildren(QLabel)
        if label.objectName() == "leaderTime"
    ]
    assert controller.library.builtin.name in names or any(
        entry.name in names for entry in controller.library.all_entries()
    )
    assert any("1 小时" in text for text in times)


def test_settings_edits_pet_name_and_description_to_manifest(controller, tmp_path):
    """改名称 / 介绍立刻写回 pet.json，保留其他字段，并刷新桌面提示。"""
    import json

    folder = _make_pet_dir(tmp_path / "editable", "editable")
    (folder / "pet.json").write_text(
        json.dumps(
            {
                "id": "editable",
                "displayName": "旧名字",
                "description": "旧的介绍",
                "author": "作者甲",
                "spritesheetPath": "spritesheet.png",
                "extra": {"site": "example"},
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    entry = controller.library.import_folder(folder, pets_dir())
    assert controller.switch_pet(entry.id) is True

    controller.open_settings()
    dialog = controller._dialog
    assert dialog.name_edit.isEnabled() and dialog.desc_edit.isEnabled()
    assert dialog.name_edit.text() == "旧名字"
    assert dialog.desc_edit.toPlainText() == "旧的介绍"

    dialog.name_edit.setText("新名字")
    dialog.desc_edit.setPlainText("新的介绍")
    # 输入有 400ms 防抖：落盘前先触发一次
    dialog._flush_meta_edit()

    saved = entry.meta.folder / "pet.json"
    data = json.loads(saved.read_text(encoding="utf-8"))
    assert data["displayName"] == "新名字"
    assert data["description"] == "新的介绍"
    # 其余字段原样保留
    assert data["id"] == "editable"
    assert data["author"] == "作者甲"
    assert data["spritesheetPath"] == "spritesheet.png"
    assert data["extra"] == {"site": "example"}
    assert not (entry.meta.folder / ".pet.json.tmp").exists()
    # 内存里的条目、桌面悬停提示与托盘提示都跟着换
    assert controller.library.get("editable").name == "新名字"
    assert controller.window.toolTip() == "新名字"
    assert controller.tray._tooltip == "桌面宠物 · 新名字"
    # 重新扫描磁盘读到的也是新名字
    assert controller.library.scan() and (
        next(item for item in controller.library.all_entries() if item.id == "editable").name
        == "新名字"
    )


def test_settings_empty_pet_name_is_rejected(controller, tmp_path):
    folder = _make_pet_dir(tmp_path / "nameless", "nameless")
    entry = controller.library.import_folder(folder, pets_dir())
    controller.switch_pet(entry.id)
    controller.open_settings()
    dialog = controller._dialog

    manifest = entry.meta.folder / "pet.json"
    before = manifest.read_text(encoding="utf-8")
    dialog.name_edit.setText("   ")
    dialog._flush_meta_edit()

    assert dialog.meta_hint.text() == "宠物名称不能为空"
    dialog.close()  # 空名称不落盘，关闭也不报错
    assert manifest.read_text(encoding="utf-8") == before


def test_settings_meta_edits_are_saved_live(controller, tmp_path):
    folder = _make_pet_dir(tmp_path / "live-meta", "live-meta")
    entry = controller.library.import_folder(folder, pets_dir())
    controller.switch_pet(entry.id)
    controller.open_settings()
    dialog = controller._dialog

    dialog.name_edit.setText("立刻保存")
    dialog.desc_edit.setPlainText("立刻生效")
    dialog._flush_meta_edit()

    data = __import__("json").loads((entry.meta.folder / "pet.json").read_text(encoding="utf-8"))
    assert data["displayName"] == "立刻保存"
    assert data["description"] == "立刻生效"
    assert controller.window.toolTip() == "立刻保存"

    # 关闭设置页时把还没落盘的输入也补写回去
    dialog.name_edit.setText("关闭前改的")
    dialog.close()
    data = __import__("json").loads((entry.meta.folder / "pet.json").read_text(encoding="utf-8"))
    assert data["displayName"] == "关闭前改的"
    assert controller.window.toolTip() == "关闭前改的"


def test_settings_builtin_pet_meta_is_read_only(controller):
    """内置宠物没有 pet.json：名称 / 介绍编辑框禁用并给出提示。"""
    controller.switch_pet(controller.library.builtin.id)
    controller.open_settings()
    dialog = controller._dialog
    assert dialog._selected_id() == controller.library.builtin.id
    assert not dialog.name_edit.isEnabled()
    assert not dialog.desc_edit.isEnabled()
    assert dialog.name_edit.text() == controller.library.builtin.name
    assert dialog.meta_hint.text() == "内置宠物没有 pet.json，无法修改名称与介绍"


def test_settings_open_pet_folder_button(controller, tmp_path, monkeypatch):
    """宠物页「打开所在目录」打开选中宠物的实际目录；内置宠物禁用。"""
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QDesktopServices

    folder = _make_pet_dir(tmp_path / "folder-pet", "folder-pet")
    entry = controller.library.import_folder(folder, pets_dir())
    controller.switch_pet(entry.id)
    controller.open_settings()
    dialog = controller._dialog

    selected = None
    for row in range(dialog.list_widget.count()):
        item = dialog.list_widget.item(row)
        if item.data(PET_ROLE) == entry.id:
            selected = item
            break
    assert selected is not None
    dialog.list_widget.setCurrentItem(selected)
    assert dialog.open_folder_button.isEnabled()

    opened: list[str] = []
    monkeypatch.setattr(
        QDesktopServices,
        "openUrl",
        lambda url: opened.append(url.toString()) or True,
    )
    dialog.open_folder_button.click()
    assert opened == [QUrl.fromLocalFile(str(entry.meta.folder)).toString()]

    builtin_item = next(
        dialog.list_widget.item(row)
        for row in range(dialog.list_widget.count())
        if dialog.list_widget.item(row).data(PET_ROLE) == controller.library.builtin.id
    )
    dialog.list_widget.setCurrentItem(builtin_item)
    assert not dialog.open_folder_button.isEnabled()
    assert dialog.open_folder_button in dialog.pets_page.findChildren(type(dialog.open_folder_button))


def test_settings_list_click_previews_and_double_click_switches_pet(
    controller, tmp_path
):
    """单击只预览，不换桌面宠物；双击才切换并写配置。"""
    from pet.config import AppSettings

    before = controller.current_pet_id
    entry = controller.library.import_folder(_make_pet_dir(tmp_path / "other", "other-pet"), pets_dir())
    controller.open_settings()
    dialog = controller._dialog
    assert controller.current_pet_id == before

    item = next(
        dialog.list_widget.item(row)
        for row in range(dialog.list_widget.count())
        if dialog.list_widget.item(row).data(PET_ROLE) == entry.id
    )
    dialog.list_widget.setCurrentItem(item)
    # 单击：右侧预览 / 名称编辑器跟着选中项，桌面宠物不变
    assert dialog._selected_id() == entry.id
    assert dialog.name_edit.text() == "other-pet"
    assert controller.current_pet_id == before
    assert controller.settings.pet_id == before
    assert AppSettings.load().pet_id == before
    assert dialog.list_widget.item(dialog.list_widget.row(item)).text() == "other-pet"

    # 双击：切换桌面宠物，列表标记为当前
    dialog.list_widget.itemDoubleClicked.emit(item)
    assert controller.current_pet_id == entry.id
    assert controller.settings.pet_id == entry.id
    assert AppSettings.load().pet_id == entry.id
    assert dialog._settings.pet_id == entry.id
    assert item.text() == "other-pet（当前）"


def test_settings_pet_list_pin_icon_moves_to_top_and_persists(controller, tmp_path):
    """列表每行最右侧的图钉点一下置顶 / 取消置顶，立即写盘并支持重开恢复。"""
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from pet.config import AppSettings
    from pet.settingsdialog import PIN_ROLE, PET_ROLE

    alpha = controller.library.import_folder(
        _make_pet_dir(tmp_path / "alpha", "alpha", color="#ff8800"), pets_dir()
    )
    zeta = controller.library.import_folder(
        _make_pet_dir(tmp_path / "zeta", "zeta", color="#00aa55"), pets_dir()
    )
    controller.open_settings()
    dialog = controller._dialog
    assert not hasattr(dialog, "pin_check")

    def ids():
        return [
            dialog.list_widget.item(row).data(PET_ROLE)
            for row in range(dialog.list_widget.count())
        ]

    def item_for(pet_id):
        for row in range(dialog.list_widget.count()):
            item = dialog.list_widget.item(row)
            if item.data(PET_ROLE) == pet_id:
                return item
        raise AssertionError(pet_id)

    def click_pin(pet_id):
        item = item_for(pet_id)
        rect = dialog.list_widget.visualItemRect(item)
        pos = QPoint(rect.right() - 4, rect.center().y())
        QTest.mouseClick(
            dialog.list_widget.viewport(),
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
            pos,
        )

    assert ids()[:3] == [controller.library.builtin.id, alpha.id, zeta.id]
    assert item_for(zeta.id).data(PIN_ROLE) is False
    assert item_for(zeta.id).text() == "zeta"

    # 点未选中那行的图钉：只置顶，不改选中项 / 桌面宠物，标签也不加文字后缀
    before_current = controller.current_pet_id
    click_pin(zeta.id)
    assert ids()[0] == zeta.id
    assert item_for(zeta.id).data(PIN_ROLE) is True
    assert item_for(zeta.id).text() == "zeta"
    assert controller.current_pet_id == before_current
    assert AppSettings.load().pinned_pets == [zeta.id]

    # 再置顶一只：按置顶顺序排在最前面，其它宠物顺延
    click_pin(alpha.id)
    assert ids()[:2] == [zeta.id, alpha.id]
    assert item_for(alpha.id).data(PIN_ROLE) is True
    assert AppSettings.load().pinned_pets == [zeta.id, alpha.id]

    # 再点一次取消置顶，回到普通顺序
    click_pin(zeta.id)
    assert ids()[0] == alpha.id
    assert item_for(zeta.id).data(PIN_ROLE) is False
    assert AppSettings.load().pinned_pets == [alpha.id]

    # 关闭再打开，置顶状态和排序都在
    dialog.close()
    controller.open_settings()
    dialog = controller._dialog
    assert ids()[0] == alpha.id
    assert item_for(alpha.id).data(PIN_ROLE) is True
    click_pin(alpha.id)
    assert ids()[0] == controller.library.builtin.id
    assert item_for(alpha.id).data(PIN_ROLE) is False
    assert AppSettings.load().pinned_pets == []


def test_pet_menu_toggles_always_on_top_and_opens_folder(
    controller, tmp_path, monkeypatch
):
    """宠物右键菜单直接切换置顶 / 打开当前宠物目录，并同步托盘与设置页。"""
    from PySide6.QtCore import QUrl, Qt
    from PySide6.QtGui import QDesktopServices

    folder = _make_pet_dir(tmp_path / "menu-pet", "menu-pet")
    entry = controller.library.import_folder(folder, pets_dir())
    controller.switch_pet(entry.id)
    controller.open_settings()
    dialog = controller._dialog

    opened: list[str] = []
    monkeypatch.setattr(
        QDesktopServices,
        "openUrl",
        lambda url: opened.append(url.toString()) or True,
    )

    menu = controller._build_pet_menu()
    folder_action = next(a for a in menu.actions() if a.text() == "打开所在目录")
    assert folder_action.isEnabled()
    folder_action.trigger()
    assert opened == [QUrl.fromLocalFile(str(entry.meta.folder)).toString()]

    top_action = next(a for a in menu.actions() if a.text() == "始终显示在最前面")
    assert top_action.isCheckable() and top_action.isChecked()
    assert controller.window.always_on_top is True
    assert controller.window.windowFlags() & Qt.WindowType.WindowStaysOnTopHint

    top_action.trigger()
    assert controller.settings.always_on_top is False
    assert controller.window.always_on_top is False
    assert not (controller.window.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)
    assert AppSettings.load().always_on_top is False
    assert controller.tray._top_action.isChecked() is False
    assert dialog.top_check.isChecked() is False
    menu.close()

    # 托盘菜单的同一项也能切回来
    controller.tray._top_action.trigger()
    assert controller.settings.always_on_top is True
    assert controller.window.always_on_top is True
    assert AppSettings.load().always_on_top is True
    assert controller.tray._top_action.isChecked() is True
    assert dialog.top_check.isChecked() is True

    # 内置宠物没有目录：右键菜单 / 托盘项都置灰
    controller.switch_pet(controller.library.builtin.id)
    assert controller.tray._open_folder_action.isEnabled() is False
    menu = controller._build_pet_menu()
    builtin_folder = next(a for a in menu.actions() if a.text() == "打开所在目录")
    assert builtin_folder.isEnabled() is False
    assert not controller.open_pet_folder()
    menu.close()


def test_tray_open_folder_tracks_imported_pet(controller, tmp_path, monkeypatch):
    """托盘「打开所在目录」跟随当前宠物：导入的宠物可打开，内置宠物禁用。"""
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QDesktopServices

    folder = _make_pet_dir(tmp_path / "tray-folder-pet", "tray-folder-pet")
    entry = controller.library.import_folder(folder, pets_dir())
    controller.switch_pet(entry.id)
    assert controller.tray._open_folder_action.isEnabled()

    opened: list[str] = []
    monkeypatch.setattr(
        QDesktopServices,
        "openUrl",
        lambda url: opened.append(url.toString()) or True,
    )
    controller.tray._open_folder_action.trigger()
    assert opened == [QUrl.fromLocalFile(str(entry.meta.folder)).toString()]
