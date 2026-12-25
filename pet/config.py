"""配置读写与开机自启。"""

from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from PySide6.QtCore import QStandardPaths
from PySide6.QtGui import QColor

from .i18n import AUTO_CODE, normalize
from .logs import get_logger

logger = get_logger("config")

DEFAULT_PET_HEIGHT = 168
MIN_PET_HEIGHT = 80
MAX_PET_HEIGHT = 420
APP_DIR_NAME = "DesktopPet"

# 交互（本地 HTTP 接口 + 对话气泡）
DEFAULT_BRIDGE_PORT = 8765
MIN_BRIDGE_PORT = 1024
MAX_BRIDGE_PORT = 65535
DEFAULT_BUBBLE_SECONDS = 6
MIN_BUBBLE_SECONDS = 2
MAX_BUBBLE_SECONDS = 120
DEFAULT_BUBBLE_BG = "#FFFFFF"
DEFAULT_BUBBLE_OPACITY = 96
MIN_BUBBLE_OPACITY = 30
MAX_BUBBLE_OPACITY = 100

# 更新代理支持的协议：http / https 走 urllib 自带代理，socks 走 PySocks
PROXY_SCHEMES = ("http", "https", "socks", "socks4", "socks4a", "socks5", "socks5h")
SOCKS_SCHEMES = ("socks", "socks4", "socks4a", "socks5", "socks5h")
DEFAULT_SOCKS_PORT = 1080

# 最近一次 AppSettings.load() 是否因为配置文件损坏而回退了默认值
_last_load_error = ""


def last_load_error() -> str:
    """配置文件损坏的原因（空串 = 上次加载正常）。"""
    return _last_load_error


def normalize_proxy(value: str) -> str:
    """规范化代理地址：空 → ``""``；缺协议补 ``http://``。

    只接受 ``http://`` / ``https://`` / ``socks*://``（可带用户名密码与端口），
    socks 未写端口时补默认 1080；格式不对抛 ``ValueError``。
    配置加载与设置页都用这个函数把关，避免坏值一路带到网络层。
    """
    text = str(value or "").strip()
    if not text:
        return ""
    if "://" not in text:
        text = "http://" + text
    try:
        parts = urlsplit(text)
        _ = parts.port  # 端口非法时抛 ValueError
    except ValueError as exc:
        raise ValueError(f"invalid proxy: {value!r}") from exc
    scheme = parts.scheme.lower()
    if scheme not in PROXY_SCHEMES:
        raise ValueError(f"unsupported proxy scheme: {scheme!r}")
    if not parts.hostname:
        raise ValueError(f"missing proxy host: {value!r}")
    if any(ch.isspace() for ch in parts.netloc):
        raise ValueError(f"whitespace in proxy: {value!r}")
    if parts.path not in ("", "/") or parts.query or parts.fragment:
        raise ValueError(f"proxy must not contain path: {value!r}")
    netloc = parts.netloc
    if scheme in SOCKS_SCHEMES and parts.port is None:
        netloc = f"{netloc}:{DEFAULT_SOCKS_PORT}"
    return urlunsplit((scheme, netloc, "", "", ""))


def app_data_dir() -> Path:
    """配置与导入宠物所在目录。

    默认使用系统配置目录（Windows: ``%LOCALAPPDATA%\\DesktopPet\\DesktopPet``），
    可用环境变量 ``DESKTOP_PET_HOME`` 覆盖（方便测试或多份配置）。
    """
    override = os.environ.get("DESKTOP_PET_HOME")
    if override:
        path = Path(override).expanduser()
    else:
        base = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppConfigLocation)
        path = Path(base) if base else Path.home() / ".desktop-pet"
        # 有些入口（脚本、无名字的 QApplication）拿到的只是基础目录，
        # 这时自己补一级应用名，避免把所有东西倒到公共目录里。
        if path.name.lower() != APP_DIR_NAME.lower():
            path = path / APP_DIR_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path


def config_path() -> Path:
    return app_data_dir() / "config.json"


def pets_dir() -> Path:
    path = app_data_dir() / "pets"
    path.mkdir(parents=True, exist_ok=True)
    return path


@dataclass
class AppSettings:
    pet_id: str = ""
    pet_height: int = DEFAULT_PET_HEIGHT
    always_on_top: bool = True
    wander: bool = True
    click_through: bool = True
    autostart: bool = True
    pos_x: int = -1
    pos_y: int = -1
    extra_dirs: list[str] = field(default_factory=list)
    # 交互：bridge_port = 0 表示不监听；bridge_token 为空表示本机不校验
    bridge_port: int = DEFAULT_BRIDGE_PORT
    bridge_token: str = ""
    bubble_seconds: int = DEFAULT_BUBBLE_SECONDS
    bubble_bg: str = DEFAULT_BUBBLE_BG
    bubble_opacity: int = DEFAULT_BUBBLE_OPACITY
    # 消息队列：开启后接口消息先排队逐条展示，关闭则直接显示（和其他选项一样默认开启）
    message_queue: bool = True
    # 界面语言：见 pet/i18n.py 的 LANGUAGES；"auto" = 跟随系统
    language: str = AUTO_CODE
    # 启动时自动检查 GitHub Release 有没有新版本
    check_updates: bool = True
    # 检查更新 / 下载 Release 用的代理（空 = 直连或跟随系统环境变量）
    proxy: str = ""

    # -- 读写 ---------------------------------------------------------
    @classmethod
    def load(cls) -> "AppSettings":
        global _last_load_error
        _last_load_error = ""
        path = config_path()
        if not path.is_file():
            return cls()
        try:
            text = path.read_text(encoding="utf-8-sig")
        except OSError as exc:
            logger.warning("读取配置文件失败，使用默认值：%s（%s）", path, exc, exc_info=exc)
            _last_load_error = str(exc) or exc.__class__.__name__
            return cls()
        if not text.strip():
            # 空文件（比如被外部工具清空 / 截断）当作还没写过配置，静默用默认值
            logger.info("配置文件为空，使用默认值：%s", path)
            return cls()
        try:
            data = json.loads(text)
        except ValueError as exc:
            logger.warning("配置文件损坏，使用默认值：%s（%s）", path, exc, exc_info=exc)
            _last_load_error = str(exc) or exc.__class__.__name__
            return cls()
        if not isinstance(data, dict):
            logger.warning(
                "配置文件损坏（顶层不是 JSON 对象），使用默认值：%s（%s）",
                path,
                type(data).__name__,
            )
            _last_load_error = f"invalid root: {type(data).__name__}"
            return cls()
        settings = cls()
        for key, value in data.items():
            if not hasattr(settings, key):
                continue
            current = getattr(settings, key)
            if isinstance(current, bool):
                setattr(settings, key, bool(value))
            elif isinstance(current, int):
                try:
                    setattr(settings, key, int(value))
                except (TypeError, ValueError) as exc:
                    logger.warning("配置项 %s 的取值非法：%r（%s）", key, value, exc)
                    continue
            elif isinstance(current, list):
                if isinstance(value, list):
                    setattr(settings, key, [str(v) for v in value])
            else:
                setattr(settings, key, str(value))
        settings.pet_height = max(MIN_PET_HEIGHT, min(MAX_PET_HEIGHT, settings.pet_height))
        # 端口 0 是合法的「关闭」；其他越界值一律当作关闭，避免启动时报看不懂的错
        if settings.bridge_port and not (MIN_BRIDGE_PORT <= settings.bridge_port <= MAX_BRIDGE_PORT):
            logger.warning("配置里的监听端口越界，已关闭本地接口：%s", settings.bridge_port)
            settings.bridge_port = 0
        settings.bubble_seconds = max(
            MIN_BUBBLE_SECONDS, min(MAX_BUBBLE_SECONDS, settings.bubble_seconds)
        )
        settings.bubble_opacity = max(
            MIN_BUBBLE_OPACITY, min(MAX_BUBBLE_OPACITY, settings.bubble_opacity)
        )
        # 底色必须是能解析的颜色，坏值退回默认白，免得气泡画不出来
        if not QColor(settings.bubble_bg).isValid():
            logger.warning("配置里的气泡底色非法，已改回默认：%r", settings.bubble_bg)
            settings.bubble_bg = DEFAULT_BUBBLE_BG
        else:
            settings.bubble_bg = QColor(settings.bubble_bg).name(QColor.NameFormat.HexRgb).upper()
        # 语言代码容错：zh-CN / en-US / 乱写的值都归一成受支持的那个
        settings.language = normalize(settings.language) if settings.language != "auto" else "auto"
        raw_proxy = settings.proxy
        try:
            settings.proxy = normalize_proxy(raw_proxy)
        except ValueError as exc:
            logger.warning("配置里的代理地址非法，已清空：%r（%s）", raw_proxy, exc)
            settings.proxy = ""
        return settings

    def save(self) -> None:
        path = config_path()
        tmp = path.with_suffix(".json.tmp")
        try:
            tmp.write_text(
                json.dumps(asdict(self), ensure_ascii=False, indent=2), encoding="utf-8"
            )
            tmp.replace(path)
        except OSError as exc:
            logger.warning("保存配置失败：%s（%s）", path, exc, exc_info=exc)

    def copy(self) -> "AppSettings":
        return AppSettings(**asdict(self))


# -- 开机自启（目前仅 Windows） -----------------------------------------
_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_RUN_VALUE = "DesktopPet"


def _launch_command() -> str:
    project_root = Path(__file__).resolve().parent.parent
    entry = project_root / "main.py"
    if getattr(sys, "frozen", False):  # PyInstaller 打包
        exe = Path(sys.executable)
        return f'"{exe}"'
    python = Path(sys.executable)
    pythonw = python.with_name("pythonw.exe")
    if pythonw.is_file():
        python = pythonw
    return f'"{python}" "{entry}"'


def set_autostart(enabled: bool) -> bool:
    if os.name != "nt":
        return False
    try:
        import winreg
    except ImportError:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0, winreg.KEY_ALL_ACCESS) as key:
            if enabled:
                winreg.SetValueEx(key, _RUN_VALUE, 0, winreg.REG_SZ, _launch_command())
            else:
                try:
                    winreg.DeleteValue(key, _RUN_VALUE)
                except FileNotFoundError as exc:
                    logger.debug("自启项本来就不存在：%s", exc)
        return True
    except OSError as exc:
        logger.warning("设置开机自启失败（enabled=%s）：%s", enabled, exc, exc_info=exc)
        return False


def is_autostart_enabled() -> bool:
    if os.name != "nt":
        return False
    try:
        import winreg
    except ImportError:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as key:
            winreg.QueryValueEx(key, _RUN_VALUE)
        return True
    except OSError as exc:
        logger.debug("开机自启未设置：%s", exc)
        return False
