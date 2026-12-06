// Binds a voice conversation to a saved agent BEFORE the first turn: POST /api/v1/voice/session on the Backend
// (which proxies it to VoiceAgent) receives the agent's id and prompt, plus the signed-in user's token so that,
// during the conversation, VoiceAgent can look up the knowledge attached to that agent in the Backend (which
// re-checks that the user owns the agent). The token is only ever sent to the backend API.

import { API_BASE_URL } from '../api/client.js'

/** Resolves to { sessionId, knowledgeEnabled, knowledgeProblem, historyEnabled, historyProblem }: whether answers are grounded in the agent's knowledge and whether the conversation is saved. */
export async function createAgentSession({ agent, voiceLanguage, token, fetchImpl, apiBaseUrl = API_BASE_URL }) {
  const doFetch = fetchImpl ?? globalThis.fetch.bind(globalThis)
  const headers = { 'Content-Type': 'application/json', Accept: 'application/json' }
  if (token) headers.Authorization = `Bearer ${token}`
  let response
  try {
    response = await doFetch(`${apiBaseUrl}/voice/session`, {
      method: 'POST',
      headers,
      body: JSON.stringify({ agent_id: agent.id, system_prompt: agent.system_prompt, language: voiceLanguage }),
    })
  } catch {
    throw new Error('Could not reach the backend to prepare this agent. Check that the API is running.')
  }
  let body = null
  try {
    body = await response.json()
  } catch {
    // an unreadable body is handled by the status check below
  }
  if (!response.ok || typeof body?.session_id !== 'string') {
    if (body?.error?.code === 'voice_agent_unavailable') {
      throw new Error('The backend could not reach the voice service. Check that VoiceAgent is running and that VOICE_AGENT_URL points to it.')
    }
    const detail = body?.error?.message
    throw new Error(`The voice service could not prepare this agent${detail ? `: ${detail}` : '.'}`)
  }
  return {
    sessionId: body.session_id,
    knowledgeEnabled: body.knowledge_enabled !== false,
    knowledgeProblem: body.knowledge_problem ?? null,
    // Will this conversation be saved to Conversations? Only an explicit `true` from the service counts.
    historyEnabled: body.history_enabled === true,
    historyProblem: body.history_problem ?? null,
  }
}

/** Tell the voice service this conversation is over so it runs the agent's "call ended" workflows (in the background). The
 * service already holds the session's token; nothing secret is sent. `keepalive` lets it finish while the page is closing.
 * Failures are ignored: they only mean those workflows do not run. */
export async function endAgentSession({ sessionId, fetchImpl, apiBaseUrl = API_BASE_URL }) {
  const doFetch = fetchImpl ?? globalThis.fetch.bind(globalThis)
  try {
    await doFetch(`${apiBaseUrl}/voice/session/end`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ session_id: sessionId }),
      keepalive: true,
    })
  } catch {
    // best effort
  }
}
