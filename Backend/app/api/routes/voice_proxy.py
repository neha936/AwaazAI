"""Reverse proxy for the VoiceAgent service, so the browser only ever talks to this API.

The Frontend reaches VoiceAgent exclusively through /api/v1/voice/*:
  HTTP  /api/v1/voice/<path>  ->  {VOICE_AGENT_URL}/voice/<path>   (method, headers, query, body forwarded)
  WS    /api/v1/voice/<path>  ->  {ws(s)}://<host>/voice/<path>    (messages relayed both ways)

VOICE_AGENT_URL falls back to VOICE_AGENT_BASE_URL and then to http://127.0.0.1:8001 (local dev).
The browser's Origin header is forwarded unchanged, so VoiceAgent's own allow-list
(STT_ALLOWED_ORIGINS) still decides which pages may connect.
"""

import asyncio
import logging

import httpx
from fastapi import APIRouter, Request, WebSocket, status
from fastapi.responses import JSONResponse, Response
from websockets.asyncio.client import connect as upstream_connect
from websockets.exceptions import ConnectionClosed

logger = logging.getLogger(__name__)

router = APIRouter(tags=["voice-proxy"])

_HOP_BY_HOP = {
    "connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te",
    "trailer", "transfer-encoding", "upgrade", "host", "content-length",
}
# accept-encoding is stripped too: httpx sets its own (gzip, deflate) and decodes the response itself.
# Forwarding the client's value could ask upstream for br (brotli), which httpx cannot decode -> garbled body.
_DROP_REQUEST_HEADERS = _HOP_BY_HOP | {"accept-encoding"}
_RESPONSE_HEADERS = {"content-type", "content-disposition", "cache-control"}
_WS_HEADERS = ("origin", "user-agent")
_MAX_WS_REASON = 123  # RFC 6455 limits a close reason to 123 bytes


def _upstream_http_url(request: Request, path: str) -> str:
    base = request.app.state.settings.voice_agent_http_url
    url = f"{base}/voice/{path}"
    if request.url.query:
        url = f"{url}?{request.url.query}"
    return url


def _upstream_ws_url(request: Request, path: str) -> str:
    base = request.app.state.settings.voice_agent_http_url
    scheme = "wss" if base.startswith("https://") else "ws"
    host = base.split("://", 1)[1] if "://" in base else base
    url = f"{scheme}://{host}/voice/{path}"
    query = request.url.query
    return f"{url}?{query}" if query else url


def _unavailable(request: Request) -> JSONResponse:
    response = JSONResponse(
        {"error": {"code": "voice_agent_unavailable", "message": "The voice service could not be reached.", "request_id": getattr(request.state, "request_id", None)}},
        status_code=status.HTTP_502_BAD_GATEWAY,
    )
    return response


@router.api_route("/voice/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"], response_model=None, include_in_schema=False)
async def proxy_http(request: Request, path: str):
    """Forward one HTTP call to VoiceAgent and return its status, content type and decoded body."""
    client: httpx.AsyncClient = request.app.state.voice_proxy_client
    headers = {key: value for key, value in request.headers.items() if key.lower() not in _DROP_REQUEST_HEADERS}
    body = await request.body()
    url = _upstream_http_url(request, path)
    upstream_request = client.build_request(request.method, url, headers=headers, content=body)
    try:
        response = await client.send(upstream_request)
    except httpx.HTTPError as exc:
        logger.warning("Voice proxy HTTP %s %s failed: %s: %s", request.method, url, type(exc).__name__, exc)
        return _unavailable(request)

    logger.info("Voice proxy HTTP %s %s -> %d", request.method, url, response.status_code)
    return Response(
        content=await response.aread(),
        status_code=response.status_code,
        headers={key: value for key, value in response.headers.items() if key.lower() in _RESPONSE_HEADERS},
    )


@router.websocket("/voice/{path:path}")
async def proxy_websocket(websocket: WebSocket, path: str) -> None:
    """Relay a WebSocket connection to VoiceAgent in both directions until either side closes.

    The upstream's close code and reason are propagated to the client when they are valid WS close
    codes, so the Frontend can tell "VoiceAgent hung up" apart from a proxy failure.
    """
    url = _upstream_ws_url(websocket, path)
    headers = {name: value for name in _WS_HEADERS if (value := websocket.headers.get(name))}
    subprotocols = [p.strip() for p in websocket.headers.get("sec-websocket-protocol", "").split(",") if p.strip()]
    close_code: int | None = None
    close_reason: str | None = None
    try:
        async with upstream_connect(
            url, additional_headers=headers, subprotocols=subprotocols or None, max_size=None,
            open_timeout=10.0,
        ) as upstream:
            # Accept only once upstream is connected, echoing the negotiated subprotocol. If the upstream
            # refuses, close() before accept() denies the handshake instead of opening a doomed socket.
            await websocket.accept(subprotocol=upstream.subprotocol)

            async def client_to_upstream() -> None:
                try:
                    while True:
                        message = await websocket.receive()
                        if message["type"] == "websocket.disconnect":
                            return
                        data = message.get("bytes")
                        await upstream.send(data if data is not None else message.get("text"))
                except Exception:
                    return

            async def upstream_to_client() -> None:
                nonlocal close_code, close_reason
                try:
                    async for message in upstream:
                        if isinstance(message, bytes):
                            await websocket.send_bytes(message)
                        else:
                            await websocket.send_text(message)
                except ConnectionClosed as exc:
                    close_code, close_reason = exc.code, exc.reason
                except Exception:
                    return

            tasks = [asyncio.create_task(client_to_upstream()), asyncio.create_task(upstream_to_client())]
            try:
                await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            finally:
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
    except asyncio.CancelledError:
        return  # the server tore the connection down; there is nothing left to relay
    except Exception as exc:
        logger.warning("Voice proxy WS %s failed: %s: %s", url, type(exc).__name__, exc)
        try:
            await websocket.close(code=1011, reason="voice service unreachable")
        except Exception:
            pass
        return

    code = close_code if close_code is not None and (close_code == 1000 or 3000 <= close_code <= 4999) else 1000
    reason = (close_reason or "")[:_MAX_WS_REASON] or None
    logger.info("Voice proxy WS %s closed (code=%s reason=%r)", url, code, reason)
    try:
        await websocket.close(code=code, reason=reason)
    except Exception:
        pass
