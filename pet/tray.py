"""系统托盘图标与菜单。"""

from __future__ import annotations

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QAction, QActionGroup, QIcon, QPixmap
from PySide6.QtWidgets import QMenu, QSystemTrayIcon, QWidget

from . import __version__
from .i18n import AUTO_CODE, LANGUAGES, language_name, system_language, tr
from .library import PetLibrary
from .package import PetPackage
from .resources import app_icon
from .theme import MENU_STYLE, dot_color, menu_icon, pet_icon, upgrade_pet_icons


class PetTray(QObject):
    """托盘菜单：显示/隐藏、切换宠物、设置、退出。"""

    toggleRequested = Signal()
    petSelected = Signal(str)
    settingsRequested = Signal()
    resetPositionRequested = Signal()
    languageSelected = Signal(str)
    checkUpdateRequested = Signal()
    updateNotificationClicked = Signal()
    alwaysOnTopToggled = Signal(bool)
    openPetFolderRequested = Signal()
    quitRequested = Signal()

    def __init__(self, library: PetLibrary, parent: QWidget | None = None):
        super().__init__(parent)
        self._library = library
        self._tooltip = tr("桌面宠物")
        self._tray = QSystemTrayIcon(parent)
        self._tray.setToolTip(self._tooltip_with_version())
        self._tray.setIcon(app_icon())
        self._tray.activated.connect(self._on_activated)
        self._tray.messageClicked.connect(self._on_message_clicked)
        self._pending_update_version = ""

        self._menu = QMenu()
        self._menu.setStyleSheet(MENU_STYLE)
        self._visible_action = self._menu.addAction(tr("隐藏宠物"))
        self._visible_action.setIcon(menu_icon("eye"))
        self._visible_action.triggered.connect(self.toggleRequested.emit)

        self._always_on_top = True
        self._top_action = self._menu.addAction(tr("始终显示在最前面"))
        self._top_action.setCheckable(True)
        self._top_action.setChecked(True)
        self._top_action.setIcon(menu_icon("check"))
        self._top_action.triggered.connect(
            lambda checked: self.alwaysOnTopToggled.emit(bool(checked))
        )

        self._pets_menu = self._menu.addMenu(tr("切换宠物"))
        self._pets_menu.setIcon(menu_icon("paw"))
        self._menu.addSeparator()

        self._settings_action = self._menu.addAction(tr("设置…"))
        self._settings_action.setIcon(menu_icon("gear"))
        self._settings_action.triggered.connect(self.settingsRequested.emit)

        self._open_folder_action = self._menu.addAction(tr("打开所在目录"))
        self._open_folder_action.setIcon(menu_icon("folder"))
        self._open_folder_action.setEnabled(False)
        self._open_folder_action.triggered.connect(self.openPetFolderRequested.emit)

        self._reset_action = self._menu.addAction(tr("重置宠物位置"))
        self._reset_action.setIcon(menu_icon("target"))
        self._reset_action.triggered.connect(self.resetPositionRequested.emit)

        self._update_action = self._menu.addAction(tr("检查更新…"))
        self._update_action.setIcon(menu_icon("update"))
        self._update_action.triggered.connect(self.checkUpdateRequested.emit)

        # 语言：托盘里直接切，不用打开设置页（选项全是母语名，本身不用翻译）
        self._language_menu = self._menu.addMenu(tr("界面语言"))
        self._language_menu.setIcon(menu_icon("globe"))
        self._language_group = QActionGroup(self._language_menu)
        self._language_group.setExclusive(True)
        self._language_group.triggered.connect(self._on_language_action)
        self._language_code = AUTO_CODE
        self._sync_language_menu()

        self._menu.addSeparator()
        self._quit_action = self._menu.addAction(tr("退出"))
        self._quit_action.setIcon(menu_icon("power"))
        self._quit_action.triggered.connect(self.quitRequested.emit)

        self._menu.addSeparator()
        self._version_action = self._menu.addAction(self._version_text())
        self._version_action.setEnabled(False)

        self._tray.setContextMenu(self._menu)
        self._pet_group = QActionGroup(self._menu)
        self._pet_group.setExclusive(True)
        self._pet_group.triggered.connect(self._on_pet_action)
        # 宠物条目先带彩色圆点，菜单真正展开时才把图标换成精灵图 idle 首帧
        self._pet_items: list[tuple[QAction, object, bool]] = []
        self._pets_menu.aboutToShow.connect(self._upgrade_pet_icons)

    # -- 生命周期 -----------------------------------------------------
    @staticmethod
    def is_available() -> bool:
        return QSystemTrayIcon.isSystemTrayAvailable()

    def show(self) -> None:
        self._tray.show()

    def hide(self) -> None:
        self._tray.hide()

    def set_icon(self, pixmap: QPixmap | None) -> None:
        if pixmap is None or pixmap.isNull():
            self._tray.setIcon(app_icon())
            return
        self._tray.setIcon(QIcon(pixmap))

    def set_icon_from_package(self, package: PetPackage | None) -> None:
        if package is None:
            self.set_icon(None)
            return
        self.set_icon(package.thumbnail(64))

    def set_tooltip(self, text: str) -> None:
        self._tooltip = text
        self._tray.setToolTip(self._tooltip_with_version())

    def _tooltip_with_version(self) -> str:
        # 宠物名是用户数据不翻译，只有外层「桌面宠物 · v1.2.3」里的名字需要翻
        return f"{self._tooltip} · v{__version__}"

    def _version_text(self) -> str:
        return tr("桌面宠物 v{version}", version=__version__)

    def set_pet_visible(self, visible: bool) -> None:
        self._text_visible = visible
        self._visible_action.setText(tr("隐藏宠物") if visible else tr("显示宠物"))
        self._visible_action.setIcon(menu_icon("eye" if visible else "eye-off"))

    def set_always_on_top(self, enabled: bool) -> None:
        """同步托盘里「始终显示在最前面」的勾选状态（图标表达勾选）。"""
        self._always_on_top = bool(enabled)
        self._top_action.setChecked(self._always_on_top)
        self._top_action.setIcon(
            menu_icon("check") if self._always_on_top else menu_icon("pin")
        )

    # -- 语言 ---------------------------------------------------------
    def set_language(self, code: str) -> None:
        """记住配置里的语言代码（``auto`` = 跟随系统）并刷新勾选状态。"""
        self._language_code = code or AUTO_CODE
        self._sync_language_menu()

    def _sync_language_menu(self) -> None:
        """重建「界面语言」子菜单：跟随系统 + 五种语言，当前那门打勾。"""
        self._language_menu.clear()
        for action in list(self._language_group.actions()):
            self._language_group.removeAction(action)

        items = [(tr("跟随系统（{name}）", name=language_name(system_language())), AUTO_CODE)]
        # LANGUAGES 是 (代码, 母语名)，这里要的是 (显示名, 代码)
        items.extend((name, code) for code, name in LANGUAGES)
        for label, code in items:
            action = QAction(label, self._language_menu)
            action.setCheckable(True)
            action.setData(code)
            selected = code == self._language_code
            action.setChecked(selected)
            # 选中的那门打勾（QSS 下原生勾选框靠不住，用图标表达），其余给个色点
            action.setIcon(
                menu_icon("check") if selected else menu_icon("dot", dot_color(code))
            )
            self._language_group.addAction(action)
            self._language_menu.addAction(action)

    def _on_language_action(self, action: QAction) -> None:
        code = action.data()
        # 点已经选中的那项不动（避免白写一次配置）
        if not code or code == self._language_code:
            return
        self._language_code = str(code)
        self.languageSelected.emit(self._language_code)

    def retranslate(self) -> None:
        """语言切换后重刷菜单文字（宠物名不翻译，数量也不变，不用重建列表）。"""
        visible = getattr(self, "_text_visible", True)
        self._visible_action.setText(tr("隐藏宠物") if visible else tr("显示宠物"))
        self._visible_action.setIcon(menu_icon("eye" if visible else "eye-off"))
        self._top_action.setText(tr("始终显示在最前面"))
        self._pets_menu.setTitle(tr("切换宠物"))
        self._settings_action.setText(tr("设置…"))
        self._open_folder_action.setText(tr("打开所在目录"))
        self._reset_action.setText(tr("重置宠物位置"))
        self._update_action.setText(tr("检查更新…"))
        self._language_menu.setTitle(tr("界面语言"))
        self._sync_language_menu()
        self._quit_action.setText(tr("退出"))
        self._version_action.setText(self._version_text())
        self._tray.setToolTip(self._tooltip_with_version())
        more = getattr(self, "_more_action", None)
        if more is not None:
            more.setText(tr("浏览全部宠物…"))

    def notify(self, title: str, message: str) -> None:
        if QSystemTrayIcon.supportsMessages():
            self._tray.showMessage(title, message, self._tray.icon(), 4000)

    def notify_update(self, version: str) -> None:
        """弹一条「发现新版本」通知；用户点通知后发 ``updateNotificationClicked``。"""
        self._pending_update_version = version
        self.notify(
            tr("发现新版本 v{version}", version=version),
            tr("点击这条通知下载并安装更新"),
        )

    def _on_message_clicked(self) -> None:
        if not self._pending_update_version:
            return
        self._pending_update_version = ""
        self.updateNotificationClicked.emit()

    # -- 宠物列表 -----------------------------------------------------
    def sync_pets(self, current_id: str) -> None:
        self._pets_menu.clear()
        self._pet_items = []
        for action in list(self._pet_group.actions()):
            self._pet_group.removeAction(action)
        for entry in self._library.all_entries():
            action = QAction(entry.name, self._pets_menu)
            action.setCheckable(True)
            action.setData(entry.id)
            action.setChecked(entry.id == current_id)
            # 占位图标：菜单展开时 _upgrade_pet_icons() 换成本宠物的 idle 首帧
            current = entry.id == current_id
            action.setIcon(
                menu_icon("check") if current else menu_icon("dot", dot_color(entry.id))
            )
            self._pet_items.append((action, entry, current))
            self._pet_group.addAction(action)
            self._pets_menu.addAction(action)
        current_entry = self._library.get(current_id)
        self._open_folder_action.setEnabled(
            current_entry is not None
            and not current_entry.meta.builtin
            and current_entry.meta.folder is not None
        )
        self._pets_menu.addSeparator()
        # 每次重建菜单都会新建这个动作，语言切换后靠 retranslate() 改文字
        self._more_action = self._pets_menu.addAction(tr("浏览全部宠物…"))
        self._more_action.setIcon(menu_icon("gear"))
        self._more_action.triggered.connect(self.settingsRequested.emit)

    def _upgrade_pet_icons(self) -> None:
        """菜单展开前换成精灵图图标（启动时不预解码，第一次展开才现算）。"""
        upgrade_pet_icons(self._pet_items)

    def _on_pet_action(self, action: QAction) -> None:
        pet_id = action.data()
        if pet_id:
            self.petSelected.emit(str(pet_id))

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.settingsRequested.emit()
        elif reason == QSystemTrayIcon.ActivationReason.MiddleClick:
            self.toggleRequested.emit()
