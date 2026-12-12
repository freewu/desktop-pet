"""系统托盘图标与菜单。"""

from __future__ import annotations

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QAction, QActionGroup, QIcon, QPixmap
from PySide6.QtWidgets import QMenu, QSystemTrayIcon, QWidget

from . import __version__
from .i18n import tr
from .library import PetLibrary
from .package import PetPackage
from .resources import app_icon


class PetTray(QObject):
    """托盘菜单：显示/隐藏、切换宠物、设置、退出。"""

    toggleRequested = Signal()
    petSelected = Signal(str)
    settingsRequested = Signal()
    resetPositionRequested = Signal()
    quitRequested = Signal()

    def __init__(self, library: PetLibrary, parent: QWidget | None = None):
        super().__init__(parent)
        self._library = library
        self._tooltip = tr("桌面宠物")
        self._tray = QSystemTrayIcon(parent)
        self._tray.setToolTip(self._tooltip_with_version())
        self._tray.setIcon(app_icon())
        self._tray.activated.connect(self._on_activated)

        self._menu = QMenu()
        self._visible_action = self._menu.addAction(tr("隐藏宠物"))
        self._visible_action.triggered.connect(self.toggleRequested.emit)

        self._pets_menu = self._menu.addMenu(tr("切换宠物"))
        self._menu.addSeparator()

        self._settings_action = self._menu.addAction(tr("设置…"))
        self._settings_action.triggered.connect(self.settingsRequested.emit)

        self._reset_action = self._menu.addAction(tr("重置宠物位置"))
        self._reset_action.triggered.connect(self.resetPositionRequested.emit)

        self._menu.addSeparator()
        self._quit_action = self._menu.addAction(tr("退出"))
        self._quit_action.triggered.connect(self.quitRequested.emit)

        self._menu.addSeparator()
        self._version_action = self._menu.addAction(self._version_text())
        self._version_action.setEnabled(False)

        self._tray.setContextMenu(self._menu)
        self._pet_group = QActionGroup(self._menu)
        self._pet_group.setExclusive(True)
        self._pet_group.triggered.connect(self._on_pet_action)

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

    def retranslate(self) -> None:
        """语言切换后重刷菜单文字（宠物名不翻译，数量也不变，不用重建列表）。"""
        visible = getattr(self, "_text_visible", True)
        self._visible_action.setText(tr("隐藏宠物") if visible else tr("显示宠物"))
        self._pets_menu.setTitle(tr("切换宠物"))
        self._settings_action.setText(tr("设置…"))
        self._reset_action.setText(tr("重置宠物位置"))
        self._quit_action.setText(tr("退出"))
        self._version_action.setText(self._version_text())
        self._tray.setToolTip(self._tooltip_with_version())
        more = getattr(self, "_more_action", None)
        if more is not None:
            more.setText(tr("浏览全部宠物…"))

    def notify(self, title: str, message: str) -> None:
        if QSystemTrayIcon.supportsMessages():
            self._tray.showMessage(title, message, self._tray.icon(), 4000)

    # -- 宠物列表 -----------------------------------------------------
    def sync_pets(self, current_id: str) -> None:
        self._pets_menu.clear()
        for action in list(self._pet_group.actions()):
            self._pet_group.removeAction(action)
        for entry in self._library.all_entries():
            action = QAction(entry.name, self._pets_menu)
            action.setCheckable(True)
            action.setData(entry.id)
            action.setChecked(entry.id == current_id)
            self._pet_group.addAction(action)
            self._pets_menu.addAction(action)
        self._pets_menu.addSeparator()
        # 每次重建菜单都会新建这个动作，语言切换后靠 retranslate() 改文字
        self._more_action = self._pets_menu.addAction(tr("浏览全部宠物…"))
        self._more_action.triggered.connect(self.settingsRequested.emit)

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
