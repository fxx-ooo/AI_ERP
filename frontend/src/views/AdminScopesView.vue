<script setup>
import { computed, onMounted, ref } from 'vue'
import { adminApi, erpApi, ApiError } from '@/api/http.js'
import { useAsync } from '@/composables/useAsync.js'
import DataTable from '@/components/DataTable.vue'
import StateBlock from '@/components/StateBlock.vue'
import PageHead from '@/components/PageHead.vue'
import { confirmAction } from '@/composables/notify.js'

const scopes = useAsync(() => adminApi.scopes({ page: 1, page_size: 50 }), { items: [] })
const departments = useAsync(() => erpApi.dict('departments'), [])
const warehouses = useAsync(() => erpApi.dict('warehouses'), [])
const employees = useAsync(() => erpApi.dict('employees'), [])

const form = ref({ user_id: 5, business_type: 'purchase', scope_dept_code: 'D07', scope_wh_code: '', scope_emp_code: 'E005' })
const actionError = ref(null)
const notice = ref('')
const busy = ref(false)

const rows = computed(() => (scopes.data.value?.items || []).map((s) => ({
  id: s.id, user_id: s.user_id, business_type: s.business_type,
  scope_dept_code: s.scope_dept_code || '不限', scope_wh_code: s.scope_wh_code || '不限',
  scope_emp_code: s.scope_emp_code || '不限', combine_rule: s.combine_rule === 'intersect' ? '取交集' : s.combine_rule,
  business_type: { purchase: '采购', inventory: '库存', production: '生产', sales: '销售', all: '全部' }[s.business_type] || s.business_type,
  source: s.source, status: s.status,
})))

async function create() {
  busy.value = true
  actionError.value = null
  notice.value = ''
  try {
    const payload = { ...form.value }
    for (const k of ['scope_dept_code', 'scope_wh_code', 'scope_emp_code']) if (!payload[k]) payload[k] = null
    await adminApi.createScope(payload)
    await scopes.run()
    notice.value = '范围已保存：多个维度取交集，留空的维度不限制。'
  } catch (e) {
    actionError.value = e instanceof ApiError ? e : new ApiError({ code: 7001, message: '保存失败' })
  } finally { busy.value = false }
}

async function remove(id) {
  if (!(await confirmAction('撤销该条数据权限配置？撤销后该用户的数据范围恢复为后端默认注入。', '撤销数据权限配置'))) return
  busy.value = true
  try { await adminApi.removeScope(id); await scopes.run() }
  catch (e) { actionError.value = e instanceof ApiError ? e : new ApiError({ code: 7001, message: '撤销失败' }) }
  finally { busy.value = false }
}

onMounted(() => { scopes.run(); departments.run(); warehouses.run(); employees.run() })
</script>

<template>
  <div class="page">
    <PageHead title="数据权限配置" description="按组织、仓库、业务员三个维度划定可查看范围，留空的维度表示不限制。管理员在此配置，业务查询时系统自动套用。">
      <template #actions><span class="tag tag--info">多维度取交集</span></template>
    </PageHead>

    <StateBlock v-if="actionError" :error="actionError" style="margin-bottom: 16px" />
    <p v-if="notice" class="tag tag--ok" role="status" style="margin-bottom: 16px">{{ notice }}</p>

    <div class="page__grid" style="grid-template-columns: minmax(0, 1.3fr) minmax(0, 1fr)">
      <section class="panel">
        <div class="panel__head"><div class="panel__title"><h2>已配置范围</h2></div><span class="small muted">{{ scopes.data.value?.total || 0 }} 条</span></div>
        <div class="panel__body--flush">
          <DataTable :rows="rows" />
          <div class="panel__body">
            <p class="receipt__label">撤销配置</p>
            <div class="inline-row">
              <button v-for="s in scopes.data.value?.items || []" :key="s.id" type="button" class="prompt-chip" @click="remove(s.id)">撤销 #{{ s.id }}</button>
            </div>
          </div>
        </div>
      </section>

      <section class="panel">
        <div class="panel__head"><div class="panel__title"><h2>新增范围</h2></div></div>
        <div class="panel__body">
          <div class="form-grid">
            <div class="field"><label for="scope-user">用户</label><input id="scope-user" v-model.number="form.user_id" class="input" type="number" name="user_id" inputmode="numeric" /></div>
            <div class="field"><label for="scope-biz">业务类型</label>
              <select id="scope-biz" v-model="form.business_type" class="select" name="business_type">
                <option value="purchase">采购</option><option value="inventory">库存</option>
                <option value="production">生产</option><option value="sales">销售</option><option value="all">全部业务</option>
              </select>
            </div>
            <div class="field"><label for="scope-dept">组织维度</label>
              <select id="scope-dept" v-model="form.scope_dept_code" class="select" name="scope_dept_code">
                <option value="">不限制</option>
                <option v-for="d in departments.data.value || []" :key="d.code" :value="d.code">{{ d.code }} {{ d.name }}</option>
              </select>
            </div>
            <div class="field"><label for="scope-wh">仓库维度</label>
              <select id="scope-wh" v-model="form.scope_wh_code" class="select" name="scope_wh_code">
                <option value="">不限制</option>
                <option v-for="w in warehouses.data.value || []" :key="w.code" :value="w.code">{{ w.code }} {{ w.name }}</option>
              </select>
            </div>
            <div class="field"><label for="scope-emp">业务员维度</label>
              <select id="scope-emp" v-model="form.scope_emp_code" class="select" name="scope_emp_code">
                <option value="">不限制</option>
                <option v-for="e in employees.data.value || []" :key="e.code" :value="e.code">{{ e.code }} {{ e.name }}</option>
              </select>
            </div>
          </div>
          <button type="button" class="btn" style="margin-top: 16px" :disabled="busy" @click="create">保存范围</button>
          <p class="small muted" style="margin-top: 12px">选项来自系统基础数据。</p>
        </div>
      </section>
    </div>
  </div>
</template>
