<script setup>
import { computed, onMounted, ref } from 'vue'
import { auditApi, ApiError } from '@/api/http.js'
import { useAsync } from '@/composables/useAsync.js'
import DataTable from '@/components/DataTable.vue'
import StateBlock from '@/components/StateBlock.vue'
import PageHead from '@/components/PageHead.vue'

const filters = ref({ event_type: '', result: '', username: '', page: 1, page_size: 20 })
const logs = useAsync(() => auditApi.logs({ ...filters.value }), { items: [] })
const denies = useAsync(() => auditApi.denyEvents({ page: 1, page_size: 20 }), { items: [] })
const view = ref('all')
const detail = ref(null)
const actionError = ref(null)
const notice = ref('')
const exportTask = ref(null)

const rows = computed(() => (view.value === 'deny' ? denies.data.value?.items : logs.data.value?.items) || [])
const total = computed(() => (view.value === 'deny' ? denies.data.value?.total : logs.data.value?.total) || 0)

async function refresh() {
  await Promise.all([logs.run(), denies.run()])
}

async function openDetail(row) {
  actionError.value = null
  try { detail.value = await auditApi.detail(row.id) }
  catch (e) { actionError.value = e instanceof ApiError ? e : new ApiError({ code: 7001, message: '详情加载失败' }) }
}

async function exportLogs() {
  actionError.value = null
  notice.value = ''
  exportTask.value = null
  try {
    const t = await auditApi.exportInit({ format: 'csv', filters: { ...filters.value } })
    exportTask.value = t
    notice.value = `导出完成：${t.row_count} 条记录（${t.filename}）。`
  } catch (e) { actionError.value = e instanceof ApiError ? e : new ApiError({ code: 7001, message: '导出失败' }) }
}

async function downloadExport() {
  if (!exportTask.value) return
  try { await auditApi.exportDownload(exportTask.value.task_id) }
  catch (e) { actionError.value = e instanceof ApiError ? e : new ApiError({ code: 7001, message: '下载失败，任务可能已过期' }) }
}

const EVENT_LABELS = { query: '查询', write: '写入', deny: '拒绝', login: '登录', read: '查阅' }
const eventLabel = (type) => EVENT_LABELS[type] || type

onMounted(refresh)
</script>

<template>
  <div class="page">
    <PageHead title="全链路审计日志" description="登录、查询、操作与后台设置都会留下记录，保存期为 1 年。权限范围外的访问会被记录但不提示具体范围。">
      <template #actions><button type="button" class="btn btn--quiet btn--sm" @click="exportLogs">导出审计（CSV / JSON）</button></template>
    </PageHead>

    <StateBlock v-if="actionError" :error="actionError" style="margin-bottom: 16px" />
    <p v-if="notice" class="tag tag--ok" role="status" style="margin-bottom: 16px">{{ notice }}</p>
    <div v-if="exportTask" class="inline-row" style="margin-bottom: 16px">
      <button type="button" class="btn btn--sm" @click="downloadExport">下载导出文件（{{ exportTask.format?.toUpperCase() }}）</button>
      <span class="small muted">任务 {{ exportTask.task_id }} · {{ exportTask.row_count }} 条 · 1 小时内有效</span>
    </div>

    <section class="panel">
      <div class="panel__head">
        <div class="panel__title"><h2>日志列表</h2></div>
        <div class="inline-row">
          <button type="button" class="btn btn--quiet btn--sm" :class="{ 'tag--info': view === 'all' }" @click="view = 'all'">全部事件</button>
          <button type="button" class="btn btn--quiet btn--sm" :class="{ 'tag--info': view === 'deny' }" @click="view = 'deny'">越权事件</button>
        </div>
      </div>
      <div class="panel__body">
        <div class="inline-row">
          <select v-model="filters.event_type" class="select" style="width: 150px" aria-label="按事件类型筛选">
            <option value="">全部事件类型</option><option value="login">login</option><option value="chat">chat</option>
            <option value="tool_call">tool_call</option><option value="write">write</option>
            <option value="deny">deny</option><option value="admin">admin</option>
          </select>
          <select v-model="filters.result" class="select" style="width: 130px" aria-label="按结果筛选">
            <option value="">全部结果</option><option value="success">success</option><option value="deny">deny</option>
          </select>
          <input v-model="filters.username" class="input" style="width: 160px" type="search" name="username" autocomplete="off" placeholder="按账号筛选…" aria-label="按账号筛选" />
          <button type="button" class="btn btn--sm" @click="refresh">查询日志</button>
        </div>
      </div>
      <div class="panel__body--flush">
        <DataTable :rows="rows" />
        <div class="table-foot">
          <span>共 {{ total }} 条 · 每页 {{ filters.page_size }} 条</span>
          <span class="inline-row">
            <button v-for="r in rows.slice(0, 5)" :key="'d' + r.id" type="button" class="prompt-chip" @click="openDetail(r)">详情 #{{ r.id }}</button>
          </span>
        </div>
      </div>
      <div v-if="detail" class="panel__body">
        <p class="receipt__label">单条详情 · {{ detail.id }}</p>
        <dl class="kv">
          <dt>账号</dt><dd class="mono">{{ detail.username }}</dd>
          <dt>事件</dt><dd>{{ eventLabel(detail.event_type) }} / {{ detail.action }}</dd>
          <dt>工具</dt><dd class="mono">{{ detail.tool_name || '—' }}</dd>
          <dt>结果</dt><dd>{{ detail.result }}<template v-if="detail.deny_reason"> · {{ detail.deny_reason }}</template></dd>
          <dt>权限层</dt><dd class="mono">{{ detail.perm_layer }}</dd>
          <dt>耗时</dt><dd class="mono">{{ detail.response_ms }} ms</dd>
          <dt>记录编号</dt><dd class="mono">{{ detail.trace_id }}</dd>
          <dt>请求摘要</dt><dd class="mono">{{ detail.request_summary }}</dd>
        </dl>
      </div>
    </section>
  </div>
</template>
