<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useSessionStore } from '@/stores/session.js'

const route = useRoute()
const router = useRouter()
const store = useSessionStore()

// 左侧导航按业务模块分组常驻，不再依赖顶栏弹出层
const GROUPS = [
  { label: '日常工作', codes: ['chat', 'tools', 'write', 'kb', 'demo'] },
  { label: '系统管理', codes: ['admin_users', 'admin_scopes', 'audit'] },
  { label: '系统维护', codes: ['ops', 'config'] },
]
const linksFor = (codes) => store.menus.filter((m) => codes.includes(m.code))

const healthText = computed(() => {
  const h = store.health
  if (!h) return '正在检查系统状态…'
  return h.status === 'ok' ? '服务正常' : '服务降级'
})

async function logout() {
  await store.logout()
  router.replace('/login')
}
</script>

<template>
  <div class="shell">
    <aside class="rail" aria-label="主导航">
      <div class="rail__brand">
        <span class="rail__mark" aria-hidden="true">ERP</span>
        <div class="min-w-0">
          <div class="rail__name">宏智制造</div>
          <div class="rail__sub">业务工作台</div>
        </div>
      </div>

      <nav class="rail__nav">
        <section v-for="group in GROUPS" :key="group.label" class="rail__section">
          <p class="rail__group">{{ group.label }}</p>
          <router-link
            v-for="item in linksFor(group.codes)"
            :key="item.path"
            class="rail__link"
            :class="{ 'is-active': route.path === item.path }"
            :to="item.path"
            :aria-current="route.path === item.path ? 'page' : undefined"
          >
            <span class="truncate">{{ item.name }}</span>
          </router-link>
        </section>

        <section class="rail__section">
          <p class="rail__group">账号</p>
          <router-link class="rail__link" :class="{ 'is-active': route.path === '/profile/password' }" to="/profile/password">
            <span class="truncate">修改密码</span>
          </router-link>
        </section>
      </nav>

      <div class="rail__foot">
        <div class="small">按角色显示可用功能</div>
      </div>
    </aside>

    <div class="shell__main">
      <header class="topbar">
        <div class="topbar__left">
          <strong>{{ route.meta.title || '工作台' }}</strong>
        </div>
        <div class="topbar__right">
          <span class="small muted">{{ healthText }}</span>
          <span class="topbar__user">{{ store.displayName }}</span>
          <span class="tag">{{ store.user?.roles?.[0] || '—' }}</span>
          <button type="button" class="btn btn--quiet btn--sm" @click="logout">退出登录</button>
        </div>
      </header>

      <main id="main" class="shell__content" tabindex="-1">
        <slot />
      </main>
    </div>
  </div>
</template>
