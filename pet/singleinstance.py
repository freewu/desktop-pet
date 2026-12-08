"""单实例保护：重复启动时把已运行的实例唤醒。"""

from __future__ import annotations

from PySide6.QtCore import QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

_SERVER_NAME = "DesktopPet-Kq7mS3"


class SingleInstance(QObject):
    """第一次启动时监听本地套接字，后续启动会触发 ``activated`` 后退出。"""

    activated = Signal()

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)
        self._server: QLocalServer | None = None

    def try_acquire(self) -> bool:
        """成功占用返回 True；已有实例在运行则唤醒它并返回 False。"""
        probe = QLocalSocket()
        probe.connectToServer(_SERVER_NAME)
        if probe.waitForConnected(200):
            probe.write(b"activate")
            probe.flush()
            probe.waitForBytesWritten(200)
            probe.disconnectFromServer()
            return False

        QLocalServer.removeServer(_SERVER_NAME)
        server = QLocalServer(self)
        if not server.listen(_SERVER_NAME):
            return True  # 无法监听时不阻塞用户，允许再开一份
        server.newConnection.connect(self._on_new_connection)
        self._server = server
        return True

    def _on_new_connection(self) -> None:
        if self._server is None:
            return
        while self._server.hasPendingConnections():
            connection = self._server.nextPendingConnection()
            if connection is not None:
                connection.disconnected.connect(connection.deleteLater)
        self.activated.emit()
