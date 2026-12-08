import { createRouter, createWebHistory } from 'vue-router'
import { useSessionStore } from '@/stores/session.js'

// 布局由 App.vue 依据 meta.bare 决定：官网/登录/兜底裸渲染，业务页套 AppShell。
// 所有业务 URL 保持不变（/chat、/tools、/mock/bill/... 等）。
const routes = [
  { path: '/', name: 'home', component: () => import('@/views/HomeView.vue'), meta: { public: true, bare: true, title: '首页' } },
  { path: '/login', name: 'login', component: () => import('@/views/LoginView.vue'), meta: { public: true, bare: true, title: '登录' } },
  { path: '/403', name: 'forbidden', component: () => import('@/views/ForbiddenView.vue'), meta: { public: true, bare: true, title: '无权限' } },
  { path: '/chat', name: 'chat', component: () => import('@/views/ChatView.vue'), meta: { title: '对话工作台', perm: 'menu:chat' } },
  { path: '/tools', name: 'tools', component: () => import('@/views/ToolsView.vue'), meta: { title: '业务能力', perm: 'menu:tools' } },
  { path: '/write', name: 'write', component: () => import('@/views/WriteView.vue'), meta: { title: '写操作中心', perm: 'menu:write' } },
  { path: '/kb', name: 'kb', component: () => import('@/views/KbView.vue'), meta: { title: '知识库管理', perm: 'menu:kb' } },
  { path: '/mock/bill/:billType/:billNo', name: 'bill', component: () => import('@/views/BillView.vue'), meta: { title: '单据详情' } },
  { path: '/admin/users', name: 'admin-users', component: () => import('@/views/AdminUsersView.vue'), meta: { title: '用户与角色', perm: 'menu:admin' } },
  { path: '/admin/scopes', name: 'admin-scopes', component: () => import('@/views/AdminScopesView.vue'), meta: { title: '数据权限', perm: 'menu:admin' } },
  { path: '/audit', name: 'audit', component: () => import('@/views/AuditView.vue'), meta: { title: '审计日志', perm: 'menu:audit' } },
  { path: '/ops', name: 'ops', component: () => import('@/views/OpsView.vue'), meta: { title: '数据维护', perm: 'menu:ops' } },
  { path: '/config', name: 'config', component: () => import('@/views/ConfigView.vue'), meta: { title: '系统配置', perm: 'menu:ops' } },
  { path: '/demo', name: 'demo', component: () => import('@/views/DemoView.vue'), meta: { title: '操作指引', perm: 'menu:chat' } },
  { path: '/profile/password', name: 'password', component: () => import('@/views/PasswordView.vue'), meta: { title: '修改密码' } },
  { path: '/:pathMatch(.*)*', name: 'not-found', component: () => import('@/views/NotFoundView.vue'), meta: { public: true, bare: true, title: '页面不存在' } },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior: () => ({ top: 0 }),
})

router.beforeEach(async (to) => {
  const store = useSessionStore()
  if (!store.isLoggedIn && !to.meta.public) return { path: '/login', query: { redirect: to.fullPath } }
  if (store.isLoggedIn && !store.ready) {
    try { await store.bootstrap() } catch { /* bootstrap 内部已用 allSettled */ }
  }
  if (to.meta.perm && !store.hasPerm(to.meta.perm)) return { path: '/403', query: { from: to.fullPath } }
  if (to.name === 'login' && store.isLoggedIn) return { path: '/chat' }
  document.title = `${to.meta.title || '工作台'} · 宏智制造 ERP`
  return true
})

export default router
