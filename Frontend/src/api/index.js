import { session } from '../auth/session.js'
import { authApi } from './auth.js'
import { agentsApi } from './agents.js'
import { agentTestsApi } from './agentTests.js'
import { analyticsApi } from './analytics.js'
import { conversationsApi } from './conversations.js'
import { API_BASE_URL, createClient } from './client.js'
import { knowledgeApi } from './knowledge.js'
import { toolsApi } from './tools.js'
import { workflowsApi } from './workflows.js'
import { usersApi } from './users.js'
import { workspacesApi } from './workspaces.js'
import { telephonyApi } from './telephony.js'
import { voiceAgentApi } from './voiceAgent.js'

export { API_BASE_URL }

export const client = createClient({
  baseUrl: API_BASE_URL,
  getToken: session.getToken,
  onUnauthorized: () => session.expire(),
})

export const api = {
  auth: authApi(client),
  users: usersApi(client),
  agents: agentsApi(client),
  agentTests: agentTestsApi(client),
  analytics: analyticsApi(client),
  conversations: conversationsApi(client),
  knowledge: knowledgeApi(client),
  tools: toolsApi(client),
  workflows: workflowsApi(client),
  voiceAgent: voiceAgentApi(client),
  telephony: telephonyApi(client),
  workspaces: workspacesApi(client),
}

export { ApiError, fieldErrorsFrom, isAbortError } from './client.js'
