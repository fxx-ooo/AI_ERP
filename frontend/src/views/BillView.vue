<script setup>
import { computed, onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import { erpApi } from '@/api/http.js'
import { useAsync } from '@/composables/useAsync.js'
import DataTable from '@/components/DataTable.vue'
import StateBlock from '@/components/StateBlock.vue'
import PageHead from '@/components/PageHead.vue'

const route = useRoute()
const bill = useAsync((type, no) => erpApi.bill(type, no), null)

const LABELS = {
  order_no: '单据编号', supplier_code: '供应商编码', supplier_name: '供应商', dept_code: '部门编码',
  buyer_code: '采购员编码', create_time: '制单时间', total_qty: '总数量', total_amount: '总金额',
  bill_status: '单据状态', require_date: '需求日期', customer_code: '客户编码', customer_name: '客户',
  delivery_date: '交付日期', product_code: '产品编码', product_name: '产品名称', plan_qty: '计划产量',
  finish_qty: '完工数量', scrap_qty: '报废数量', workshop_name: '车间', plan_end_date: '计划完工日',
  line_no: '行号', material_code: '物料编码', order_qty: '订单数量', unit_price: '单价',
  received_qty: '已收数量', unreceived_qty: '未收数量', picked_qty: '领用数量', delivered_qty: '已交数量',
  unit: '单位', qty: '数量',
}

const title = computed(() => {
  const map = { po: '采购订单', so: '销售订单', wo: '生产工单', in: '入库单' }
  return map[route.params.billType] || route.params.billType
})

const mainEntries = computed(() => Object.entries(bill.data.value?.main || {}).map(([k, v]) => [LABELS[k] || k, v]))

function load() { bill.run(route.params.billType, route.params.billNo) }

const BILL_LABELS = { order_no: '单据号', bill_no: '单据号', supplier_code: '供应商编码', supplier_name: '供应商', warehouse_code: '仓库编码', warehouse_name: '仓库', department_code: '部门编码', employee_code: '业务员编码', bill_date: '单据日期', bill_status: '单据状态', total_qty: '总数量', total_amount: '总金额', remark: '备注', created_at: '创建时间' }
const billLabel = (v) => BILL_LABELS[v] || v

onMounted(load)
watch(() => [route.params.billType, route.params.billNo], load)
</script>

<template>
  <div class="page">
    <PageHead :title="`${title} · ${route.params.billNo}`" description="查看单据主表与明细，系统按账号权限自动过滤可查看的内容。">
      <template #actions>
        <router-link class="btn btn--quiet btn--sm" to="/chat">返回对话工作台</router-link>
      </template>
    </PageHead>

    <StateBlock v-if="bill.loading.value" empty empty-title="正在读取单据…" empty-hint="正在按单据号读取主表与明细。" />
    <StateBlock v-else-if="bill.error.value" :error="bill.error.value" action-label="重新读取" @action="load" />

    <template v-else-if="bill.data.value">
      <div class="page__grid">
        <section class="panel">
          <div class="panel__head">
            <div class="panel__title"><h2>单据主表</h2></div>
            <span class="tag tag--info mono">{{ bill.data.value.bill_no }}</span>
          </div>
          <div class="panel__body">
            <dl class="kv">
              <template v-for="[k, v] in mainEntries" :key="k">
                <dt>{{ billLabel(k) }}</dt>
                <dd :class="{ mono: /编码|编号|时间|日期|金额|数量/.test(k) }">{{ v === null || v === '' ? '—' : v }}</dd>
              </template>
            </dl>
          </div>
        </section>

        <section class="panel">
          <div class="panel__head">
            <div class="panel__title"><h2>单据明细</h2></div>
            <span class="small muted">{{ bill.data.value.details.length }} 行</span>
          </div>
          <div class="panel__body--flush">
            <DataTable :rows="bill.data.value.details" />
            <div class="table-foot">
              <span>数据时间 {{ bill.data.value.data_time }}</span>
              <span>金额与数量按字符串原样展示，不做浮点运算</span>
            </div>
          </div>
        </section>
      </div>

      <p class="small muted" style="margin-top: 16px">以上信息以系统登记内容为准，如有疑问请联系单据所属部门核对。</p>
    </template>
  </div>
</template>
