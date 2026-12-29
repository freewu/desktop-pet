"""桌面宠物窗口：无边框、透明、置顶，负责播放动画和交互。"""

from __future__ import annotations

import math
import random

from PySide6.QtCore import QPoint, QRect, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication, QPainter, QPixmap
from PySide6.QtWidgets import QWidget

from .animations import (
    AMBIENT_STATES,
    CELL_HEIGHT,
    CELL_WIDTH,
    DEFAULT_STATE,
    AnimSpec,
)
from .config import MAX_PET_HEIGHT, MIN_PET_HEIGHT
from .i18n import tr
from .logs import get_logger
from .package import PetPackage

logger = get_logger("petwindow")

# 移动时的倾斜角度（度）：散步时身体朝前进方向倾斜 + 轻微左右摇摆，
# 拖拽时按鼠标横向速度倾斜（像被拎着甩起来）。正角度 = 顺时针 = 向右倾。
WALK_TILT = 6.0
WALK_TILT_WOBBLE = 3.0
WALK_WOBBLE_STEP = 0.25
DRAG_TILT = 12.0
DRAG_TILT_PER_PX = 1.5
# 散步方向相对水平线的最大偏角（度）：允许斜着走，不只是水平左右平移。
WALK_MAX_ANGLE = 20.0
WALK_SPEED = 2


class PetWindow(QWidget):
    """把宠物精灵画在屏幕上的一层透明窗口。"""

    contextMenuRequested = Signal(QPoint)
    settingsRequested = Signal()
    petResized = Signal(int)
    positionChanged = Signal()
    # 窗口每移动一次就发（拖拽 / 散步的每一步），给气泡这类「跟随」用；
    # 刻意和 positionChanged 分开：那个会写配置，不能每像素都发。
    moved = Signal()
    hiddenByUser = Signal()

    def __init__(self, pet_height: int, always_on_top: bool = True, parent: QWidget | None = None):
        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Tool
            | Qt.WindowType.NoDropShadowWindowHint
        )
        if always_on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        super().__init__(parent, flags)

        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_AlwaysShowToolTips, True)
        self.setMouseTracking(True)
        self.setWindowTitle("Desktop Pet")

        self._package: PetPackage | None = None
        self._height = pet_height
        self._state = DEFAULT_STATE
        self._index = 0
        self._loop = True
        self._on_finish = None
        self._pixmap: QPixmap | None = None
        self._always_on_top = always_on_top
        self._click_through = False
        self._wander = False

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._advance)

        self._ambient_timer = QTimer(self)
        self._ambient_timer.setSingleShot(True)
        self._ambient_timer.timeout.connect(self._trigger_ambient)

        self._walk_timer = QTimer(self)
        self._walk_timer.setInterval(16)
        self._walk_timer.timeout.connect(self._walk_step)
        self._walk_direction = 1
        self._walk_remaining = 0
        # 散步方向（度，相对水平线；0 = 纯水平），正 = 向下（屏幕 y 增大）
        self._walk_angle = 0.0
        # 像素级余量：斜向走一步的 dx / dy 往往不是整数，攒够 1 px 再动
        self._walk_accum_x = 0.0
        self._walk_accum_y = 0.0
        self._walk_phase = 0.0
        # 当前绘制角度（度）：散步 / 拖拽时非 0，静止时回到 0
        self._tilt = 0.0
        self._drag_last_x: int | None = None

        self._drag_offset: QPoint | None = None
        self._dragging = False
        self._press_pos = QPoint()
        self._quit_on_close = False

        self._apply_size()

    # -- 外部接口 -----------------------------------------------------
    @property
    def package(self) -> PetPackage | None:
        return self._package

    @property
    def state(self) -> str:
        return self._state

    @property
    def tilt(self) -> float:
        """当前绘制角度（度）：0 = 正立，正 = 向右（顺时针）倾。"""
        return self._tilt

    def pixmap_valid(self) -> bool:
        """当前帧是否真的画出来了（用于避免“宠物消失”这类问题）。"""
        return self._pixmap is not None and not self._pixmap.isNull()

    def set_package(self, package: PetPackage) -> bool:
        """换上新的宠物包。返回 False 表示这个包里没有可显示的画面。"""
        if package.first_visible_state() is None:
            # 不舍卒换上一张全透明的图集，否则桌面上「宠物就消失了」
            return False
        self._package = package
        self._pixmap = None
        self._set_tilt(0.0)
        self.setToolTip(package.meta.name)
        self.play(DEFAULT_STATE, loop=True)
        self._schedule_ambient()
        return self._pixmap is not None and not self._pixmap.isNull()

    def retranslate(self) -> None:
        """语言切换后重刷悬停提示（宠物名是用户数据，不翻译，只显示名字）。"""
        package = getattr(self, "_package", None)
        if package is not None:
            self.setToolTip(package.meta.name)

    def set_pet_height(self, height: int) -> None:
        if height == self._height:
            return
        self._height = height
        self._apply_size()

    def pet_height(self) -> int:
        return self._height

    @property
    def always_on_top(self) -> bool:
        return self._always_on_top

    def set_always_on_top(self, enabled: bool) -> None:
        if enabled == self._always_on_top:
            return
        self._always_on_top = enabled
        visible = self.isVisible()
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, enabled)
        if visible:
            self.show()
            if enabled:
                self.raise_()

    def set_click_through(self, enabled: bool) -> None:
        self._click_through = enabled
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, enabled)

    def set_wander(self, enabled: bool) -> None:
        self._wander = enabled
        if not enabled:
            self._stop_walk()

    def set_quit_on_close(self, enabled: bool) -> None:
        """没有系统托盘时，关闭窗口就意味着退出程序。"""
        self._quit_on_close = enabled

    # -- 尺寸与位置 ---------------------------------------------------
    def sprite_size(self) -> QSize:
        width = max(1, round(self._height * CELL_WIDTH / CELL_HEIGHT))
        return QSize(width, self._height)

    def _apply_size(self) -> None:
        old = self.geometry()
        size = self.sprite_size()
        if old.width() == 0:
            self.resize(size)
            return
        # 保持底边中心不动，缩放时宠物不会跳走
        center_x = old.center().x()
        bottom = old.bottom()
        self.resize(size)
        self.move(center_x - size.width() // 2, bottom - size.height() + 1)
        self.update()

    def move_to_default_position(self) -> None:
        screen = self.screen() or QGuiApplication.primaryScreen()
        area = screen.availableGeometry() if screen else QRect(0, 0, 1280, 800)
        size = self.size()
        self.move(
            area.right() - size.width() - 60,
            area.bottom() - size.height() - 40,
        )

    def ensure_on_screen(self) -> None:
        screen = self.screen() or QGuiApplication.primaryScreen()
        if screen is None:
            return
        area = screen.availableGeometry()
        size = self.size()
        x = min(max(self.x(), area.left()), area.right() - size.width())
        y = min(max(self.y(), area.top()), area.bottom() - size.height())
        if (x, y) != (self.x(), self.y()):
            self.move(x, y)

    def refresh_native_window(self) -> None:
        """重新确认窗口可见并保持置顶。

        ``setWindowFlag`` 会隐藏原生窗口，必须紧接着 ``show()``；
        切换宠物后调用一次，可以兼容个别桌面环境丢失置顶 / 可见性的情况。
        """
        if self.isVisible():
            self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, self._always_on_top)
        self.show()
        self.raise_()

    # -- 动画 ---------------------------------------------------------
    def play(self, state: str, loop: bool = True, on_finish=None) -> None:
        if self._package is None:
            return
        if not self._package.has_state(state) or self._package.is_blank(state):
            # 空行 / 空图集：换成第一个有画面的状态，避免屏幕上什么都不剩
            state = self._package.first_visible_state() or DEFAULT_STATE
        spec = self._package.spec(state)
        if spec.name != self._state or not loop:
            self._index = 0
        self._state = spec.name
        self._loop = loop
        self._on_finish = on_finish
        self._render_frame()
        self._timer.start(max(16, spec.duration(self._index)))

    def _current_spec(self) -> AnimSpec | None:
        if self._package is None:
            return None
        return self._package.spec(self._state)

    def _render_frame(self) -> None:
        if self._package is None:
            return
        self._pixmap = self._package.frame(self._state, self._index)
        self.update()

    def _advance(self) -> None:
        spec = self._current_spec()
        if spec is None:
            return
        self._index += 1
        if self._index >= spec.frames:
            if self._loop:
                self._index = 0
            else:
                self._index = spec.frames - 1
                self._finish_action()
                return
        self._render_frame()
        self._timer.start(max(16, spec.duration(self._index)))

    def _finish_action(self) -> None:
        callback, self._on_finish = self._on_finish, None
        if callback is not None:
            callback()
        self.play(DEFAULT_STATE, loop=True)
        self._schedule_ambient()

    # -- 随机小动作 ---------------------------------------------------
    def _schedule_ambient(self) -> None:
        if self._dragging:
            return
        self._ambient_timer.start(random.randint(5000, 14000))

    def _trigger_ambient(self) -> None:
        if self._package is None:
            return
        if self._dragging or self._state != DEFAULT_STATE:
            self._schedule_ambient()
            return
        if self._wander and random.random() < 0.45:
            self._start_walk()
            return
        if random.random() < 0.25:
            self._play_look()
            return
        candidates = [s for s in AMBIENT_STATES if self._package.has_state(s)]
        if not candidates:
            self._schedule_ambient()
            return
        state = random.choice(candidates)
        self.play(state, loop=False)

    def _play_look(self) -> None:
        """v2 宠物会朝不同方向看一眼。"""
        if self._package is None:
            return
        rows = [s for s in ("look-a", "look-b") if self._package.has_state(s)]
        if not rows:
            self._schedule_ambient()
            return
        self.play(random.choice(rows), loop=False)

    def perform_action(self, state: str, loop: bool = False) -> bool:
        """外部接口（HTTP / 托盘）要求的动作：打断散步与随机小动作，播一遍。

        返回 False 表示当前宠物没有这个动作（图集版本不同或缺行）。
        """
        if self._package is None or self._package.is_blank(state):
            return False
        if not self._package.has_state(state):
            logger.info("当前宠物没有动作：%s", state)
            return False
        self._stop_walk()
        self._ambient_timer.stop()
        self.play(state, loop=loop)
        if loop:
            # 循环动作要让下一次点击 / 随机小动作能接管
            self._schedule_ambient()
        return True

    def react(self) -> None:
        """单击时的反馈动作。"""
        if self._package is None:
            return
        if self._package.has_state("waving"):
            self.play("waving", loop=False)
        else:
            self.play(DEFAULT_STATE, loop=True)

    # -- 桌面漫游 -----------------------------------------------------
    def _start_walk(self) -> None:
        screen = self.screen() or QGuiApplication.primaryScreen()
        if screen is None or self._package is None:
            return
        area = screen.availableGeometry()
        left_space = self.x() - area.left()
        right_space = area.right() - (self.x() + self.width())
        if left_space < 40 and right_space < 40:
            self._schedule_ambient()
            return
        if left_space < 40:
            self._walk_direction = 1
        elif right_space < 40:
            self._walk_direction = -1
        else:
            self._walk_direction = random.choice((-1, 1))
        self._walk_remaining = random.randint(60, min(320, max(left_space, right_space)))
        # 散步带一个角度：在水平方向上下偏一点，走成斜线（不只是水平左右移动）
        self._walk_angle = random.uniform(-WALK_MAX_ANGLE, WALK_MAX_ANGLE)
        self._walk_accum_x = 0.0
        self._walk_accum_y = 0.0
        self._walk_phase = 0.0
        self._set_tilt(self._walk_direction * WALK_TILT)
        state = "running-right" if self._walk_direction > 0 else "running-left"
        if not self._package.has_state(state):
            state = "running" if self._package.has_state("running") else DEFAULT_STATE
        self.play(state, loop=True)
        self._walk_timer.start()

    def _walk_step(self) -> None:
        if self._walk_remaining <= 0:
            self._stop_walk()
            return
        screen = self.screen() or QGuiApplication.primaryScreen()
        if screen is None:
            self._stop_walk()
            return
        area = screen.availableGeometry()
        angle = math.radians(self._walk_angle)
        self._walk_accum_x += WALK_SPEED * self._walk_direction * math.cos(angle)
        self._walk_accum_y += WALK_SPEED * math.sin(angle)
        dx = int(self._walk_accum_x)
        dy = int(self._walk_accum_y)
        self._walk_accum_x -= dx
        self._walk_accum_y -= dy
        new_x = self.x() + dx
        new_y = self.y() + dy
        if (
            new_x <= area.left()
            or new_x + self.width() >= area.right()
            or new_y <= area.top()
            or new_y + self.height() >= area.bottom()
        ):
            self._stop_walk()
            return
        if dx or dy:
            self.move(new_x, new_y)
        self._walk_remaining -= abs(dx) + abs(dy)
        # 走路时朝前进方向倾 + 轻微左右摇摆，看起来像一摇一摆地走
        self._walk_phase += WALK_WOBBLE_STEP
        self._set_tilt(
            self._walk_direction * WALK_TILT
            + WALK_TILT_WOBBLE * math.sin(self._walk_phase)
        )

    def _stop_walk(self) -> None:
        if self._walk_timer.isActive():
            self._walk_timer.stop()
        self._walk_angle = 0.0
        self._walk_accum_x = 0.0
        self._walk_accum_y = 0.0
        self._walk_phase = 0.0
        self._set_tilt(0.0)
        if self._state in ("running-left", "running-right"):
            self.play(DEFAULT_STATE, loop=True)
        self.positionChanged.emit()
        self._schedule_ambient()

    def _set_tilt(self, degrees: float) -> None:
        """设置绘制角度；只在角度真的变了时重绘。"""
        degrees = max(-DRAG_TILT, min(DRAG_TILT, float(degrees)))
        if abs(degrees - self._tilt) < 0.01:
            return
        self._tilt = degrees
        self.update()

    def moveEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        super().moveEvent(event)
        self.moved.emit()

    # -- 绘制 ---------------------------------------------------------
    def paintEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        if self._pixmap is None or self._pixmap.isNull():
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        if abs(self._tilt) >= 0.01:
            # 以底边中心（脚底）为轴心旋转，倾斜时宠物不会「离地」
            painter.translate(self.width() / 2, self.height())
            painter.rotate(self._tilt)
            painter.translate(-self.width() / 2, -self.height())
        painter.drawPixmap(self.rect(), self._pixmap)

    # -- 鼠标交互 -----------------------------------------------------
    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_pos = event.globalPosition().toPoint()
            self._drag_offset = self._press_pos - self.frameGeometry().topLeft()
            self._drag_last_x = self._press_pos.x()
            self._dragging = False
            event.accept()
            return
        if event.button() == Qt.MouseButton.RightButton:
            self.contextMenuRequested.emit(event.globalPosition().toPoint())
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._drag_offset is None:
            return
        current = event.globalPosition().toPoint()
        if not self._dragging:
            if (current - self._press_pos).manhattanLength() < 6:
                return
            self._dragging = True
            self._ambient_timer.stop()
            self._stop_walk()
            if self._package and self._package.has_state("waiting"):
                self.play("waiting", loop=True)
        # 拖拽时按鼠标横向速度倾斜（被拎着甩起来的感觉），松手回正
        last_x = self._drag_last_x if self._drag_last_x is not None else current.x()
        self._drag_last_x = current.x()
        self._set_tilt((current.x() - last_x) * DRAG_TILT_PER_PX)
        self.move(current - self._drag_offset)
        event.accept()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() != Qt.MouseButton.LeftButton:
            super().mouseReleaseEvent(event)
            return
        was_dragging = self._dragging
        self._drag_offset = None
        self._drag_last_x = None
        self._dragging = False
        self._set_tilt(0.0)
        self.ensure_on_screen()
        self.positionChanged.emit()
        if was_dragging:
            self.play(DEFAULT_STATE, loop=True)
            self._schedule_ambient()
        else:
            self.react()
        event.accept()

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self._package is not None:
            if self._package.has_state("jumping"):
                self.play("jumping", loop=False)
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def wheelEvent(self, event) -> None:  # noqa: N802
        delta = 12 if event.angleDelta().y() > 0 else -12
        new_height = max(MIN_PET_HEIGHT, min(MAX_PET_HEIGHT, self._height + delta))
        if new_height != self._height:
            self.set_pet_height(new_height)
            self.petResized.emit(new_height)
        event.accept()

    def closeEvent(self, event) -> None:  # noqa: N802
        if self._quit_on_close:
            event.accept()
            QGuiApplication.quit()
            return
        event.ignore()
        self.hide()
        self.hiddenByUser.emit()
