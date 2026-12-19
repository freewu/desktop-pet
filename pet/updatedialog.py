"""检查更新 / 下载并安装的对话框。

界面只负责展示与触发：真正的网络、解压、写替换脚本都在 :mod:`pet.updater` 里，
检查更新和下载 / 解压都在后台线程里跑，避免卡住界面；手动检查先用 ``checking=True``
弹出「正在检查更新…」窗口，结果回来由 :meth:`UpdateDialog.apply_result` 原地换掉正文。
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QThread, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from . import RELEASES_URL, __version__
from . import updater
from .i18n import tr
from .logs import get_logger
from .settingsdialog import STYLE

logger = get_logger("update")

#: 还在跑的下载线程：对话框关掉 / 被销毁后也要有引用，免得 QThread 提前析构
_ACTIVE_WORKERS: list["_DownloadWorker"] = []


def _release_worker(worker: "_DownloadWorker") -> None:
    if worker in _ACTIVE_WORKERS:
        _ACTIVE_WORKERS.remove(worker)
    worker.deleteLater()


class _DownloadWorker(QThread):
    """后台下载更新 zip 并解压到暂存目录（不创建任何 QPixmap / 窗口）。"""

    progressed = Signal(int, int)  # 已下载字节 / 总字节（0 = 未知）
    staged = Signal(str)  # 解压后的可执行文件路径
    failed = Signal(str)
    cancelled = Signal()

    def __init__(
        self,
        asset: updater.UpdateAsset,
        staging_dir: Path | None = None,
        parent: QWidget | None = None,
        proxy: str = "",
    ):
        super().__init__(parent)
        self._asset = asset
        self._staging_dir = staging_dir
        self._proxy = proxy or ""
        self._cancel = False

    def cancel(self) -> None:
        self._cancel = True

    def run(self) -> None:
        try:
            archive = updater.download_update(
                self._asset,
                progress=self._on_progress,
                should_cancel=lambda: self._cancel,
                proxy=self._proxy,
            )
            payload = updater.stage_update(archive, self._staging_dir)
        except updater.UpdateCancelled:
            self.cancelled.emit()
        except Exception as exc:  # noqa: BLE001 - 线程里所有失败都转成消息回主线程
            logger.warning("下载 / 解压更新失败：%s", exc, exc_info=exc)
            self.failed.emit(str(exc) or exc.__class__.__name__)
        else:
            self.staged.emit(str(payload))

    def _on_progress(self, done: int, total: int) -> None:
        self.progressed.emit(int(done), int(total))


class UpdateDialog(QDialog):
    """「检查更新」结果 / 下载安装进度对话框。"""

    #: 更新脚本已启动，控制器应该立刻退出程序让脚本替换可执行文件
    installScheduled = Signal()

    def __init__(
        self,
        info: updater.UpdateInfo | None,
        *,
        current: str = __version__,
        error: str = "",
        checking: bool = False,
        parent: QWidget | None = None,
        can_install: bool | None = None,
        proxy: str = "",
    ):
        super().__init__(parent)
        self.setWindowTitle(tr("检查更新"))
        self.setModal(False)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        self.setStyleSheet(STYLE)
        self.setMinimumWidth(520)

        self._info = info
        self._current = current
        self._error = error
        # 手动检查还没结果时先开一个「正在检查更新…」窗口，主线程一格都不等
        self._checking = bool(checking) and info is None and not error
        self._can_install = updater.can_self_update() if can_install is None else can_install
        self._proxy = proxy or ""
        self._asset = info.asset_for() if info is not None else None
        self._worker: _DownloadWorker | None = None
        self._installing = False
        self._scheduled = False
        self._container: QWidget | None = None

        self._outer = QVBoxLayout(self)
        self._outer.setContentsMargins(0, 0, 0, 0)
        self._build_ui()

    @property
    def is_checking(self) -> bool:
        """还在等后台检查结果（窗口里显示「正在检查更新…」）。"""
        return self._checking

    def apply_result(
        self, info: updater.UpdateInfo | None, error: str = ""
    ) -> None:
        """后台检查回来了：原地换成结果，不重建窗口、不闪。"""
        if not self._checking:
            return
        self._info = info
        self._error = error
        self._checking = False
        self._asset = info.asset_for() if info is not None else None
        self._build_ui()

    # -- UI -----------------------------------------------------------
    def _build_ui(self) -> None:
        container = self._container
        if container is not None:
            self._outer.removeWidget(container)
            container.setParent(None)
            container.deleteLater()
        self._container = container = QWidget(self)
        self._outer.addWidget(container)
        layout = QVBoxLayout(container)
        layout.setContentsMargins(20, 18, 20, 16)
        layout.setSpacing(10)
        self.notes_view: QPlainTextEdit | None = None

        self.title_label = QLabel(self._title())
        self.title_label.setObjectName("infoTitle")
        self.title_label.setWordWrap(True)
        layout.addWidget(self.title_label)

        self.body_label = QLabel(self._body())
        self.body_label.setObjectName("infoText")
        self.body_label.setWordWrap(True)
        if self._error:
            self.body_label.setStyleSheet("color: #f87171;")
        layout.addWidget(self.body_label)

        if self._info is not None:
            notes = self._info.notes
            if notes:
                self.notes_view = QPlainTextEdit()
                self.notes_view.setReadOnly(True)
                self.notes_view.setPlainText(notes)
                self.notes_view.setMaximumHeight(190)
                self.notes_view.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
                layout.addWidget(self.notes_view)
            else:
                empty = QLabel(tr("这个版本没有附发行说明。"))
                empty.setObjectName("hint")
                empty.setWordWrap(True)
                layout.addWidget(empty)

        self.hint_label = QLabel(self._hint())
        self.hint_label.setObjectName("hint")
        self.hint_label.setWordWrap(True)
        self.hint_label.setVisible(bool(self.hint_label.text()))
        layout.addWidget(self.hint_label)

        self.progress = QProgressBar()
        if self._checking:
            self.progress.setRange(0, 0)  # 忙碌态：不确定还要等多久
            self.progress.setVisible(True)
        else:
            self.progress.setRange(0, 100)
            self.progress.setValue(0)
            self.progress.setVisible(False)
        layout.addWidget(self.progress)

        self.status_label = QLabel("")
        self.status_label.setObjectName("hint")
        self.status_label.setWordWrap(True)
        self.status_label.setVisible(False)
        layout.addWidget(self.status_label)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.page_button = QPushButton(tr("打开下载页"))
        self.page_button.clicked.connect(self._open_page)
        self.page_button.setVisible(not self._checking and self._info is not None)
        actions.addWidget(self.page_button)
        actions.addStretch(1)

        self.install_button = QPushButton(tr("下载并安装"))
        self.install_button.setObjectName("primary")
        self.install_button.setEnabled(
            not self._checking and self._can_install and self._asset is not None
        )
        self.install_button.clicked.connect(self._start_install)
        self.install_button.setVisible(not self._checking and self._info is not None)
        actions.addWidget(self.install_button)

        self.close_button = QPushButton(self._close_text())
        self.close_button.clicked.connect(self.reject)
        if self._info is None and not self._checking:
            self.close_button.setObjectName("primary")
        actions.addWidget(self.close_button)
        layout.addLayout(actions)

        self.setMinimumHeight(0)
        self.adjustSize()

    def _close_text(self) -> str:
        if self._checking:
            return tr("取消")
        return tr("稍后") if self._info is not None else tr("关闭")

    def _title(self) -> str:
        if self._checking:
            return tr("正在检查更新…")
        if self._error:
            return tr("检查更新失败")
        if self._info is None:
            return tr("已是最新版本")
        return tr("发现新版本 v{version}", version=self._info.version)

    def _body(self) -> str:
        if self._checking:
            return tr("正在向 GitHub 查询最新版本，请稍候。")
        if self._error:
            return self._error
        if self._info is None:
            return tr("当前版本 v{version} 已是最新。", version=self._current)
        return tr(
            "当前版本 v{current}，最新版本 v{version}。",
            current=self._current,
            version=self._info.version,
        )

    def _hint(self) -> str:
        if self._checking or self._info is None:
            return ""
        if not self._can_install:
            return tr("当前是源码运行，无法自动替换程序，请打开下载页手动下载。")
        if self._asset is None:
            return tr("这个版本没有提供当前平台的安装包，请打开下载页手动下载。")
        return tr("下载完成后会自动替换当前程序并重新启动，配置和宠物都不受影响。")

    def _open_page(self) -> None:
        url = self._info.page_url if self._info is not None else RELEASES_URL
        QDesktopServices.openUrl(QUrl(url or RELEASES_URL))

    # -- 下载与安装 -----------------------------------------------------
    def _start_install(self) -> None:
        if self._info is None or self._asset is None or self._worker is not None:
            return
        if not self._can_install:
            return
        self._set_installing(True)
        worker = _DownloadWorker(self._asset, proxy=self._proxy)
        worker.progressed.connect(self._on_progress)
        worker.staged.connect(self._on_staged)
        worker.failed.connect(self._on_failed)
        worker.cancelled.connect(self._on_cancelled)
        worker.finished.connect(lambda w=worker: _release_worker(w))
        worker.finished.connect(self._on_worker_finished)
        self._worker = worker
        _ACTIVE_WORKERS.append(worker)
        worker.start()

    def _set_installing(self, active: bool) -> None:
        self._installing = active
        self.install_button.setEnabled(not active and self._can_install and self._asset is not None)
        self.page_button.setEnabled(not active)
        if active:
            self.close_button.setText(tr("取消下载"))
            self.progress.setRange(0, 100)
            self.progress.setValue(0)
            self.progress.setVisible(True)
            self.status_label.setStyleSheet("")
            self.status_label.setText(
                tr("正在下载 v{version}…", version=self._info.version if self._info else "")
            )
            self.status_label.setVisible(True)
        elif not self._scheduled:
            self.close_button.setText(tr("稍后") if self._info is not None else tr("关闭"))

    def _on_progress(self, done: int, total: int) -> None:
        if total > 0:
            self.progress.setRange(0, 100)
            self.progress.setValue(min(100, int(done * 100 / total)))
        else:
            self.progress.setRange(0, 0)

    def _on_staged(self, payload: str) -> None:
        self._installing = False
        self.progress.setRange(0, 100)
        self.progress.setValue(100)
        self.status_label.setStyleSheet("")
        self.status_label.setText(tr("正在安装更新并重启…"))
        self.status_label.setVisible(True)
        self.install_button.setEnabled(False)
        self.page_button.setEnabled(False)
        try:
            updater.schedule_install(Path(payload))
        except updater.UpdateError as exc:
            logger.warning("启动更新脚本失败：%s", exc, exc_info=exc)
            self._on_failed(str(exc))
            return
        self._scheduled = True
        self.close_button.setEnabled(False)
        self.installScheduled.emit()

    def _on_failed(self, message: str) -> None:
        self._installing = False
        self.progress.setVisible(False)
        self.status_label.setStyleSheet("color: #f87171;")
        self.status_label.setText(tr("更新失败：{error}", error=message))
        self.status_label.setVisible(True)
        self.install_button.setEnabled(self._can_install and self._asset is not None)
        self.page_button.setEnabled(True)
        self.close_button.setText(tr("稍后"))

    def _on_cancelled(self) -> None:
        self._installing = False
        self.progress.setVisible(False)
        self.status_label.setStyleSheet("")
        self.status_label.setText(tr("已取消下载更新"))
        self.status_label.setVisible(True)
        self.install_button.setEnabled(self._can_install and self._asset is not None)
        self.page_button.setEnabled(True)
        self.close_button.setText(tr("稍后"))

    def _on_worker_finished(self) -> None:
        sender = self.sender()
        if sender is self._worker:
            self._worker = None

    # -- 收起对话框 -----------------------------------------------------
    def cancel_download(self, wait_ms: int = 0) -> None:
        """取消正在进行的下载；``wait_ms`` > 0 时等线程退出（退出程序前用）。"""
        worker, self._worker = self._worker, None
        if worker is not None:
            worker.cancel()
            if wait_ms > 0 and not worker.isFinished():
                worker.wait(wait_ms)

    def done(self, result: int) -> None:
        worker, self._worker = self._worker, None
        if worker is not None:
            # 只发取消信号，不阻塞界面；线程还在跑时由 _ACTIVE_WORKERS 托住引用，
            # 等它自然结束后 _release_worker() 再 deleteLater()
            worker.cancel()
        super().done(result)
