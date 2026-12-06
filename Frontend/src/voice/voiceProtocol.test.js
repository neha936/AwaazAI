import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  buildConfigMessage,
  buildTextMessage,
  END_MESSAGE,
  LANGUAGES,
  MAX_RECORD_SECONDS,
  parseServerEvent,
  validateVoiceUrl,
  voiceWebSocketUrl,
} from './voiceProtocol.js'

test('the voice WebSocket URL is derived from the API base URL', () => {
  assert.equal(voiceWebSocketUrl('http://127.0.0.1:8000/api/v1'), 'ws://127.0.0.1:8000/api/v1/voice/stream')
  assert.equal(voiceWebSocketUrl('https://api.example.com/api/v1/'), 'wss://api.example.com/api/v1/voice/stream')
  assert.equal(voiceWebSocketUrl('http://127.0.0.1:8000/api/v1/'), 'ws://127.0.0.1:8000/api/v1/voice/stream')
})

test('ws and wss URLs are accepted, whatever the host: the backend proxy is the boundary', () => {
  for (const url of ['ws://localhost:8000/api/v1/voice/stream', 'ws://127.0.0.1:8000/api/v1/voice/stream', 'wss://api.example.com/api/v1/voice/stream']) {
    assert.deepEqual(validateVoiceUrl(url), { ok: true, url })
  }
})

test('malformed URLs and non-WebSocket schemes are refused', () => {
  for (const url of ['', 'not a url', 'http://localhost:8001/voice/stream', 'https://localhost/voice/stream', 'file:///etc/passwd']) {
    assert.equal(validateVoiceUrl(url).ok, false, url)
  }
})

test('the config message matches VoiceAgent: type, language, optional session_id and sample_rate', () => {
  assert.deepEqual(buildConfigMessage({ language: 'hinglish' }), { type: 'config', language: 'hinglish' })
  assert.deepEqual(buildConfigMessage({ language: 'hindi', sampleRate: 16000, sessionId: 'abc-1' }), {
    type: 'config', language: 'hindi', session_id: 'abc-1', sample_rate: 16000,
  })
  assert.deepEqual(LANGUAGES.toSorted(), ['english', 'hindi', 'hinglish'])
})

test('end and text messages match the protocol; recording stops before the server limit of 120 s', () => {
  assert.deepEqual(END_MESSAGE, { type: 'end' })
  assert.deepEqual(buildTextMessage('Namaste'), { type: 'text', text: 'Namaste' })
  assert.ok(MAX_RECORD_SECONDS < 120)
})

test('parseServerEvent accepts JSON events and rejects everything else', () => {
  assert.deepEqual(parseServerEvent('{"type":"ready","session_id":"s"}'), { type: 'ready', session_id: 's' })
  for (const bad of ['', 'nope', '[]', '{}', '{"type":5}', 'null', new ArrayBuffer(4), undefined]) assert.equal(parseServerEvent(bad), null)
})
