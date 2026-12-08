<script setup>
import { computed, ref } from 'vue'
import { ERROR_HINTS } from '@/api/http.js'

const props = defineProps({
  error: { type: Object, default: null },
  empty: { type: Boolean, default: false },
  emptyTitle: { type: String, default: '未查询到数据' },
  emptyHint: { type: String, default: '调整筛选条件后重新查询，系统不会编造记录填充空结果。' },
  actionLabel: { type: String, default: '' },
})
const emit = defineEmits(['action'])
const expanded = ref(false)

const kind = computed(() => {
  if (!props.error) return props.empty ? 'empty' : 'none'
  if ([4003, 7001].includes(props.error.code)) return 'service'
  return 'error'
})
const hint = computed(() => props.error?.hint || ERROR_HINTS[props.error?.code] || '请稍后重试。')
</script>

<template>
  <div v-if="kind !== 'none'" class="state-block" :class="{ 'state-block--error': kind === 'error', 'state-block--service': kind === 'service' }" role="status" aria-live="polite">
    <template v-if="kind === 'empty'">
      <p class="state-block__title">{{ emptyTitle }}</p>
      <p class="small muted">{{ emptyHint }}</p>
      <button v-if="actionLabel" type="button" class="btn btn--ghost btn--sm" @click="emit('action')">{{ actionLabel }}</button>
    </template>
    <template v-else>
      <p class="state-block__title">{{ error?.message || '请求未完成' }}</p>
      <p class="small muted">{{ hint }}</p>
      <button type="button" class="btn btn--quiet btn--sm" @click="expanded = !expanded">
        {{ expanded ? '收起处理详情' : '查看处理详情' }}
      </button>
      <div v-if="expanded" class="small">
        <span class="tag">状态 {{ error?.code }}</span>
        <span class="trace">记录编号：{{ error?.trace_id || '—' }}</span>
      </div>
      <button v-if="actionLabel" type="button" class="btn btn--ghost btn--sm" @click="emit('action')">{{ actionLabel }}</button>
    </template>
  </div>
</template>
