// The client side of the voice protocol (documented in VoiceAgent/app/voice/protocol.py).
// The browser never reaches VoiceAgent directly: the Backend proxies /api/v1/voice/* to it, so the
// WebSocket URL is just the API base URL with an http(s) -> ws(s) scheme swap.

import { API_BASE_URL } from '../api/client.js'

export const LANGUAGES = ['hinglish', 'hindi', 'english']
export const MAX_TEXT_CHARS = 2000 // server limit for a typed message
export const MAX_RECORD_SECONDS = 100 // the server stops accepting audio after 120 s: end the turn before that

/** ws(s):// URL of the voice stream through the Backend proxy, e.g. http://host:8000/api/v1 -> ws://host:8000/api/v1/voice/stream */
export function voiceWebSocketUrl(apiBase = API_BASE_URL) {
  const base = String(apiBase ?? '').replace(/\/+$/, '')
  return `${base.replace(/^http/, 'ws')}/voice/stream`
}

/**
 * The voice URL is derived from VITE_API_URL (a build-time setting), so it is trusted config, not user input.
 * Only the ws/wss scheme is checked here; VoiceAgent still enforces its own Origin allow-list upstream.
 * Returns { ok, url } or { ok: false, reason }.
 */
export function validateVoiceUrl(value) {
  let url
  try {
    url = new URL(value)
  } catch {
    return { ok: false, reason: 'The voice service URL is not a valid URL.' }
  }
  if (url.protocol !== 'ws:' && url.protocol !== 'wss:') {
    return { ok: false, reason: 'The voice service URL must start with ws:// (or wss://).' }
  }
  return { ok: true, url: url.toString() }
}

export function buildConfigMessage({ language, sampleRate = null, sessionId = null }) {
  const message = { type: 'config', language }
  if (sessionId) message.session_id = sessionId
  if (sampleRate) message.sample_rate = sampleRate
  return message
}

export const END_MESSAGE = Object.freeze({ type: 'end' })

export function buildTextMessage(text) {
  return { type: 'text', text }
}

/** Parse a TEXT frame from the server. Returns the event object, or null if it is not a well-formed event. */
export function parseServerEvent(raw) {
  if (typeof raw !== 'string') return null
  let event
  try {
    event = JSON.parse(raw)
  } catch {
    return null
  }
  return event && typeof event === 'object' && typeof event.type === 'string' ? event : null
}
