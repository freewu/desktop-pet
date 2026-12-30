"""气泡提示音：按设置页选中的音色播放系统提示音或现场合成的短音。

不依赖 QtMultimedia（PySide6-Essentials 没带它）也不打包音频文件：
- ``chime`` / ``alert`` / ``success`` 用各平台自带的系统提示音
  （Windows ``winsound.MessageBeep``、macOS ``afplay`` 播系统文件、
  Linux ``canberra-gtk-play`` 播主题事件）；
- ``wind_chime`` / ``bell`` / ``phone`` / ``pop`` / ``marimba`` 用纯 Python
  合成 16-bit 单声道 WAV（缓存在 ``<配置目录>/cache/sounds/``），再用系统播放器
  播放（Windows ``winsound.PlaySound``、macOS ``afplay``、Linux 依次找
  ``canberra-gtk-play`` / ``paplay`` / ``pw-play`` / ``aplay`` / ``ffplay`` / ``play``）；
- ``beep`` 与所有后端不可用 / 失败时退回 ``QApplication.beep()``；
- ``off`` = 不播放。

所有失败只写日志、不抛异常——提示音只是锦上添花，不能影响气泡显示。
"""

from __future__ import annotations

import math
import os
import shutil
import struct
import subprocess
import sys
import wave
from pathlib import Path

from .config import (
    BUBBLE_SOUND_DEFAULT,
    BUBBLE_SOUND_OFF,
    BUBBLE_SOUND_VALUES,
    app_data_dir,
)
from .logs import get_logger

logger = get_logger("sound")

#: 需要现场合成 WAV 的音色（其余走系统提示音 / Qt beep）。
SYNTH_SOUND_CHOICES = ("wind_chime", "bell", "phone", "pop", "marimba")

#: 合成 WAV 的采样率（提示音很短，22050 足够清楚而且生成快）。
SAMPLE_RATE = 22050

#: 各平台系统音色映射（缺省回退到 chime）。
_WINDOWS_FLAGS = {
    "chime": "MB_ICONASTERISK",
    "alert": "MB_ICONEXCLAMATION",
    "success": "MB_OK",
}
_MACOS_FILES = {
    "chime": "Glass.aiff",
    "alert": "Ping.aiff",
    "success": "Hero.aiff",
}
_LINUX_EVENTS = {
    "chime": "message",
    "alert": "dialog-warning",
    "success": "complete",
}
MACOS_SOUND_DIR = "/System/Library/Sounds"


def _beep() -> bool:
    """Qt 自带的系统 beep（没有 QApplication 时什么也不做）。"""
    try:
        from PySide6.QtGui import QGuiApplication
        from PySide6.QtWidgets import QApplication

        if QGuiApplication.instance() is None:
            return False
        QApplication.beep()
        return True
    except Exception as exc:  # noqa: BLE001 - 提示音失败不能影响主流程
        logger.warning("Qt beep 失败：%s", exc, exc_info=exc)
        return False


# -- 合成 WAV ---------------------------------------------------------
def _add_note(
    notes: list[tuple[float, float, float, float, float]],
    start: float,
    freq: float,
    amp: float,
    decay: float,
    length: float,
    harmonics: tuple[tuple[float, float], ...] = ((1.0, 1.0),),
) -> None:
    """往音符表里加一个带泛音的音（频率 = freq * 倍频，振幅 = amp * 权重）。"""
    for ratio, weight in harmonics:
        notes.append((start, freq * ratio, amp * weight, decay, length))


def _sound_notes(
    choice: str,
) -> tuple[list[tuple[float, float, float, float, float]], float] | None:
    """各合成音色的音符表与总时长（秒）。"""
    notes: list[tuple[float, float, float, float, float]] = []
    if choice == "wind_chime":
        # 风铃：几颗高音金属铃先后轻响，余音很长
        for start, freq, amp in (
            (0.00, 1318.5, 0.30),
            (0.14, 1568.0, 0.26),
            (0.27, 1975.5, 0.24),
            (0.42, 2349.3, 0.20),
            (0.60, 2637.0, 0.18),
        ):
            _add_note(
                notes,
                start,
                freq,
                amp,
                3.2,
                0.75,
                ((1.0, 1.0), (2.0, 0.18), (3.0, 0.08)),
            )
        return notes, 1.4
    if choice == "bell":
        # 铃铛：两下敲击，带非谐波泛音的金属钟感
        for start in (0.0, 0.32):
            _add_note(
                notes,
                start,
                880.0,
                0.50,
                4.2,
                0.85,
                (
                    (1.0, 1.0),
                    (2.01, 0.45),
                    (2.98, 0.22),
                    (4.2, 0.10),
                    (5.4, 0.06),
                ),
            )
        return notes, 1.25
    if choice == "phone":
        # 电话：两遍 440 + 480 Hz 双音「嘟——嘟——」
        for start in (0.0, 0.55):
            for freq in (440.0, 480.0):
                notes.append((start, freq, 0.30, 1.0, 0.32))
        return notes, 0.95
    if choice == "pop":
        # 气泡：短促上扬的「啵」
        notes.append((0.0, 660.0, 0.60, 16.0, 0.16))
        notes.append((0.035, 1320.0, 0.42, 20.0, 0.14))
        return notes, 0.24
    if choice == "marimba":
        # 木琴：C5 - E5 - G5 - C6 上行四个音
        for start, freq in (
            (0.00, 523.25),
            (0.11, 659.25),
            (0.22, 783.99),
            (0.36, 1046.5),
        ):
            _add_note(
                notes,
                start,
                freq,
                0.42,
                5.5,
                0.50,
                ((1.0, 1.0), (2.0, 0.12)),
            )
        return notes, 0.95
    return None


def _render_pcm(
    notes: list[tuple[float, float, float, float, float]], duration: float
) -> bytes:
    """把音符表渲染成 16-bit 单声道 PCM 字节。"""
    total = int(duration * SAMPLE_RATE)
    samples = [0.0] * total
    for start, freq, amp, decay, length in notes:
        begin = int(start * SAMPLE_RATE)
        if begin >= total:
            continue
        count = min(int(length * SAMPLE_RATE), total - begin)
        for offset in range(count):
            t = offset / SAMPLE_RATE
            attack = min(1.0, t / 0.005)
            remaining = length - t
            release = min(1.0, remaining / 0.02) if remaining < 0.02 else 1.0
            env = attack * release * math.exp(-decay * t)
            samples[begin + offset] += (
                amp * env * math.sin(2.0 * math.pi * freq * t)
            )
    peak = max((abs(sample) for sample in samples), default=0.0)
    scale = 0.92 / peak if peak > 0.92 else 1.0
    return b"".join(
        struct.pack("<h", int(max(-1.0, min(1.0, sample * scale)) * 32767))
        for sample in samples
    )


def _synth_wav_path(choice: str) -> Path | None:
    """返回合成音色的 WAV 缓存路径（没有就现场生成）；失败返回 None。"""
    if choice not in SYNTH_SOUND_CHOICES:
        return None
    try:
        directory = app_data_dir() / "cache" / "sounds"
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"{choice}.wav"
        if path.is_file() and path.stat().st_size > 44:
            return path
        spec = _sound_notes(choice)
        if spec is None:
            return None
        notes, duration = spec
        pcm = _render_pcm(notes, duration)
        tmp = path.with_name(f".{path.name}.tmp")
        with wave.open(str(tmp), "wb") as handle:
            handle.setnchannels(1)
            handle.setsampwidth(2)
            handle.setframerate(SAMPLE_RATE)
            handle.writeframes(pcm)
        os.replace(tmp, path)
        return path
    except Exception as exc:  # noqa: BLE001 - 写盘失败只记日志、回退 beep
        logger.warning("生成提示音 %s 失败：%s", choice, exc, exc_info=exc)
        return None


# -- 平台播放 ---------------------------------------------------------
def _play_windows(choice: str) -> bool:
    """Windows：播放系统提示音或合成的 WAV（异步，不卡界面）。"""
    import winsound

    if choice in SYNTH_SOUND_CHOICES:
        path = _synth_wav_path(choice)
        if path is None:
            return False
        winsound.PlaySound(
            str(path), winsound.SND_FILENAME | winsound.SND_ASYNC
        )
        return True
    flag = getattr(winsound, _WINDOWS_FLAGS.get(choice, "MB_ICONASTERISK"))
    winsound.MessageBeep(flag)
    return True


def _play_macos(choice: str) -> bool:
    """macOS：用系统自带的 afplay 播放系统提示音文件或合成的 WAV。"""
    if not shutil.which("afplay"):
        return False
    if choice in SYNTH_SOUND_CHOICES:
        path = _synth_wav_path(choice)
        if path is None:
            return False
        sound_path = str(path)
    else:
        filename = _MACOS_FILES.get(choice, "Glass.aiff")
        sound_path = os.path.join(MACOS_SOUND_DIR, filename)
        if not os.path.isfile(sound_path):
            return False
    subprocess.Popen(  # noqa: S603 - 固定路径，不接用户输入
        ["/usr/bin/afplay", sound_path],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return True


def _play_linux_file(path: Path) -> bool:
    """Linux：找一个能播 WAV 的命令行播放器播放文件。"""
    candidates = (
        ("canberra-gtk-play", ["-f", str(path)]),
        ("paplay", [str(path)]),
        ("pw-play", [str(path)]),
        ("aplay", ["-q", str(path)]),
        (
            "ffplay",
            ["-nodisp", "-autoexit", "-loglevel", "quiet", str(path)],
        ),
        ("play", ["-q", str(path)]),
    )
    for program_name, args in candidates:
        program = shutil.which(program_name)
        if not program:
            continue
        subprocess.Popen(  # noqa: S603 - 固定参数，不接用户输入
            [program, *args],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return True
    return False


def _play_linux(choice: str) -> bool:
    """Linux：合成音色找播放器播 WAV，其余播 canberra 主题事件。"""
    if choice in SYNTH_SOUND_CHOICES:
        path = _synth_wav_path(choice)
        return path is not None and _play_linux_file(path)
    program = shutil.which("canberra-gtk-play")
    if not program:
        return False
    event = _LINUX_EVENTS.get(choice, "message")
    subprocess.Popen(  # noqa: S603 - 固定参数，不接用户输入
        [program, "-i", event],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return True


def play_notification_sound(choice: str = BUBBLE_SOUND_DEFAULT) -> bool:
    """按 ``choice`` 播放一声提示音；返回是否成功触发了某种播放方式。

    - ``off``（或其他空值）直接不播放；
    - ``beep`` 直接用 ``QApplication.beep()``；
    - 合成音色（风铃 / 铃铛 / 电话 / 气泡 / 木琴）播放现场生成的 WAV；
    - 其余音色走平台系统提示音，后端不可用 / 失败时退回 ``QApplication.beep()``。
    离屏平台（测试）或显式设置 ``DESKTOP_PET_SILENT=1`` 时直接跳过，
    避免批量测试时响成一片。
    """
    if not choice or choice == BUBBLE_SOUND_OFF:
        return False
    if choice not in BUBBLE_SOUND_VALUES:
        choice = BUBBLE_SOUND_DEFAULT
    if os.environ.get("DESKTOP_PET_SILENT") == "1":
        return False
    if os.environ.get("QT_QPA_PLATFORM", "").lower() == "offscreen":
        return False
    if choice == "beep":
        played = _beep()
        if played:
            logger.debug("气泡提示音已播放（系统蜂鸣）")
        return played
    try:
        if sys.platform.startswith("win"):
            played = _play_windows(choice)
        elif sys.platform == "darwin":
            played = _play_macos(choice)
        else:
            played = _play_linux(choice)
    except Exception as exc:  # noqa: BLE001 - 缺少后端 / 播放失败都退回 beep
        logger.warning("播放系统提示音失败，改用 Qt beep：%s", exc, exc_info=exc)
        played = False
    if played:
        logger.debug("气泡提示音已播放（%s）", choice)
        return True
    if _beep():
        logger.debug("气泡提示音已播放（Qt beep）")
        return True
    return False
