"""本地 HTTP 接口：把外部消息推到宠物的对话气泡里。

只监听 ``127.0.0.1``，别的地方连不上；再加一个可选的 access token，
避免本机其它程序（或浏览器里的网页）随手就让宠物说话。

用法（``bridge_token`` 为空时不校验）::

    # 说一句话（可临时改底色 / 不透明度）
    curl -X POST http://127.0.0.1:8765/say \\
         -H "X-Access-Token: <token>" \\
         -H "Content-Type: application/json" \\
         -d '{"text": "构建完成 ✅", "seconds": 8, "color": "#1E90FF", "opacity": 60}'

    # 带一个可点击的链接（气泡下方多一行，点一下用浏览器打开；link_color 可选）
    curl -X POST http://127.0.0.1:8765/say \\
         -H "X-Access-Token: <token>" \\
         -H "Content-Type: application/json" \\
         -d '{"type": "link", "text": "构建 #42 失败了", "url": "https://ci.example.com/42", "link_text": "查看日志", "link_color": "#0B5FFF"}'

    # 让宠物做个动作
    curl -X POST http://127.0.0.1:8765/action \\
         -H "X-Access-Token: <token>" \\
         -H "Content-Type: application/json" \\
         -d '{"action": "jumping"}'

也可以直接发纯文本 body，或 ``GET /health`` 看接口活没活。

线程模型：``http.server`` 跑在自己的守护线程里，收到消息后只 emit Qt 信号，
真正的窗口操作（气泡）在主线程做。
"""

from __future__ import annotations

import hmac
import json
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

from PySide6.QtCore import QObject, Signal

from . import __version__
from .bubble import MAX_OPACITY, MIN_OPACITY, normalize_color, normalize_link
from .logs import get_logger

logger = get_logger("bridge")

#: 绑定的地址：只对本机开放。
BIND_HOST = "127.0.0.1"

#: 请求体上限，防止一次塞进来几 MB 文本把气泡撑爆。
MAX_BODY_BYTES = 8 * 1024

#: 抽干残留 body 时单次读的超时（秒）：客户端谎报 Content-Length 不能把处理线程挂死。
BODY_DRAIN_TIMEOUT = 1.0

#: 气泡文本上限（字符）。
MAX_TEXT_CHARS = 500

#: 单条消息允许的驻留时长范围（秒）；0 表示用配置里的默认值。
MIN_SECONDS = 1
MAX_SECONDS = 120

#: ``/say`` 支持的消息类型：普通文本，或带一行可点击链接的链接消息。
MESSAGE_TYPES: tuple[str, ...] = ("text", "link")

#: 链接消息里放链接地址的键名（认第一个有值的）。
LINK_KEYS = ("url", "link", "href", "open", "target")

#: 链接显示文字的键名（不传就用链接本身）。
LINK_TEXT_KEYS = ("link_text", "linkText", "label", "link_label")

#: 链接行颜色的键名（不传就按气泡底色自动选）。
LINK_COLOR_KEYS = ("link_color", "linkColor", "link_colour")

#: 动作别名 -> 图集里的状态名。对外只认这套（大小写 / 下划线都做了归一）。
ACTION_ALIASES: dict[str, str] = {
    "idle": "idle",
    "rest": "idle",
    "default": "idle",
    "待机": "idle",
    "休息": "idle",
    "waving": "waving",
    "wave": "waving",
    "hello": "waving",
    "hi": "waving",
    "挥手": "waving",
    "招手": "waving",
    "打招呼": "waving",
    "jumping": "jumping",
    "jump": "jumping",
    "跳跃": "jumping",
    "跳": "jumping",
    "running": "running",
    "run": "running",
    "跑步": "running",
    "奔跑": "running",
    "跑": "running",
    "running-right": "running-right",
    "run-right": "running-right",
    "right": "running-right",
    "向右跑": "running-right",
    "running-left": "running-left",
    "run-left": "running-left",
    "left": "running-left",
    "向左跑": "running-left",
    "failed": "failed",
    "fail": "failed",
    "error": "failed",
    "失败": "failed",
    "出错": "failed",
    "waiting": "waiting",
    "wait": "waiting",
    "busy": "waiting",
    "等待": "waiting",
    "忙": "waiting",
    "review": "review",
    "think": "review",
    "thinking": "review",
    "思考": "review",
    "看看": "review",
    "look": "look-a",
    "look-a": "look-a",
    "look-b": "look-b",
    "看": "look-a",
}

#: 对外公开的动作名（图集里的状态名，v1 没有 look-a / look-b）。
ACTIONS: tuple[str, ...] = (
    "idle",
    "waving",
    "jumping",
    "running",
    "running-left",
    "running-right",
    "waiting",
    "review",
    "failed",
    "look-a",
    "look-b",
)


def normalize_action(value: object) -> str:
    """把外部传入的动作名收敛成图集状态名；不认识返回空串。"""
    key = str(value or "").strip().lower().replace("_", "-").replace(" ", "-")
    return ACTION_ALIASES.get(key, "")


class BridgeError(Exception):
    """接口启动失败（端口被占用 / 无权限等）。"""


def _extract_text(payload: dict) -> str:
    for key in ("text", "message", "msg", "say"):
        value = payload.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def _extract_message_type(payload: dict) -> str:
    """消息类型：``link`` / ``text``；没写返回空串（按有没有链接自动判断）。"""
    for key in ("type", "kind", "message_type"):
        raw = payload.get(key)
        if isinstance(raw, str) and raw.strip():
            value = raw.strip().lower()
            return "link" if value in ("link", "url", "href", "a") else "text"
    return ""


def _extract_link(payload: dict) -> tuple[str, str]:
    """取出（链接, 显示文字）。

    没传返回两个空串；传了但不合法（协议不认 / 不是个网址）返回 ``("?", "")``，
    由调用方回 400——机器调用要能看出自己传错了。
    """
    raw = ""
    for key in LINK_KEYS:
        value = payload.get(key)
        if isinstance(value, str) and value.strip():
            raw = value.strip()
            break
    if not raw:
        return "", ""
    url = normalize_link(raw)
    if not url:
        return "?", ""
    caption = ""
    for key in LINK_TEXT_KEYS:
        value = payload.get(key)
        if isinstance(value, str) and value.strip():
            caption = value.strip()
            break
    return url, caption


def _extract_action(payload: dict) -> str:
    for key in ("action", "cmd", "command", "do", "state"):
        raw = payload.get(key)
        if isinstance(raw, str) and raw.strip():
            return normalize_action(raw)
    return ""


def _extract_flag(payload: dict, *keys: str) -> bool:
    for key in keys:
        if key not in payload:
            continue
        value = payload.get(key)
        if isinstance(value, bool):
            return value
        if isinstance(value, (int, float)):
            return bool(value)
        if isinstance(value, str):
            return value.strip().lower() in ("1", "true", "yes", "on", "loop")
    return False


def _extract_color(payload: dict) -> str:
    """气泡底色；没传返回空串（= 用设置里的），传了但不合法返回 ``"?"``。"""
    for key in ("color", "background", "bg", "colour", "bubble_bg"):
        if key not in payload:
            continue
        raw = payload.get(key)
        if raw is None or (isinstance(raw, str) and not raw.strip()):
            continue
        text = normalize_color(str(raw), fallback="")
        return text or "?"
    return ""


def _extract_link_color(payload: dict) -> str:
    """链接行颜色；没传返回空串（= 自动选），传了但不合法返回 ``"?"``。"""
    for key in LINK_COLOR_KEYS:
        if key not in payload:
            continue
        raw = payload.get(key)
        if raw is None or (isinstance(raw, str) and not raw.strip()):
            continue
        text = normalize_color(str(raw), fallback="")
        return text or "?"
    return ""


def _extract_opacity(payload: dict) -> int:
    """气泡不透明度（0 = 用设置里的）。

    ``0.5`` 这种小数按「比例」理解（= 50%），``50`` 这种整数按百分比理解。
    """
    for key in ("opacity", "alpha", "bubble_opacity"):
        if key not in payload:
            continue
        value = payload.get(key)
        if value is None:
            continue
        try:
            number = float(value)
        except (TypeError, ValueError):
            continue
        if isinstance(value, float) and 0.0 <= number <= 1.0:
            number *= 100.0
        if number <= 0:
            continue
        return int(max(MIN_OPACITY, min(MAX_OPACITY, round(number))))
    return 0


def _extract_seconds(payload: dict) -> int:
    value = payload.get("seconds", payload.get("duration", 0))
    try:
        seconds = int(float(value))
    except (TypeError, ValueError):
        return 0
    return max(0, min(MAX_SECONDS, seconds))


class BridgeServer(QObject):
    """监听本地端口，把收到的请求通过信号抛给主线程处理。"""

    #: 文本、驻留秒数（0 = 用配置）、底色（空 = 用配置）、不透明度（0 = 用配置）、
    #: 链接（空 = 普通文本消息，非空 = 可点击的链接）、链接显示文字（空 = 显示链接本身）、
    #: 链接颜色（空 = 按底色自动选）
    messageReceived = Signal(str, int, str, int, str, str, str)
    #: 动作名（图集状态名）、是否循环
    actionReceived = Signal(str, bool)

    def __init__(self, token: str = "", port: int = 0, parent: QObject | None = None):
        super().__init__(parent)
        self._token = token or ""
        self._port = int(port)
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    # -- 生命周期 -----------------------------------------------------
    @property
    def port(self) -> int:
        """实际监听的端口（启动前是配置值，启动后可能是系统分配的临时端口）。"""
        server = self._server
        if server is not None:
            try:
                return int(server.server_address[1])
            except (IndexError, TypeError) as exc:
                logger.warning("读取监听端口失败：%s", exc, exc_info=exc)
        return self._port

    @property
    def running(self) -> bool:
        return self._server is not None

    @property
    def token(self) -> str:
        return self._token

    def start(self) -> int:
        """开始监听，返回实际端口；起不来抛 :class:`BridgeError`。"""
        if self._server is not None:
            return self.port
        try:
            server = ThreadingHTTPServer((BIND_HOST, self._port), self._make_handler())
        except OSError as exc:
            logger.warning("本地接口启动失败（端口 %s）：%s", self._port, exc, exc_info=exc)
            raise BridgeError(f"端口 {self._port} 无法监听：{exc}") from exc
        server.daemon_threads = True
        self._server = server
        self._thread = threading.Thread(
            target=self._serve, name="DesktopPetBridge", daemon=True
        )
        self._thread.start()
        logger.info("本地接口已启动：http://%s:%s/say", BIND_HOST, self.port)
        return self.port

    def stop(self) -> None:
        server, thread = self._server, self._thread
        self._server, self._thread = None, None
        if server is None:
            return
        try:
            server.shutdown()
        except Exception as exc:  # noqa: BLE001 - 关服务失败不该影响退出
            logger.warning("关闭本地接口失败：%s", exc, exc_info=exc)
        try:
            server.server_close()
        except Exception as exc:  # noqa: BLE001
            logger.warning("释放监听端口失败：%s", exc, exc_info=exc)
        if thread is not None and thread.is_alive():
            thread.join(timeout=5)
        logger.info("本地接口已停止")

    # -- 内部 ---------------------------------------------------------
    def _serve(self) -> None:
        server = self._server
        if server is None:
            return
        try:
            server.serve_forever(poll_interval=0.2)
        except Exception as exc:  # noqa: BLE001 - 线程里不能把异常抛给 Qt
            logger.error("本地接口线程异常退出：%s", exc, exc_info=exc)

    def _authorized(self, token: str | None, header: str | None) -> bool:
        if not self._token:
            return True
        given = (token or "").strip()
        if not given and header:
            prefix = "bearer "
            if header.lower().startswith(prefix):
                given = header[len(prefix) :].strip()
        return bool(given) and hmac.compare_digest(given, self._token)

    def _make_handler(self) -> type[BaseHTTPRequestHandler]:
        bridge = self

        class Handler(BaseHTTPRequestHandler):
            server_version = f"DesktopPet/{__version__}"
            protocol_version = "HTTP/1.1"

            # -- 工具 --------------------------------------------------
            def log_message(self, fmt: str, *args) -> None:  # noqa: A003 - 覆盖基类
                logger.debug("bridge: " + fmt, *args)

            def _reply(self, status: HTTPStatus, payload: dict) -> None:
                # 回响应前先把没读完的 body 抽干（见 _drain_body），所有错误分支都受益
                self._drain_body()
                self.close_connection = True
                body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                try:
                    self.send_response(int(status))
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    self.send_header("Content-Length", str(len(body)))
                    self.send_header("Connection", "close")
                    self.end_headers()
                    self.wfile.write(body)
                except (BrokenPipeError, ConnectionResetError) as exc:
                    logger.debug("客户端提前断开：%s", exc)

            def _authorize(self) -> bool:
                if bridge._authorized(
                    self.headers.get("X-Access-Token"),
                    self.headers.get("Authorization"),
                ):
                    return True
                self._reply(HTTPStatus.UNAUTHORIZED, {"ok": False, "error": "invalid token"})
                return False

            def _content_length(self) -> int:
                try:
                    return max(0, int(self.headers.get("Content-Length") or 0))
                except (TypeError, ValueError):
                    return 0

            def _body_remaining(self) -> int:
                """还没从 socket 读走的请求体字节数（按已读计数算，避免重复读）。"""
                return max(0, self._content_length() - getattr(self, "_body_consumed", 0))

            def _drain_body(self, limit: int = MAX_BODY_BYTES * 8) -> None:
                """把还没读完的 body 读掉。

                ``_reply`` 里会自动调：只要没读完就回错误码（404 / 401 / 400 / 413）并关
                连接，客户端还在写 body 时就会看到 ConnectionReset / ConnectionAbortedError
                而不是我们的响应（CI 上偶发，Windows 最明显）。
                """
                remaining = min(self._body_remaining(), max(0, limit))
                if remaining <= 0:
                    return
                sock = getattr(self, "connection", None)
                previous: float | None = None
                if sock is not None:
                    try:
                        previous = sock.gettimeout()
                        sock.settimeout(BODY_DRAIN_TIMEOUT)
                    except OSError:
                        sock = None
                try:
                    while remaining > 0:
                        chunk = self.rfile.read(min(65536, remaining))
                        if not chunk:
                            break
                        remaining -= len(chunk)
                        self._body_consumed = getattr(self, "_body_consumed", 0) + len(
                            chunk
                        )
                except OSError as exc:
                    logger.debug("读取请求体失败：%s", exc)
                finally:
                    if sock is not None:
                        try:
                            sock.settimeout(previous)
                        except OSError:
                            pass

            def _read_body(self) -> bytes:
                length = self._content_length()
                if length <= 0:
                    return b""
                if length > MAX_BODY_BYTES:
                    raise ValueError("请求体太大")
                data = self.rfile.read(length)
                self._body_consumed = getattr(self, "_body_consumed", 0) + len(data)
                return data

            # -- 路由 --------------------------------------------------
            def do_GET(self) -> None:  # noqa: N802 - 基类命名
                path, _, query = self.path.partition("?")
                if path == "/action":
                    # 浏览器里点一下就能让宠物做动作：/action?action=jumping&loop=1
                    if not self._authorize():
                        return
                    params = parse_qs(query)
                    self._handle_action(
                        {
                            "action": (params.get("action") or params.get("name") or [""])[0],
                            "loop": (params.get("loop") or ["0"])[0],
                        }
                    )
                    return
                if path not in ("/", "/health", "/status"):
                    self._reply(HTTPStatus.NOT_FOUND, {"ok": False, "error": "unknown path"})
                    return
                self._reply(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "app": "DesktopPet",
                        "version": __version__,
                        "endpoints": ["POST /say", "POST /action"],
                        "actions": list(ACTIONS),
                        "message_types": list(MESSAGE_TYPES),
                    },
                )

            def do_POST(self) -> None:  # noqa: N802
                path = self.path.split("?")[0]
                if path not in ("/", "/say", "/bubble", "/action"):
                    self._reply(HTTPStatus.NOT_FOUND, {"ok": False, "error": "unknown path"})
                    return
                if not self._authorize():
                    return
                try:
                    raw = self._read_body()
                except ValueError as exc:
                    # _reply 会自己 _drain_body()，残留的 body 读掉再回 413
                    self._reply(
                        HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                        {"ok": False, "error": str(exc)},
                    )
                    return
                if path == "/action":
                    payload = self._json_payload(raw)
                    if payload is None:
                        self._reply(
                            HTTPStatus.BAD_REQUEST,
                            {"ok": False, "error": "invalid json"},
                        )
                        return
                    self._handle_action(payload)
                    return

                text, seconds, color, opacity = "", 0, "", 0
                message_type, link, link_text, link_color = "", "", "", ""
                if raw:
                    payload = self._json_payload(raw)
                    if isinstance(payload, dict):
                        text = _extract_text(payload)
                        seconds = _extract_seconds(payload)
                        color = _extract_color(payload)
                        opacity = _extract_opacity(payload)
                        message_type = _extract_message_type(payload)
                        link, link_text = _extract_link(payload)
                        link_color = _extract_link_color(payload)
                    else:
                        text = raw.decode("utf-8", "replace").strip()
                if color == "?":
                    self._reply(
                        HTTPStatus.BAD_REQUEST,
                        {"ok": False, "error": "invalid color"},
                    )
                    return
                if link == "?":
                    self._reply(
                        HTTPStatus.BAD_REQUEST,
                        {"ok": False, "error": "invalid link"},
                    )
                    return
                if link_color == "?":
                    self._reply(
                        HTTPStatus.BAD_REQUEST,
                        {"ok": False, "error": "invalid link color"},
                    )
                    return
                if message_type == "link" and not link and text:
                    # 只写了 {"type": "link", "text": "https://…"}：把正文当链接
                    link = normalize_link(text)
                    if not link:
                        self._reply(
                            HTTPStatus.BAD_REQUEST,
                            {"ok": False, "error": "invalid link"},
                        )
                        return
                    link_text, text = link_text, ""
                if message_type == "link" and not link:
                    self._reply(
                        HTTPStatus.BAD_REQUEST,
                        {"ok": False, "error": "invalid link"},
                    )
                    return
                if not text and not link:
                    self._reply(
                        HTTPStatus.BAD_REQUEST,
                        {"ok": False, "error": "empty text"},
                    )
                    return
                if len(text) > MAX_TEXT_CHARS:
                    text = text[:MAX_TEXT_CHARS] + "…"
                if len(link_text) > MAX_TEXT_CHARS:
                    link_text = link_text[:MAX_TEXT_CHARS] + "…"
                logger.info(
                    "收到气泡消息（%d 字，%s 秒，底色 %s，不透明度 %s，链接 %s）",
                    len(text),
                    seconds or "默认",
                    color or "默认",
                    opacity or "默认",
                    link or "无",
                )
                bridge.messageReceived.emit(
                    text, seconds, color, opacity, link, link_text, link_color
                )
                self._reply(HTTPStatus.OK, {"ok": True})

            # -- 动作 --------------------------------------------------
            def _json_payload(self, raw: bytes) -> dict | None:
                if not raw:
                    return {}
                try:
                    payload = json.loads(raw.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    return None
                return payload if isinstance(payload, dict) else None

            def _handle_action(self, payload: dict) -> None:
                action = _extract_action(payload)
                if not action:
                    self._reply(
                        HTTPStatus.BAD_REQUEST,
                        {
                            "ok": False,
                            "error": "unknown action",
                            "actions": list(ACTIONS),
                        },
                    )
                    return
                loop = _extract_flag(payload, "loop", "repeat", "forever")
                logger.info("收到动作请求：%s（循环 %s）", action, loop)
                bridge.actionReceived.emit(action, loop)
                self._reply(HTTPStatus.OK, {"ok": True, "action": action, "loop": loop})

        return Handler
