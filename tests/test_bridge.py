"""本地 HTTP 接口（bridge）测试：全部走 127.0.0.1 的真实请求，不碰外网。"""

from __future__ import annotations

import json
import socket
import urllib.error
import urllib.request

import pytest

from pet.bridge import BIND_HOST, MAX_BODY_BYTES, BridgeError, BridgeServer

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


def _get(port: int, path: str = "/health"):
    return urllib.request.urlopen(f"http://{BIND_HOST}:{port}{path}", timeout=5)


@pytest.fixture
def bridge(qapp):
    server = BridgeServer(token=TOKEN, port=0)
    port = server.start()
    received: list[tuple[str, int]] = []
    server.messageReceived.connect(lambda text, seconds: received.append((text, seconds)))
    server.received = received  # 方便断言
    yield server
    server.stop()


def test_bridge_say_with_token(bridge, qapp):
    response = _post(bridge.port, json.dumps({"text": "构建完成 ✅"}).encode("utf-8"))
    assert response.status == 200
    assert json.loads(response.read())["ok"] is True
    # 信号是排队送达主线程的，processEvents 一下
    qapp.processEvents()
    assert bridge.received == [("构建完成 ✅", 0)]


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
    assert bridge.received == [("bearer", 0)]


def test_bridge_accepts_plain_text_body(bridge, qapp):
    response = _post(bridge.port, b"hello from curl")
    assert response.status == 200
    qapp.processEvents()
    assert bridge.received == [("hello from curl", 0)]


def test_bridge_passes_seconds(bridge, qapp):
    _post(bridge.port, json.dumps({"text": "long", "seconds": 9}).encode("utf-8"))
    qapp.processEvents()
    assert bridge.received == [("long", 9)]


def test_bridge_rejects_empty_body(bridge):
    with pytest.raises(urllib.error.HTTPError) as excinfo:
        _post(bridge.port, b"")
    assert excinfo.value.code == 400


def test_bridge_rejects_unknown_path(bridge):
    with pytest.raises(urllib.error.HTTPError) as excinfo:
        _post(bridge.port, b'{"text": "hi"}', path="/nope")
    assert excinfo.value.code == 404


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
    text, _seconds = bridge.received[0]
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
