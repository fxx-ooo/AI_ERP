<script setup>
import { computed } from 'vue'

const props = defineProps({
  columns: { type: Array, default: () => [] },
  rows: { type: Array, default: () => [] },
  jumps: { type: Array, default: () => [] },
  caption: { type: String, default: '' },
})

const FIELD_LABELS = {
  user_id: '账号编号', username: '登录账号', real_name: '姓名', roles: '角色', status: '状态',
  perm_code: '权限项', perm_name: '权限名称', domain: '业务域', business_type: '业务类型',
  scope_dept_code: '组织', scope_wh_code: '仓库', scope_emp_code: '业务员',
  combine_rule: '组合方式', source: '来源',
  doc_id: '文档编号', title: '标题', doc_type: '文档类型', file_name: '文件名', file_size: '文件大小',
  cur_version: '当前版本', chunk_count: '分段数', index_status: '索引状态', perm_domain: '可见范围',
  created_at: '创建时间', updated_at: '更新时间',
  tool_name: '能力标识', tool_name_cn: '能力名称', tool_category: '类型', require_confirm: '需二次确认', phase: '阶段',
  material_code: '物料编码', material_name: '物料名称', warehouse_code: '仓库编码', warehouse_name: '仓库名称',
  bill_no: '单据号', order_no: '单据号', bill_status: '单据状态', qty: '数量', amount: '金额',
  stock_amount: '库存金额', stock_qty: '库存数量', last_out_date: '最后出库日期', supplier_name: '供应商',
  event_type: '事件', action: '动作', result: '结果', response_ms: '耗时', request_summary: '请求摘要',
  trace_id: '流水号', perm_layer: '触发环节',
  task_id: '任务编号', processed: '已处理', total: '总数', percent: '进度', message: '说明', errors: '错误',
  cfg_key: '配置项', cfg_group: '分组', cfg_value: '值', remark: '说明', is_sensitive: '敏感项',
  word: '敏感词', category: '分类', code: '编号', name: '名称', seq: '序号', expect: '预期', score: '相关度',
  req_no: '操作编号', idem_key: '操作编号', confirm_expire_at: '确认截止', erp_bill_no: '单据号',
  index_slot: '索引', switch_allowed: '可切换', lag: '待补写',
  query_hit_rate: '查询命中率', chunk_hit_rate: '内容命中率', query_keys: '查询缓存数', chunk_keys: '内容缓存数',
  embedding_model: '内容模型', collection_name: '内容集合', watermark: '同步位置', last_synced_at: '最后同步时间',
  pending_count: '待同步条数', is_active: '使用中', last_switch_at: '最后切换时间', id: '序号',
}
const VALUE_LABELS = {
  purchase: '采购', inventory: '库存', production: '生产', sales: '销售', all: '全部',
  indexed: '已入索引', stale: '待重建', indexing: '处理中', pending: '等待中',
  success: '成功', deny: '拒绝', block: '拦截', audit: '留痕', read: '查阅', write: '写入',
  true: '是', false: '否',
}
const defs = computed(() => {
  const label = (field) => FIELD_LABELS[field] || field
  if (props.columns?.length) return props.columns.map((c) => ({ ...c, label: label(c.field) }))
  const first = props.rows[0] || {}
  return Object.keys(first).map((field) => ({ field, label: label(field), type: 'string' }))
})

const jumpByRow = computed(() => {
  const map = new Map()
  for (const j of props.jumps) {
    if (!j.bill_no) continue
    if (!map.has(j.bill_no)) map.set(j.bill_no, j)
  }
  return map
})

function jumpFor(row) {
  for (const key of ['order_no', 'bill_no', 'req_no', 'material_code']) {
    if (row[key] && jumpByRow.value.has(row[key])) return jumpByRow.value.get(row[key])
  }
  return props.jumps.find((j) => j.url) || null
}

function display(value) {
  if (value === null || value === undefined || value === '') return '—'
  if (typeof value === 'boolean') return value ? '是' : '否'
  if (typeof value === 'object') return JSON.stringify(value)
  return VALUE_LABELS[value] || String(value)
}
</script>

<template>
  <div class="table-scroll">
    <table class="ledger-table">
      <caption v-if="caption">{{ caption }}</caption>
      <thead>
        <tr>
          <th v-for="c in defs" :key="c.field" scope="col">{{ c.label || c.field }}<span v-if="c.unit" class="small muted"> / {{ c.unit }}</span></th>
          <th v-if="jumps.length" scope="col">单据</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="(row, i) in rows" :key="row.id ?? row.order_no ?? row.material_code ?? i">
          <td v-for="c in defs" :key="c.field" :class="{ num: c.type === 'decimal' || c.type === 'number' }">
            <span :class="{ mono: /code|no|id|date|time|_at/i.test(c.field) }">{{ display(row[c.field]) }}</span>
          </td>
          <td v-if="jumps.length">
            <router-link v-if="jumpFor(row)?.url" :to="jumpFor(row).url">查看原单</router-link>
            <span v-else class="muted small">—</span>
          </td>
        </tr>
        <tr v-if="!rows.length">
          <td :colspan="defs.length + (jumps.length ? 1 : 0)" class="muted">未查询到符合条件的记录。</td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
