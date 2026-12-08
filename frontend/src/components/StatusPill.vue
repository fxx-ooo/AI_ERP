<script setup>
import { computed } from 'vue'

const props = defineProps({ value: { type: [String, Number, Boolean, null], default: '' } })

const LABELS = {
  preview: '待确认', confirmed: '已确认', pending_approval: '待审批', approved: '已批准',
  executing: '执行中', executed: '已执行', rejected: '已驳回', expired: '已失效',
  reversed: '已冲销', failed: '失败', indexed: '已入索引', stale: '待重建',
  indexing: '索引中', pending: '待处理', ok: '正常', degraded: '降级',
  success: '成功', deny: '拦截', 全部到货: '全部到货', 部分到货: '部分到货',
  生产中: '生产中', 已下达: '已下达', 已关闭: '已关闭', 1: '启用', 0: '停用',
}

const tone = computed(() => {
  const v = String(props.value)
  if (['executed', 'approved', 'indexed', 'success', 'ok', '已关闭', '全部到货'].includes(v)) return 'ok'
  if (['rejected', 'expired', 'failed', 'deny', 'stale', 'degraded'].includes(v)) return 'stop'
  if (['preview', 'pending_approval', 'executing', 'indexing', 'pending', '生产中', '已下达', '部分到货'].includes(v)) return 'warn'
  if (['confirmed', 'reversed'].includes(v)) return 'info'
  return ''
})

const text = computed(() => LABELS[String(props.value)] ?? String(props.value ?? '—'))
</script>

<template>
  <span class="tag" :class="tone ? `tag--${tone}` : ''">{{ text }}</span>
</template>
