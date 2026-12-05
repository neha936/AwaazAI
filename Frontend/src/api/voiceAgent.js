// GET /voice-agent/status -> { configured: bool, status: 'ok'|'not_configured'|'unavailable'|'timeout', detail|null }
// Always HTTP 200 when authenticated; the body carries the result.

export function voiceAgentApi(client) {
  return {
    status(options) {
      return client.get('/voice-agent/status', options)
    },
    // -> { status: 'ok'|..., providers: [{ provider, model, priority, configured, state, cooldown_remaining_seconds, last_failure }] }
    // Provider names and health only; the backend never forwards keys.
    llmStatus(options) {
      return client.get('/voice-agent/llm-status', options)
    },
  }
}
