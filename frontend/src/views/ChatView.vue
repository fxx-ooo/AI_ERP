<script setup>
import { computed, nextTick, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { chatApi, metaApi, streamChat, newIdempotencyKey, ApiError } from '@/api/http.js'
import { useAsync } from '@/composables/useAsync.js'
import DataTable from '@/components/DataTable.vue'
import StateBlock from '@/components/StateBlock.vue'
import PageHead from '@/components/PageHead.vue'
import { confirmAction } from '@/composables/notify.js'

const route = useRoute()
const router = useRouter()

const sessions = useAsync(() => chatApi.sessions({ page: 1, page_size: 20 }), { items: [] })
const script = useAsync(() => metaApi.demoScript(), { steps: [] })

const activeId = ref('sess_77')
const messages = ref([
  { id: 'seed-1', role: 'user', content: '什么是呆滞物料，判定标准是什么' },
  { id: 'seed-2', role: 'assistant', content: '呆滞物料指连续 90 天无出库记录的原材料，按最后出库日期起算。判定标准来自《呆滞物料判定与处置规范》第二章。', intent_type: 'rule_qa', sources: [{ doc_id: 'KB-002', version: 'v3', chapter: '第二章 呆滞判定标准', chunk_id: 'KB-002:v3:004', content: '连续 90 天无出库记录的原材料判定为呆滞物料', score: 0.91 }], frames: [], trace_id: 'JL20261208001' },
])
const draft = ref('')
const streaming = ref(false)
const streamError = ref(null)
const logEl = ref(null)
const composerEl = ref(null)
let controller = null

const prompts = computed(() => (script.data.value?.steps || []).filter((s) => s.seq >= 2 && s.seq <= 8))
const activeSession = computed(() => (sessions.data.value?.items || []).find((s) => s.session_id === activeId.value))

function scrollToEnd() {
  nextTick(() => { if (logEl.value) logEl.value.scrollTop = logEl.value.scrollHeight })
}

async function newSession() {
  const created = await chatApi.createSession({ title: '新会话' })
  await sessions.run()
  activeId.value = created.session_id
  messages.value = []
  composerEl.value?.focus()
}

async function removeSession(id) {
  if (!(await confirmAction('删除该会话及其消息？此操作不可撤销。', '删除会话'))) return
  await chatApi.deleteSession(id)
  await sessions.run()
  if (activeId.value === id) activeId.value = sessions.data.value?.items?.[0]?.session_id || ''
}

function selectSession(id) {
  activeId.value = id
  messages.value = messages.value.filter((m) => m.session_id === id || !m.session_id)
}

function applyPrompt(step) {
  draft.value = step.title.replace(/^提问：|^追问：|^点击「查看原单」/, '').trim()
  composerEl.value?.focus()
}

async function send() {
  const content = draft.value.trim()
  if (!content || streaming.value) return
  streamError.value = null
  messages.value.push({ id: `u-${Date.now()}`, role: 'user', content })
  draft.value = ''
  const reply = {
    id: `a-${Date.now()}`, role: 'assistant', content: '', intent_type: '',
    tool_name: null, result: null, sources: [], write_preview: null,
    frames: [], trace_id: '', error: null, message_id: '',
  }
  messages.value.push(reply)
  streaming.value = true
  scrollToEnd()
  controller = new AbortController()

  try {
    await streamChat({ session_id: activeId.value || 'sess_77', content, client_msg_id: newIdempotencyKey() }, {
      signal: controller.signal,
      onFrame: (event, data) => {
        reply.frames.push({ event, data })
        switch (event) {
          case 'intent':
            reply.intent_type = data.intent_type
            reply.tool_name = data.tool_name
            break
          case 'tool_call':
            reply.tool_name = data.tool_name
            break
          case 'delta':
            reply.content += data.content || ''
            break
          case 'result':
            reply.result = data
            reply.trace_id = data.trace_id || ''
            break
          case 'sources':
            reply.sources = data || []
            break
          case 'write_preview':
            reply.write_preview = data
            break
          case 'error':
            reply.error = { code: data.code, message: data.message, trace_id: data.trace_id }
            reply.trace_id = data.trace_id || ''
            break
          case 'done':
            reply.message_id = data.message_id || ''
            break
        }
        scrollToEnd()
      },
    })
  } catch (e) {
    streamError.value = e instanceof ApiError ? e : new ApiError({ code: 7001, message: '流式连接失败' })
  } finally {
    streaming.value = false
    controller = null
    scrollToEnd()
  }
}

function stop() {
  controller?.abort()
  streaming.value = false
}

async function feedback(message, value) {
  if (!message.message_id) return
  try {
    await chatApi.feedback(message.message_id, { feedback: value, comment: '' })
    message.feedback = value
  } catch { /* 反馈失败不打断阅读 */ }
}

function goWrite(reqNo) {
  router.push({ path: '/write', query: { req: reqNo } })
}

const FRAME_LABELS = {
  intent: '识别问题', tool_call: '调用能力', delta: '生成回答', result: '整理结果',
  write_preview: '生成操作预览', sources: '定位依据', error: '处理异常', done: '完成',
}
const frameLabel = (event) => FRAME_LABELS[event] || event

onMounted(async () => {
  await Promise.all([sessions.run(), script.run()])
  if (route.query.q) draft.value = String(route.query.q)
})
</script>

<template>
  <div class="page">
    <PageHead title="对话工作台" description="在这里查询业务、查阅制度、核对单据；回答附带依据来源，没有依据的内容不会编造。">
      <template #actions>
        <router-link class="btn btn--quiet btn--sm" to="/demo">查看 9 步操作指引</router-link>
      </template>
    </PageHead>

    <div class="chat">
      <aside class="panel chat__sessions" aria-label="会话列表">
        <div class="panel__head">
          <div class="panel__title"><h2>会话</h2></div>
          <button type="button" class="btn btn--ghost btn--sm" @click="newSession">新建会话</button>
        </div>
        <div style="overflow-y: auto">
          <button v-for="s in sessions.data.value?.items || []" :key="s.session_id" type="button"
            class="session-item" :class="{ 'is-active': activeId === s.session_id }" @click="selectSession(s.session_id)">
            <span class="session-item__title truncate">{{ s.title }}</span>
            <span class="session-item__meta mono">{{ s.message_count }} 条 · {{ new Intl.DateTimeFormat('zh-CN', { year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date(s.updated_at)) }}</span>
          </button>
          <p v-if="!sessions.loading.value && !(sessions.data.value?.items || []).length" class="small muted" style="padding: 16px">暂无会话，点击「新建会话」开始。</p>
        </div>
        <button v-if="activeSession" type="button" class="btn btn--quiet btn--sm" style="margin: 8px" @click="removeSession(activeSession.session_id)">删除当前会话</button>
      </aside>

      <section class="panel chat__main" aria-label="对话内容">
        <div class="panel__head">
          <div class="panel__title"><h2>{{ activeSession?.title || '新会话' }}</h2></div>
          <span class="tag" :class="streaming ? 'tag--warn' : 'tag--ok'">{{ streaming ? '正在生成…' : '就绪' }}</span>
        </div>

        <div ref="logEl" class="chat__log" role="log" aria-live="polite" aria-label="消息记录">
          <article v-for="m in messages" :key="m.id" class="msg" :class="m.role === 'user' ? 'msg--user' : ''">
            <template v-if="m.role === 'user'">
              <p class="msg__bubble">{{ m.content }}</p>
            </template>

            <div v-else class="receipt">
              <div class="receipt__head">
                <span>业务回执</span>
                <span class="mono">记录编号 {{ m.trace_id || '—' }}</span>
              </div>

              <div class="receipt__body">{{ m.content || '正在整理结果…' }}</div>

              <StateBlock v-if="m.error" :error="{ code: m.error.code, message: m.error.message, trace_id: m.error.trace_id, hint: '暂时无法取得可靠数据，请稍后重试。' }" style="margin-top: 8px" />

              <div v-if="m.frames?.length" class="receipt__section">
                <details>
                  <summary class="small" style="cursor: pointer">执行过程 · {{ m.frames.length }} 步</summary>
                  <div v-for="(f, i) in m.frames" :key="i" class="frame-line">{{ frameLabel(f.event) }}</div>
                </details>
              </div>

              <div v-if="m.result" class="receipt__section">
                <p class="receipt__label">查询结果 · {{ m.result.total }} 行</p>
                <DataTable :columns="m.result.columns" :rows="m.result.rows" :jumps="m.result.jumps" />
              </div>

              <div v-if="m.sources?.length" class="receipt__section">
                <p class="receipt__label">引用依据 · {{ m.sources.length }} 处</p>
                <div v-for="s in m.sources" :key="s.chunk_id" class="source-item">
                  <span class="tag tag--info">{{ s.doc_id }} {{ s.version }}</span>
                  <span class="small"> {{ s.chapter }} · 相关度 {{ s.score }}</span>
                  <p class="small muted">{{ s.content }}</p>
                </div>
              </div>

              <div v-if="m.write_preview" class="receipt__section">
                <p class="receipt__label">操作预览 · 尚未写入系统</p>
                <p class="small">操作编号 {{ m.write_preview.req_no }}</p>
                <ul class="small muted"><li v-for="(p, i) in m.write_preview.preview" :key="i">{{ p }}</li></ul>
                <button type="button" class="btn btn--write btn--sm" style="margin-top: 8px" @click="goWrite(m.write_preview.req_no)">前往写操作中心核对</button>
              </div>

              <div v-if="m.message_id" class="receipt__section inline-row">
                <span class="small muted">这条回答有帮助吗？</span>
                <button type="button" class="btn btn--quiet btn--sm" :disabled="m.feedback" @click="feedback(m, 'up')">准确</button>
                <button type="button" class="btn btn--quiet btn--sm" :disabled="m.feedback" @click="feedback(m, 'down')">不准确</button>
                <span v-if="m.feedback" class="small muted">已记录，谢谢。</span>
              </div>
            </div>
          </article>

          <StateBlock v-if="streamError" :error="streamError" />
        </div>

        <div class="chat__composer">
          <div class="chat__prompts" aria-label="常用问题">
            <button v-for="p in prompts" :key="p.seq" type="button" class="prompt-chip" :title="p.expect" @click="applyPrompt(p)">
              {{ p.seq }}. {{ p.title.replace(/^提问：|^追问：/, '').slice(0, 22) }}
            </button>
          </div>
          <form class="composer-row" @submit.prevent="send">
            <label for="composer" class="small" style="position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0)">输入业务问题</label>
            <textarea id="composer" ref="composerEl" v-model="draft" class="textarea" rows="2"
              placeholder="输入业务问题，例如：列出呆滞超过 90 天的物料…" @keydown.enter.exact.prevent="send"></textarea>
            <button type="submit" class="btn" :disabled="streaming || !draft.trim()">{{ streaming ? '生成中…' : '发送问题' }}</button>
            <button v-if="streaming" type="button" class="btn btn--quiet" @click="stop">中断</button>
          </form>
        </div>
      </section>
    </div>
  </div>
</template>
