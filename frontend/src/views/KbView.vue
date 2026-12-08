<script setup>
import { computed, onMounted, ref } from 'vue'
import { kbApi, ApiError } from '@/api/http.js'
import { useAsync } from '@/composables/useAsync.js'
import DataTable from '@/components/DataTable.vue'
import StateBlock from '@/components/StateBlock.vue'
import StatusPill from '@/components/StatusPill.vue'
import PageHead from '@/components/PageHead.vue'
import { confirmAction } from '@/composables/notify.js'

const docs = useAsync(() => kbApi.documents({ page: 1, page_size: 50 }), { items: [] })
const selected = ref(null)
const tab = ref('edit')
const busy = ref(false)
const actionError = ref(null)
const notice = ref('')

const editContent = ref('')
const diff = ref(null)
const chunks = ref(null)
const searchQuery = ref('呆滞物料判定标准')
const hits = ref(null)
const task = ref(null)

const newDoc = ref({ title: '', domain: 'purchase', doc_type: 'policy', perm_domain: 'purchase' })

const TABS = [
  { key: 'edit', label: '在线编辑' }, { key: 'diff', label: '版本对比' },
  { key: 'chunks', label: '内容分段' }, { key: 'search', label: '检索预览' },
  { key: 'task', label: '文档处理' },
]

const chunkRows = computed(() => chunks.value?.items || [])
const docRows = computed(() => (docs.data.value?.items || []).map((d) => ({
  doc_id: d.doc_id, title: d.title, domain: d.domain, cur_version: d.cur_version,
  index_status: d.index_status, chunk_count: d.chunk_count, file_size: d.file_size,
})))

async function refresh() {
  await docs.run()
  if (selected.value) selected.value = (docs.data.value?.items || []).find((d) => d.doc_id === selected.value.doc_id) || selected.value
}

async function selectDoc(doc) {
  selected.value = doc
  actionError.value = null
  notice.value = ''
  try {
    const full = await kbApi.detail(doc.doc_id)
    editContent.value = `《${full.title}》\n\n${full.doc_type === 'policy' ? '本文件规定业务判定标准与处置流程，适用范围以正文第一章为准。' : '本文件说明操作步骤与注意事项。'}\n\n（正文摘要，依据文档登记信息整理）`
  } catch { editContent.value = '' }
}

async function action(fn, successText) {
  busy.value = true
  actionError.value = null
  notice.value = ''
  try {
    await fn()
    notice.value = successText
  } catch (e) {
    actionError.value = e instanceof ApiError ? e : new ApiError({ code: 7001, message: '操作失败' })
  } finally {
    busy.value = false
  }
}

async function switchTab(key) {
  tab.value = key
  if (!selected.value) return
  if (key === 'diff' && !diff.value) await action(async () => { diff.value = await kbApi.diff(selected.value.doc_id, { from_version: 'v1', to_version: 'v2' }) }, '')
  if (key === 'chunks' && !chunks.value) await action(async () => { chunks.value = await kbApi.chunks(selected.value.doc_id, { page: 1 }) }, '')
}

const saveContent = () => action(async () => {
  await kbApi.saveContent(selected.value.doc_id, { content: editContent.value, remark: '在线编辑' })
  await refresh()
}, '正文已保存并生成新版本，索引状态转 stale，需重建。')

const createDoc = () => action(async () => {
  if (!newDoc.value.title.trim()) throw new ApiError({ code: 3001, message: '文档标题不能为空' })
  const created = await kbApi.create({ ...newDoc.value })
  await refresh()
  await selectDoc(created)
  newDoc.value.title = ''
}, '文档已登记，索引状态为 pending。')

const removeDoc = async () => {
  if (!(await confirmAction('删除文档会软删失效其切片，不物理删除。确认删除？', '删除文档'))) return
  await action(async () => {
    await kbApi.remove(selected.value.doc_id)
    selected.value = null
    await refresh()
  }, '文档已删除，切片软删失效。')
}

const runSearch = () => action(async () => { hits.value = await kbApi.searchTest({ query: searchQuery.value, top_k: 5 }) }, '')

const initTask = () => action(async () => { task.value = await kbApi.initTask({ doc_id: selected.value?.doc_id, batch_size: 50 }) }, '任务已创建。')
const stepTask = () => action(async () => { task.value = await kbApi.stepTask(task.value?.task_id || 'RW20261208001') }, '已处理一批。')
const pollTask = () => action(async () => { task.value = await kbApi.pollTask(task.value?.task_id || 'RW20261208001') }, '进度已更新。')
const cancelTask = async () => {
  if (!(await confirmAction('取消当前摄取任务？已处理批次不会回滚。', '取消摄取任务'))) return
  await action(async () => { await kbApi.cancelTask(task.value?.task_id || 'RW20261208001'); task.value = { ...task.value, status: 'expired', message: '任务已取消' } }, '任务已取消。')
}

const TASK_LABELS = { pending: '等待中', running: '处理中', expired: '已取消', failed: '失败', done: '已完成' }
const taskLabel = (v) => TASK_LABELS[v] || v

onMounted(async () => {
  await refresh()
  if (docs.data.value?.items?.length) await selectDoc(docs.data.value.items[0])
})
</script>

<template>
  <div class="page">
    <PageHead title="知识库管理" description="集中管理业务文档：登记、在线编辑、版本对比、内容查看与检索预览；文档处理后才能用于问答。" />

    <StateBlock v-if="actionError" :error="actionError" style="margin-bottom: 16px" />
    <p v-if="notice" class="tag tag--ok" role="status" style="margin-bottom: 16px">{{ notice }}</p>

    <div class="page__grid" style="grid-template-columns: minmax(0, 1fr) minmax(0, 1.25fr)">
      <section class="panel">
        <div class="panel__head"><div class="panel__title"><h2>文档清单</h2></div><span class="small muted">{{ docs.data.value?.total || 0 }} 篇</span></div>
        <div class="panel__body--flush">
          <DataTable :rows="docRows" />
        </div>
        <div class="panel__body">
          <p class="receipt__label">选择文档</p>
          <div class="inline-row">
            <button v-for="d in docs.data.value?.items || []" :key="d.doc_id" type="button" class="prompt-chip"
              :class="{ 'tag--info': selected?.doc_id === d.doc_id }" @click="selectDoc(d)">{{ d.doc_id }} {{ d.title.slice(0, 12) }}</button>
          </div>
        </div>
        <div class="panel__body">
          <p class="receipt__label">登记新文档</p>
          <div class="form-grid">
            <div class="field"><label for="doc-title">标题</label><input id="doc-title" v-model="newDoc.title" class="input" name="title" placeholder="例如 仓储作业规范…" /></div>
            <div class="field"><label for="doc-domain">业务域</label>
              <select id="doc-domain" v-model="newDoc.domain" class="select" name="domain">
                <option value="purchase">purchase</option><option value="inventory">inventory</option>
                <option value="production">production</option><option value="sales">sales</option>
              </select>
            </div>
          </div>
          <button type="button" class="btn btn--sm" style="margin-top: 8px" :disabled="busy" @click="createDoc">登记文档</button>
          <button v-if="selected" type="button" class="btn btn--quiet btn--sm" style="margin-left: 8px" :disabled="busy" @click="removeDoc">删除当前文档</button>
        </div>
      </section>

      <section class="panel">
        <div class="panel__head">
          <div class="panel__title"><h2>{{ selected?.title || '未选择文档' }}</h2></div>
          <StatusPill v-if="selected" :value="selected.index_status" />
        </div>
        <div class="panel__body">
          <div class="inline-row" role="tablist" aria-label="文档操作">
            <button v-for="t in TABS" :key="t.key" type="button" role="tab" :aria-selected="tab === t.key"
              class="btn btn--quiet btn--sm" :class="{ 'tag--info': tab === t.key }" @click="switchTab(t.key)">{{ t.label }}</button>
          </div>

          <div v-if="tab === 'edit'" style="margin-top: 16px">
            <div class="field">
              <label for="doc-content">正文（保存后生成新版本）</label>
              <textarea id="doc-content" v-model="editContent" class="textarea" name="content" rows="9"></textarea>
            </div>
            <button type="button" class="btn" style="margin-top: 8px" :disabled="busy || !selected" @click="saveContent">保存正文</button>
          </div>

          <div v-else-if="tab === 'diff'" style="margin-top: 16px">
            <template v-if="diff">
              <p class="small muted">{{ diff.from_version }} → {{ diff.to_version }}</p>
              <div v-for="(d, i) in diff.diff" :key="i" class="source-item">
                <span class="tag" :class="d.type === 'add' ? 'tag--ok' : 'tag--stop'">{{ d.type === 'add' ? '新增' : '删除' }}</span>
                <span class="mono small"> 行 {{ d.line }}</span>
                <p class="small">{{ d.text }}</p>
              </div>
            </template>
            <StateBlock v-else empty empty-title="暂无版本对比" empty-hint="请保存一次正文生成新版本后再查看差异。" />
          </div>

          <div v-else-if="tab === 'chunks'" style="margin-top: 16px">
            <DataTable v-if="chunkRows.length" :rows="chunkRows" />
            <StateBlock v-else empty empty-title="未查询到切片" empty-hint="文档摄取完成后才会生成切片列表。" />
          </div>

          <div v-else-if="tab === 'search'" style="margin-top: 16px">
            <div class="field"><label for="search-q">检索语句</label>
              <input id="search-q" v-model="searchQuery" class="input" name="query" placeholder="例如 呆滞物料判定标准…" />
            </div>
            <button type="button" class="btn" style="margin-top: 8px" :disabled="busy" @click="runSearch">执行检索预览</button>
            <div v-if="hits" style="margin-top: 16px">
              <p class="small muted">槽位 {{ hits.index_slot }} · 命中 {{ hits.hits.length }} 条 · {{ hits.elapsed_ms }} ms · 缓存 {{ hits.cache_hit ? '命中' : '未命中' }}</p>
              <div v-for="h in hits.hits" :key="h.chunk_id" class="source-item">
                <span class="tag tag--info">{{ h.doc_id }} {{ h.version }}</span>
                <span class="small"> {{ h.chapter }} · {{ h.score }}</span>
                <p class="small muted">{{ h.content }}</p>
              </div>
            </div>
          </div>

          <div v-else style="margin-top: 16px">
            <p class="small muted">文档处理按顺序进行：创建任务 → 分批读取 → 查看进度 → 取消任务。</p>
            <div class="inline-row" style="margin-top: 8px">
              <button type="button" class="btn btn--sm" :disabled="busy" @click="initTask">Init</button>
              <button type="button" class="btn btn--quiet btn--sm" :disabled="busy" @click="stepTask">Step</button>
              <button type="button" class="btn btn--quiet btn--sm" :disabled="busy" @click="pollTask">Poll</button>
              <button type="button" class="btn btn--write btn--sm" :disabled="busy" @click="cancelTask">Cancel</button>
            </div>
            <dl v-if="task" class="kv" style="margin-top: 16px">
              <dt>任务编号</dt><dd class="mono">{{ task.task_id }}</dd>
              <dt>状态</dt><dd>{{ taskLabel(task.status) }}</dd>
              <dt>进度</dt><dd class="mono">{{ task.processed }} / {{ task.total }}（{{ task.percent }}%）</dd>
              <dt>说明</dt><dd>{{ task.message }}</dd>
              <dt>错误</dt><dd class="mono">{{ task.errors?.length ? task.errors.join(', ') : '—' }}</dd>
            </dl>
            <StateBlock v-else empty empty-title="尚无任务" empty-hint="点击 Init 创建摄取任务。" />
          </div>
        </div>
      </section>
    </div>
  </div>
</template>
