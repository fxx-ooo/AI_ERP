<script setup>
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { authApi, ApiError } from '@/api/http.js'
import { useSessionStore } from '@/stores/session.js'
import StateBlock from '@/components/StateBlock.vue'

const route = useRoute()
const router = useRouter()
const store = useSessionStore()

const tab = ref('account') // account | demo
const form = ref({ username: 'chenlx', password: '', captcha: '' })
const captcha = ref({ captcha_id: '', image: '', expire_in: 300 })
const errors = ref({})
const apiError = ref(null)
const loading = ref(false)

const usernameInput = ref(null)
const passwordInput = ref(null)
const captchaInput = ref(null)

const DEMO_ACCOUNTS = [
  { name: 'chenlx', label: '管理员' },
  { name: 'liujg', label: '采购' },
  { name: 'zhouxf', label: '计划' },
]

async function refreshCaptcha() {
  try {
    captcha.value = await authApi.captcha()
  } catch (e) {
    apiError.value = e instanceof ApiError ? e : new ApiError({ code: 7001, message: '验证码加载失败' })
  }
}

function validate() {
  const next = {}
  if (!form.value.username.trim()) next.username = '请输入账号'
  if (!form.value.password) next.password = '请输入密码'
  if (!form.value.captcha.trim()) next.captcha = '请输入图中字符'
  errors.value = next
  if (next.username) usernameInput.value?.focus()
  else if (next.password) passwordInput.value?.focus()
  else if (next.captcha) captchaInput.value?.focus()
  return Object.keys(next).length === 0
}

async function submit() {
  apiError.value = null
  if (!validate()) return
  loading.value = true
  try {
    await store.login({
      username: form.value.username.trim(),
      password: form.value.password,
      captcha_id: captcha.value.captcha_id,
      captcha: form.value.captcha.trim(),
    })
    router.replace(route.query.redirect || '/chat')
  } catch (e) {
    apiError.value = e instanceof ApiError ? e : new ApiError({ code: 7001, message: '登录失败' })
    form.value.captcha = ''
    refreshCaptcha()
  } finally {
    loading.value = false
  }
}

async function enterDemo(name) {
  if (loading.value) return
  apiError.value = null
  loading.value = true
  try {
    await store.enterDemo(name)
    router.replace(route.query.redirect || '/chat')
  } catch (e) {
    apiError.value = e instanceof ApiError ? e : new ApiError({ code: 7001, message: '进入工作台失败' })
  } finally {
    loading.value = false
  }
}

function goHome() {
  router.push('/')
}

onMounted(refreshCaptcha)
</script>

<template>
  <div class="auth" id="main">
    <section class="auth__brand" aria-labelledby="auth-title">
      <div class="auth__brand-top">
        <svg class="auth__logo" viewBox="0 0 32 32" aria-hidden="true">
          <rect x="2" y="4" width="28" height="24" rx="3" fill="none" stroke="currentColor" stroke-width="2" />
          <path d="M2 11h28M9 11v17M16 11v17" fill="none" stroke="currentColor" stroke-width="1.6" opacity="0.7" />
          <circle cx="23" cy="18" r="3.2" fill="currentColor" />
        </svg>
        <div>
          <strong>宏智制造</strong>
          <small>HONGZHI ERP</small>
        </div>
      </div>

      <div class="auth__brand-copy">
        <p class="auth__eyebrow">连接成长的每一种可能</p>
        <h1 id="auth-title" class="auth__title">以专业服务，<br />陪伴每一步远行。</h1>
        <p class="auth__desc">把采购、库存、生产与销售的数据连成线索，让每个答案都能追到原单。</p>
      </div>

      <div class="auth__brand-foot">
        <div class="auth__facts">
          <div><strong>采购</strong><span>协同</span></div>
          <div><strong>库存</strong><span>追溯</span></div>
          <div><strong>生产</strong><span>洞察</span></div>
        </div>
        <p class="auth__fineprint">登录后可查看的数据范围由系统自动确定。</p>
      </div>
    </section>

    <section class="auth__panel" aria-label="登录表单">
      <div class="auth__card enter">
        <div class="auth__org">
          <span>HONGZHI ERP</span>
          <div class="auth__org-tabs" role="tablist" aria-label="登录方式">
            <button type="button" role="tab" :aria-selected="tab === 'account'" :class="{ 'is-active': tab === 'account' }" @click="tab = 'account'">员工登录</button>
            <button type="button" role="tab" :aria-selected="tab === 'demo'" :class="{ 'is-active': tab === 'demo' }" @click="tab = 'demo'">演示账号</button>
          </div>
        </div>

        <div v-if="tab === 'account'" class="auth__segment" role="tablist" aria-label="账号类型">
          <button type="button" role="tab" aria-selected="true" class="is-active">账号登录</button>
          <button type="button" role="tab" aria-selected="false" @click="tab = 'demo'">快速体验</button>
        </div>

        <template v-if="tab === 'account'">
          <h2 class="auth__title-sm">欢迎登录</h2>
          <p class="auth__sub">进入你的专属业务工作台。</p>

          <div v-if="route.query.reason === 'expired'" class="auth__notice" role="status">登录状态已失效，请重新登录。</div>
          <StateBlock v-if="apiError" :error="apiError" style="margin-top: 16px" />

          <form class="auth__form" novalidate @submit.prevent="submit">
            <div class="field">
              <label for="username">账号</label>
              <input id="username" ref="usernameInput" v-model="form.username" class="input" type="text" name="username"
                autocomplete="username" spellcheck="false" :aria-invalid="Boolean(errors.username)" :aria-describedby="errors.username ? 'username-err' : undefined" placeholder="请输入账号" />
              <span v-if="errors.username" id="username-err" class="field-error">{{ errors.username }}</span>
            </div>

            <div class="field">
              <label for="password">密码</label>
              <input id="password" ref="passwordInput" v-model="form.password" class="input" type="password" name="password"
                autocomplete="current-password" :aria-invalid="Boolean(errors.password)" :aria-describedby="errors.password ? 'password-err' : undefined" placeholder="请输入密码" />
              <span v-if="errors.password" id="password-err" class="field-error">{{ errors.password }}</span>
            </div>

            <div class="field">
              <label for="captcha">图形验证码</label>
              <div class="captcha-row">
                <input id="captcha" ref="captchaInput" v-model="form.captcha" class="input mono" type="text" name="captcha"
                  autocomplete="one-time-code" autocapitalize="characters" spellcheck="false" maxlength="4"
                  :aria-invalid="Boolean(errors.captcha)" :aria-describedby="errors.captcha ? 'captcha-err' : undefined" placeholder="图中 4 位字符" />
                <button type="button" class="captcha-btn" aria-label="点击刷新图形验证码" @click="refreshCaptcha">
                  <img class="captcha-img" :src="captcha.image" width="118" height="44" alt="图形验证码，含 4 位字符" />
                </button>
              </div>
              <span v-if="errors.captcha" id="captcha-err" class="field-error">{{ errors.captcha }}</span>
            </div>

            <button type="submit" class="btn btn--block auth__submit" :disabled="loading">{{ loading ? '正在登录…' : '登录' }}</button>
          </form>

          <div class="auth__links">
            <button type="button" class="link-btn" @click="tab = 'demo'">忘记密码 / 联系管理员重置</button>
            <button type="button" class="link-btn" @click="goHome">← 返回官网首页</button>
          </div>
        </template>

        <template v-else>
          <h2 class="auth__title-sm">快速体验</h2>
          <p class="auth__sub">选择一个账号，点击即可直接进入工作台。</p>
          <StateBlock v-if="apiError" :error="apiError" style="margin-top: 16px" />
          <div class="auth__demo-list">
            <button v-for="a in DEMO_ACCOUNTS" :key="a.name" type="button" class="auth__demo-item" :disabled="loading" @click="enterDemo(a.name)">
              <span class="auth__demo-avatar" aria-hidden="true">{{ a.label.slice(0, 1) }}</span>
              <span class="auth__demo-meta"><strong>{{ a.label }}</strong><small class="mono">{{ a.name }}</small></span>
              <span aria-hidden="true">→</span>
            </button>
          </div>
          <div class="auth__links">
            <button type="button" class="link-btn" @click="tab = 'account'">← 使用账号登录</button>
            <button type="button" class="link-btn" @click="goHome">返回官网首页</button>
          </div>
        </template>
      </div>
    </section>
  </div>
</template>
