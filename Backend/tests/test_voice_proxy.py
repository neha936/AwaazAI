"""The /api/v1/voice proxy: HTTP calls and the WebSocket stream are forwarded to VOICE_AGENT_URL."""

import asyncio
import gzip

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api.routes import voice_proxy
from app.main import create_app
from tests.conftest import make_settings


def proxy_app(settings, database, transport=None):
    app = create_app(settings=settings, database=database, voice_proxy_transport=transport)
    return TestClient(app)


def test_voice_agent_http_url_prefers_voice_agent_url_then_base_url_then_local():
    assert make_settings(voice_agent_url="http://va.test:9000/").voice_agent_http_url == "http://va.test:9000"
    assert make_settings(voice_agent_base_url="http://va.test:9000/").voice_agent_http_url == "http://va.test:9000"
    assert make_settings().voice_agent_http_url == "http://127.0.0.1:8001"
    assert make_settings(voice_agent_url="http://a.test", voice_agent_base_url="http://b.test").voice_agent_http_url == "http://a.test"


def test_http_proxy_forwards_method_path_query_headers_and_body(settings, database):
    seen = {}

    def upstream(request: httpx.Request) -> httpx.Response:
        seen["method"], seen["url"], seen["headers"], seen["body"] = (
            request.method, str(request.url), dict(request.headers), request.content,
        )
        return httpx.Response(200, json={"session_id": "sess-1", "knowledge_enabled": True})

    with proxy_app(make_settings(voice_agent_url="http://voice-agent.test"), database, httpx.MockTransport(upstream)) as client:
        response = client.post(
            "/api/v1/voice/session?x=1",
            json={"agent_id": "a1", "system_prompt": "hi", "language": "english"},
            headers={
                "Authorization": "Bearer user-token",
                "Origin": "http://localhost:5173",
                "Accept-Encoding": "gzip, deflate, br",
            },
        )

    assert response.status_code == 200
    assert response.json()["session_id"] == "sess-1"
    assert seen["method"] == "POST"
    assert seen["url"] == "http://voice-agent.test/voice/session?x=1"
    assert seen["headers"]["authorization"] == "Bearer user-token"
    assert seen["headers"]["origin"] == "http://localhost:5173"
    # The client's accept-encoding is never forwarded: httpx asks for what it can decode itself.
    assert "br" not in seen["headers"].get("accept-encoding", "")
    assert b"agent-1" not in seen["body"] and b"a1" in seen["body"]


def test_http_proxy_decodes_gzip_and_never_leaks_content_encoding(settings, database):
    payload = gzip.compress(b'{"session_id":"gz-1","ok":true}')

    def upstream(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            content=payload,
            headers={"content-type": "application/json", "content-encoding": "gzip"},
        )

    with proxy_app(make_settings(voice_agent_url="http://voice-agent.test"), database, httpx.MockTransport(upstream)) as client:
        response = client.post("/api/v1/voice/session", json={})

    assert response.status_code == 200
    assert response.json() == {"session_id": "gz-1", "ok": True}
    assert "content-encoding" not in response.headers
    assert response.content == b'{"session_id":"gz-1","ok":true}'


def test_http_proxy_returns_upstream_errors_and_502_when_unreachable(settings, database):
    def upstream(request: httpx.Request) -> httpx.Response:
        return httpx.Response(422, json={"error": {"code": "bad", "message": "nope"}})

    with proxy_app(make_settings(voice_agent_url="http://voice-agent.test"), database, httpx.MockTransport(upstream)) as client:
        response = client.post("/api/v1/voice/session", json={})
    assert response.status_code == 422
    assert response.json()["error"]["message"] == "nope"

    def down(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    with proxy_app(make_settings(voice_agent_url="http://voice-agent.test"), database, httpx.MockTransport(down)) as client:
        response = client.post("/api/v1/voice/session", json={})
    assert response.status_code == 502
    assert response.json()["error"]["code"] == "voice_agent_unavailable"


class _FakeUpstream:
    """Echo server: every client message is sent back as a server message."""

    def __init__(self):
        self.received = []
        self.queue = asyncio.Queue()
        self.subprotocol = None

    async def send(self, data):
        self.received.append(data)
        await self.queue.put(data)

    async def close(self):
        pass

    def __aiter__(self):
        return self._iterate()

    async def _iterate(self):
        while True:
            yield await self.queue.get()


@pytest.fixture
def fake_upstream(monkeypatch):
    created = []

    def fake_connect(url, **kwargs):
        upstream = _FakeUpstream()
        created.append({"url": url, "headers": kwargs.get("additional_headers"), "upstream": upstream})

        class _Ctx:
            async def __aenter__(self):
                return upstream

            async def __aexit__(self, *args):
                return False

        return _Ctx()

    monkeypatch.setattr(voice_proxy, "upstream_connect", fake_connect)
    return created


def test_ws_proxy_relays_messages_both_ways_and_forwards_origin(settings, database, fake_upstream):
    with proxy_app(make_settings(voice_agent_url="https://va.example.com"), database) as client:
        with client.websocket_connect(
            "/api/v1/voice/stream",
            headers={"Origin": "http://localhost:5173"},
        ) as ws:
            ws.send_text('{"type":"config","language":"english"}')
            assert ws.receive_text() == '{"type":"config","language":"english"}'

    assert len(fake_upstream) == 1
    assert fake_upstream[0]["url"] == "wss://va.example.com/voice/stream"
    assert fake_upstream[0]["headers"]["origin"] == "http://localhost:5173"
    assert fake_upstream[0]["upstream"].received == ['{"type":"config","language":"english"}']


def test_ws_proxy_relays_binary_frames(settings, database, fake_upstream):
    with proxy_app(make_settings(voice_agent_url="http://voice-agent.test"), database) as client:
        with client.websocket_connect("/api/v1/voice/stream") as ws:
            ws.send_bytes(b"\xff\xf3pcm")
            assert ws.receive_bytes() == b"\xff\xf3pcm"

    assert fake_upstream[0]["url"] == "ws://voice-agent.test/voice/stream"


def test_ws_proxy_closes_client_when_upstream_ends_early(settings, database, monkeypatch):
    """An upstream that hangs up right after the handshake closes the client cleanly (code 1000)."""

    class _SilentUpstream:
        subprotocol = None

        async def send(self, data):
            pass

        async def close(self):
            pass

        def __aiter__(self):
            return self._iterate()

        async def _iterate(self):
            return
            yield  # pragma: no cover - makes this an async generator

    class _Ctx:
        async def __aenter__(self):
            return _SilentUpstream()

        async def __aexit__(self, *args):
            return False

    monkeypatch.setattr(voice_proxy, "upstream_connect", lambda url, **kw: _Ctx())
    from starlette.websockets import WebSocketDisconnect

    with proxy_app(make_settings(voice_agent_url="http://voice-agent.test"), database) as client:
        with pytest.raises(WebSocketDisconnect) as excinfo:
            with client.websocket_connect("/api/v1/voice/stream") as ws:
                ws.receive_text()
    assert excinfo.value.code == 1000


def test_ws_proxy_closes_cleanly_when_upstream_is_down(settings, database, monkeypatch):
    class _Failing:
        async def __aenter__(self):
            raise OSError("connection refused")

        async def __aexit__(self, *args):
            return False

    monkeypatch.setattr(voice_proxy, "upstream_connect", lambda url, **kw: _Failing())
    with proxy_app(make_settings(voice_agent_url="http://voice-agent.test"), database) as client:
        with pytest.raises(Exception):
            with client.websocket_connect("/api/v1/voice/stream") as ws:
                ws.receive_text()
