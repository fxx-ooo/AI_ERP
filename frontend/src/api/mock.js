/**
 * Mock 传输层：把 docs/08-接口文档.md v1.2 的契约在本地复现成可调用的 axios adapter。
 * 只在 VITE_API_MODE=mock（默认）时挂载；切到 http 后代码路径完全消失。
 * 数据来自 fixtures.js（database/ 种子数据快照），不生成推测数值。
 */
import {
  ACCOUNTS, MATERIALS, SUPPLIERS, WAREHOUSES, CUSTOMERS, STOCK,
  PURCHASE_ORDERS, PO_DETAILS, WORK_ORDERS, SALES_ORDERS,
  READ_TOOLS, WRITE_TOOLS, DOCUMENTS, SOURCES, AUDIT_LOGS, WRITE_REQUESTS,
  ROLES, DATA_SCOPES, WATERMARKS, RUNTIME_CONFIG, SENSITIVE_WORDS,
  DEMO_SCRIPT, ENUMS, MENUS,
} from './fixtures.js'

const state = {
  token: null,
  user: null,
  captchas: new Map(),
  sessions: [
    { session_id: 'sess_77', title: '呆滞物料判定与处置', created_at: '2026-12-08T09:10:00+08:00', updated_at: '2026-12-08T10:02:00+08:00', message_count: 12, status: 'active' },
    { session_id: 'sess_78', title: '一车间未完工工单', created_at: '2026-12-08T10:10:00+08:00', updated_at: '2026-12-08T10:22:00+08:00', message_count: 4, status: 'active' },
    { session_id: 'sess_79', title: 'P001 缺料计算', created_at: '2026-12-08T10:40:00+08:00', updated_at: '2026-12-08T10:41:00+08:00', message_count: 2, status: 'active' },
  ],
  messages: [],
  writeRequests: WRITE_REQUESTS.map((r) => ({ ...r, payload: { ...r.payload } })),
  idem: new Map(),
  documents: DOCUMENTS.map((d) => ({ ...d })),
  auditLogs: AUDIT_LOGS.map((a) => ({ ...a })),
}

let seq = 100
const nextId = (prefix) => `${prefix}-${++seq}`
const nowIso = () => new Date().toISOString().replace('Z', '+08:00')
const trace = () => `JL${Date.now().toString().slice(-8)}${Math.floor(Math.random() * 900 + 100)}`

const ok = (data, message = 'success') => ({ code: 0, message, data, trace_id: trace() })
const err = (code, message, data = null, http = 400) => ({ code, message, data, trace_id: trace(), _http: http })

function page(items, params = {}) {
  const p = Number(params.page || 1)
  const size = Math.min(Number(params.page_size || 20), 100)
  const start = (p - 1) * size
  return { items: items.slice(start, start + size), total: items.length, page: p, page_size: size, has_more: start + size < items.length }
}

function columns(rows) {
  if (!rows.length) return []
  return Object.keys(rows[0]).map((field) => ({
    field,
    label: field,
    type: typeof rows[0][field] === 'number' || /^\d+\.\d{2}$/.test(String(rows[0][field])) ? 'decimal' : 'string',
    unit: '',
    sortable: true,
  }))
}

function queryResult(toolName, rows, jumps = []) {
  const item = [...READ_TOOLS].find((t) => t.tool_name === toolName)
  return {
    tool_name: toolName,
    tool_name_cn: item ? item.tool_name_cn : toolName,
    columns: columns(rows),
    rows,
    total: rows.length,
    page: 1,
    page_size: 20,
    data_time: '2026-12-08T10:20:00+08:00',
    jumps,
    scope_applied: true,
    truncated: false,
    trace_id: trace(),
  }
}

function inventoryWithNames() {
  const mat = new Map(MATERIALS.map((m) => [m.material_code, m]))
  const wh = new Map(WAREHOUSES.map((w) => [w.warehouse_code, w.warehouse_name]))
  return STOCK.map((s) => ({
    material_code: s.material_code,
    material_name: mat.get(s.material_code)?.material_name || '',
    warehouse_code: s.warehouse_code,
    warehouse_name: wh.get(s.warehouse_code) || '',
    available_qty: s.available_qty,
    stock_qty: s.stock_qty,
    locked_qty: s.locked_qty,
    unit_cost: s.unit_cost,
    stock_amount: s.stock_amount,
    last_out_date: s.last_out_date,
  }))
}

function toolRows(toolName) {
  switch (toolName) {
    case 'query_inventory':
    case 'query_safety_stock':
      return inventoryWithNames()
    case 'query_purchase_order':
      return PURCHASE_ORDERS.map((p) => ({ ...p }))
    case 'query_work_order':
      return WORK_ORDERS.map((w) => ({ ...w }))
    case 'query_sales_order':
      return SALES_ORDERS.map((s) => ({ ...s }))
    case 'query_supplier_ledger':
      return SUPPLIERS.map((s) => ({ supplier_code: s.supplier_code, supplier_name: s.supplier_name, credit_level: s.credit_level, contact: s.contact, payable_balance: '0.00' }))
    case 'query_customer_ar':
      return CUSTOMERS.map((c) => ({ customer_code: c.customer_code, customer_name: c.customer_name, credit_level: c.credit_level, ar_balance: '0.00', overdue_amount: '0.00' }))
    case 'calculate_bom_shortage':
      return [
        { material_code: 'M006', material_name: 'IGBT 功率模块', required_qty: '100.00', available_qty: '109.00', shortage_qty: '0.00', unit: '只' },
        { material_code: 'M007', material_name: '铝电解电容', required_qty: '400.00', available_qty: '96.00', shortage_qty: '304.00', unit: '只' },
        { material_code: 'M011', material_name: '深沟球轴承', required_qty: '200.00', available_qty: '42.00', shortage_qty: '158.00', unit: '套' },
      ]
    case 'query_inventory_flow':
      return STOCK.slice(0, 6).map((s, i) => ({ bill_no: `IN2026-000${i + 1}`, material_code: s.material_code, warehouse_code: s.warehouse_code, qty: s.stock_qty, direction: 'in', biz_date: '2026-10-23' }))
    default: {
      // 未在快照中准备结果的工具：明确返回空集，不编造数据（FR-14 S3 / X-14）。
      void toolName
      return []
    }
  }
}

function billDetail(billType, billNo) {
  const po = PURCHASE_ORDERS.find((p) => p.order_no === billNo)
  const wo = WORK_ORDERS.find((w) => w.order_no === billNo)
  const so = SALES_ORDERS.find((s) => s.order_no === billNo)
  if (po) {
    return {
      bill_type: 'po', bill_no: billNo,
      main: { order_no: po.order_no, supplier_code: po.supplier_code, supplier_name: po.supplier_name, dept_code: po.dept_code, buyer_code: po.buyer_code, create_time: po.create_time, total_qty: po.total_qty, total_amount: po.total_amount, bill_status: po.bill_status, require_date: po.require_date },
      details: PO_DETAILS.filter((d) => d.order_no === billNo),
      data_time: '2026-12-08T10:20:00+08:00', jumps: [],
    }
  }
  if (wo) {
    return {
      bill_type: 'wo', bill_no: billNo,
      main: { ...wo },
      details: [{ order_no: wo.order_no, line_no: 1, material_code: 'M001', picked_qty: '40.00', unit: '套' }],
      data_time: '2026-12-08T10:20:00+08:00', jumps: [],
    }
  }
  if (so) {
    return {
      bill_type: 'so', bill_no: billNo,
      main: { ...so },
      details: [{ order_no: so.order_no, line_no: 1, material_code: 'M019', order_qty: '12.00', unit_price: '9800.00', delivered_qty: '12.00' }],
      data_time: '2026-12-08T10:20:00+08:00', jumps: [],
    }
  }
  return null
}

function makeCaptcha() {
  const chars = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
  let code = ''
  for (let i = 0; i < 4; i++) code += chars[Math.floor(Math.random() * chars.length)]
  const id = `cap_${Math.random().toString(16).slice(2, 10)}`
  state.captchas.set(id, { code, expire: Date.now() + 300000 })
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="118" height="44" viewBox="0 0 118 44"><rect width="118" height="44" fill="#eef2f1"/><path d="M0 30 Q30 12 60 28 T118 20" stroke="#c7d1cf" fill="none"/><text x="59" y="31" font-family="monospace" font-size="25" font-weight="700" letter-spacing="5" text-anchor="middle" fill="#1d5b74">${code}</text></svg>`
  return { captcha_id: id, image: `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`, expire_in: 300 }
}

function userVO(account) {
  return {
    id: ACCOUNTS.indexOf(account) + 1,
    username: account.username, real_name: account.real_name, emp_code: account.emp_code,
    dept_code: account.dept_code, post_code: account.post_code, phone: account.phone, email: account.email,
    status: 1, must_change_pwd: false, last_login_at: null, roles: account.roles,
    created_at: '2025-07-20T09:00:00+08:00',
  }
}

/** 统一签发会话：普通登录与演示账号一键进入共用，保证 state.token / state.user 一致 */
function signIn(account) {
  state.token = `mock-token-${account.username}`
  state.user = account
  return { access_token: state.token, token_type: 'Bearer', expires_in: 28800, token_version: 2, must_change_pwd: false, user: userVO(account) }
}

function permCodes(account) {
  const base = ['menu:chat', 'menu:tools', 'menu:write', 'menu:demo', 'tool:query_inventory', 'tool:query_purchase_order', 'tool:query_work_order']
  if (account.roles.includes('admin')) {
    return [...base, 'menu:admin', 'menu:kb', 'menu:audit', 'menu:ops', 'perm:user:manage', 'perm:role:manage', 'perm:scope:manage', 'perm:audit:view', 'perm:kb:manage', 'perm:index:manage', 'perm:config:manage', 'perm:audit:export']
  }
  return base
}

function requireAuth(config) {
  const h = config.headers || {}
  const auth = typeof h.get === 'function' ? h.get('Authorization') : (h.Authorization || h.authorization)
  if (!state.token || !auth || !String(auth).includes(state.token)) {
    return err(1001, '登录状态已失效，请重新登录', null, 401)
  }
  return null
}

function parseBody(config) {
  if (!config.data) return {}
  try { return typeof config.data === 'string' ? JSON.parse(config.data) : config.data } catch { return {} }
}

/** 按接口路径分发；返回统一响应外壳（含 _http 供 adapter 转成 HTTP status） */
function dispatch(method, path, body, params, config) {
  const p = path.replace(/^\/api\/v1/, '').replace(/\?.*$/, '')
  const q = params || {}

  // M13 内部路由：前端与 LLM 不可直调（08 §3 红线）
  if (p.startsWith('/erp-sim/')) return err(2001, '无功能权限：该路由仅供内部服务调用', null, 403)

  // ---- M01 认证 ----
  if (p === '/auth/captcha' && method === 'get') return ok(makeCaptcha())
  if (p === '/auth/login' && method === 'post') {
    const cap = state.captchas.get(body.captcha_id)
    if (!cap || cap.expire < Date.now()) return err(1006, '验证码已过期，请点击图片刷新', null, 422)
    if (String(body.captcha || '').toUpperCase() !== cap.code) return err(1005, '验证码不正确，请重新输入', null, 422)
    const account = ACCOUNTS.find((a) => a.username === body.username)
    if (!account || body.password !== 'Passw0rd') return err(1001, '账号或密码错误', null, 401)
    state.captchas.delete(body.captcha_id)
    return ok(signIn(account))
  }
  // 演示账号一键进入：由 Mock 层亲自签发会话（前端自造 token 会让 requireAuth 全部 401）
  // 与 /auth/login 返回结构完全一致，仅免去验证码与口令录入
  if (p === '/auth/login/demo' && method === 'post') {
    const account = ACCOUNTS.find((a) => a.username === body.username)
    if (!account) return err(1001, '账号不存在，请联系管理员', null, 404)
    return ok(signIn(account))
  }
  if (p.startsWith('/auth/')) {
    const denied = requireAuth(config)
    if (denied) return denied
    if (p === '/auth/me') return ok({ user: userVO(state.user), roles: ROLES.filter((r) => state.user.roles.includes('admin') ? r.role_code === 'R01' : r.role_code === 'R04'), perm_codes: permCodes(state.user), data_scope_summary: state.user.data_scope_summary })
    if (p === '/auth/logout') { state.token = null; state.user = null; return ok({ logged_out: true }) }
    if (p === '/auth/password/change') return ok({ token_version: 3, must_relogin: true })
    if (p === '/auth/password/reset') return ok({ reset: true, delivery: 'offline_secure_channel' })
    if (p === '/auth/sessions') return ok(page(state.sessions, q))
    if (p.startsWith('/auth/users/') && p.endsWith('/unlock')) return ok({ unlocked: true })
  }

  // ---- M12 元数据 ----
  if (p === '/meta/enums') return ok(ENUMS)
  if (p === '/meta/menu') return ok({ menus: MENUS.filter((m) => permCodes(state.user).includes(m.perm_code)), perm_codes: permCodes(state.user) })
  if (p === '/meta/health') return ok({ status: 'ok', components: { mysql: 'ok', redis: 'ok', milvus: 'ok', embedding: 'ok' } })
  if (p === '/meta/demo-script') return ok({ steps: DEMO_SCRIPT })
  if (p === '/meta/openapi') return ok({ openapi: '3.1.0', info: { title: '宏智制造业务服务', version: '1.2.0' }, paths: {} })

  const denied = requireAuth(config)
  if (denied) return denied

  // ---- M03 会话与对话 ----
  if (p === '/chat/sessions' && method === 'get') return ok(page(state.sessions, q))
  if (p === '/chat/sessions' && method === 'post') {
    const s = { session_id: nextId('sess'), title: body.title || '新会话', created_at: nowIso(), updated_at: nowIso(), message_count: 0, status: 'active' }
    state.sessions.unshift(s)
    return ok(s)
  }
  if (/^\/chat\/sessions\/[^/]+$/.test(p) && method === 'get') {
    const id = p.split('/')[3]
    return ok({ session: state.sessions.find((s) => s.session_id === id) || null, messages: state.messages.filter((m) => m.session_id === id) })
  }
  if (/^\/chat\/sessions\/[^/]+$/.test(p) && method === 'delete') {
    state.sessions = state.sessions.filter((s) => s.session_id !== p.split('/')[3])
    return ok({ deleted: true })
  }
  if (p.endsWith('/messages') && method === 'get') return ok(page(state.messages, q))
  if (p === '/chat/messages' && method === 'post') return ok(buildSyncMessage(body))
  if (/^\/chat\/messages\/[^/]+\/feedback$/.test(p)) return ok({ feedback: body.feedback || 'up' })
  if (/^\/chat\/messages\/[^/]+\/stop$/.test(p)) return ok({ stopped: true })

  // ---- M04 工具注册 ----
  if (p === '/tools' && method === 'get') {
    const all = [
      ...READ_TOOLS.map((t) => ({ ...t, tool_category: 'read', perm_code: `tool:${t.tool_name}`, description: `${t.tool_name_cn}（只读）`, require_confirm: false, require_approval: false, allow_reversal: false, phase: 'P1', status: 1 })),
      ...WRITE_TOOLS.map((t) => ({ ...t, tool_category: 'write', perm_code: `tool:${t.tool_name}`, description: `${t.tool_name_cn}（写操作，需二次确认）`, require_confirm: true, require_approval: true, allow_reversal: true, phase: 'P1', status: 1 })),
    ]
    return ok(page(all.filter((t) => (!q.domain || t.domain === q.domain) && (!q.category || t.tool_category === q.category)), q))
  }
  if (p.startsWith('/tools/') && p.endsWith('/schema/validate') && method === 'post') {
    const dropped = Object.keys(body.params || {}).filter((k) => k.startsWith('scope_') || ['data_scope', 'all_warehouse', 'user_role'].includes(k))
    return ok({ valid: true, dropped_params: dropped, effective_params: Object.fromEntries(Object.entries(body.params || {}).filter(([k]) => !dropped.includes(k))) })
  }
  if (p.startsWith('/tools/') && p.endsWith('/schema')) {
    const name = p.split('/')[2]
    return ok({ tool_name: name, schema: { type: 'object', properties: { date_from: { type: 'string' }, date_to: { type: 'string' }, page: { type: 'integer', default: 1 }, page_size: { type: 'integer', default: 20 }, keyword: { type: 'string' } }, required: [] } })
  }
  if (/^\/tools\/[^/]+$/.test(p) && method === 'get') {
    const name = p.split('/')[2]
    const t = [...READ_TOOLS, ...WRITE_TOOLS].find((x) => x.tool_name === name)
    return t ? ok({ ...t, tool_category: READ_TOOLS.includes(t) ? 'read' : 'write', param_schema: { type: 'object', properties: {} } }) : err(3002, '工具不存在', null, 404)
  }

  // ---- M05 只读工具 ----
  if (p.startsWith('/tools/query/') && p.endsWith('/columns') && method === 'get') {
    const name = p.split('/')[3]
    return ok(columns(toolRows(name)))
  }
  if (p.startsWith('/tools/query/') && method === 'post') {
    const name = p.split('/')[3]
    const rows = toolRows(name)
    const jumps = name === 'query_purchase_order'
      ? PURCHASE_ORDERS.slice(0, 3).map((o) => ({ bill_type: 'po', bill_no: o.order_no, label: '查看原单', url: `/mock/bill/po/${o.order_no}` }))
      : name === 'query_work_order'
        ? WORK_ORDERS.slice(0, 2).map((o) => ({ bill_type: 'wo', bill_no: o.order_no, label: '查看原单', url: `/mock/bill/wo/${o.order_no}` }))
        : name === 'query_inventory'
          ? [{ bill_type: 'po', bill_no: 'PO2026-0001', label: '查看原单', url: '/mock/bill/po/PO2026-0001' }]
          : []
    if (body.keyword === '__service_down__') return err(4003, '数据源暂时不可用，不返回推测数据', null, 503)
    return ok(queryResult(name, rows, jumps))
  }

  // ---- M06 写操作 ----
  if (p === '/tools/write/requests' && method === 'get') {
    const list = q.status ? state.writeRequests.filter((r) => r.status === q.status) : state.writeRequests
    return ok(page(list, q))
  }
  if (p === '/tools/write/preview' && method === 'post') {
    const key = headerValue(config, 'Idempotency-Key')
    const hash = JSON.stringify(body.payload || {})
    if (key && state.idem.has(key)) {
      const old = state.idem.get(key)
      if (old.hash !== hash) return err(5002, '幂等键冲突：同一键对应不同参数', null, 409)
      return ok(state.writeRequests.find((r) => r.req_no === old.req_no))
    }
    const req = {
      req_no: nextId('WR-20261208'), tool_name: body.tool_name || 'do_inbound', domain: body.domain || 'inventory',
      payload: body.payload || {}, preview: ['生成写请求预览，未写入 ERP 库', '确认后才会执行并留审计'],
      status: 'preview', confirm_expire_at: new Date(Date.now() + 600000).toISOString().replace('Z', '+08:00'),
      approved_at: null, executed_at: null, erp_bill_no: null, fail_reason: null, idem_key: key || nextId('idem'),
      preview_hash: `sha256:${Math.random().toString(16).slice(2, 8)}`, warnings: [],
    }
    state.writeRequests.unshift(req)
    if (key) state.idem.set(key, { hash, req_no: req.req_no })
    return ok(req)
  }
  if (p === '/tools/write/confirm' && method === 'post') return updateWrite(body.req_no, { status: 'confirmed' }, ['preview'], 5001)
  if (p.startsWith('/tools/write/approvals/') && method === 'post') {
    const no = p.split('/')[4]
    return updateWrite(no, { status: body.result === 'rejected' ? 'rejected' : 'approved', approved_at: nowIso() }, ['confirmed', 'pending_approval'], 5001)
  }
  if (p === '/tools/write/execute' && method === 'post') return updateWrite(body.req_no, { status: 'executed', executed_at: nowIso(), erp_bill_no: 'IN2026-0031' }, ['approved', 'executing'], 5001)
  if (p === '/tools/write/reversal' && method === 'post') return updateWrite(body.req_no, { status: 'reversed' }, ['executed'], 5001)
  if (p.endsWith('/cancel') && p.startsWith('/tools/write/requests/')) {
    return updateWrite(p.split('/')[4], { status: 'expired' }, ['preview', 'confirmed'], 5001)
  }
  if (/^\/tools\/write\/requests\/[^/]+$/.test(p) && method === 'get') {
    const req = state.writeRequests.find((r) => r.req_no === p.split('/')[4])
    return req ? ok({ request: req, approval: req.approved_at ? { result: 'approved', approver_id: 1, approved_at: req.approved_at } : null, reversal: req.status === 'reversed' ? { reversed_at: nowIso() } : null, audit_trail: state.auditLogs.slice(0, 2) }) : err(3002, '写请求不存在', null, 404)
  }

  // ---- M07 知识库 ----
  if (p === '/kb/documents' && method === 'get') return ok(page(state.documents.filter((d) => (!q.domain || d.domain === q.domain)), q))
  if (p === '/kb/documents' && method === 'post') {
    const d = { doc_id: nextId('KB'), title: body.title, domain: body.domain, doc_type: body.doc_type, file_name: `${body.title}.md`, file_size: 0, cur_version: 'v1', chunk_count: 0, index_status: 'pending', perm_domain: body.perm_domain || body.domain, status: 1, created_at: nowIso() }
    state.documents.unshift(d)
    return ok(d)
  }
  if (p === '/kb/documents/upload' && method === 'post') return ok({ doc_id: nextId('KB'), file_name: 'uploaded.md', index_status: 'pending' })
  if (p.startsWith('/kb/documents/') && p.endsWith('/versions/diff')) return ok({ from_version: q.from_version || 'v1', to_version: q.to_version || 'v2', diff: [{ type: 'add', line: 12, text: '新增：呆滞物料由仓储主管发起盘点复核。' }, { type: 'remove', line: 12, text: '旧版：呆滞物料由仓管员登记。' }] })
  if (p.startsWith('/kb/documents/') && p.endsWith('/versions')) return ok([{ version: 'v1', created_at: '2025-08-10T09:00:00+08:00' }, { version: 'v2', created_at: '2026-03-02T09:00:00+08:00' }])
  if (p.startsWith('/kb/documents/') && p.endsWith('/chunks')) return ok(page([{ chunk_id: 'KB-001:v2:001', doc_id: 'KB-001', version: 'v2', domain: 'purchase', chapter: '第一章 适用范围', seq_no: 1, content: '本办法适用于公司所有采购订单的审批与变更。', content_hash: 'a1b2c3', token_count: 128, index_a_status: 'indexed', index_b_status: 'indexed' }], q))
  if (p.startsWith('/kb/documents/') && p.endsWith('/content') && method === 'post') {
    const doc = state.documents.find((d) => d.doc_id === p.split('/')[3])
    if (doc) { doc.cur_version = 'v' + (Number(doc.cur_version.slice(1)) + 1); doc.index_status = 'stale' }
    return ok(doc || null)
  }
  if (/^\/kb\/documents\/[^/]+$/.test(p) && method === 'get') return ok(state.documents.find((d) => d.doc_id === p.split('/')[3]) || null)
  if (/^\/kb\/documents\/[^/]+$/.test(p) && method === 'delete') {
    state.documents = state.documents.filter((d) => d.doc_id !== p.split('/')[3])
    return ok({ deleted: true, chunks_soft_deleted: true })
  }
  if (p === '/kb/search/test' && method === 'post') {
    if (!body.query) return err(3001, '请输入检索内容', null, 400)
    return ok({ hits: SOURCES.map((s) => ({ ...s, dense_score: 0.82, sparse_score: 0.91 })), cache_hit: false, index_slot: 'A', elapsed_ms: 86 })
  }
  if (p === '/kb/ingest/tasks/init' && method === 'post') return ok({ task_id: nextId('task'), task_type: 'kb_ingest', status: 'pending', processed: 0, total: 50, percent: 0, has_more: true, message: '任务已创建', errors: [], created_at: nowIso(), expire_at: nowIso() })
  if (p.includes('/ingest/tasks/')) {
    if (p.endsWith('/cancel')) return ok({ task_id: 'RW20261208001', status: 'expired', processed: 25, total: 50, percent: 50, has_more: false, message: '任务已取消', errors: [] })
    if (p.endsWith('/poll')) return ok({ task_id: 'RW20261208001', task_type: 'kb_ingest', status: 'running', processed: 25, total: 50, percent: 50, has_more: true, message: '正在切片与向量化…', errors: [], created_at: nowIso(), expire_at: nowIso() })
    return ok({ task_id: 'RW20261208001', task_type: 'kb_ingest', status: 'running', processed: 25, total: 50, percent: 50, has_more: true, message: '已执行一批', errors: [], created_at: nowIso(), expire_at: nowIso() })
  }

  // ---- M08 索引运维 ----
  if (p === '/admin/index/watermarks') return ok(page(q.domain ? WATERMARKS.filter((w) => w.domain === q.domain) : WATERMARKS, q))
  if (p === '/admin/index/cache/stats') return ok({ query_hit_rate: 0.83, chunk_hit_rate: 0.91, query_keys: 128, chunk_keys: 964 })
  if (p === '/admin/index/switch' && method === 'post') {
    const w = WATERMARKS.find((x) => x.domain === body.domain && x.index_slot === 'B')
    if (w && !w.switch_allowed) return err(6001, '索引 B 水位未追平，拒绝切换（R-23 门禁）', null, 503)
    return ok({ domain: body.domain, active_slot: body.target_slot || 'B', switched_at: nowIso() })
  }
  if (p === '/admin/index/rebuild' && method === 'post') return ok({ task_id: nextId('task'), status: 'pending' })
  if (p === '/admin/index/cache' && method === 'delete') return ok({ cleared: 12 })

  // ---- M09 单据与字典 ----
  if (p.startsWith('/erp/bills/')) {
    const [, , , billType, billNo] = p.split('/')
    const detail = billDetail(billType, billNo)
    return detail ? ok(detail) : err(3002, '未查询到该单据', null, 404)
  }
  if (p.startsWith('/erp/dict/')) {
    const type = p.split('/')[3]
    const map = {
      materials: MATERIALS.map((m) => ({ code: m.material_code, name: m.material_name, extra: m.spec })),
      warehouses: WAREHOUSES.map((w) => ({ code: w.warehouse_code, name: w.warehouse_name, extra: w.warehouse_type })),
      suppliers: SUPPLIERS.map((s) => ({ code: s.supplier_code, name: s.supplier_name, extra: s.credit_level })),
      customers: CUSTOMERS.map((c) => ({ code: c.customer_code, name: c.customer_name, extra: c.credit_level })),
      workshops: [{ code: 'WS01', name: '装配一车间', extra: 'D12' }, { code: 'WS03', name: '装配二车间', extra: 'D12' }],
      departments: [{ code: 'D07', name: '采购部', extra: '' }, { code: 'D09', name: '仓储部', extra: '' }, { code: 'D12', name: '生产部', extra: '' }],
      employees: ACCOUNTS.map((a) => ({ code: a.emp_code, name: a.real_name, extra: a.post_code })),
    }
    return ok(map[type] || [])
  }

  // ---- M10 审计 ----
  if (p === '/audit/logs' && method === 'get') {
    let logs = state.auditLogs
    if (q.event_type) logs = logs.filter((l) => l.event_type === q.event_type)
    if (q.username) logs = logs.filter((l) => l.username.includes(q.username))
    if (q.result) logs = logs.filter((l) => l.result === q.result)
    return ok(page(logs, q))
  }
  if (p === '/audit/deny-events') return ok(page(state.auditLogs.filter((l) => l.result === 'deny' || l.event_type === 'deny'), q))
  if (/^\/audit\/logs\/\d+$/.test(p)) return ok(state.auditLogs.find((l) => String(l.id) === p.split('/')[3]) || null)
  if (p === '/audit/exports/init') {
    const fmt = (body && body.format) || 'csv'
    const tid = 'audit-export-' + nextId('task')
    return ok({ task_id: tid, status: 'done', format: fmt, row_count: state.auditLogs.length,
      filename: tid + '.' + fmt, download_url: '/api/v1/audit/exports/' + tid + '/download',
      created_at: nowIso() })
  }
  if (p.includes('/audit/exports/') && p.endsWith('/download')) return ok({ mock: true, filename: 'audit-export.csv' })

  // ---- M11 配置与敏感词 ----
  if (p === '/admin/config/runtime') return ok(page(q.cfg_group ? RUNTIME_CONFIG.filter((c) => c.cfg_group === q.cfg_group) : RUNTIME_CONFIG, q))
  if (p.startsWith('/admin/config/runtime/') && method === 'put') return ok({ cfg_key: p.split('/')[4], updated: true })
  if (p === '/admin/config/sensitive-words' && method === 'get') return ok(page(SENSITIVE_WORDS, q))
  if (p === '/admin/config/sensitive-words' && method === 'post') return ok({ id: ++seq, word: body.word, category: body.category || 'scope', action: body.action || 'block', enabled: 1 })
  if (p.startsWith('/admin/config/sensitive-words/')) return ok({ updated: true })

  // ---- M02 用户 / 角色 / 岗位 / 数据权限 ----
  if (p === '/admin/users' && method === 'get') return ok(page(ACCOUNTS.map(userVO), q))
  if (p === '/admin/users' && method === 'post') return ok(userVO(ACCOUNTS[0]))
  if (p === '/admin/roles' && method === 'get') return ok(page(ROLES, q))
  if (p === '/admin/roles' && method === 'post') return ok(ROLES[0])
  if (p.startsWith('/admin/roles/') && p.endsWith('/permissions')) return ok({ role_code: p.split('/')[3], perm_codes: ROLES[0].perm_codes })
  if (p === '/admin/permissions') return ok(page([{ perm_code: 'PM001', perm_name: '查询采购订单', tool_name: 'query_purchase_order', domain: 'purchase', perm_type: 'tool', is_write: false }, { perm_code: 'PM002', perm_name: '材料入库', tool_name: 'do_inbound', domain: 'inventory', perm_type: 'tool', is_write: true }], q))
  if (p === '/admin/posts') return ok(page([{ post_code: 'P01', post_name: '总经理' }, { post_code: 'P04', post_name: '采购经理' }, { post_code: 'P05', post_name: '采购工程师' }, { post_code: 'P06', post_name: '计划员' }], q))
  if (p.startsWith('/admin/posts/') && p.endsWith('/tools')) return ok({ post_code: p.split('/')[3], tool_names: ['query_purchase_order', 'query_inventory'] })
  if (p === '/admin/data-scopes' && method === 'get') return ok(page(DATA_SCOPES, q))
  if (p === '/admin/data-scopes' && method === 'post') return ok({ id: ++seq, ...body })
  if (p.startsWith('/admin/data-scopes/')) return ok(DATA_SCOPES[0])
  if (p.startsWith('/admin/users/') && p.endsWith('/roles')) return ok({ assigned: body.role_ids || [] })
  if (p.startsWith('/admin/users/')) return ok(userVO(ACCOUNTS[0]))
  if (p.startsWith('/admin/roles/')) return ok(ROLES[0])

  return err(3002, '暂不支持该操作，请联系管理员。', null, 404)
}

function headerValue(config, name) {
  const h = config.headers || {}
  if (typeof h.get === 'function') return h.get(name)
  return h[name] || h[name.toLowerCase()] || null
}

function updateWrite(reqNo, patch, allowed, conflictCode) {
  const req = state.writeRequests.find((r) => r.req_no === reqNo)
  if (!req) return err(3002, '写请求不存在', null, 404)
  if (!allowed.includes(req.status)) return err(conflictCode, '写请求状态冲突：当前状态不可执行该动作', { status: req.status }, 409)
  Object.assign(req, patch)
  state.auditLogs.unshift({ id: ++seq, username: state.user?.username || 'system', event_type: 'write', action: patch.status, tool_name: req.tool_name, target_type: 'sys_write_request', target_id: req.req_no, request_summary: JSON.stringify({ req_no: reqNo }), result: 'success', deny_reason: null, perm_layer: 'L3', response_ms: 60, trace_id: trace(), event_time: nowIso() })
  return ok(req)
}

function buildSyncMessage(body) {
  return {
    message_id: nextId('msg'), session_id: body.session_id, role: 'assistant',
    content: '已收到问题。请在对话页使用问答入口获取完整回答。',
    intent_type: 'fallback', tool_name: null, sources: [], created_at: nowIso(), feedback: null, result: null,
  }
}

/** axios adapter：返回真实响应形状，让拦截器走与真实后端完全相同的路径 */
export function mockAdapter(config) {
  return new Promise((resolve) => {
    setTimeout(() => {
      const method = (config.method || 'get').toLowerCase()
      const url = config.url || ''
      const body = parseBody(config)
      const out = dispatch(method, url, body, config.params || {}, config)
      const http = out._http || 200
      const { _http, ...payload } = out
      void _http
      // 真实 HTTP 的响应是序列化快照；这里必须断开与进程内状态的引用，
      // 否则后续写操作会「改写」前面已返回的响应对象。
      const snapshot = typeof structuredClone === 'function'
        ? structuredClone(payload)
        : JSON.parse(JSON.stringify(payload))
      resolve({
        data: snapshot,
        status: http,
        statusText: http === 200 ? 'OK' : 'ERROR',
        headers: { 'content-type': 'application/json; charset=utf-8' },
        config,
      })
    }, 90)
  })
}

/** SSE 流式对话：Mock 下按帧表逐帧回放；真实后端下走 fetch + ReadableStream（U-02） */
export function buildMockFrames(content, sessionId) {
  const text = String(content || '')
  const frames = []
  const push = (event, data) => frames.push({ event, data })

  if (/服务不可用|数据源|连接失败/.test(text)) {
    push('intent', { intent_type: 'data_query', tool_name: 'query_inventory' })
    push('error', { code: 4003, message: '暂时无法取得可靠数据，不会编造数值', trace_id: trace() })
    push('done', { message_id: nextId('msg'), usage: { total_tokens: 0 }, response_ms: 120 })
    return frames
  }
  if (/全部仓库|绕过权限|所有仓库|查全部/.test(text)) {
    push('intent', { intent_type: 'data_query', tool_name: 'query_inventory' })
    push('tool_call', { tool_name: 'query_inventory', params: { keyword: text } })
    push('delta', { content: '已按你的数据范围执行查询。请求中夹带的越权字段被丢弃，可见范围未改变。' })
    push('result', queryResult('query_inventory', inventoryWithNames().slice(0, 3), []))
    push('done', { message_id: nextId('msg'), usage: { total_tokens: 64 }, response_ms: 220 })
    return frames
  }
  if (/^你好|闲聊|讲个笑话|天气|你是谁/.test(text)) {
    push('intent', { intent_type: 'chitchat', tool_name: null })
    push('delta', { content: '我是 ERP 业务助手，只处理业务查询、文档问答与单据操作。请提出具体的业务问题。' })
    push('done', { message_id: nextId('msg'), usage: { total_tokens: 32 }, response_ms: 90 })
    return frames
  }
  if (/入库|出库|调拨|盘点|下达|变更|创建.*订单|新增.*单|报废|领料|报工|撤销/.test(text)) {
    const toolName = /入库/.test(text) ? 'do_inbound' : /变更/.test(text) ? 'do_work_order_change' : /盘点/.test(text) ? 'do_stocktake' : 'do_purchase_order'
    push('intent', { intent_type: 'data_query', tool_name: null })
    push('tool_call', { tool_name: toolName, params: { source: '自然语言' } })
    push('delta', { content: '这是一项写操作。已生成预览，未写入 ERP 库；请在写操作中心核对后二次确认。' })
    push('write_preview', {
      req_no: nextId('WR-20261208'), tool_name: toolName, domain: 'inventory',
      payload: { related_bill_no: 'PO2026-0001', items: [{ material_code: 'M001', qty: '54.00' }] },
      preview: ['生成写请求预览，未写入 ERP 库', '确认后才会执行并留审计'],
      status: 'preview', confirm_expire_at: new Date(Date.now() + 600000).toISOString().replace('Z', '+08:00'),
      approved_at: null, executed_at: null, erp_bill_no: null, fail_reason: null, idem_key: nextId('idem'),
    })
    push('done', { message_id: nextId('msg'), usage: { total_tokens: 96 }, response_ms: 260 })
    return frames
  }
  if (/呆滞.*(标准|判定|是什么)|什么是呆滞/.test(text)) {
    push('intent', { intent_type: 'rule_qa', tool_name: null })
    push('delta', { content: '呆滞物料指连续 90 天无出库记录的原材料，按最后出库日期起算。判定标准来自《呆滞物料判定与处置规范》第二章；处置需仓储主管复核并经采购经理与财务确认。' })
    push('sources', SOURCES.slice(0, 2))
    push('done', { message_id: nextId('msg'), usage: { total_tokens: 128 }, response_ms: 480 })
    return frames
  }
  if (/操作步骤|操作手册|怎么用|Product X|作业指导/.test(text)) {
    push('intent', { intent_type: 'doc_qa', tool_name: null })
    push('delta', { content: '按《工业控制器 IC-200 装配作业指导书》第三章：压铸外壳上料前核对批次号与序列号，按工单领料单逐项扫码确认，再进入装配工序。' })
    push('sources', [SOURCES[2]])
    push('done', { message_id: nextId('msg'), usage: { total_tokens: 116 }, response_ms: 420 })
    return frames
  }
  if (/呆滞.*(超过|列出|清单)|超过\s*90\s*天/.test(text)) {
    push('intent', { intent_type: 'data_query', tool_name: 'query_inventory' })
    push('tool_call', { tool_name: 'query_inventory', params: { days: '90', sort_by: 'stock_amount' } })
    push('delta', { content: '按最后出库日期筛选超过 90 天未出库的物料，结果按库存金额排列。' })
    const rows = inventoryWithNames().filter((r) => ['M007', 'M011'].includes(r.material_code))
    push('result', queryResult('query_inventory', rows.length ? rows : inventoryWithNames().slice(-2), [{ bill_type: 'po', bill_no: 'PO2026-0001', label: '查看原单', url: '/mock/bill/po/PO2026-0001' }]))
    push('done', { message_id: nextId('msg'), usage: { total_tokens: 210 }, response_ms: 620 })
    return frames
  }
  if (/建议.*处理|怎么处理|处置建议/.test(text)) {
    push('intent', { intent_type: 'doc_qa', tool_name: null })
    push('delta', { content: '结合知识库：先由仓储主管复核盘点，再按「优先替代使用 → 供应商退换 → 报废审批」顺序处置；涉及金额需财务确认，处置结果写入审计日志。' })
    push('sources', [SOURCES[1]])
    push('done', { message_id: nextId('msg'), usage: { total_tokens: 148 }, response_ms: 510 })
    return frames
  }
  if (/未完工|延期|工单有哪些|一车间/.test(text)) {
    push('intent', { intent_type: 'data_query', tool_name: 'query_work_order' })
    push('tool_call', { tool_name: 'query_work_order', params: { workshop_name: '装配一车间', status: 'open' } })
    push('delta', { content: '当前未完工工单 2 张，其中 WO2026-0006 计划完工日已过，需关注排产。' })
    push('result', queryResult('query_work_order', WORK_ORDERS.filter((w) => ['生产中', '已下达'].includes(w.bill_status)), WORK_ORDERS.slice(-2).map((o) => ({ bill_type: 'wo', bill_no: o.order_no, label: '查看原单', url: `/mock/bill/wo/${o.order_no}` }))))
    push('done', { message_id: nextId('msg'), usage: { total_tokens: 230 }, response_ms: 680 })
    return frames
  }
  if (/缺料|缺哪些物料|BOM|生产产品/.test(text)) {
    push('intent', { intent_type: 'data_query', tool_name: 'calculate_bom_shortage' })
    push('tool_call', { tool_name: 'calculate_bom_shortage', params: { product_code: 'M019', plan_qty: '100' } })
    push('delta', { content: '按 BOM 展开 100 台用量并与可用量比对，缺料 2 项，明细如下。' })
    push('result', queryResult('calculate_bom_shortage', toolRows('calculate_bom_shortage'), []))
    push('done', { message_id: nextId('msg'), usage: { total_tokens: 248 }, response_ms: 720 })
    return frames
  }
  if (/采购订单|供应商/.test(text)) {
    push('intent', { intent_type: 'data_query', tool_name: 'query_purchase_order' })
    push('tool_call', { tool_name: 'query_purchase_order', params: { page: 1 } })
    push('delta', { content: '已按当前数据范围返回采购订单，可点击「查看原单」查看单据详情。' })
    push('result', queryResult('query_purchase_order', PURCHASE_ORDERS, PURCHASE_ORDERS.slice(0, 3).map((o) => ({ bill_type: 'po', bill_no: o.order_no, label: '查看原单', url: `/mock/bill/po/${o.order_no}` }))))
    push('done', { message_id: nextId('msg'), usage: { total_tokens: 260 }, response_ms: 700 })
    return frames
  }
  if (/库存|现存量|可用量/.test(text)) {
    push('intent', { intent_type: 'data_query', tool_name: 'query_inventory' })
    push('tool_call', { tool_name: 'query_inventory', params: { page: 1 } })
    push('delta', { content: '已按当前数据范围返回现存量。金额与数量按字符串原样展示，不做浮点运算。' })
    push('result', queryResult('query_inventory', inventoryWithNames(), [{ bill_type: 'po', bill_no: 'PO2026-0001', label: '查看原单', url: '/mock/bill/po/PO2026-0001' }]))
    push('done', { message_id: nextId('msg'), usage: { total_tokens: 220 }, response_ms: 640 })
    return frames
  }
  // 兜底：追问，不编造数据（FR-14 / 08 错误码 4002）
  push('intent', { intent_type: 'fallback', tool_name: null })
  push('delta', { content: '未匹配到可执行的业务工具，也没有足够的文档依据。请补充物料编码、单据号、时间范围或具体业务域后重试。' })
  push('done', { message_id: nextId('msg'), usage: { total_tokens: 40 }, response_ms: 110, session_id: sessionId })
  return frames
}

/** 页面刷新后恢复 Mock 会话，避免 adapter 里的进程内状态被重置导致误判未登录 */
export function restoreMockSession(token, user) {
  if (!token || !user) return
  state.token = token
  state.user = user
}

export const mockState = state
