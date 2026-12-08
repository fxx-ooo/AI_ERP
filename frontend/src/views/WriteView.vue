<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { writeApi, toolsApi, newIdempotencyKey, ApiError } from '@/api/http.js'
import { useAsync } from '@/composables/useAsync.js'
import { confirmAction, toast } from '@/composables/notify.js'
import DataTable from '@/components/DataTable.vue'
import StateBlock from '@/components/StateBlock.vue'
import StatusPill from '@/components/StatusPill.vue'
import PageHead from '@/components/PageHead.vue'

const route = useRoute()
const list = useAsync(() => writeApi.list({ page: 1, page_size: 50 }), { items: [] })
const toolList = useAsync(() => toolsApi.list({ category: 'write', page_size: 100 }), { items: [] })

const selected = ref(null)
const detail = ref(null)
const busy = ref(false)
const actionError = ref(null)
const idemKey = ref(newIdempotencyKey())

const form = ref({ tool_name: 'do_inbound', domain: 'inventory', payload: JSON.stringify({ warehouse_code: 'W01', bill_type: 'purchase_in', related_bill_no: 'PO2026-0001', items: [{ material_code: 'M001', qty: '54.00', unit_price: '86.00', batch_no: 'B20261208' }] }, null, 2) })
const payloadError = ref('')

const STEPS = [
  { key: 'preview', label: '预览' }, { key: 'confirmed', label: '确认' },
  { key: 'approved', label: '审批' }, { key: 'executed', label: '执行' },
]
const currentStep = computed(() => {
  const s = selected.value?.status
  if (!s) return -1
  if (['confirmed', 'pending_approval'].includes(s)) return 1
  if (['approved', 'executing'].includes(s)) return 2
  if (['executed', 'reversed'].includes(s)) return 3
  return 0
})

function stepClass(index) {
  if (currentStep.value > index || (currentStep.value === 3 && index < 3)) return 'is-done'
  if (currentStep.value === index) return 'is-current'
  return ''
}

async function refresh(reqNo) {
  await list.run()
  if (reqNo) {
    selected.value = (list.data.value?.items || []).find((r) => r.req_no === reqNo) || null
  } else if (selected.value) {
    selected.value = (list.data.value?.items || []).find((r) => r.req_no === selected.value.req_no) || selected.value
  }
  if (selected.value) {
    try { detail.value = await writeApi.detail(selected.value.req_no) } catch { detail.value = null }
  }
}

function select(req) {
  selected.value = req
  actionError.value = null
  refresh(req.req_no)
}

async function runAction(fn) {
  if (!selected.value) return
  busy.value = true
  actionError.value = null
  try {
    await fn()
    await refresh(selected.value.req_no)
  } catch (e) {
    actionError.value = e instanceof ApiError ? e : new ApiError({ code: 7001, message: '操作失败' })
  } finally {
    busy.value = false
  }
}

function parsePayload() {
  try {
    const value = JSON.parse(form.value.payload)
    payloadError.value = ''
    return value
  } catch {
    payloadError.value = '操作内容格式不正确，请检查引号与逗号后重试。'
    return null
  }
}

async function createPreview() {
  const payload = parsePayload()
  if (!payload) return
  actionError.value = null
  idemKey.value = newIdempotencyKey()
  busy.value = true
  try {
    const req = await writeApi.preview({ tool_name: form.value.tool_name, domain: form.value.domain, payload }, idemKey.value)
    await refresh(req.req_no)
  } catch (e) {
    actionError.value = e instanceof ApiError ? e : new ApiError({ code: 7001, message: '预览生成失败' })
  } finally {
    busy.value = false
  }
}

async function guardedAction(message, fn, successText) {
  if (!selected.value || !(await confirmAction(message, '写操作二次确认'))) return
  await runAction(fn)
  toast(successText)
}

const confirm = () => guardedAction('确认执行该操作？确认后进入审批与执行。', () => writeApi.confirm({ req_no: selected.value.req_no }, idemKey.value), '操作已二次确认。')
const approve = () => runAction(() => writeApi.approve(selected.value.req_no, 'approved'))
const execute = () => guardedAction('确认写入系统？该操作会生成单据并留下操作记录。', () => writeApi.execute({ req_no: selected.value.req_no }, idemKey.value), '执行完成，已留下操作记录。')
const reverse = () => guardedAction('撤销会生成一张反向冲销单，原单据保留。确认撤销？', () => writeApi.reversal({ req_no: selected.value.req_no }, idemKey.value), '已生成反向冲销单。')
const cancel = () => guardedAction('取消后该操作不再继续执行，确认取消？', () => writeApi.cancel(selected.value.req_no), '操作已取消。')

const TOOL_LABELS = { do_inbound: '采购入库', do_outbound: '销售出库', do_purchase_order: '生成采购单', do_work_order: '下达工单' }
const DOMAIN_LABELS = { purchase: '采购', inventory: '库存', production: '生产', sales: '销售' }
const toolLabel = (name) => TOOL_LABELS[name] || name
const domainLabel = (name) => DOMAIN_LABELS[name] || name

onMounted(async () => {
  await Promise.all([list.run(), toolList.run()])
  const reqNo = route.query.req
  if (reqNo) await refresh(reqNo)
  else if (list.data.value?.items?.length) select(list.data.value.items[0])
})
</script>

<template>
  <div class="page">
    <PageHead title="写操作中心" description="先预览再确认，确认后进入审批与执行；预览不会改动系统数据，确认结果 10 分钟内有效，重复提交不会生成重复单据。">
      <template #actions><span class="tag tag--info mono">操作编号 {{ idemKey.slice(0, 8) }}…</span></template>
    </PageHead>

    <StateBlock v-if="actionError" :error="actionError" style="margin-bottom: 16px" />

    <div class="steps" aria-label="操作状态">
      <div v-for="(s, i) in STEPS" :key="s.key" class="step" :class="stepClass(i)">
        <span class="mono">{{ i + 1 }}</span> {{ s.label }}
      </div>
      <span v-if="selected" class="tag" style="margin-left: 8px">当前 <StatusPill :value="selected.status" /></span>
    </div>

    <div class="page__grid">
      <section class="panel">
        <div class="panel__head"><div class="panel__title"><h2>操作申请</h2></div><span class="small muted">{{ list.data.value?.total || 0 }} 条</span></div>
        <div class="panel__body--flush">
          <div v-for="r in list.data.value?.items || []" :key="r.req_no">
            <button type="button" class="session-item" :class="{ 'is-active': selected?.req_no === r.req_no }" @click="select(r)">
              <span class="session-item__title mono">{{ r.req_no }}</span>
              <span class="session-item__meta">{{ r.tool_name }} · <StatusPill :value="r.status" /></span>
            </button>
          </div>
          <StateBlock v-if="!list.loading.value && !(list.data.value?.items || []).length" empty empty-title="暂无操作申请" empty-hint="可在右侧新建操作预览，或在对话页提出操作需求。" />
        </div>
      </section>

      <section class="panel">
        <div class="panel__head"><div class="panel__title"><h2>操作详情</h2></div><span class="small muted" v-if="selected">{{ selected.req_no }}</span></div>
        <div class="panel__body">
          <template v-if="selected">
            <dl class="kv">
              <dt>状态</dt><dd><StatusPill :value="selected.status" /></dd>
              <dt>操作类型</dt><dd>{{ toolLabel(selected.tool_name) }}</dd>
              <dt>业务域</dt><dd>{{ domainLabel(selected.domain) }}</dd>
              <dt>确认截止</dt><dd class="mono">{{ selected.confirm_expire_at }}</dd>
              <dt>系统单据号</dt><dd class="mono">{{ selected.erp_bill_no || '—' }}</dd>
              <dt>操作编号</dt><dd class="mono">{{ selected.idem_key }}</dd>
            </dl>

            <p class="receipt__label" style="margin-top: 16px">预览影响</p>
            <ul class="small muted"><li v-for="(p, i) in selected.preview" :key="i">{{ p }}</li></ul>

            <p class="receipt__label" style="margin-top: 16px">操作内容</p>
            <details class="small" style="margin-top: 8px"><summary style="cursor: pointer">查看操作内容</summary><pre class="mono small" style="white-space: pre-wrap; margin-top: 8px">{{ JSON.stringify(selected.payload, null, 2) }}</pre></details>

            <div class="inline-row" style="margin-top: 16px">
              <button v-if="selected.status === 'preview'" type="button" class="btn" :disabled="busy" @click="confirm">二次确认</button>
              <button v-if="['confirmed', 'pending_approval'].includes(selected.status)" type="button" class="btn" :disabled="busy" @click="approve">自批通过</button>
              <button v-if="['approved', 'executing'].includes(selected.status)" type="button" class="btn btn--write" :disabled="busy" @click="execute">执行写入</button>
              <button v-if="selected.status === 'executed'" type="button" class="btn btn--write" :disabled="busy" @click="reverse">撤销 / 冲销</button>
              <button v-if="['preview', 'confirmed'].includes(selected.status)" type="button" class="btn btn--quiet" :disabled="busy" @click="cancel">取消请求</button>
            </div>

            <div v-if="detail?.approval || detail?.reversal" class="receipt__section">
              <p class="receipt__label">审批与撤销记录</p>
              <p v-if="detail.approval" class="small">审批结果 {{ detail.approval.result }} · {{ detail.approval.approved_at }}</p>
              <p v-if="detail.reversal" class="small">冲销时间 {{ detail.reversal.reversed_at }}</p>
            </div>
            <div v-if="detail?.audit_trail?.length" class="receipt__section">
              <p class="receipt__label">审计留痕</p>
              <DataTable :rows="detail.audit_trail" />
            </div>
          </template>
          <StateBlock v-else empty empty-title="未选择写请求" empty-hint="从左侧列表选择一条，或在右侧创建新的预览请求。" />
        </div>
      </section>
    </div>

    <section class="panel" style="margin-top: 16px">
      <div class="panel__head"><div class="panel__title"><h2>创建写请求预览</h2></div><span class="small muted">不写入 ERP 库</span></div>
      <div class="panel__body">
        <div class="form-grid">
          <div class="field">
            <label for="write-tool">写工具</label>
            <select id="write-tool" v-model="form.tool_name" class="select" name="tool_name">
              <option v-for="t in toolList.data.value?.items || []" :key="t.tool_name" :value="t.tool_name">{{ t.tool_name_cn }} · {{ t.tool_name }}</option>
            </select>
          </div>
          <div class="field">
            <label for="write-domain">业务域</label>
            <select id="write-domain" v-model="form.domain" class="select" name="domain">
              <option value="purchase">purchase 采购</option>
              <option value="inventory">inventory 库存</option>
              <option value="production">production 生产</option>
              <option value="sales">sales 销售</option>
            </select>
          </div>
        </div>
        <div class="field" style="margin-top: 16px">
          <label for="write-payload">操作内容（标准格式）</label>
          <textarea id="write-payload" v-model="form.payload" class="textarea mono" name="payload" rows="7"
            :aria-invalid="Boolean(payloadError)" :aria-describedby="payloadError ? 'payload-err' : undefined"></textarea>
          <span v-if="payloadError" id="payload-err" class="field-error">{{ payloadError }}</span>
        </div>
        <button type="button" class="btn btn--write" style="margin-top: 16px" :disabled="busy" @click="createPreview">{{ busy ? '处理中…' : '生成预览' }}</button>
      </div>
    </section>
  </div>
</template>
