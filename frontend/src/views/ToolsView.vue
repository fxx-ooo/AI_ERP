<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { toolsApi, queryApi, ApiError } from '@/api/http.js'
import { useAsync } from '@/composables/useAsync.js'
import DataTable from '@/components/DataTable.vue'
import StateBlock from '@/components/StateBlock.vue'
import PageHead from '@/components/PageHead.vue'

const filters = ref({ domain: '', category: '' })
const tools = useAsync(() => toolsApi.list({ ...filters.value, page: 1, page_size: 100 }), { items: [] })
const selected = ref(null)
const schema = ref(null)
const result = ref(null)
const validateInput = ref(JSON.stringify({ material_code: 'M001', page: 1, scope_wh_code: 'ALL' }, null, 2))
const validateOut = ref(null)
const actionError = ref(null)
const busy = ref(false)

const rows = computed(() => (tools.data.value?.items || []).map((t) => ({
  tool_name: t.tool_name, tool_name_cn: t.tool_name_cn, domain: t.domain,
  tool_category: t.tool_category, perm_code: t.perm_code, require_confirm: t.require_confirm ? '是' : '否',
  phase: t.phase, status: t.status,
})))

async function select(row) {
  selected.value = (tools.data.value?.items || []).find((t) => t.tool_name === row.tool_name) || null
  actionError.value = null
  result.value = null
  try { schema.value = await toolsApi.schema(selected.value.tool_name) } catch { schema.value = null }
}

async function executeQuery() {
  if (!selected.value || selected.value.tool_category !== 'read') return
  busy.value = true
  actionError.value = null
  try { result.value = await queryApi.execute(selected.value.tool_name, { page: 1 }) }
  catch (e) { actionError.value = e instanceof ApiError ? e : new ApiError({ code: 7001, message: '查询失败' }) }
  finally { busy.value = false }
}

async function validate() {
  if (!selected.value) return
  busy.value = true
  actionError.value = null
  try {
    const params = JSON.parse(validateInput.value)
    validateOut.value = await toolsApi.validate(selected.value.tool_name, params)
  } catch (e) {
    actionError.value = e instanceof ApiError ? e : new ApiError({ code: 3001, message: '参数不是合法 JSON，请检查后重试' })
  } finally { busy.value = false }
}

onMounted(() => tools.run())
watch(filters, () => tools.run(), { deep: true })
</script>

<template>
  <div class="page">
    <PageHead title="业务能力与参数核对" description="这里列出了系统可用的查询与操作能力，以及每项能力的使用条件。系统会按账号权限自动过滤可查看的数据。" />

    <StateBlock v-if="actionError" :error="actionError" style="margin-bottom: 16px" />

    <div class="page__grid" style="grid-template-columns: minmax(0, 1.5fr) minmax(0, 1fr)">
      <section class="panel">
        <div class="panel__head">
          <div class="panel__title"><h2>可用能力</h2></div>
          <div class="inline-row">
            <select v-model="filters.domain" class="select" style="width: 140px" aria-label="按业务域筛选">
              <option value="">全部业务域</option><option value="purchase">purchase</option>
              <option value="inventory">inventory</option><option value="production">production</option><option value="sales">sales</option>
            </select>
            <select v-model="filters.category" class="select" style="width: 120px" aria-label="按类型筛选">
              <option value="">全部类型</option><option value="read">只读</option><option value="write">写操作</option>
            </select>
          </div>
        </div>
        <div class="panel__body--flush">
          <DataTable :rows="rows" caption="使用下方「快速选择」按钮选中能力并查看参数要求。" />
          <div class="panel__body">
            <p class="receipt__label">快速选择</p>
            <div class="inline-row">
              <button v-for="t in (tools.data.value?.items || []).slice(0, 8)" :key="t.tool_name" type="button" class="prompt-chip" @click="select(t)">{{ t.tool_name }}</button>
            </div>
          </div>
          <div class="table-foot"><span>共 {{ tools.data.value?.total || 0 }} 项能力</span><span>参数以系统实际要求为准</span></div>
        </div>
      </section>

      <div class="page__stack">
        <section class="panel">
          <div class="panel__head"><div class="panel__title"><h2>参数说明</h2></div></div>
          <div class="panel__body">
            <template v-if="selected">
              <dl class="kv">
                <dt>能力标识</dt><dd class="mono">{{ selected.tool_name }}</dd>
                <dt>中文名</dt><dd>{{ selected.tool_name_cn }}</dd>
                <dt>类别</dt><dd>{{ selected.tool_category }}</dd>
                <dt>所需权限</dt><dd>需具备对应功能的访问权限</dd>
              </dl>
              <details class="small" style="margin-top: 12px"><summary style="cursor: pointer">查看参数详情</summary><pre class="mono small" style="white-space: pre-wrap; margin-top: 8px">{{ JSON.stringify(schema?.schema || {}, null, 2) }}</pre></details>
              <button v-if="selected.tool_category === 'read'" type="button" class="btn btn--sm" style="margin-top: 8px" :disabled="busy" @click="executeQuery">执行只读查询</button>
              <div v-if="result" style="margin-top: 12px">
                <DataTable :columns="result.columns" :rows="result.rows" :jumps="result.jumps" />
              </div>
            </template>
            <StateBlock v-else empty empty-title="未选择工具" empty-hint="点击上方快速选择中的一个工具名。" />
          </div>
        </section>

        <section class="panel">
          <div class="panel__head"><div class="panel__title"><h2>权限范围验证</h2></div></div>
          <div class="panel__body">
            <p class="small muted">超出权限的筛选条件会被系统忽略，可查看的数据范围不会因此改变。</p>
            <label for="validate-input" class="small" style="display: block; margin-top: 8px">参数 JSON</label>
            <textarea id="validate-input" v-model="validateInput" class="textarea mono" rows="5" name="params"></textarea>
            <button type="button" class="btn btn--sm" style="margin-top: 8px" :disabled="busy || !selected" @click="validate">校验参数</button>
            <div v-if="validateOut" style="margin-top: 12px">
              <p class="small">已忽略：<span class="tag tag--stop mono">{{ validateOut.dropped_params.length || '无' }} 项</span></p>
              <p class="small">生效参数：<span class="mono">{{ JSON.stringify(validateOut.effective_params) }}</span></p>
            </div>
          </div>
        </section>
      </div>
    </div>
  </div>
</template>
