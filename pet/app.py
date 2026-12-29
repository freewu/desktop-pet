"""应用控制器：把宠物窗口、托盘、设置页串起来。"""

from __future__ import annotations

import os
import threading
import time
from collections import deque
from pathlib import Path

from PySide6.QtCore import QObject, QPoint, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QActionGroup, QDesktopServices
from PySide6.QtWidgets import QApplication, QDialog, QMenu, QMessageBox

from . import __version__, updater
from .bridge import BridgeError, BridgeServer
from .bubble import SpeechBubble
from .config import AppSettings, config_path, last_load_error
from .i18n import AUTO_CODE, set_language, tr
from .library import PetLibrary
from .logs import get_logger
from .package import PetEntry, PetPackage
from .petwindow import PetWindow
from .settingsdialog import SettingsDialog
from .theme import MENU_STYLE, dot_color, menu_icon, pet_icon, upgrade_pet_icons
from .tray import PetTray
from .updatedialog import UpdateDialog

logger = get_logger("app")

#: 启动后延迟多久再后台查更新（先把宠物 / 托盘起来，别跟启动抢时间）。
AUTO_UPDATE_DELAY_MS = 4000

#: 消息队列相邻两条之间的额外间隔（留给气泡 180ms 淡出动画）。
QUEUE_GAP_MS = 250

#: 每隔多久把当前宠物的展示时长落盘一次（异常退出最多丢 1 分钟）
DISPLAY_SAVE_INTERVAL_MS = 60_000


class _UpdateChecker(QObject):
    """后台查 GitHub Release 最新版本（守护线程，不阻塞界面 / 不拖住退出）。"""

    checked = Signal(object)  # updater.UpdateInfo | None
    failed = Signal(str)

    def __init__(self, proxy: str = "", parent: QObject | None = None):
        super().__init__(parent)
        self._proxy = proxy or ""

    def start(self) -> None:
        threading.Thread(
            target=self._run, name="desktop-pet-update-check", daemon=True
        ).start()

    def _run(self) -> None:
        try:
            info = updater.check_for_update(proxy=self._proxy)
        except Exception as exc:  # noqa: BLE001 - 任何失败都回主线程提示（手动检查时）
            # UpdateError 的消息自己已经带「检查更新失败：」，这里别再加一层
            logger.warning("%s", exc, exc_info=exc)
            self.failed.emit(str(exc) or exc.__class__.__name__)
        else:
            self.checked.emit(info)


class PetApplication(QObject):
    #: 后台配置加载线程完成后通知主线程（跨线程自动走 QueuedConnection）
    settingsLoaded = Signal()

    def __init__(self, app: QApplication):
        super().__init__(app)
        self.app = app
        self.app.setQuitOnLastWindowClosed(False)

        # 配置在后台线程里加载，主程序先用默认值把界面起起来；读盘慢 / 出错都不会
        # 阻塞或影响主程序。正常情况下后台加载线程在窗口构造期间就已完成，
        # start() 开头会直接应用，和同步加载表现一致。
        self._settings_ready = threading.Event()
        self._loaded_settings: AppSettings | None = None
        self._loaded_config_error = ""
        self._settings_loaded = False
        self._config_error = ""
        self._config_warning: QMessageBox | None = None
        self._config_warning_scheduled = False
        self._auto_update_scheduled = False
        self.settings = AppSettings()
        self.settingsLoaded.connect(self._on_settings_loaded)
        threading.Thread(
            target=self._load_settings_worker,
            name="desktop-pet-config",
            daemon=True,
        ).start()
        # 先把界面语言定下来，后面所有控件、菜单、提示都按这个语言创建
        set_language(self.settings.language)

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
        self.window.petResized.connect(lambda *_: self._reposition_bubble())
        self.window.positionChanged.connect(self._remember_position)
        # 散步 / 拖拽的每一步都会发 moved（positionChanged 只在松手时发，且会写配置）
        self.window.moved.connect(self._reposition_bubble)
        self.window.hiddenByUser.connect(self._on_window_hidden)

        self.tray = PetTray(self.library)
        self.tray.toggleRequested.connect(self.toggle_pet_visibility)
        self.tray.petSelected.connect(self.switch_pet)
        self.tray.settingsRequested.connect(self.open_settings)
        self.tray.resetPositionRequested.connect(self.reset_position)
        self.tray.languageSelected.connect(self.select_language)
        self.tray.checkUpdateRequested.connect(lambda: self.check_for_updates(manual=True))
        self.tray.updateNotificationClicked.connect(self._on_update_notification_clicked)
        self.tray.alwaysOnTopToggled.connect(self.set_always_on_top)
        self.tray.openPetFolderRequested.connect(self.open_pet_folder)
        self.tray.quitRequested.connect(self.quit)
        self.tray.set_language(self.settings.language)
        self.tray.set_always_on_top(self.settings.always_on_top)

        # 宠物头顶的对话气泡（本地接口 / 预览按钮共用）
        self.bubble = SpeechBubble()
        self._apply_bubble_style()
        self._bridge: BridgeServer | None = None
        self._bridge_status = ""
        # 消息队列（设置页「交互 → 启用消息队列」）：待展示的气泡消息 + 当前这条的计时
        self._message_queue: deque[tuple[str, int, str, int, str, str, str]] = deque()
        self._queue_busy = False
        self._queue_timer = QTimer(self)
        self._queue_timer.setSingleShot(True)
        self._queue_timer.timeout.connect(self._on_queue_timer)

        # 展示时长统计：窗口可见时累计当前宠物的时间，隐藏 / 切换时结算
        self._display_pet_id: str | None = None
        self._display_started: float | None = None
        self._display_timer = QTimer(self)
        self._display_timer.setInterval(DISPLAY_SAVE_INTERVAL_MS)
        self._display_timer.timeout.connect(self._flush_display_time)

        self._dialog: SettingsDialog | None = None
        # 设置页拖动大小滑块时的「原高度」，取消 / 关闭时回滚用
        self._preview_base_height: int | None = None
        self._current_entry: PetEntry | None = None
        self._started = False
        self._hidden_by_user = False
        # 更新检测：最近一次发现的新版本 / 后台检查任务 / 更新对话框
        self._update_info: updater.UpdateInfo | None = None
        self._update_checker: _UpdateChecker | None = None
        self._manual_when_done = False
        self._manual_dismissed = False
        self._update_dialog: UpdateDialog | None = None

    # -- 配置加载（后台线程） ------------------------------------------
    def _load_settings_worker(self) -> None:
        try:
            loaded = AppSettings.load()
            error = last_load_error()
        except Exception as exc:  # noqa: BLE001 - 配置加载失败也绝不影响主程序
            logger.warning("加载配置失败，使用默认值：%s", exc, exc_info=exc)
            loaded = AppSettings()
            error = str(exc) or exc.__class__.__name__
        self._loaded_settings = loaded
        self._loaded_config_error = error
        self._settings_ready.set()
        try:
            self.settingsLoaded.emit()
        except RuntimeError:
            pass

    def _on_settings_loaded(self) -> None:
        if self._settings_loaded or not self._settings_ready.is_set():
            return
        self._apply_loaded_settings()

    def _apply_loaded_if_ready(self) -> bool:
        if self._settings_loaded:
            return True
        if not self._settings_ready.is_set():
            return False
        self._apply_loaded_settings()
        return True

    def _apply_loaded_settings(self) -> None:
        """把后台线程读到的配置应用到已经建好的界面上（不阻塞事件循环）。"""
        loaded = self._loaded_settings or AppSettings()
        self.settings = loaded
        self._config_error = self._loaded_config_error
        self._settings_loaded = True
        extra_dirs = tuple(Path(p).expanduser() for p in loaded.extra_dirs)
        if extra_dirs != tuple(self.library.extra_dirs):
            self.library.extra_dirs = extra_dirs
            self.library.scan()
        self.window.set_pet_height(loaded.pet_height)
        self.window.set_always_on_top(loaded.always_on_top)
        self.tray.set_always_on_top(loaded.always_on_top)
        self.window.set_wander(loaded.wander)
        self.window.set_click_through(loaded.click_through)
        self._apply_bubble_style()
        self._apply_language()
        if not self._started:
            return
        if loaded.pos_x >= 0 and loaded.pos_y >= 0:
            self.window.move(loaded.pos_x, loaded.pos_y)
        else:
            self.window.move_to_default_position()
        self.window.ensure_on_screen()
        self.switch_pet(loaded.pet_id, notify_errors=False)
        self._sync_display_tracking()
        self._sync_bridge()
        self._schedule_config_warning()
        self._maybe_auto_check_update()

    # -- 启动 ---------------------------------------------------------
    def start(self) -> None:
        # 正常情况下后台线程此时早已加载完，直接应用（不会阻塞）；没读完就先用默认值
        # 启动，等 settingsLoaded 信号到了再异步补上。
        self._apply_loaded_if_ready()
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
        self._started = True
        self._sync_display_tracking()
        self._sync_bridge()
        self._schedule_config_warning()
        self._maybe_auto_check_update()

    def _schedule_config_warning(self) -> None:
        """配置文件损坏的提示放到事件循环里异步弹，且不阻塞主程序。"""
        if not self._config_error or self._config_warning_scheduled:
            return
        self._config_warning_scheduled = True
        QTimer.singleShot(0, self._warn_config_error)

    def _warn_config_error(self) -> None:
        """配置文件损坏时用非模态系统弹窗告知用户已按默认配置启动。"""
        if not self._config_error or self._config_warning is not None:
            return
        title = tr("配置文件损坏")
        box = QMessageBox(
            QMessageBox.Icon.Warning,
            title,
            tr(
                "配置文件无法解析，已按默认配置启动。\n{path}\n\n{error}",
                path=str(config_path()),
                error=self._config_error,
            ),
            QMessageBox.StandardButton.Ok,
        )
        # macOS 的 offscreen 平台下构造参数里的标题会丢，显式再设一次（真机同样生效）
        box.setWindowTitle(title)
        box.setWindowModality(Qt.WindowModality.NonModal)
        box.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        box.finished.connect(lambda *_: setattr(self, "_config_warning", None))
        self._config_warning = box
        box.show()

    # -- 展示时长统计（排行榜） ---------------------------------------
    def _add_display_elapsed(self) -> None:
        """把当前这段可见时间结算进配置，并把起点挪到当下（继续计时）。"""
        if self._display_started is None or not self._display_pet_id:
            return
        now = time.monotonic()
        elapsed = int(now - self._display_started)
        if elapsed <= 0:
            return
        usage = self.settings.pet_display_seconds
        usage[self._display_pet_id] = max(0, int(usage.get(self._display_pet_id, 0))) + elapsed
        self._display_started = now
        if self._settings_loaded:
            self._save_settings()

    def _flush_display_time(self) -> None:
        """计时器兜底落盘 / 打开设置页前结算当前宠物已展示的时间。"""
        self._add_display_elapsed()

    def _display_usage_snapshot(self) -> dict[str, int]:
        """排行榜要显示的实时秒数（包含尚未落盘的当前会话，不写盘）。"""
        usage = {
            str(pet_id): max(0, int(seconds))
            for pet_id, seconds in self.settings.pet_display_seconds.items()
        }
        if self._display_pet_id and self._display_started is not None:
            elapsed = int(time.monotonic() - self._display_started)
            if elapsed > 0:
                usage[self._display_pet_id] = usage.get(self._display_pet_id, 0) + elapsed
        return usage

    def _sync_display_tracking(self) -> None:
        """按窗口可见性与当前宠物开始 / 暂停 / 切换展示计时。"""
        active = (
            self._started
            and self._settings_loaded
            and self.window.isVisible()
            and not self._hidden_by_user
        )
        target = self.current_pet_id if active else ""
        if target == (self._display_pet_id or ""):
            if not target:
                self._display_timer.stop()
            elif self._display_started is None:
                self._display_started = time.monotonic()
                self._display_timer.start()
            return
        self._add_display_elapsed()
        self._display_pet_id = target or None
        if target:
            self._display_started = time.monotonic()
            self._display_timer.start()
        else:
            self._display_started = None
            self._display_timer.stop()

    def _stop_display_tracking(self) -> None:
        """退出前结算最后一段展示时间并停掉计时器。"""
        self._add_display_elapsed()
        self._display_pet_id = None
        self._display_started = None
        self._display_timer.stop()

    # -- 宠物切换 -----------------------------------------------------
    @property
    def current_pet_id(self) -> str:
        return self._current_entry.id if self._current_entry else ""

    def switch_pet(self, pet_id: str, notify_errors: bool = False) -> bool:
        """切换宠物。返回是否切换成功。

        新宠物加载失败（或图集里没有可见画面）时保留当前宠物，
        避免桌面上突然空空如也。
        """
        entry = self.library.resolve(pet_id)
        package, problem = self._loadable_package(entry)
        if package is None:
            logger.warning("宠物「%s」无法加载：%s", pet_id, problem)
            if self._current_entry is not None:
                if notify_errors:
                    QMessageBox.warning(None, tr("无法切换宠物"), problem)
                self._refresh_window()
                return False
            # 启动阶段一只可用宠物都没有：回退到内置宠物
            entry = self.library.builtin
            package = entry.package()
            if package is None:  # 理论上不会发生
                self._refresh_window()
                return False

        self._current_entry = entry
        applied = self.window.set_package(package)
        if not applied:
            # 理论上已被 _loadable_package 拦住，这里再兜一层
            fallback = self.library.builtin.package()
            if fallback is not None:
                entry = self.library.builtin
                package = fallback
                self._current_entry = entry
                self.window.set_package(package)

        self.settings.pet_id = entry.id
        self._save_settings()

        self.tray.set_icon_from_package(package)
        self.tray.set_tooltip(f"{tr('桌面宠物')} · {entry.name}")
        self.tray.sync_pets(entry.id)
        self._refresh_window()
        self._sync_display_tracking()
        return True

    def _loadable_package(self, entry: PetEntry) -> tuple[PetPackage | None, str]:
        """加载宠物包并确认里面有可显示的画面。"""
        package = entry.package()
        if package is None:
            reason = entry.error or tr("未知错误")
            return None, tr("「{name}」加载失败：\n{reason}", name=entry.name, reason=reason)
        if package.first_visible_state() is None:
            return None, tr(
                "「{name}」的精灵图里没有可见画面，请检查 spritesheet", name=entry.name
            )
        return package, ""

    def _refresh_window(self) -> None:
        """切换宠物后确保宠物窗口仍在桌面上（可见 + 置顶 + 在屏幕内）。"""
        if self._started and not self._hidden_by_user:
            self.window.ensure_on_screen()
            self.window.refresh_native_window()
        self.tray.set_pet_visible(self.window.isVisible() and not self._hidden_by_user)

    # -- 本地接口 + 对话气泡 -------------------------------------------
    def _sync_bridge(self) -> None:
        """按当前配置起 / 停本地接口（端口或 token 变了就重启）。"""
        port = int(self.settings.bridge_port)
        token = self.settings.bridge_token or ""
        bridge = self._bridge
        if bridge is not None and bridge.running and bridge.port == port and bridge.token == token:
            return
        self._stop_bridge()
        if port <= 0:
            self._bridge_status = ""
            return
        bridge = BridgeServer(token=token, port=port, parent=self)
        bridge.messageReceived.connect(self._on_bridge_message)
        bridge.actionReceived.connect(self._on_bridge_action)
        try:
            bridge.start()
        except BridgeError as exc:
            self._bridge_status = tr("启动失败：{error}", error=exc)
            logger.warning("本地接口没起来：%s", exc, exc_info=exc)
            bridge.deleteLater()
            return
        self._bridge = bridge
        self._bridge_status = tr("运行中：127.0.0.1:{port}", port=bridge.port)
        logger.info("本地接口监听 127.0.0.1:%s", bridge.port)

    def _stop_bridge(self) -> None:
        bridge, self._bridge = self._bridge, None
        if bridge is not None:
            bridge.stop()
            bridge.deleteLater()

    def _on_bubble_style_preview(self, background: str, opacity: int) -> None:
        """设置页调气泡颜色 / 透明度：立刻生效（不写配置）。"""
        self.bubble.set_style(background, opacity)

    def _apply_bubble_style(self) -> None:
        """把配置里的底色 / 不透明度同步给气泡。"""
        self.bubble.set_style(self.settings.bubble_bg, self.settings.bubble_opacity)

    def _on_bridge_message(
        self,
        text: str,
        seconds: int,
        background: str = "",
        opacity: int = 0,
        link: str = "",
        link_text: str = "",
        link_color: str = "",
    ) -> None:
        geometry = self._pet_geometry()
        if geometry is None:
            # 用户主动隐藏了宠物，就别莫名其妙弹出气泡
            logger.debug("宠物已隐藏，忽略气泡消息：%s", text[:24])
            return
        message = (text, seconds, background, opacity, link, link_text, link_color)
        if self.settings.message_queue:
            self._message_queue.append(message)
            logger.debug("气泡消息入队（待展示 %d 条）", len(self._message_queue))
            self._show_next_queued_message()
            return
        self._show_bridge_message(*message)

    def _show_bridge_message(
        self,
        text: str,
        seconds: int,
        background: str = "",
        opacity: int = 0,
        link: str = "",
        link_text: str = "",
        link_color: str = "",
    ) -> float:
        """把一条消息交给气泡，返回实际驻留秒数（0 = 没显示）。"""
        geometry = self._pet_geometry()
        if geometry is None:
            return 0.0
        effective = float(seconds or self.settings.bubble_seconds)
        self.bubble.show_message(
            text,
            effective,
            geometry,
            # 接口没传就用设置里的默认样式
            background=background or None,
            opacity=opacity or None,
            link=link or None,
            link_text=link_text,
            link_color=link_color or None,
        )
        self._raise_bubble()
        return effective

    def _show_next_queued_message(self) -> None:
        """队列空闲时取下一条展示，并按这条的驻留时长启动下一次计时。"""
        if self._queue_busy:
            return
        while self._message_queue:
            message = self._message_queue.popleft()
            shown = self._show_bridge_message(*message)
            if shown > 0:
                self._queue_busy = True
                self._queue_timer.start(
                    int(max(1.0, shown) * 1000) + QUEUE_GAP_MS
                )
                return
        self._queue_busy = False

    def _on_queue_timer(self) -> None:
        """当前这条气泡已驻留够时间：清零忙碌标记，继续展示下一条。"""
        self._queue_busy = False
        self._show_next_queued_message()

    def _clear_message_queue(self) -> None:
        self._message_queue.clear()
        self._queue_timer.stop()
        self._queue_busy = False

    def _on_bridge_action(self, action: str, loop: bool) -> None:
        if not self.window.isVisible():
            logger.debug("宠物已隐藏，忽略动作请求：%s", action)
            return
        if not self.window.perform_action(action, loop=loop):
            logger.info("当前宠物做不了这个动作：%s", action)

    def _on_action_previewed(self, action: str, loop: bool) -> None:
        """设置页「交互 → 动作」：立刻让桌面上的宠物做一次（不写配置）。

        宠物被隐藏时先把窗口请出来：这是用户显式点的按钮，不是来消息，
        什么都不发生只会让人以为功能坏了。
        """
        if not self.window.isVisible():
            self._hidden_by_user = False
            self._show_pet()
        if not self.window.perform_action(action, loop=loop):
            logger.info("当前宠物做不了这个动作：%s", action)

    def _on_bubble_preview(self, text: str) -> None:
        # 预览时宠物可能被隐藏，退而用设置页的位置，至少让用户看见效果
        geometry = self._pet_geometry()
        if geometry is None and self._dialog is not None:
            geometry = self._dialog.frameGeometry()
        self.bubble.show_message(text, self.settings.bubble_seconds, geometry)
        self._raise_bubble()

    def _pet_geometry(self):
        return self.window.frameGeometry() if self.window.isVisible() else None

    def _raise_bubble(self) -> None:
        """气泡要稳定浮在宠物上方（置顶窗口之间也要争一下层级）。"""
        if self.bubble.isVisible():
            self.bubble.raise_()

    def _reposition_bubble(self) -> None:
        if not self.bubble.isVisible():
            return
        geometry = self._pet_geometry()
        if geometry is None:
            self.bubble.hide_now()
            return
        self.bubble.follow(geometry)

    # -- 设置页 -------------------------------------------------------
    def show_settings_and_pet(self) -> None:
        """重复启动时：把宠物显示出来并弹出设置页。"""
        if not self.window.isVisible():
            self._show_pet()
        self._hidden_by_user = False
        self.window.raise_()
        self.open_settings()

    def open_settings(self) -> None:
        if self._dialog is not None and self._dialog.isVisible():
            self._dialog.raise_()
            self._dialog.activateWindow()
            return
        dialog = SettingsDialog(
            self.library,
            self.settings,
            bridge_status=self._bridge_status,
            usage_provider=self._display_usage_snapshot,
        )
        dialog.accepted.connect(lambda: self.apply_settings(dialog.result_settings()))
        dialog.bubblePreview.connect(self._on_bubble_preview)
        dialog.bubbleStylePreview.connect(self._on_bubble_style_preview)
        dialog.actionPreviewed.connect(self._on_action_previewed)
        dialog.petChanged.connect(self._on_pet_changed)
        dialog.petMetaChanged.connect(self._on_pet_meta_changed)
        dialog.heightPreviewed.connect(self._on_height_previewed)
        dialog.checkUpdateRequested.connect(lambda: self.check_for_updates(manual=True))
        dialog.finished.connect(self._on_dialog_finished)
        self._preview_base_height = self.window.pet_height()
        self._dialog = dialog
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()

    def _on_pet_changed(self, pet_id: str) -> None:
        """设置页里换了宠物（例如刚导入一只）：立刻切到它并落盘。"""
        if not pet_id or pet_id == self.current_pet_id:
            return
        if self.switch_pet(pet_id, notify_errors=True) and not self.window.isVisible() and not self._hidden_by_user:
            self._show_pet()

    def _on_pet_meta_changed(self, pet_id: str) -> None:
        """设置页改了名称 / 介绍并写回 pet.json：刷新悬停提示与托盘菜单。"""
        if not pet_id:
            return
        entry = self.library.get(pet_id)
        if entry is None:
            return
        if pet_id == self.current_pet_id:
            # 设置页重扫过宠物库，控制器手上的旧条目换成最新的
            self._current_entry = entry
            package = self.window.package
            if package is not None:
                package.meta = entry.meta
            self.window.setToolTip(entry.name)
            self.tray.set_tooltip(f"{tr('桌面宠物')} · {entry.name}")
        self.tray.sync_pets(self.current_pet_id)

    def _on_height_previewed(self, height: int) -> None:
        """设置页拖动滑块时实时缩放桌宠（仅预览，不写配置）。"""
        if self._preview_base_height is None:
            return
        self.window.set_pet_height(height)
        self.window.ensure_on_screen()

    def _on_dialog_finished(self, result: int) -> None:
        if (
            result != int(QDialog.DialogCode.Accepted.value)
            and self._preview_base_height is not None
        ):
            # 取消 / 直接关闭：把预览期间的尺寸退回去
            self.window.set_pet_height(self._preview_base_height)
            self.window.ensure_on_screen()
        self._preview_base_height = None
        # 气泡颜色 / 透明度也是预览；取消或直接关闭时按配置回滚
        self._apply_bubble_style()
        if self._dialog is not None:
            self._dialog.deleteLater()
            self._dialog = None

    def apply_settings(self, new_settings: AppSettings) -> None:
        changed_pet = new_settings.pet_id != self.current_pet_id
        changed_language = new_settings.language != self.settings.language
        # 设置页的配置快照里没有最新统计：先结算当前会话再把累计时长带过去
        self._add_display_elapsed()
        new_settings.pet_display_seconds = dict(self.settings.pet_display_seconds)
        self.settings = new_settings
        self._settings_loaded = True
        self._save_settings()
        if not self.settings.message_queue:
            # 关掉消息队列后不再补播旧消息，避免过一会儿突然冒出气泡
            self._clear_message_queue()

        self.window.set_pet_height(new_settings.pet_height)
        self.window.set_always_on_top(new_settings.always_on_top)
        self.tray.set_always_on_top(new_settings.always_on_top)
        self.window.set_wander(new_settings.wander)
        self.window.set_click_through(new_settings.click_through)
        self._apply_bubble_style()
        self.window.ensure_on_screen()
        self.window.show()

        self._sync_bridge()
        if changed_language:
            self._apply_language()

        if changed_pet:
            self.switch_pet(new_settings.pet_id, notify_errors=True)
        else:
            self.tray.sync_pets(self.current_pet_id)
            self.tray.set_pet_visible(self.window.isVisible())
        self._sync_display_tracking()

    def _apply_language(self) -> None:
        """切换界面语言：托盘菜单、宠物右键菜单、悬停提示下一帧就跟着变。

        设置页本身不重建（用户正站在里面点按钮，重建会把人吓一跳）：它自己再打开
        一次就是新语言，这条写在「基本 → 语言」的提示里。
        """
        code = set_language(self.settings.language)
        logger.info("界面语言：%s", code)
        self.tray.set_language(self.settings.language)
        self.tray.retranslate()
        self.window.retranslate()
        if self._current_entry is not None:
            self.tray.set_tooltip(f"{tr('桌面宠物')} · {self._current_entry.name}")

    def select_language(self, code: str) -> None:
        """托盘菜单里直接切语言：立刻生效并写配置，不用打开设置页。"""
        code = code or AUTO_CODE
        if code == self.settings.language:
            return
        self.settings.language = code
        self._save_settings()
        self._apply_language()
        # 设置页正开着就把它的下拉拨过去，否则点「确定」会把语言又改回来
        if self._dialog is not None and self._dialog.isVisible():
            self._dialog.sync_language(code)

    # -- 托盘动作 -----------------------------------------------------
    def set_always_on_top(self, enabled: bool) -> None:
        """宠物右键菜单 / 托盘里直接切换置顶：立刻生效并写配置。"""
        enabled = bool(enabled)
        changed = self.settings.always_on_top != enabled
        self.settings.always_on_top = enabled
        self.window.set_always_on_top(enabled)
        self.tray.set_always_on_top(enabled)
        if self._dialog is not None and self._dialog.isVisible():
            self._dialog.sync_always_on_top(enabled)
        if changed:
            self._save_settings()

    def open_pet_folder(self) -> bool:
        """打开当前宠物所在的文件夹（内置宠物没有目录，返回 False）。"""
        entry = self.library.get(self.current_pet_id) or self._current_entry
        if entry is None or entry.meta.builtin or entry.meta.folder is None:
            return False
        return QDesktopServices.openUrl(QUrl.fromLocalFile(str(entry.meta.folder)))

    def toggle_pet_visibility(self) -> None:
        if self.window.isVisible():
            self.window.hide()
            self._hidden_by_user = True
        else:
            self._hidden_by_user = False
            self._show_pet()
        self.tray.set_pet_visible(self.window.isVisible())
        self._sync_display_tracking()

    def _show_pet(self) -> None:
        """把宠物显示出来并保持置顶（不会因为标志变更而留在隐藏状态）。"""
        self.window.ensure_on_screen()
        self.window.refresh_native_window()
        self.tray.set_pet_visible(True)
        self._sync_display_tracking()

    def _on_window_hidden(self) -> None:
        self._clear_message_queue()
        self.bubble.hide_now()
        self._hidden_by_user = True
        self.tray.set_pet_visible(False)
        self._sync_display_tracking()

    def reset_position(self) -> None:
        self.window.move_to_default_position()
        self._remember_position()
        if not self.window.isVisible():
            self._hidden_by_user = False
            self._show_pet()

    def quit(self) -> None:
        self._stop_display_tracking()
        self._remember_position()
        self._clear_message_queue()
        self._stop_bridge()
        self.bubble.hide_now()
        self.window.hide()
        self.tray.hide()
        if self._dialog is not None:
            self._dialog.close()
        if self._update_dialog is not None:
            # 还在下载的话先取消并等线程收尾，别让 QThread 在进程退出时被销毁
            self._update_dialog.cancel_download(3000)
            self._update_dialog.close()
        self.app.quit()

    # -- 更新检测 -----------------------------------------------------
    def _maybe_auto_check_update(self) -> None:
        if self._auto_update_scheduled or not self._settings_loaded:
            return
        if not self.settings.check_updates:
            return
        if os.environ.get(updater.OFFLINE_ENV):
            logger.debug("离线模式（%s），跳过自动检查更新", updater.OFFLINE_ENV)
            return
        self._auto_update_scheduled = True
        QTimer.singleShot(
            AUTO_UPDATE_DELAY_MS, lambda: self.check_for_updates(manual=False)
        )

    def check_for_updates(self, manual: bool = False) -> None:
        """在后台子线程检查 GitHub Release，主线程一格都不等。

        ``manual=False`` 是启动时的自动检查：有新版本就弹托盘通知；
        ``manual=True`` 是用户点「检查更新…」：立刻弹「正在检查更新…」窗口，
        结果回来后原地换掉正文。
        """
        if self._update_checker is not None:
            if manual:
                self._manual_when_done = True
                self._manual_dismissed = False
                self._show_checking_dialog()
            return
        if manual and os.environ.get(updater.OFFLINE_ENV):
            self._open_update_dialog(None, error=tr("当前离线，无法检查更新"))
            return
        if manual:
            self._manual_dismissed = False
            self._show_checking_dialog()
        checker = _UpdateChecker(self.settings.proxy)
        # 明确排队回主线程：信号是在守护线程里发出的，不能直接改 UI / 托盘
        checker.checked.connect(
            lambda info, c=checker: self._on_update_checked(info, manual, c),
            Qt.ConnectionType.QueuedConnection,
        )
        checker.failed.connect(
            lambda message, c=checker: self._on_update_check_failed(message, manual, c),
            Qt.ConnectionType.QueuedConnection,
        )
        self._update_checker = checker
        checker.start()

    def _finish_update_checker(self, checker: _UpdateChecker) -> bool:
        if self._update_checker is checker:
            self._update_checker = None
        checker.deleteLater()
        manual = bool(self._manual_when_done)
        self._manual_when_done = False
        return manual

    def _show_checking_dialog(self) -> None:
        """手动检查：不等结果，先把「正在检查更新…」窗口显示出来。"""
        dialog = self._update_dialog
        if dialog is not None and dialog.isVisible():
            dialog.raise_()
            dialog.activateWindow()
            return
        self._open_update_dialog(None, checking=True)

    def _show_update_result(
        self, info: updater.UpdateInfo | None, error: str = ""
    ) -> None:
        """手动检查的结果：还在等的那一刻就原地更新，否则新开结果窗口。"""
        if self._manual_dismissed:
            self._manual_dismissed = False
            return
        dialog = self._update_dialog
        if dialog is not None and dialog.isVisible() and dialog.is_checking:
            dialog.apply_result(info, error)
            dialog.raise_()
            dialog.activateWindow()
            return
        self._open_update_dialog(info, error=error)

    def _on_update_checked(
        self, info: updater.UpdateInfo | None, manual: bool, checker: _UpdateChecker
    ) -> None:
        manual = self._finish_update_checker(checker) or manual
        if info is None:
            if manual:
                self._show_update_result(None)
            return
        self._update_info = info
        if manual:
            self._show_update_result(info)
        else:
            self.tray.notify_update(info.version)

    def _on_update_check_failed(
        self, message: str, manual: bool, checker: _UpdateChecker
    ) -> None:
        manual = self._finish_update_checker(checker) or manual
        if manual:
            self._show_update_result(None, error=message)

    def _on_update_notification_clicked(self) -> None:
        """用户点了「发现新版本」的托盘通知：打开更新对话框。"""
        info = self._update_info
        if info is None:
            self.check_for_updates(manual=True)
        else:
            self._open_update_dialog(info)

    def _open_update_dialog(
        self,
        info: updater.UpdateInfo | None,
        error: str = "",
        *,
        checking: bool = False,
    ) -> None:
        if self._update_dialog is not None and self._update_dialog.isVisible():
            self._update_dialog.raise_()
            self._update_dialog.activateWindow()
            return
        dialog = UpdateDialog(
            info,
            current=__version__,
            error=error,
            checking=checking,
            proxy=self.settings.proxy,
        )
        dialog.installScheduled.connect(self.quit)
        dialog.finished.connect(self._on_update_dialog_finished)
        self._update_dialog = dialog
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()

    def _on_update_dialog_finished(self, result: int) -> None:
        dialog = self._update_dialog
        if dialog is not None:
            # 还在「正在检查更新…」时用户就关了：结果回来别再弹出来
            if dialog.is_checking:
                self._manual_dismissed = True
            dialog.deleteLater()
            self._update_dialog = None

    # -- 辅助 ---------------------------------------------------------
    def _save_settings(self) -> None:
        """配置还没从后台线程读完时绝不写盘，避免默认值覆盖用户配置。"""
        if not self._settings_loaded:
            return
        self.settings.save()

    def _remember_position(self) -> None:
        self.settings.pos_x = self.window.x()
        self.settings.pos_y = self.window.y()
        self._save_settings()

    def _on_pet_resized(self, height: int) -> None:
        self.settings.pet_height = height
        self._save_settings()

    def _show_pet_menu(self, global_pos: QPoint) -> None:
        menu = self._build_pet_menu()
        menu.popup(global_pos)

    def _build_pet_menu(self) -> QMenu:
        """宠物头顶的右键菜单：和托盘同一套深色样式 + 彩色图标。"""
        menu = QMenu(self.window)
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        menu.setStyleSheet(MENU_STYLE)

        pets_menu = menu.addMenu(tr("切换宠物"))
        pets_menu.setIcon(menu_icon("paw"))
        group = QActionGroup(pets_menu)
        group.setExclusive(True)
        pet_items: list[tuple[QAction, object, bool]] = []
        for entry in self.library.all_entries():
            action = QAction(entry.name, pets_menu)
            action.setCheckable(True)
            action.setChecked(entry.id == self.current_pet_id)
            current = entry.id == self.current_pet_id
            # 占位图标：子菜单展开时才换成本宠物的 idle 首帧（菜单秒开）
            action.setIcon(
                menu_icon("check") if current else menu_icon("dot", dot_color(entry.id))
            )
            action.triggered.connect(lambda _checked=False, pid=entry.id: self._switch_from_menu(pid))
            group.addAction(action)
            pets_menu.addAction(action)
            pet_items.append((action, entry, current))
        pets_menu.aboutToShow.connect(lambda: upgrade_pet_icons(pet_items))

        menu.addSeparator()
        settings_action = menu.addAction(tr("设置…"))
        settings_action.setIcon(menu_icon("gear"))
        settings_action.triggered.connect(self.open_settings)
        top_action = menu.addAction(tr("始终显示在最前面"))
        top_action.setCheckable(True)
        top_action.setChecked(bool(self.settings.always_on_top))
        top_action.setIcon(
            menu_icon("check") if self.settings.always_on_top else menu_icon("pin")
        )
        top_action.triggered.connect(self.set_always_on_top)
        current_entry = self.library.get(self.current_pet_id) or self._current_entry
        has_folder = (
            current_entry is not None
            and not current_entry.meta.builtin
            and current_entry.meta.folder is not None
        )
        folder_action = menu.addAction(tr("打开所在目录"))
        folder_action.setIcon(menu_icon("folder"))
        folder_action.setEnabled(has_folder)
        folder_action.triggered.connect(self.open_pet_folder)
        visible = self.window.isVisible()
        hide_action = menu.addAction(tr("隐藏宠物") if visible else tr("显示宠物"))
        hide_action.setIcon(menu_icon("eye" if visible else "eye-off"))
        hide_action.triggered.connect(self.toggle_pet_visibility)
        menu.addSeparator()
        update_action = menu.addAction(tr("检查更新…"))
        update_action.setIcon(menu_icon("update"))
        update_action.triggered.connect(lambda: self.check_for_updates(manual=True))
        quit_action = menu.addAction(tr("退出"))
        quit_action.setIcon(menu_icon("power"))
        quit_action.triggered.connect(self.quit)
        return menu

    def _switch_from_menu(self, pet_id: str) -> None:
        switched = self.switch_pet(pet_id, notify_errors=True)
        if switched and not self.window.isVisible() and not self._hidden_by_user:
            self._show_pet()
