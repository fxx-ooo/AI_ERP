/**
 * 契约冒烟测试（纯 Node ESM，无浏览器 / 无 Vite 运行时依赖）
 *
 *   npm run test:contract
 *
 * 验证对象：src/api/mock.js —— docs/08-接口文档.md v1.2 的本地契约实现。
 * 测试直接驱动 mockAdapter，并在本文件内复刻 http.js 响应拦截器的
 * 「统一响应外壳 → code!==0 抛错 / code===0 返回 data」转换逻辑。
 *
 * 边界：只验证 Mock 契约形状与状态机，不替代真实后端联调、不做数据库校验。
 * 真实后端就绪后应另跑 OpenAPI 契约测试与端到端测试。
 */
import axios from 'axios'
import { mockAdapter, buildMockFrames } from '../src/api/mock.js'
import { WATERMARKS, RUNTIME_CONFIG, PURCHASE_ORDERS } from '../src/api/fixtures.js'

const client = axios.create({
  baseURL: '/api/v1',
  adapter: mockAdapter,
  validateStatus: () => true,
  timeout: 5000,
})

let token = ''

client.interceptors.request.use((config) => {
  if (token) config.headers.set('Authorization', `Bearer ${token}`)
  return config
})

// 与 src/api/http.js 的响应拦截器保持同构
client.interceptors.response.use((res) => {
  const payload = res.data
  if (!payload || typeof payload.code === 'undefined') {
    throw new Error('响应格式不符合接口契约：缺少 code 字段')
  }
  if (payload.code !== 0) {
    const error = new Error(payload.message)
    error.code = payload.code
    error.trace_id = payload.trace_id
    error.http = res.status
    error.data = payload.data
    throw error
  }
  return payload.data
})

const call = (method, url, { params, data, idemKey } = {}) => client.request({
  method,
  url,
  params,
  data,
  headers: idemKey ? { 'Idempotency-Key': idemKey } : {},
})

function assert(cond, msg) {
  if (!cond) throw new Error(msg || '断言失败')
}

async function expectCode(promise, code) {
  try {
    await promise
  } catch (e) {
    assert(e.code === code, `期望错误码 ${code}，实际 ${e.code}（${e.message}）`)
    return e
  }
  throw new Error(`期望错误码 ${code}，但请求成功了`)
}

async function login(username = 'chenlx', password = 'Passw0rd') {
  const cap = await call('get', '/auth/captcha')
  const svg = decodeURIComponent(cap.image.slice(cap.image.indexOf(',') + 1))
  const code = (svg.match(/>([A-Z2-9]{4})<\/text>/) || [])[1]
  assert(code, '无法从验证码 SVG 中解析出 4 位字符')
  const out = await call('post', '/auth/login', {
    data: { username, password, captcha_id: cap.captcha_id, captcha: code },
  })
  token = out.access_token
  return out
}

let passed = 0
let failed = 0
const lines = []

async function check(group, name, fn) {
  try {
    const detail = await fn()
    passed++
    lines.push(`PASS  [${group}] ${name}${detail ? ` :: ${detail}` : ''}`)
  } catch (e) {
    failed++
    lines.push(`FAIL  [${group}] ${name} :: ${e?.message || String(e)}`)
  }
}

// ---------------------------------------------------------------- M01 认证
await check('M01', '未登录访问会话列表返回 1001', async () => {
  token = ''
  await expectCode(call('get', '/chat/sessions'), 1001)
  return '未携带/无效 Token 被拒绝'
})

await check('M01', '图形验证码返回 id / image / expire_in', async () => {
  const cap = await call('get', '/auth/captcha')
  assert(cap.captcha_id && cap.image.startsWith('data:image/svg+xml'), '验证码结构不完整')
  assert(cap.expire_in === 300, '过期时间应为 300 秒')
  return `captcha_id=${cap.captcha_id}`
})

await check('M01', '验证码错误返回 1005（U-19）', async () => {
  const cap = await call('get', '/auth/captcha')
  await expectCode(call('post', '/auth/login', {
    data: { username: 'chenlx', password: 'Passw0rd', captcha_id: cap.captcha_id, captcha: 'ZZZZ' },
  }), 1005)
  return '错误验证码被拦截'
})

await check('M01', '口令错误返回 1001', async () => {
  const cap = await call('get', '/auth/captcha')
  const svg = decodeURIComponent(cap.image.slice(cap.image.indexOf(',') + 1))
  const code = (svg.match(/>([A-Z2-9]{4})<\/text>/) || [])[1]
  await expectCode(call('post', '/auth/login', {
    data: { username: 'chenlx', password: 'wrong', captcha_id: cap.captcha_id, captcha: code },
  }), 1001)
  return '口令不返回明文提示'
})

await check('M01', '正确登录返回 access_token / user / roles', async () => {
  const out = await login()
  assert(out.access_token && out.token_type === 'Bearer', 'Token 结构不符')
  assert(out.user.username === 'chenlx' && out.user.roles.includes('admin'), '用户 VO 不符')
  return `${out.user.real_name} / ${out.user.roles.join(',')}`
})

await check('M01', '演示账号一键进入返回与正常登录同构的会话', async () => {
  const out = await call('post', '/auth/login/demo', { data: { username: 'chenlx' } })
  assert(out.access_token && out.token_type === 'Bearer', 'Token 结构不符')
  assert(out.user.username === 'chenlx' && out.user.roles.includes('admin'), '用户 VO 不符')
  assert(out.expires_in === 28800 && out.must_change_pwd === false, '登录响应字段不一致')
  token = out.access_token
  const me = await call('get', '/auth/me')
  assert(me.user.username === 'chenlx', '签发会话未被 requireAuth 接受')
  return `${out.user.real_name} / 免验证码直接签发`
})

await check('M01', '演示账号不存在返回 1001', async () => {
  await expectCode(call('post', '/auth/login/demo', { data: { username: 'not_exist' } }), 1001)
  await login() // 恢复 admin 会话，避免影响后续用例
  return '未知账号被拒绝'
})

await check('M01', '/auth/me 返回权限点与数据范围摘要', async () => {
  const me = await call('get', '/auth/me')
  assert(me.perm_codes.includes('perm:user:manage'), 'admin 权限点缺失')
  assert(me.data_scope_summary, 'data_scope_summary 缺失')
  return `${me.perm_codes.length} 个权限点`
})

await check('M12', '/meta/menu 按权限点过滤且无越权菜单', async () => {
  const menu = await call('get', '/meta/menu')
  assert(menu.menus.length > 0, '菜单为空')
  for (const m of menu.menus) assert(menu.perm_codes.includes(m.perm_code), `菜单 ${m.perm_code} 越权`)
  return `${menu.menus.length} 个菜单项，均通过权限校验`
})

await check('M12', '/meta/health 四个组件均为 ok', async () => {
  const h = await call('get', '/meta/health')
  assert(h.status === 'ok', '整体状态非 ok')
  assert(Object.values(h.components).every((v) => v === 'ok'), '存在异常组件')
  return Object.keys(h.components).join('/')
})

await check('M12', '/meta/demo-script 为 9 步主脚本', async () => {
  const s = await call('get', '/meta/demo-script')
  assert(s.steps.length === 9, `实际 ${s.steps.length} 步`)
  return '9 步'
})

await check('M12', '/meta/openapi 版本为 1.2.0', async () => {
  const o = await call('get', '/meta/openapi')
  assert(o.info.version === '1.2.0', '版本不符')
  return o.info.version
})

// ------------------------------------------------------------ 权限红线 / M04
await check('RED', 'M13 内部路由 /erp-sim 直调返回 2001', async () => {
  await expectCode(call('get', '/erp-sim/query', { params: { sql: 'select 1' } }), 2001)
  return '前端与 LLM 均不可直调'
})

await check('RED', '越权字段被丢弃且 effective_params 不残留', async () => {
  const v = await call('post', '/tools/query_inventory/schema/validate', {
    data: { params: { material_code: 'M001', scope_wh_code: 'ALL', all_warehouse: true, user_role: 'admin', page: 1 } },
  })
  assert(v.dropped_params.includes('scope_wh_code'), 'scope_wh_code 未被丢弃')
  assert(v.dropped_params.includes('all_warehouse'), 'all_warehouse 未被丢弃')
  assert(!('scope_wh_code' in v.effective_params), 'effective_params 仍残留越权字段')
  return `dropped=${v.dropped_params.join(',')}`
})

await check('M04', '工具清单同时包含 read / write 分类', async () => {
  const list = await call('get', '/tools', { params: { page: 1, page_size: 100 } })
  assert(list.items.some((t) => t.tool_category === 'read'), '缺少只读工具')
  assert(list.items.some((t) => t.tool_category === 'write'), '缺少写工具')
  assert(list.items.filter((t) => t.tool_category === 'write').every((t) => t.require_confirm && t.require_approval), '写工具未标记二次确认/审批')
  return `${list.total} 个工具`
})

await check('M04', 'schema 路径按工具名正确解析（回归 split bug）', async () => {
  const s = await call('get', '/tools/query_inventory/schema')
  assert(s.tool_name === 'query_inventory', `实际 ${s.tool_name}`)
  assert(s.schema.type === 'object', 'schema 非 object')
  return s.tool_name
})

await check('M04', '不存在的工具返回 3002', async () => {
  await expectCode(call('get', '/tools/no_such_tool'), 3002)
  return '未查询到数据'
})

await check('M04', '分页外壳统一为 items/total/page/page_size/has_more', async () => {
  const p = await call('get', '/tools', { params: { page: 1, page_size: 3 } })
  for (const k of ['items', 'total', 'page', 'page_size', 'has_more']) assert(k in p, `缺少 ${k}`)
  assert(p.items.length === 3 && p.has_more === true, '分页切片不正确')
  return `page=${p.page}, size=${p.page_size}, total=${p.total}`
})

// -------------------------------------------------------------------- M05
await check('M05', '采购订单查询返回相对路由原单跳转（U-13）', async () => {
  const r = await call('post', '/tools/query/query_purchase_order', { data: { params: { page: 1 } } })
  assert(r.jumps.length > 0, '缺少 jumps')
  assert(r.jumps.every((j) => j.url.startsWith('/mock/bill/po/')), '跳转不是前端相对路由')
  assert(r.jumps[0].bill_no === PURCHASE_ORDERS[0].order_no, '跳转单号与种子数据不一致')
  return r.jumps[0].url
})

await check('M05', '查询结果 scope_applied=true 且金额/数量为字符串', async () => {
  const r = await call('post', '/tools/query/query_inventory', { data: { params: { page: 1 } } })
  assert(r.scope_applied === true, '未标记已应用数据范围')
  const row = r.rows[0]
  assert(typeof row.stock_amount === 'string' && typeof row.available_qty === 'string', '金额/数量不是字符串')
  return `${r.total} 行，金额按字符串原样返回`
})

await check('M05', '数据源不可用返回 4003 且不携带 result', async () => {
  const e = await expectCode(call('post', '/tools/query/query_inventory', {
    data: { params: {}, keyword: '__service_down__' },
  }), 4003)
  assert(!e.data?.rows, '错误响应不应携带结果数据')
  return '不返回推测数据（FR-14）'
})

await check('M05', '未准备快照的工具返回空集而非编造数据', async () => {
  const r = await call('post', '/tools/query/query_unknown_tool', { data: { params: {} } })
  assert(Array.isArray(r.rows) && r.rows.length === 0 && r.total === 0, '返回了非空结果')
  return '空集 · 无虚构值'
})

await check('M09', '单据详情返回主表与明细', async () => {
  const d = await call('get', `/erp/bills/po/${PURCHASE_ORDERS[0].order_no}`)
  assert(d.main.order_no === PURCHASE_ORDERS[0].order_no, '主表单号不符')
  assert(d.details.length > 0, '明细为空')
  return `${d.bill_type} / ${d.bill_no} / ${d.details.length} 行明细`
})

await check('M09', '不存在的单据返回 3002', async () => {
  await expectCode(call('get', '/erp/bills/po/NO-SUCH-BILL'), 3002)
  return '未查询到数据'
})

await check('M09', '字典返回种子库真实编码', async () => {
  const d = await call('get', '/erp/dict/warehouses')
  assert(d.some((x) => x.code === 'W01'), '缺少 W01')
  return `${d.length} 个仓库`
})

// ------------------------------------------------------------ M06 写操作状态机
const WR = {}
const idem = 'idempotency-key-contract-smoke-0001'

await check('M06', 'preview 生成写请求但不写 ERP 库', async () => {
  const r = await call('post', '/tools/write/preview', {
    data: { tool_name: 'do_inbound', domain: 'inventory', payload: { related_bill_no: 'PO2026-0001', qty: '54.00' } },
    idemKey: idem,
  })
  assert(r.status === 'preview' && r.erp_bill_no === null, '预览阶段不应产生 ERP 单号')
  WR.req_no = r.req_no
  WR.s1 = r.status
  return `${r.req_no} / ${r.status}`
})

await check('M06', '同一幂等键 + 同一 payload 复用同一写请求', async () => {
  const r = await call('post', '/tools/write/preview', {
    data: { tool_name: 'do_inbound', domain: 'inventory', payload: { related_bill_no: 'PO2026-0001', qty: '54.00' } },
    idemKey: idem,
  })
  assert(r.req_no === WR.req_no, '生成了新的 req_no')
  return r.req_no
})

await check('M06', '同一幂等键 + 不同 payload 返回 5002（X-05）', async () => {
  await expectCode(call('post', '/tools/write/preview', {
    data: { tool_name: 'do_inbound', domain: 'inventory', payload: { related_bill_no: 'PO2026-0002', qty: '99.00' } },
    idemKey: idem,
  }), 5002)
  return '幂等键冲突被拒绝'
})

await check('M06', 'confirm 将状态推进到 confirmed', async () => {
  const r = await call('post', '/tools/write/confirm', { data: { req_no: WR.req_no }, idemKey: idem })
  assert(r.status === 'confirmed', `实际 ${r.status}`)
  WR.s2 = r.status
  return r.status
})

await check('M06', '跳过审批直接 execute 返回 5001', async () => {
  const e = await expectCode(call('post', '/tools/write/execute', { data: { req_no: WR.req_no }, idemKey: idem }), 5001)
  assert(e.data?.status === 'confirmed', '错误响应未回传当前状态')
  return `当前状态 ${e.data.status}，非法流转被拒绝`
})

await check('M06', 'approve 将状态推进到 approved', async () => {
  const r = await call('post', `/tools/write/approvals/${WR.req_no}`, { data: { req_no: WR.req_no, result: 'approved' } })
  assert(r.status === 'approved' && r.approved_at, '审批状态或时间缺失')
  WR.s3 = r.status
  return r.status
})

await check('M06', 'execute 生成 ERP 单号并进入 executed', async () => {
  const r = await call('post', '/tools/write/execute', { data: { req_no: WR.req_no }, idemKey: idem })
  assert(r.status === 'executed' && r.erp_bill_no, '未生成 ERP 单号')
  WR.s4 = r.status
  return `${r.status} / ${r.erp_bill_no}`
})

await check('M06', 'reversal 生成冲销状态而非物理删除', async () => {
  const r = await call('post', '/tools/write/reversal', { data: { req_no: WR.req_no }, idemKey: idem })
  assert(r.status === 'reversed', `实际 ${r.status}`)
  WR.s5 = r.status
  const d = await call('get', `/tools/write/requests/${WR.req_no}`)
  assert(d.request && d.reversal, '冲销后记录或冲销信息不可查')
  return '记录保留 + reversal 信息可查'
})

await check('M06', '各阶段响应快照互不污染（回归引用别名 bug）', async () => {
  const chain = [WR.s1, WR.s2, WR.s3, WR.s4].join('>')
  assert(chain === 'preview>confirmed>approved>executed', `状态快照被后续写入改写：${chain}`)
  return chain
})

await check('M06', '已冲销请求再次 execute 返回 5001', async () => {
  await expectCode(call('post', '/tools/write/execute', { data: { req_no: WR.req_no }, idemKey: idem }), 5001)
  return '终态不可回退'
})

await check('M06', 'preview 阶段可 cancel 为 expired', async () => {
  const r = await call('post', '/tools/write/preview', {
    data: { tool_name: 'do_stocktake', domain: 'inventory', payload: { wh: 'W01' } },
  })
  const c = await call('post', `/tools/write/requests/${r.req_no}/cancel`)
  assert(c.status === 'expired', `实际 ${c.status}`)
  return `${r.req_no} → expired`
})

// ------------------------------------------------------------------ M07 / M08
await check('M07', 'Init → Step → Poll → Cancel 长任务链路', async () => {
  const init = await call('post', '/kb/ingest/tasks/init', { data: { doc_id: 'KB-001', batch_size: 50 } })
  assert(init.status === 'pending' && init.total === 50, 'Init 被通用路由吞掉或状态错误')
  const step = await call('post', `/kb/ingest/tasks/${init.task_id}/step`)
  assert(step.processed > 0, 'Step 未推进进度')
  const poll = await call('get', `/kb/ingest/tasks/${init.task_id}/poll`)
  assert(poll.status === 'running' && poll.has_more === true, 'Poll 状态不符')
  const cancel = await call('post', `/kb/ingest/tasks/${init.task_id}/cancel`)
  assert(cancel.status === 'expired', 'Cancel 未终止任务')
  return `${init.task_id} / ${poll.percent}% → ${cancel.status}`
})

await check('M07', '检索测试返回命中；空 query 返回 3001', async () => {
  const r = await call('post', '/kb/search/test', { data: { query: '呆滞物料判定标准', top_k: 5 } })
  assert(r.hits.length > 0 && r.index_slot === 'A', '检索结果不符')
  await expectCode(call('post', '/kb/search/test', { data: { query: '' } }), 3001)
  return `${r.hits.length} 条命中 / 空查询被拒`
})

await check('M08', 'R-23 水位门禁：未追平域拒绝切换（6001）', async () => {
  const blocked = WATERMARKS.find((w) => w.index_slot === 'B' && !w.switch_allowed)
  assert(blocked, '种子数据中没有未追平的 B 槽')
  await expectCode(call('post', '/admin/index/switch', { data: { domain: blocked.domain, target_slot: 'B' } }), 6001)
  return `${blocked.domain} 切换被拒`
})

await check('M08', '已追平域允许切换 A/B', async () => {
  const allowed = WATERMARKS.find((w) => w.index_slot === 'B' && w.switch_allowed)
  assert(allowed, '种子数据中没有可切换的 B 槽')
  const r = await call('post', '/admin/index/switch', { data: { domain: allowed.domain, target_slot: 'B' } })
  assert(r.active_slot === 'B', '切换后活动槽不是 B')
  return `${allowed.domain} → ${r.active_slot}`
})

await check('M08', '缓存统计与按前缀清理', async () => {
  const s = await call('get', '/admin/index/cache/stats')
  assert(typeof s.query_hit_rate === 'number' && typeof s.chunk_hit_rate === 'number', '命中率不是数值')
  const c = await call('delete', '/admin/index/cache', { params: { prefix: 'emb' } })
  assert(c.cleared > 0, '清理数量异常')
  return `query ${(s.query_hit_rate * 100).toFixed(1)}% / cleared ${c.cleared}`
})

// ------------------------------------------------------------ M10 / M11 / M02
await check('M10', '审计日志分页与按结果过滤', async () => {
  const all = await call('get', '/audit/logs', { params: { page: 1, page_size: 50 } })
  assert(all.items.length > 0, '日志为空')
  const deny = await call('get', '/audit/deny-events', { params: { page: 1, page_size: 20 } })
  assert('has_more' in deny, '越权事件分页外壳不完整')
  const t = await call('post', '/audit/exports/init', { data: { format: 'csv', filters: {} } })
  assert(t.task_id && t.status === 'pending', '导出任务未创建')
  return `${all.total} 条日志 / export ${t.task_id}`
})

await check('M11', '敏感配置项仅以掩码返回', async () => {
  const r = await call('get', '/admin/config/runtime', { params: { page: 1, page_size: 100 } })
  const sensitive = r.items.filter((c) => c.is_sensitive)
  assert(sensitive.length > 0, '没有敏感配置项')
  assert(sensitive.every((c) => !c.cfg_value || c.cfg_value.includes('*')), '敏感项返回了明文')
  return `${sensitive.length} 项掩码`
})

await check('M02', '数据权限范围配置可创建且含三维字段', async () => {
  const r = await call('post', '/admin/data-scopes', {
    data: { user_id: 5, business_type: 'purchase', scope_dept_code: 'D07', scope_wh_code: null, scope_emp_code: 'E005', combine_rule: 'intersect' },
  })
  assert(r.combine_rule === 'intersect' && r.scope_wh_code === null, '组合规则或 NULL 维度不符')
  return `id=${r.id} / NULL 维度不限制`
})

await check('M03', '会话创建、列表、删除闭环', async () => {
  const before = await call('get', '/chat/sessions', { params: { page: 1, page_size: 50 } })
  const created = await call('post', '/chat/sessions', { data: { title: '冒烟测试会话' } })
  const mid = await call('get', '/chat/sessions', { params: { page: 1, page_size: 50 } })
  assert(mid.total === before.total + 1, '新建后总数未增加')
  await call('delete', `/chat/sessions/${created.session_id}`)
  const after = await call('get', '/chat/sessions', { params: { page: 1, page_size: 50 } })
  assert(after.total === before.total, '删除后总数未恢复')
  return `${before.total} → ${mid.total} → ${after.total}`
})

// ------------------------------------------------------------------ SSE 帧表
function frameEvents(content) {
  return buildMockFrames(content, 'sess_77').map((f) => f.event)
}
function frameData(content, event) {
  return buildMockFrames(content, 'sess_77').filter((f) => f.event === event).map((f) => f.data)
}

await check('SSE', '业务查询分支帧序完整且 result 带跳转', async () => {
  const events = frameEvents('列出呆滞超过 90 天的物料，按金额排序')
  for (const e of ['intent', 'tool_call', 'delta', 'result', 'done']) assert(events.includes(e), `缺少 ${e} 帧`)
  const [result] = frameData('列出呆滞超过 90 天的物料，按金额排序', 'result')
  assert(result.jumps[0].url.startsWith('/mock/bill/'), 'result 缺少原单跳转')
  return events.join(' → ')
})

await check('SSE', '4003 错误分支只有 error 帧、无 result（不编造数据）', async () => {
  const events = frameEvents('数据源连接失败')
  assert(events.includes('error') && !events.includes('result'), `帧序异常：${events.join(',')}`)
  const [error] = frameData('数据源连接失败', 'error')
  assert(error.code === 4003 && error.trace_id, '错误帧缺少 code / trace_id')
  return 'error → done，无结构化结果'
})

await check('SSE', '闲聊分支不触发工具、不带结构化结果', async () => {
  const events = frameEvents('你好，讲个笑话')
  assert(!events.includes('tool_call') && !events.includes('result'), '闲聊触发了工具调用')
  assert(frameData('你好，讲个笑话', 'intent')[0].tool_name === null, 'intent 携带了工具名')
  return events.join(' → ')
})

await check('SSE', '兜底分支为 fallback 且不返回推测数据', async () => {
  const events = frameEvents('随便问点什么')
  assert(frameData('随便问点什么', 'intent')[0].intent_type === 'fallback', '意图不是 fallback')
  assert(!events.includes('result'), '兜底分支返回了结构化结果')
  return events.join(' → ')
})

await check('SSE', '写操作分支产出 write_preview 且状态为 preview', async () => {
  const [preview] = frameData('请对 PO2026-0001 做材料入库', 'write_preview')
  assert(preview && preview.status === 'preview' && preview.erp_bill_no === null, '预览帧不合规')
  assert(frameEvents('请对 PO2026-0001 做材料入库').includes('done'), '缺少 done 帧')
  return `${preview.tool_name} / ${preview.status}`
})

await check('SSE', '所有分支以 done 帧收尾', async () => {
  const samples = ['列出呆滞超过 90 天的物料', '数据源连接失败', '你好', '请入库', '随便问点什么', '查询采购订单']
  for (const s of samples) assert(frameEvents(s).at(-1) === 'done', `「${s}」未以 done 收尾`)
  return `${samples.length} 个分支均闭合`
})

// ---------------------------------------------------------------------- 输出
console.log(lines.join('\n'))
console.log(`\n${'='.repeat(64)}`)
console.log(`契约冒烟测试：${passed} PASS / ${failed} FAIL / 共 ${passed + failed} 项`)
console.log('='.repeat(64))
if (failed) process.exitCode = 1
