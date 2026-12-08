<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { authApi, ApiError } from '@/api/http.js'
import { useSessionStore } from '@/stores/session.js'
import StateBlock from '@/components/StateBlock.vue'
import PageHead from '@/components/PageHead.vue'

const router = useRouter()
const store = useSessionStore()
const form = ref({ old_password: '', new_password: '', confirm_password: '' })
const errors = ref({})
const apiError = ref(null)
const notice = ref('')
const busy = ref(false)
const oldInput = ref(null)
const newInput = ref(null)
const confirmInput = ref(null)

function validate() {
  const e = {}
  if (!form.value.old_password) e.old_password = '请输入当前密码'
  if (!/^(?=.*[A-Za-z])(?=.*\d).{8,}$/.test(form.value.new_password)) e.new_password = '新密码至少 8 位，且包含字母与数字'
  if (form.value.confirm_password !== form.value.new_password) e.confirm_password = '两次输入的新密码不一致'
  errors.value = e
  if (e.old_password) oldInput.value?.focus()
  else if (e.new_password) newInput.value?.focus()
  else if (e.confirm_password) confirmInput.value?.focus()
  return Object.keys(e).length === 0
}

async function submit() {
  apiError.value = null
  notice.value = ''
  if (!validate()) return
  busy.value = true
  try {
    await authApi.changePassword({ old_password: form.value.old_password, new_password: form.value.new_password })
    notice.value = '密码已修改，之前的登录状态已失效。即将返回登录页…'
    form.value = { old_password: '', new_password: '', confirm_password: '' }
    await store.logout()
    setTimeout(() => router.replace('/login'), 1200)
  } catch (e) {
    apiError.value = e instanceof ApiError ? e : new ApiError({ code: 7001, message: '修改失败' })
  } finally { busy.value = false }
}
</script>

<template>
  <div class="page">
    <PageHead title="修改密码" description="修改密码后需要重新登录，之前的登录状态会全部失效；单次登录有效期为 8 小时。" />
    <section class="panel" style="max-width: 620px">
      <div class="panel__head"><div class="panel__title"><h2>修改本人密码</h2></div></div>
      <div class="panel__body">
        <StateBlock v-if="apiError" :error="apiError" style="margin-bottom: 16px" />
        <p v-if="notice" class="tag tag--ok" role="status" style="margin-bottom: 16px">{{ notice }}</p>
        <form class="page__stack" novalidate @submit.prevent="submit">
          <div class="field">
            <label for="old-pwd">当前密码</label>
            <input id="old-pwd" ref="oldInput" v-model="form.old_password" class="input" type="password" name="old_password"
              autocomplete="current-password" :aria-invalid="Boolean(errors.old_password)" />
            <span v-if="errors.old_password" class="field-error">{{ errors.old_password }}</span>
          </div>
          <div class="field">
            <label for="new-pwd">新密码</label>
            <input id="new-pwd" ref="newInput" v-model="form.new_password" class="input" type="password" name="new_password"
              autocomplete="new-password" :aria-invalid="Boolean(errors.new_password)" placeholder="至少 8 位，字母 + 数字…" />
            <span v-if="errors.new_password" class="field-error">{{ errors.new_password }}</span>
          </div>
          <div class="field">
            <label for="confirm-pwd">确认新密码</label>
            <input id="confirm-pwd" ref="confirmInput" v-model="form.confirm_password" class="input" type="password" name="confirm_password"
              autocomplete="new-password" :aria-invalid="Boolean(errors.confirm_password)" />
            <span v-if="errors.confirm_password" class="field-error">{{ errors.confirm_password }}</span>
          </div>
          <button type="submit" class="btn" :disabled="busy">{{ busy ? '正在修改…' : '保存新密码' }}</button>
        </form>
      </div>
    </section>
  </div>
</template>
