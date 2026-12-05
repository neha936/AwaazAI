from typing import Literal

from pydantic import BaseModel
from fastapi import APIRouter

from app.api.dependencies import CurrentUser, VoiceAgentDep
from app.core.errors import VoiceAgentTimeoutError, VoiceAgentUnavailableError

router = APIRouter(prefix="/voice-agent", tags=["voice-agent"])


class VoiceAgentStatus(BaseModel):
    configured: bool
    status: Literal["ok", "not_configured", "unavailable", "timeout"]
    detail: str | None = None


class LlmProviderStatus(BaseModel):
    """One AI provider as VoiceAgent sees it. Names and failure categories only: no keys, no provider messages."""

    provider: str
    model: str | None = None
    priority: int | None = None
    configured: bool
    state: Literal["available", "cooling_down", "not_configured"]
    cooldown_remaining_seconds: int = 0
    last_failure: str | None = None


class LlmStatus(BaseModel):
    status: Literal["ok", "not_configured", "unavailable", "timeout"]
    providers: list[LlmProviderStatus] = []


@router.get("/llm-status", response_model=LlmStatus)
async def voice_agent_llm_status(_: CurrentUser, client: VoiceAgentDep) -> LlmStatus:
    """Which AI providers the voice service can use and whether any is cooling down. Signed-in users only; always 200."""
    if not client.configured:
        return LlmStatus(status="not_configured")
    try:
        raw = await client.llm_status()
    except VoiceAgentTimeoutError:
        return LlmStatus(status="timeout")
    except VoiceAgentUnavailableError:
        return LlmStatus(status="unavailable")
    providers = []
    for item in raw:
        try:
            providers.append(LlmProviderStatus.model_validate(item))  # unknown extra fields are dropped, never passed on
        except ValueError:
            continue
    return LlmStatus(status="ok", providers=providers)


@router.get("/status", response_model=VoiceAgentStatus)
async def voice_agent_status(_: CurrentUser, client: VoiceAgentDep) -> VoiceAgentStatus:
    """Report whether the VoiceAgent service is reachable. Always 200; the body carries the result."""
    if not client.configured:
        return VoiceAgentStatus(configured=False, status="not_configured", detail="VOICE_AGENT_BASE_URL is not set")
    try:
        await client.health()
    except VoiceAgentTimeoutError as exc:
        return VoiceAgentStatus(configured=True, status="timeout", detail=exc.message)
    except VoiceAgentUnavailableError as exc:
        return VoiceAgentStatus(configured=True, status="unavailable", detail=exc.message)
    return VoiceAgentStatus(configured=True, status="ok")
