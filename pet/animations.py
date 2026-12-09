"""Codex Pet 精灵图集（spritesheet）规范。

图集为 8 列网格，单元格 192x208：

* v1：8 列 x 9 行，整图 1536x1872
* v2：8 列 x 11 行，整图 1536x2288（额外两行 16 个方向的注视动画）

参考：Codex Pet Contract / Animation Rows。
"""

from __future__ import annotations

from dataclasses import dataclass

CELL_WIDTH = 192
CELL_HEIGHT = 208
COLUMNS = 8

ROWS_V1 = 9
ROWS_V2 = 11


@dataclass(frozen=True)
class AnimSpec:
    """一段循环动画：位于图集第 ``row`` 行，共 ``frames`` 帧。"""

    name: str
    row: int
    frames: int
    durations: tuple[int, ...]

    def duration(self, index: int) -> int:
        if not self.durations:
            return 120
        return self.durations[min(index, len(self.durations) - 1)]


def _ramp(base: int, last: int, count: int) -> tuple[int, ...]:
    """前 ``count-1`` 帧为 ``base``，最后一帧为 ``last``。"""
    return tuple([base] * (count - 1) + [last])


_IDLE = (280, 110, 110, 140, 140, 320)

#: v1 标准 9 行动画，顺序与 Codex 官方一致。
V1_SPECS: tuple[AnimSpec, ...] = (
    AnimSpec("idle", 0, 6, _IDLE),
    AnimSpec("running-right", 1, 8, _ramp(120, 220, 8)),
    AnimSpec("running-left", 2, 8, _ramp(120, 220, 8)),
    AnimSpec("waving", 3, 4, _ramp(140, 280, 4)),
    AnimSpec("jumping", 4, 5, _ramp(140, 280, 5)),
    AnimSpec("failed", 5, 8, _ramp(140, 240, 8)),
    AnimSpec("waiting", 6, 6, _ramp(150, 260, 6)),
    AnimSpec("running", 7, 6, _ramp(120, 220, 6)),
    AnimSpec("review", 8, 6, _ramp(150, 280, 6)),
)

#: v2 在图集第 9、10 行追加 16 个顺时针注视方向。
LOOK_SPECS: tuple[AnimSpec, ...] = (
    AnimSpec("look-a", 9, 8, _ramp(110, 110, 8)),
    AnimSpec("look-b", 10, 8, _ramp(110, 110, 8)),
)

V2_SPECS: tuple[AnimSpec, ...] = V1_SPECS + LOOK_SPECS

#: 空闲时可能随机触发的环境动作（不包含一次性动画）。
AMBIENT_STATES = ("waving", "jumping", "waiting", "review", "running")


def specs_for_version(version: int, available_rows: int | None = None) -> dict[str, AnimSpec]:
    """返回 ``状态名 -> AnimSpec``，并过滤掉图集中不存在的行。"""
    specs = V2_SPECS if int(version) >= 2 else V1_SPECS
    result: dict[str, AnimSpec] = {}
    for spec in specs:
        if available_rows is not None and spec.row >= available_rows:
            continue
        result[spec.name] = spec
    return result


DEFAULT_STATE = "idle"

#: 状态的展示色（设置页的状态标签），每个状态一个颜色，方便一眼区分。
STATE_COLORS: dict[str, str] = {
    "idle": "#3d7cf4",
    "running-right": "#22c55e",
    "running-left": "#14b8a6",
    "waving": "#f59e0b",
    "jumping": "#a855f7",
    "failed": "#ef4444",
    "waiting": "#8b95a5",
    "running": "#eab308",
    "review": "#06b6d4",
    "look-a": "#ec4899",
    "look-b": "#f97316",
}

#: 未知状态从这里按名字稳定地取一个颜色，保证互不重复。
FALLBACK_COLORS: tuple[str, ...] = (
    "#60a5fa",
    "#34d399",
    "#fbbf24",
    "#f472b6",
    "#c084fc",
    "#38bdf8",
    "#fb923c",
    "#4ade80",
)


def state_label(state: str) -> str:
    """状态的展示名：``idle`` → ``待机``，未知状态原样返回。"""
    return STATE_LABELS.get(state, state)


def state_color(state: str) -> str:
    """状态的展示色；未知状态用名字哈希从兜底色表里稳定取一个。"""
    known = STATE_COLORS.get(state)
    if known:
        return known
    index = sum(ord(char) for char in state) % len(FALLBACK_COLORS)
    return FALLBACK_COLORS[index]
STATE_LABELS: dict[str, str] = {
    "idle": "待机",
    "running-right": "向右跑",
    "running-left": "向左跑",
    "waving": "挥手",
    "jumping": "跳跃",
    "failed": "失败",
    "waiting": "等待",
    "running": "忙碌",
    "review": "审阅",
    "look-a": "注视（左半圈）",
    "look-b": "注视（右半圈）",
}


def state_label(state: str) -> str:
    """状态的展示名：``idle`` → ``待机``，未知状态原样返回。"""
    return STATE_LABELS.get(state, state)


def state_color(state: str) -> str:
    """状态的展示色；未知状态用名字哈希从兜底色表里稳定取一个。"""
    known = STATE_COLORS.get(state)
    if known:
        return known
    index = sum(ord(char) for char in state) % len(FALLBACK_COLORS)
    return FALLBACK_COLORS[index]
