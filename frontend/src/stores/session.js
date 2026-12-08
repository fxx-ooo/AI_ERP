import { defineStore } from 'pinia'
import { authApi, metaApi, getToken, getUser, setSession, clearSession } from '@/api/http.js'

export const useSessionStore = defineStore('session', {
  state: () => ({
    token: getToken(),
    user: getUser(),
    menus: [],
    perm_codes: [],
    health: null,
    ready: false,
  }),
  getters: {
    isLoggedIn: (s) => Boolean(s.token && s.user),
    isAdmin: (s) => (s.user?.roles || []).includes('admin'),
    displayName: (s) => s.user?.real_name || s.user?.username || '未登录',
  },
  actions: {
    hasPerm(code) {
      if (!code) return true
      return this.perm_codes.includes(code)
    },
    applySession(data) {
      setSession(data.access_token, data.user)
      this.token = data.access_token
      this.user = data.user
    },
    async login(form) {
      this.applySession(await authApi.login(form))
      await this.bootstrap()
    },
    async enterDemo(username) {
      this.applySession(await authApi.demoLogin({ username }))
      await this.bootstrap()
    },
    async logout() {
      try { await authApi.logout() } catch { /* 登出失败也要清本地会话 */ }
      clearSession()
      this.$reset()
    },
    async bootstrap() {
      if (!this.isLoggedIn) { this.ready = true; return }
      const [me, menu, health] = await Promise.allSettled([authApi.me(), metaApi.menu(), metaApi.health()])
      if (me.status === 'fulfilled' && me.value?.user) {
        this.user = me.value.user
        localStorage.setItem('ai_erp_user', JSON.stringify(me.value.user))
      }
      if (menu.status === 'fulfilled' && menu.value) {
        this.menus = menu.value.menus || []
        this.perm_codes = menu.value.perm_codes || []
      }
      if (health.status === 'fulfilled') this.health = health.value
      this.ready = true
    },
  },
})
