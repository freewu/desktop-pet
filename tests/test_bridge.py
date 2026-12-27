"""本地 HTTP 接口（bridge）测试：全部走 127.0.0.1 的真实请求，不碰外网。"""

from __future__ import annotations

import json
import socket
import urllib.error
import urllib.request

import pytest

from pet.bridge import (
    ACTIONS,
    BIND_HOST,
    MAX_BODY_BYTES,
    MAX_SECONDS,
    BridgeError,
    BridgeServer,
    normalize_action,
)

TOKEN = "s3cret-token"


def _post(port: int, body: bytes, *, token: str | None = TOKEN, path: str = "/say", headers=None):
    request = urllib.request.Request(
        f"http://{BIND_HOST}:{port}{path}", data=body, method="POST"
    )
    request.add_header("Content-Type", "application/json")
    if token is not None:
        request.add_header("X-Access-Token", token)
    for key, value in (headers or {}).items():
        request.add_header(key, value)
    return urllib.request.urlopen(request, timeout=5)


def _get(port: int, path: str = "/health", *, token: str | None = None):
    request = urllib.request.Request(f"http://{BIND_HOST}:{port}{path}")
    if token:
        request.add_header("X-Access-Token", token)
    return urllib.request.urlopen(request, timeout=5)


@pytest.fixture
def bridge(qapp):
    server = BridgeServer(token=TOKEN, port=0)
    port = server.start()
    received: list[tuple[str, int, str, int, str, str, str]] = []
    server.messageReceived.connect(
        lambda text, seconds, color, opacity, link, link_text, link_color: received.append(
            (text, seconds, color, opacity, link, link_text, link_color)
        )
    )
    server.received = received  # 方便断言
    actions: list[tuple[str, bool]] = []
    server.actionReceived.connect(lambda action, loop: actions.append((action, loop)))
    server.actions = actions
    yield server
    server.stop()


def test_bridge_say_with_token(bridge, qapp):
    response = _post(bridge.port, json.dumps({"text": "构建完成 ✅"}).encode("utf-8"))
    assert response.status == 200
    assert json.loads(response.read())["ok"] is True
    # 信号是排队送达主线程的，processEvents 一下
    qapp.processEvents()
    assert bridge.received == [("构建完成 ✅", 0, "", 0, "", "", "")]


def test_bridge_rejects_wrong_token(bridge):
    with pytest.raises(urllib.error.HTTPError) as excinfo:
        _post(bridge.port, b'{"text": "hi"}', token="nope")
    assert excinfo.value.code == 401
    assert bridge.received == []


def test_bridge_rejects_missing_token(bridge):
    with pytest.raises(urllib.error.HTTPError) as excinfo:
        _post(bridge.port, b'{"text": "hi"}', token=None)
    assert excinfo.value.code == 401


def test_bridge_accepts_bearer_header(bridge, qapp):
    response = _post(
        bridge.port,
        b'{"message": "bearer"}',
        token=None,
        headers={"Authorization": f"Bearer {TOKEN}"},
    )
    assert response.status == 200
    qapp.processEvents()
    assert bridge.received == [("bearer", 0, "", 0, "", "", "")]


def test_bridge_accepts_plain_text_body(bridge, qapp):
    response = _post(bridge.port, b"hello from curl")
    assert response.status == 200
    qapp.processEvents()
    assert bridge.received == [("hello from curl", 0, "", 0, "", "", "")]


def test_bridge_passes_seconds(bridge, qapp):
    _post(bridge.port, json.dumps({"text": "long", "seconds": 9}).encode("utf-8"))
    qapp.processEvents()
    assert bridge.received == [("long", 9, "", 0, "", "", "")]


def test_bridge_rejects_empty_body(bridge):
    with pytest.raises(urllib.error.HTTPError) as excinfo:
        _post(bridge.port, b"")
    assert excinfo.value.code == 400


def test_bridge_rejects_unknown_path(bridge):
    with pytest.raises(urllib.error.HTTPError) as excinfo:
        _post(bridge.port, b'{"text": "hi"}', path="/nope")
    assert excinfo.value.code == 404


def test_bridge_drains_body_before_error_replies(bridge):
    """带 body 的错误请求（404 / 401）要先把 body 读掉再回，否则客户端还在写 body 时
    连接会被 RST 打断（CI 上 Windows 偶发 ConnectionAbortedError）。"""
    body = b'{"text": "' + b"x" * (64 * 1024) + b'"}'
    request = (
        "POST /nope HTTP/1.1\r\n"
        f"Host: {BIND_HOST}:{bridge.port}\r\n"
        "Content-Type: application/json\r\n"
        f"Content-Length: {len(body)}\r\n"
        "Connection: close\r\n"
        "\r\n"
    ).encode("ascii") + body
    with socket.create_connection((BIND_HOST, bridge.port), timeout=10) as conn:
        conn.sendall(request)
        chunks = []
        while True:
            chunk = conn.recv(4096)
            if not chunk:
                break
            chunks.append(chunk)
    reply = b"".join(chunks)
    assert reply.startswith(b"HTTP/1.1 404")


def test_bridge_error_reply_does_not_hang_on_truncated_body(bridge):
    """Content-Length 报大但客户端只发了一点（甚至不发）时，仍要正常回 404。"""
    import time

    request = (
        "POST /nope HTTP/1.1\r\n"
        f"Host: {BIND_HOST}:{bridge.port}\r\n"
        "Content-Length: 4096\r\n"
        "\r\n"
        "short"
    ).encode("ascii")
    with socket.create_connection((BIND_HOST, bridge.port), timeout=10) as conn:
        conn.sendall(request)
        started = time.monotonic()
        conn.shutdown(socket.SHUT_WR)
        reply = conn.recv(4096)
    assert reply.startswith(b"HTTP/1.1 404")
    assert time.monotonic() - started < 5


def test_bridge_health_is_public(bridge):
    response = _get(bridge.port)
    payload = json.loads(response.read())
    assert payload["ok"] is True
    assert payload["app"] == "DesktopPet"
    assert "POST /say" in payload["endpoints"]


def test_bridge_truncates_long_text(bridge, qapp):
    long_text = "长" * 900
    _post(bridge.port, json.dumps({"text": long_text}).encode("utf-8"))
    qapp.processEvents()
    text = bridge.received[0][0]
    assert text.endswith("…")
    assert len(text) <= 501


def test_bridge_without_token_allows_local_calls(qapp):
    server = BridgeServer(token="", port=0)
    port = server.start()
    try:
        assert _post(port, b'{"text": "no token"}', token=None).status == 200
    finally:
        server.stop()


def test_bridge_port_in_use_raises_bridge_error():
    blocker = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    blocker.bind((BIND_HOST, 0))
    blocker.listen(1)
    port = blocker.getsockname()[1]
    try:
        server = BridgeServer(token=TOKEN, port=port)
        with pytest.raises(BridgeError):
            server.start()
        assert server.running is False
    finally:
        blocker.close()


def test_bridge_stop_frees_port(qapp):
    first = BridgeServer(token=TOKEN, port=0)
    port = first.start()
    first.stop()
    second = BridgeServer(token=TOKEN, port=port)
    try:
        assert second.start() == port
    finally:
        second.stop()


def test_bridge_rejects_oversized_body(bridge):
    big = b"x" * (MAX_BODY_BYTES + 10)
    with pytest.raises(urllib.error.HTTPError) as excinfo:
        _post(bridge.port, big)
    assert excinfo.value.code == 413


# -- /say 的临时样式 ------------------------------------------------------
def test_say_accepts_color_and_opacity(bridge, qapp):
    _post(
        bridge.port,
        json.dumps({"text": "蓝色", "color": "#1e90ff", "opacity": 60}).encode("utf-8"),
    )
    qapp.processEvents()
    assert bridge.received == [("蓝色", 0, "#1E90FF", 60, "", "", "")]


def test_say_accepts_fraction_opacity_and_bg_alias(bridge, qapp):
    _post(bridge.port, json.dumps({"text": "x", "bg": "#abc", "alpha": 0.5}).encode("utf-8"))
    qapp.processEvents()
    assert bridge.received == [("x", 0, "#AABBCC", 50, "", "", "")]


def test_say_clamps_opacity_bounds(bridge, qapp):
    _post(bridge.port, json.dumps({"text": "x", "opacity": 5}).encode("utf-8"))
    qapp.processEvents()
    assert bridge.received[-1][3] == 30  # 低于下限按 30%
    _post(bridge.port, json.dumps({"text": "x", "opacity": 500}).encode("utf-8"))
    qapp.processEvents()
    assert bridge.received[-1][3] == 100


def test_say_without_style_uses_settings(bridge, qapp):
    _post(bridge.port, json.dumps({"text": "默认"}).encode("utf-8"))
    qapp.processEvents()
    assert bridge.received[-1] == ("默认", 0, "", 0, "", "", "")


def test_say_rejects_invalid_color(bridge):
    with pytest.raises(urllib.error.HTTPError) as excinfo:
        _post(bridge.port, json.dumps({"text": "x", "color": "not-a-color"}).encode("utf-8"))
    assert excinfo.value.code == 400
    assert bridge.received == []


def test_say_link_color_is_passed_through(bridge, qapp):
    """link_color 是链接行的颜色：传了原样传出（归一成 #RRGGBB），不传为空（自动选）。"""
    _post(
        bridge.port,
        json.dumps(
            {
                "type": "link",
                "text": "看日志",
                "url": "https://ci.example.com/42",
                "link_color": "#ff0000",
            }
        ).encode("utf-8"),
    )
    qapp.processEvents()
    assert bridge.received[-1][4] == "https://ci.example.com/42"
    assert bridge.received[-1][6] == "#FF0000"


def test_say_rejects_invalid_link_color(bridge):
    with pytest.raises(urllib.error.HTTPError) as excinfo:
        _post(
            bridge.port,
            json.dumps(
                {
                    "type": "link",
                    "text": "x",
                    "url": "https://ci.example.com/42",
                    "link_color": "not-a-color",
                }
            ).encode("utf-8"),
        )
    assert excinfo.value.code == 400
    assert json.loads(excinfo.value.read())["error"] == "invalid link color"
    assert bridge.received == []


# -- 链接消息 -----------------------------------------------------------
def test_say_link_message(bridge, qapp):
    response = _post(
        bridge.port,
        json.dumps(
            {
                "type": "link",
                "text": "构建 #42 失败了",
                "url": "https://ci.example.com/42",
                "link_text": "查看日志",
            }
        ).encode("utf-8"),
    )
    assert response.status == 200
    qapp.processEvents()
    assert bridge.received == [
        (
            "构建 #42 失败了",
            0,
            "",
            0,
            "https://ci.example.com/42",
            "查看日志",
            "",
        )
    ]


def test_say_link_without_type_still_works(bridge, qapp):
    """没写 type 但给了 url：就按链接消息处理（不用非得写 type）。"""
    _post(
        bridge.port,
        json.dumps({"text": "看这里", "link": "https://example.com/x"}).encode("utf-8"),
    )
    qapp.processEvents()
    assert bridge.received[-1][4] == "https://example.com/x"
    assert bridge.received[-1][5] == ""  # 没传 link_text 就空着，气泡显示链接本身


def test_say_link_only_body(bridge, qapp):
    """只给 type=link + 正文是一个网址：正文当链接，链接自带文字。"""
    _post(
        bridge.port,
        json.dumps({"type": "link", "text": "https://example.com/a"}).encode("utf-8"),
    )
    qapp.processEvents()
    text, _seconds, _color, _opacity, link, _link_text, _link_color = bridge.received[-1]
    assert link == "https://example.com/a"
    assert text == ""  # 正文已经变成链接，不再重复画一遍


def test_say_link_keeps_body_text(bridge, qapp):
    _post(
        bridge.port,
        json.dumps({"url": "https://example.com/b"}).encode("utf-8"),
    )
    qapp.processEvents()
    text, _seconds, _color, _opacity, link, _link_text, _link_color = bridge.received[-1]
    assert text == ""
    assert link == "https://example.com/b"


def test_say_rejects_invalid_link(bridge):
    for body in (
        {"text": "x", "url": "javascript:alert(1)"},
        {"text": "x", "url": "不是个网址"},
        {"type": "link", "text": "也不是网址"},
        {"type": "link"},
    ):
        with pytest.raises(urllib.error.HTTPError) as excinfo:
            _post(bridge.port, json.dumps(body).encode("utf-8"))
        assert excinfo.value.code == 400, body
        assert json.loads(excinfo.value.read())["error"] == "invalid link"
    assert bridge.received == []


# -- /action ------------------------------------------------------------
def test_action_triggers_signal(bridge, qapp):
    response = _post(
        bridge.port, json.dumps({"action": "jumping"}).encode("utf-8"), path="/action"
    )
    payload = json.loads(response.read())
    qapp.processEvents()
    assert payload == {"ok": True, "action": "jumping", "loop": False}
    assert bridge.actions == [("jumping", False)]


def test_action_accepts_aliases_and_chinese(bridge, qapp):
    for raw, expected in (("wave", "waving"), ("挥手", "waving"), ("出错", "failed"), ("LOOK_A", "look-a")):
        _post(bridge.port, json.dumps({"action": raw}).encode("utf-8"), path="/action")
        qapp.processEvents()
        assert bridge.actions[-1][0] == expected


def test_action_loop_flag(bridge, qapp):
    _post(
        bridge.port,
        json.dumps({"action": "running", "loop": True}).encode("utf-8"),
        path="/action",
    )
    qapp.processEvents()
    assert bridge.actions == [("running", True)]


def test_action_rejects_unknown(bridge):
    with pytest.raises(urllib.error.HTTPError) as excinfo:
        _post(bridge.port, b'{"action": "dancing"}', path="/action")
    assert excinfo.value.code == 400
    body = json.loads(excinfo.value.read())
    assert body["error"] == "unknown action"
    assert "jumping" in body["actions"]
    assert bridge.actions == []


def test_action_via_get_is_handy_for_browsers(bridge, qapp):
    response = _get(bridge.port, "/action?action=waving&loop=1", token=TOKEN)
    assert response.status == 200
    qapp.processEvents()
    assert bridge.actions == [("waving", True)]


def test_action_needs_token(bridge):
    with pytest.raises(urllib.error.HTTPError) as excinfo:
        _post(bridge.port, b'{"action": "jumping"}', path="/action", token=None)
    assert excinfo.value.code == 401


def test_health_lists_action_endpoint_and_actions(bridge):
    payload = json.loads(_get(bridge.port).read())
    assert "POST /action" in payload["endpoints"]
    assert set(ACTIONS) <= set(payload["actions"])
    assert payload["message_types"] == ["text", "link"]


def test_normalize_action_covers_documented_names():
    for name in ACTIONS:
        assert normalize_action(name) == name
    assert normalize_action("jump") == "jumping"
    assert normalize_action("") == ""
    assert normalize_action(None) == ""
    assert normalize_action("跳") == "jumping"
    assert MAX_SECONDS >= 1
