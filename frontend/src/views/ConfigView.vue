<script setup>
import { onMounted, ref } from 'vue'
import { configApi, ApiError } from '@/api/http.js'
import { useAsync } from '@/composables/useAsync.js'
import DataTable from '@/components/DataTable.vue'
import StateBlock from '@/components/StateBlock.vue'
import PageHead from '@/components/PageHead.vue'
import { confirmAction } from '@/composables/notify.js'

const runtime = useAsync(() => configApi.runtime({ page: 1, page_size: 100 }), { items: [] })
const words = useAsync(() => configApi.sensitiveWords({ page: 1, page_size: 100 }), { items: [] })
const editing = ref(null)
const editValue = ref('')
const newWord = ref({ word: '', category: 'scope', action: 'block' })
const actionError = ref(null)
const notice = ref('')

function startEdit(row) {
  if (row.is_sensitive) { notice.value = '敏感项只显示掩码，无法查看或修改。'; return }
  editing.value = row.cfg_key
  editValue.value = row.cfg_value
}

function refreshAll() { runtime.run(); words.run() }

async function action(fn, text) {
  actionError.value = null
  notice.value = ''
  try { await fn(); notice.value = text; refreshAll() }
  catch (e) { actionError.value = e instanceof ApiError ? e : new ApiError({ code: 7001, message: '操作失败' }) }
}

const save = (key) => action(() => configApi.updateRuntime(key, { cfg_value: editValue.value }), `${configLabel(key)} 已更新。`)
const addWord = () => action(async () => {
  if (!newWord.value.word.trim()) throw new ApiError({ code: 3001, message: '敏感词不能为空' })
  await configApi.addSensitiveWord({ ...newWord.value })
  newWord.value.word = ''
}, '敏感词已新增。')
const removeWord = async (id) => {
  if (!(await confirmAction('删除该敏感词？删除后该词不再触发拦截或留痕。', '删除敏感词'))) return
  await action(() => configApi.removeSensitiveWord(id), '敏感词已删除。')
}

const CONFIG_LABELS = { LLM_TIMEOUT_MS: '智能问答超时', EMBEDDING_TIMEOUT_MS: '内容处理超时', MILVUS_TIMEOUT_MS: '资料检索超时', LLM_API_KEY: '接口密钥', CONTEXT_TURNS: '对话轮数', IDEMPOTENCY_KEY_TTL: '操作编号有效期', ERP_GATEWAY: '业务系统接入方式' }
const GROUP_LABELS = { model: '智能服务', security: '安全', chat: '对话', write: '操作', erp: '业务系统' }
const configLabel = (v) => CONFIG_LABELS[v] || v
const groupLabel = (v) => GROUP_LABELS[v] || v

onMounted(refreshAll)
</script>

<template>
  <div class="page">
    <PageHead title="运行时配置与敏感词" description="在这里调整系统运行参数。密码、密钥等敏感信息只显示掩码，无法查看或修改；敏感词按设定方式处理。" />

    <StateBlock v-if="actionError" :error="actionError" style="margin-bottom: 16px" />
    <p v-if="notice" class="tag tag--ok" role="status" style="margin-bottom: 16px">{{ notice }}</p>

    <div class="page__grid">
      <section class="panel">
        <div class="panel__head"><div class="panel__title"><h2>运行时配置</h2></div><span class="small muted">{{ runtime.data.value?.total || 0 }} 项</span></div>
        <div class="panel__body--flush">
          <table class="ledger-table">
            <thead><tr><th scope="col">配置项</th><th scope="col">分组</th><th scope="col">值</th><th scope="col">说明</th><th scope="col">操作</th></tr></thead>
            <tbody>
              <tr v-for="r in runtime.data.value?.items || []" :key="r.cfg_key">
                <td>{{ configLabel(r.cfg_key) }}</td>
                <td>{{ groupLabel(r.cfg_group) }}</td>
                <td class="mono">
                  <template v-if="editing === r.cfg_key"><input v-model="editValue" class="input mono" :aria-label="`编辑 ${r.cfg_key}`" /></template>
                  <template v-else>{{ r.cfg_value }}</template>
                </td>
                <td class="small muted">{{ r.remark }}</td>
                <td>
                  <button v-if="editing === r.cfg_key" type="button" class="btn btn--sm" @click="save(r.cfg_key)">保存</button>
                  <button v-else type="button" class="btn btn--quiet btn--sm" :disabled="Boolean(r.is_sensitive)" @click="startEdit(r)">{{ r.is_sensitive ? '不可编辑' : '编辑' }}</button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section class="panel">
        <div class="panel__head"><div class="panel__title"><h2>敏感词</h2></div></div>
        <div class="panel__body--flush"><DataTable :rows="words.data.value?.items || []" /></div>
        <div class="panel__body">
          <p class="receipt__label">新增敏感词</p>
          <div class="form-grid">
            <div class="field"><label for="sw-word">敏感词</label><input id="sw-word" v-model="newWord.word" class="input" name="word" autocomplete="off" placeholder="例如 全部仓库…" /></div>
            <div class="field"><label for="sw-action">处理方式</label>
              <select id="sw-action" v-model="newWord.action" class="select" name="action">
                <option value="block">拦截</option><option value="audit">仅留痕</option>
              </select>
            </div>
          </div>
          <button type="button" class="btn btn--sm" style="margin-top: 8px" @click="addWord">新增</button>
          <div class="inline-row" style="margin-top: 12px">
            <button v-for="w in words.data.value?.items || []" :key="w.id" type="button" class="prompt-chip" @click="removeWord(w.id)">删除 #{{ w.id }}</button>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>
