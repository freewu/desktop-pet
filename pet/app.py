"""应用控制器：把宠物窗口、托盘、设置页串起来。"""

from __future__ import annotations

from PySide6.QtCore import QObject, QPoint, Qt
from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox

from .config import AppSettings
from .library import PetLibrary
from .package import PetEntry
from .petwindow import PetWindow
from .settingsdialog import SettingsDialog
from .tray import PetTray


class PetApplication(QObject):
    def __init__(self, app: QApplication):
        super().__init__(app)
        self.app = app
        self.app.setQuitOnLastWindowClosed(False)

        self.settings = AppSettings.load()
        self.library = PetLibrary(tuple(self.settings.extra_dirs))
        self.library.scan()

        self.window = PetWindow(
            self.settings.pet_height,
            always_on_top=self.settings.always_on_top,
        )
        self.window.set_wander(self.settings.wander)
        self.window.set_click_through(self.settings.click_through)
        self.window.contextMenuRequested.connect(self._show_pet_menu)
        self.window.settingsRequested.connect(self.open_settings)
        self.window.petResized.connect(self._on_pet_resized)
        self.window.positionChanged.connect(self._remember_position)
        self.window.hiddenByUser.connect(lambda: self.tray.set_pet_visible(False))

        self.tray = PetTray(self.library)
        self.tray.toggleRequested.connect(self.toggle_pet_visibility)
        self.tray.petSelected.connect(self.switch_pet)
        self.tray.settingsRequested.connect(self.open_settings)
        self.tray.resetPositionRequested.connect(self.reset_position)
        self.tray.quitRequested.connect(self.quit)

        self._dialog: SettingsDialog | None = None
        self._current_entry: PetEntry | None = None

    # -- 启动 ---------------------------------------------------------
    def start(self) -> None:
        self.switch_pet(self.settings.pet_id, notify_errors=True)

        if self.settings.pos_x >= 0 and self.settings.pos_y >= 0:
            self.window.move(self.settings.pos_x, self.settings.pos_y)
        else:
            self.window.move_to_default_position()
        self.window.ensure_on_screen()
        self.window.show()

        if PetTray.is_available():
            self.tray.show()
            self.tray.set_pet_visible(True)
        else:
            # 没有托盘时，关闭宠物窗口等于退出，否则用户无法结束程序
            self.tray.hide()
            self.window.set_quit_on_close(True)

    # -- 宠物切换 -----------------------------------------------------
    @property
    def current_pet_id(self) -> str:
        return self._current_entry.id if self._current_entry else ""

    def switch_pet(self, pet_id: str, notify_errors: bool = False) -> None:
        entry = self.library.resolve(pet_id)
        package = entry.package()
        if package is None:
            if notify_errors:
                QMessageBox.warning(
                    None, "无法加载宠物", f"「{entry.name}」加载失败：\n{entry.error}"
                )
            if self._current_entry is not None:
                return
            package = self.library.builtin.package()
            if package is None:
                return
            entry = self.library.builtin

        self._current_entry = entry
        self.window.set_package(package)
        self.settings.pet_id = entry.id
        self.settings.save()

        self.tray.set_icon_from_package(package)
        self.tray.set_tooltip(f"桌面宠物 · {entry.name}")
        self.tray.sync_pets(entry.id)

    # -- 设置页 -------------------------------------------------------
    def show_settings_and_pet(self) -> None:
        """重复启动时：把宠物显示出来并弹出设置页。"""
        if not self.window.isVisible():
            self.window.show()
            self.tray.set_pet_visible(True)
        self.window.raise_()
        self.open_settings()

    def open_settings(self) -> None:
        if self._dialog is not None and self._dialog.isVisible():
            self._dialog.raise_()
            self._dialog.activateWindow()
            return
        dialog = SettingsDialog(self.library, self.settings)
        dialog.accepted.connect(lambda: self.apply_settings(dialog.result_settings()))
        dialog.finished.connect(self._on_dialog_finished)
        self._dialog = dialog
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()

    def _on_dialog_finished(self, _result: int) -> None:
        if self._dialog is not None:
            self._dialog.deleteLater()
            self._dialog = None

    def apply_settings(self, new_settings: AppSettings) -> None:
        changed_pet = new_settings.pet_id != self.current_pet_id
        self.settings = new_settings
        self.settings.save()

        self.window.set_pet_height(new_settings.pet_height)
        self.window.set_always_on_top(new_settings.always_on_top)
        self.window.set_wander(new_settings.wander)
        self.window.set_click_through(new_settings.click_through)
        self.window.ensure_on_screen()
        self.window.show()

        if changed_pet:
            self.switch_pet(new_settings.pet_id, notify_errors=True)
        else:
            self.tray.sync_pets(self.current_pet_id)
            self.tray.set_pet_visible(self.window.isVisible())

    # -- 托盘动作 -----------------------------------------------------
    def toggle_pet_visibility(self) -> None:
        if self.window.isVisible():
            self.window.hide()
        else:
            self.window.show()
            self.window.raise_()
        self.tray.set_pet_visible(self.window.isVisible())

    def reset_position(self) -> None:
        self.window.move_to_default_position()
        self._remember_position()
        if not self.window.isVisible():
            self.window.show()
            self.tray.set_pet_visible(True)

    def quit(self) -> None:
        self._remember_position()
        self.window.hide()
        self.tray.hide()
        if self._dialog is not None:
            self._dialog.close()
        self.app.quit()

    # -- 辅助 ---------------------------------------------------------
    def _remember_position(self) -> None:
        self.settings.pos_x = self.window.x()
        self.settings.pos_y = self.window.y()
        self.settings.save()

    def _on_pet_resized(self, height: int) -> None:
        self.settings.pet_height = height
        self.settings.save()

    def _show_pet_menu(self, global_pos: QPoint) -> None:
        menu = QMenu(self.window)
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)

        pets_menu = menu.addMenu("切换宠物")
        group = QActionGroup(pets_menu)
        group.setExclusive(True)
        for entry in self.library.all_entries():
            action = QAction(entry.name, pets_menu)
            action.setCheckable(True)
            action.setChecked(entry.id == self.current_pet_id)
            action.triggered.connect(lambda _checked=False, pid=entry.id: self._switch_from_menu(pid))
            group.addAction(action)
            pets_menu.addAction(action)

        menu.addSeparator()
        settings_action = menu.addAction("设置…")
        settings_action.triggered.connect(self.open_settings)
        hide_action = menu.addAction("隐藏宠物")
        hide_action.triggered.connect(self.toggle_pet_visibility)
        menu.addSeparator()
        quit_action = menu.addAction("退出")
        quit_action.triggered.connect(self.quit)
        menu.popup(global_pos)

    def _switch_from_menu(self, pet_id: str) -> None:
        self.switch_pet(pet_id, notify_errors=True)
        if not self.window.isVisible():
            self.window.show()
            self.tray.set_pet_visible(True)
