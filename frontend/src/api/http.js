import axios from 'axios'
import { mockAdapter, buildMockFrames, restoreMockSession } from './mock.js'

export const API_MODE = import.meta.env.VITE_API_MODE || 'mock'
export const isMock = API_MODE === 'mock'

const TOKEN_KEY = 'ai_erp_token'
const USER_KEY = 'ai_erp_user'

export function getToken() { return localStorage.getItem(TOKEN_KEY) || '' }
export function getUser() {
  try { return JSON.parse(localStorage.getItem(USER_KEY) || 'null') } catch { return null }
}
export function setSession(token, user) {
  localStorage.setItem(TOKEN_KEY, token)
  localStorage.setItem(USER_KEY, JSON.stringify(user))
  if (isMock) restoreMockSession(token, user)
}
export function clearSession() {
  localStorage.removeItem(TOKEN_KEY)
  localStorage.removeItem(USER_KEY)
}

restoreMockSession(getToken(), getUser())

/** 前端生成 UUIDv4 幂等键（U-10 / X-05）；同一用户操作生命周期内复用 */
export function newIdempotencyKey() {
  if (globalThis.crypto?.randomUUID) return globalThis.crypto.randomUUID()
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
    const r = Math.floor(Math.random() * 16)
    return (c === 'x' ? r : (r & 0x3) | 0x8).toString(16)
  })
}

/** 08 §2.5 错误码 → 前端动作；message 由后端给安全文案，这里只补「下一步」 */
export const ERROR_HINTS = {
  1001: '请检查账号与密码后重新登录。',
  1002: '登录状态已失效，请重新登录。',
  1003: '会话已超时，请重新登录。',
  1004: '账号已被临时锁定，请稍后再试或联系管理员解锁。',
  1005: '验证码不正确，请点击图片刷新后重输。',
  1006: '验证码已过期，请点击图片刷新。',
  2001: '当前角色没有该功能的权限，请联系管理员开通。',
  2002: '该问题超出助手范围，请换一个业务问题。',
  3001: '请检查输入内容后重新提交。',
  3002: '未查询到数据，请调整查询条件。',
  4001: '查询条件不完整，请补充后重新提问。',
  4002: '还缺少必要条件，请补充物料编码、单据号或时间范围。',
  4003: '暂时无法取得可靠数据，系统不会编造数值，请稍后重试。',
  5001: '单据状态已变化，请刷新后重试。',
  5002: '检测到重复提交，请勿用同一操作编号提交不同内容。',
  6001: '数据尚未同步完成，暂不能切换，请稍后再试。',
  7001: '系统暂时无法完成该操作，请稍后重试并保留页面上的记录编号。',
}

export class ApiError extends Error {
  constructor({ code, message, trace_id, http, data }) {
    super(message || ERROR_HINTS[code] || '请求未完成')
    this.name = 'ApiError'
    this.code = code
    this.trace_id = trace_id || ''
    this.http = http || 200
    this.data = data ?? null
    this.hint = ERROR_HINTS[code] || '请检查网络或稍后重试。'
  }
}

const client = axios.create({
  baseURL: '/api/v1',
  timeout: 30000,
  validateStatus: () => true,
  ...(isMock ? { adapter: mockAdapter } : {}),
})

client.interceptors.request.use((config) => {
  const token = getToken()
  if (token) config.headers.set('Authorization', `Bearer ${token}`)
  if (config.idemKey) config.headers.set('Idempotency-Key', config.idemKey)
  return config
})

client.interceptors.response.use(
  (res) => {
    const payload = res.data
    if (!payload || typeof payload.code === 'undefined') {
      return Promise.reject(new ApiError({ code: 7001, message: '响应格式不符合接口契约', http: res.status, trace_id: '' }))
    }
    if (payload.code !== 0) {
      const error = new ApiError({ code: payload.code, message: payload.message, trace_id: payload.trace_id, http: res.status, data: payload.data })
      if ([1001, 1002, 1003].includes(payload.code) && !['/auth/login', '/auth/login/demo'].includes(res.config?.url)) {
        clearSession()
        window.dispatchEvent(new CustomEvent('api:unauthorized', { detail: error }))
      }
      return Promise.reject(error)
    }
    // 真实后端下部分列表接口返回裸数组，而页面统一按 {items,total} 信封消费（与 mock 同源）。
    // 仅对标记 asList 的请求做归一化；mock 已返回信封、erpApi.dict 等裸数组接口不受影响。
    if (res.config?.asList && Array.isArray(payload.data)) {
      const items = payload.data
      const page = Number(res.config.params?.page || 1)
      const pageSize = Number(res.config.params?.page_size || items.length || 20)
      return { items, total: items.length, page, page_size: pageSize, has_more: false }
    }
    return payload.data
  },
  (error) => Promise.reject(new ApiError({ code: 7001, message: '网络请求失败，请检查服务是否启动', trace_id: '', http: 0 })),
)

const req = (method, url, { params, data, idemKey, asList } = {}) =>
  client.request({ method, url, params, data, idemKey, ...(asList ? { asList: true } : {}) })

export const authApi = {
  captcha: () => req('get', '/auth/captcha'),
  login: (data) => req('post', '/auth/login', { data }),
  demoLogin: (data) => req('post', '/auth/login/demo', { data }),
  logout: () => req('post', '/auth/logout'),
  me: () => req('get', '/auth/me'),
  changePassword: (data) => req('post', '/auth/password/change', { data }),
  resetPassword: (data) => req('post', '/auth/password/reset', { data }),
  unlock: (id) => req('post', `/auth/users/${id}/unlock`),
  sessions: () => req('get', '/auth/sessions'),
}

export const metaApi = {
  enums: (params) => req('get', '/meta/enums', { params }),
  menu: () => req('get', '/meta/menu'),
  health: () => req('get', '/meta/health'),
  demoScript: () => req('get', '/meta/demo-script'),
  openapi: () => req('get', '/meta/openapi'),
}

export const chatApi = {
  sessions: (params) => req('get', '/chat/sessions', { params, asList: true }),
  createSession: (data) => req('post', '/chat/sessions', { data }),
  session: (id) => req('get', `/chat/sessions/${id}`),
  deleteSession: (id) => req('delete', `/chat/sessions/${id}`),
  messages: (id, params) => req('get', `/chat/sessions/${id}/messages`, { params }),
  syncMessage: (data) => req('post', '/chat/messages', { data }),
  feedback: (id, data) => req('post', `/chat/messages/${id}/feedback`, { data }),
  stop: (id) => req('post', `/chat/messages/${id}/stop`),
}

/**
 * SSE 流式对话（U-02）：真实后端用 fetch + ReadableStream 读流，Authorization 走 Header；
 * Mock 模式按 08 §5.M03 帧表逐帧回放。两条路径对页面暴露完全相同的 onFrame 回调。
 */
export async function streamChat(payload, { onFrame, signal } = {}) {
  if (isMock) {
    const frames = buildMockFrames(payload.content, payload.session_id)
    for (const frame of frames) {
      if (signal?.aborted) return
      onFrame?.(frame.event, frame.data)
      await new Promise((resolve) => setTimeout(resolve, frame.event === 'delta' ? 90 : 55))
    }
    return
  }
  const response = await fetch('/api/v1/chat/messages/stream', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'text/event-stream',
      Authorization: `Bearer ${getToken()}`,
    },
    body: JSON.stringify({ session_id: payload.session_id, content: payload.content, stream: true, context_turns: 5 }),
    signal,
  })
  if (!response.ok || !response.body) {
    throw new ApiError({ code: 7001, message: '流式连接未能建立', http: response.status, trace_id: response.headers.get('x-trace-id') || '' })
  }
  const reader = response.body.getReader()
  const decoder = new TextDecoder('utf-8')
  let buffer = ''
  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const chunks = buffer.split('\n\n')
    buffer = chunks.pop() || ''
    for (const chunk of chunks) {
      let event = 'message'
      let raw = ''
      for (const line of chunk.split('\n')) {
        if (line.startsWith('event:')) event = line.slice(6).trim()
        if (line.startsWith('data:')) raw += line.slice(5).trim()
      }
      if (!raw) continue
      try { onFrame?.(event, JSON.parse(raw)) } catch { /* 忽略不完整帧，等待下一批 */ }
    }
  }
}

export const toolsApi = {
  list: (params) => req('get', '/tools', { params, asList: true }),
  detail: (name) => req('get', `/tools/${name}`),
  schema: (name) => req('get', `/tools/${name}/schema`),
  validate: (name, params) => req('post', `/tools/${name}/schema/validate`, { data: { params } }),
}

export const queryApi = {
  execute: (name, params) => req('post', `/tools/query/${name}`, { data: { params } }),
  columns: (name) => req('get', `/tools/query/${name}/columns`),
}

export const writeApi = {
  preview: (data, idemKey) => req('post', '/tools/write/preview', { data, idemKey }),
  confirm: (data, idemKey) => req('post', '/tools/write/confirm', { data, idemKey }),
  approve: (reqNo, result) => req('post', `/tools/write/approvals/${reqNo}`, { data: { req_no: reqNo, result } }),
  execute: (data, idemKey) => req('post', '/tools/write/execute', { data, idemKey }),
  reversal: (data, idemKey) => req('post', '/tools/write/reversal', { data, idemKey }),
  list: (params) => req('get', '/tools/write/requests', { params, asList: true }),
  detail: (reqNo) => req('get', `/tools/write/requests/${reqNo}`),
  cancel: (reqNo) => req('post', `/tools/write/requests/${reqNo}/cancel`),
}

export const kbApi = {
  documents: (params) => req('get', '/kb/documents', { params }),
  create: (data) => req('post', '/kb/documents', { data }),
  detail: (id) => req('get', `/kb/documents/${id}`),
  remove: (id) => req('delete', `/kb/documents/${id}`),
  saveContent: (id, data) => req('post', `/kb/documents/${id}/content`, { data }),
  versions: (id) => req('get', `/kb/documents/${id}/versions`),
  diff: (id, params) => req('get', `/kb/documents/${id}/versions/diff`, { params }),
  chunks: (id, params) => req('get', `/kb/documents/${id}/chunks`, { params }),
  searchTest: (data) => req('post', '/kb/search/test', { data }),
  initTask: (data) => req('post', '/kb/ingest/tasks/init', { data }),
  stepTask: (id) => req('post', `/kb/ingest/tasks/${id}/step`),
  pollTask: (id) => req('get', `/kb/ingest/tasks/${id}/poll`),
  cancelTask: (id) => req('post', `/kb/ingest/tasks/${id}/cancel`),
}

export const opsApi = {
  watermarks: (params) => req('get', '/admin/index/watermarks', { params, asList: true }),
  switch: (data) => req('post', '/admin/index/switch', { data }),
  rebuild: (data) => req('post', '/admin/index/rebuild', { data }),
  cacheStats: () => req('get', '/admin/index/cache/stats'),
  clearCache: (params) => req('delete', '/admin/index/cache', { params }),
}

export const erpApi = {
  bill: (billType, billNo) => req('get', `/erp/bills/${billType}/${billNo}`),
  dict: (type) => req('get', `/erp/dict/${type}`),
}

export const auditApi = {
  logs: (params) => req('get', '/audit/logs', { params, asList: true }),
  detail: (id) => req('get', `/audit/logs/${id}`),
  denyEvents: (params) => req('get', '/audit/deny-events', { params, asList: true }),
  exportInit: (data) => req('post', '/audit/exports/init', { data }),
  // 下载走 axios 带 Authorization header（后端鉴权从 header 读 token），绕开 JSON 解包
  exportDownload: async (taskId) => {
    const res = await client.get(`/audit/exports/${taskId}/download`, { responseType: 'blob' })
    const blob = res.data
    const disposition = res.headers['content-disposition'] || ''
    const m = disposition.match(/filename="?([^";]+)"?/)
    const filename = m ? m[1] : `audit-export-${taskId}.csv`
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = filename
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
  },
}

export const configApi = {
  runtime: (params) => req('get', '/admin/config/runtime', { params, asList: true }),
  updateRuntime: (key, data) => req('put', `/admin/config/runtime/${key}`, { data }),
  sensitiveWords: (params) => req('get', '/admin/config/sensitive-words', { params, asList: true }),
  addSensitiveWord: (data) => req('post', '/admin/config/sensitive-words', { data }),
  updateSensitiveWord: (id, data) => req('put', `/admin/config/sensitive-words/${id}`, { data }),
  removeSensitiveWord: (id) => req('delete', `/admin/config/sensitive-words/${id}`),
}

export const adminApi = {
  users: (params) => req('get', '/admin/users', { params, asList: true }),
  createUser: (data) => req('post', '/admin/users', { data }),
  roles: (params) => req('get', '/admin/roles', { params, asList: true }),
  rolePermissions: (id) => req('get', `/admin/roles/${id}/permissions`),
  setRolePermissions: (id, data) => req('put', `/admin/roles/${id}/permissions`, { data }),
  permissions: (params) => req('get', '/admin/permissions', { params, asList: true }),
  posts: (params) => req('get', '/admin/posts', { params }),
  postTools: (code) => req('get', `/admin/posts/${code}/tools`),
  scopes: (params) => req('get', '/admin/data-scopes', { params, asList: true }),
  createScope: (data) => req('post', '/admin/data-scopes', { data }),
  updateScope: (id, data) => req('put', `/admin/data-scopes/${id}`, { data }),
  removeScope: (id) => req('delete', `/admin/data-scopes/${id}`),
  assignRoles: (id, data) => req('post', `/admin/users/${id}/roles`, { data }),
}
