<script setup>
import { onMounted, ref } from 'vue'
import { metaApi } from '@/api/http.js'
import { useAsync } from '@/composables/useAsync.js'
import StateBlock from '@/components/StateBlock.vue'
import PageHead from '@/components/PageHead.vue'
import StatusPill from '@/components/StatusPill.vue'

const script = useAsync(() => metaApi.demoScript(), { steps: [] })
const health = useAsync(() => metaApi.health(), null)
const done = ref(new Set([1, 9]))

function toggle(seq) {
  const next = new Set(done.value)
  if (next.has(seq)) next.delete(seq); else next.add(seq)
  done.value = next
}

function question(step) {
  return step.title.replace(/^提问：|^追问：/, '').trim()
}

const COMPONENT_LABELS = { database: '业务数据库', embedding: '内容索引', llm: '智能服务', cache: '缓存服务' }
const componentLabel = (v) => COMPONENT_LABELS[v] || v

onMounted(() => { script.run(); health.run() })
</script>

<template>
  <div class="page">
    <PageHead title="9 步操作指引" description="按 9 个步骤体验完整业务流程，每步都可以跳转到对应页面实际操作。" />

    <StateBlock v-if="script.error.value" :error="script.error.value" action-label="重新加载" @action="script.run" />

    <div class="page__grid" style="grid-template-columns: minmax(0, 1.6fr) minmax(0, 1fr)">
      <section class="panel">
        <div class="panel__head"><div class="panel__title"><h2>操作步骤</h2></div><span class="small muted">已完成 {{ done.size }} / {{ script.data.value?.steps?.length || 9 }}</span></div>
        <div class="panel__body">
          <article v-for="s in script.data.value?.steps || []" :key="s.seq" class="script-step">
            <div class="script-step__no">{{ String(s.seq).padStart(2, '0') }}</div>
            <div class="min-w-0">
              <div class="spread">
                <h3>{{ s.title }}</h3>
                <label class="inline-row small" style="cursor: pointer">
                  <input type="checkbox" name="reproduced" :checked="done.has(s.seq)" :aria-label="`标记第 ${s.seq} 步已复现`" @change="toggle(s.seq)" /> 已复现
                </label>
              </div>
              <p class="small muted">说明：{{ s.expect }}</p>
              <div class="inline-row" style="margin-top: 8px">
                <router-link v-if="s.seq >= 2 && s.seq <= 8 && !s.title.startsWith('点击')" class="btn btn--quiet btn--sm" :to="{ path: '/chat', query: { q: question(s) } }">在对话页操作</router-link>
                <router-link v-if="s.seq === 5" class="btn btn--quiet btn--sm" to="/mock/bill/po/PO2026-0001">查看单据</router-link>
                <router-link v-if="s.seq === 9" class="btn btn--quiet btn--sm" to="/audit">查看操作记录</router-link>
              </div>
            </div>
          </article>
        </div>
      </section>

      <div class="page__stack">
        <section class="panel">
          <div class="panel__head"><div class="panel__title"><h2>系统状态</h2></div><StatusPill :value="health.data.value?.status || 'pending'" /></div>
          <div class="panel__body">
            <dl class="kv">
              <template v-for="(v, k) in health.data.value?.components || {}" :key="k">
                <dt>{{ componentLabel(k) }}</dt><dd><StatusPill :value="v" /></dd>
              </template>
            </dl>
            <p class="small muted" style="margin-top: 8px">系统状态检查不会暴露任何连接信息或密码。</p>
          </div>
        </section>

        <section class="panel">
          <div class="panel__head"><div class="panel__title"><h2>使用须知</h2></div></div>
          <div class="panel__body">
            <ul class="small muted">
              <li>查询结果以系统登记内容为准，未查询到时不填充推测数值。</li>
              <li>尝试查看权限外的数据不会扩大可见范围；数据源不可用时明确提示，不会编造数据。</li>
              <li>写操作必须二次确认后才进入审批与执行；撤销生成反向冲销单，不物理删除。</li>
            </ul>
          </div>
        </section>
      </div>
    </div>
  </div>
</template>
