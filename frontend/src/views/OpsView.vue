<script setup>
import { computed, onMounted, ref } from 'vue'
import { opsApi, ApiError } from '@/api/http.js'
import { useAsync } from '@/composables/useAsync.js'
import DataTable from '@/components/DataTable.vue'
import StateBlock from '@/components/StateBlock.vue'
import StatusPill from '@/components/StatusPill.vue'
import PageHead from '@/components/PageHead.vue'
import { confirmAction } from '@/composables/notify.js'

const watermarks = useAsync(() => opsApi.watermarks({ page: 1, page_size: 50 }), { items: [] })
const cache = useAsync(() => opsApi.cacheStats(), null)
const actionError = ref(null)
const notice = ref('')
const busy = ref(false)

async function action(fn, text) {
  busy.value = true
  actionError.value = null
  notice.value = ''
  try { await fn(); notice.value = text }
  catch (e) { actionError.value = e instanceof ApiError ? e : new ApiError({ code: 7001, message: '操作失败' }) }
  finally { busy.value = false }
}

const switchSlot = (domain) => action(() => opsApi.switch({ domain, target_slot: 'B' }), `${domainLabel(domain)} 索引已切换。`)
const rebuild = (domain) => action(() => opsApi.rebuild({ domain, index_slot: 'B' }), `${domainLabel(domain)} 索引重建任务已创建。`)
const clearCache = async () => {
  if (!(await confirmAction('按前缀清理缓存？此操作会影响命中率统计。', '清理缓存'))) return
  await action(() => opsApi.clearCache({ prefix: 'emb' }), '缓存已清理。')
}

const DOMAIN_LABELS = {
  purchase: '采购', inventory: '库存', stock: '库存', production: '生产',
  workorder: '生产', sales: '销售', sale: '销售', finance: '财务', hr: '人事',
}
const domainLabel = (v) => DOMAIN_LABELS[v] || v

// 域清单从真实水位数据派生（去重），不再硬编码，避免真实库域名与前端写死值错位
const domains = computed(() => [...new Set((watermarks.data.value?.items || []).map((w) => w.domain))])

onMounted(() => { watermarks.run(); cache.run() })
</script>

<template>
  <div class="page">
    <PageHead title="向量索引与缓存运维" description="查看各业务域索引的最新状态与切换条件，未同步完成时不能切换；同时展示查询与内容的缓存使用情况。">
      <template #actions><button type="button" class="btn btn--quiet btn--sm" :disabled="busy" @click="clearCache">清理缓存</button></template>
    </PageHead>

    <StateBlock v-if="actionError" :error="actionError" style="margin-bottom: 16px" />
    <p v-if="notice" class="tag tag--ok" role="status" style="margin-bottom: 16px">{{ notice }}</p>

    <div class="page__grid" style="grid-template-columns: minmax(0, 1.6fr) minmax(0, 1fr)">
      <section class="panel">
        <div class="panel__head"><div class="panel__title"><h2>索引状态</h2></div><span class="small muted">{{ watermarks.data.value?.total || 0 }} 行</span></div>
        <div class="panel__body--flush">
          <DataTable :rows="watermarks.data.value?.items || []" />
          <div class="panel__body">
            <p class="receipt__label">切换与重建</p>
            <div class="inline-row">
              <button v-for="d in domains" :key="d" type="button" class="btn btn--quiet btn--sm" :disabled="busy" @click="switchSlot(d)">切换{{ domainLabel(d) }}索引</button>
            </div>
            <p class="small muted" style="margin-top: 8px">B 槽待同步条数 &gt; 0 时切换会被门禁拦截；先重建追平再切换。</p>
            <div class="inline-row" style="margin-top: 8px">
              <button v-for="d in domains" :key="'r' + d" type="button" class="prompt-chip" @click="rebuild(d)">重建{{ domainLabel(d) }}索引</button>
            </div>
          </div>
        </div>
      </section>

      <section class="panel">
        <div class="panel__head"><div class="panel__title"><h2>缓存统计</h2></div><StatusPill value="ok" /></div>
        <div class="panel__body">
          <dl class="kv">
            <dt>查询命中率</dt><dd class="mono">{{ cache.data.value ? (cache.data.value.query_hit_rate * 100).toFixed(1) + '%' : '—' }}</dd>
            <dt>内容命中率</dt><dd class="mono">{{ cache.data.value ? (cache.data.value.chunk_hit_rate * 100).toFixed(1) + '%' : '—' }}</dd>
            <dt>查询缓存数</dt><dd class="mono">{{ cache.data.value?.query_keys ?? '—' }}</dd>
            <dt>内容缓存数</dt><dd class="mono">{{ cache.data.value?.chunk_keys ?? '—' }}</dd>
          </dl>
          <p class="small muted" style="margin-top: 12px">命中率达到 80% 说明缓存使用良好；更多能力会在后续版本中提供。</p>
        </div>
      </section>
    </div>
  </div>
</template>
