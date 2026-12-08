<script setup>
import { computed, onMounted, ref } from 'vue'
import { adminApi, authApi, ApiError } from '@/api/http.js'
import { useAsync } from '@/composables/useAsync.js'
import DataTable from '@/components/DataTable.vue'
import StateBlock from '@/components/StateBlock.vue'
import StatusPill from '@/components/StatusPill.vue'
import PageHead from '@/components/PageHead.vue'
import { confirmAction } from '@/composables/notify.js'

const users = useAsync(() => adminApi.users({ page: 1, page_size: 50 }), { items: [] })
const roles = useAsync(() => adminApi.roles({ page: 1, page_size: 50 }), { items: [] })
const permissions = useAsync(() => adminApi.permissions({ page: 1, page_size: 100 }), { items: [] })

const selectedRole = ref(null)
const checkedPerms = ref([])
const actionError = ref(null)
const notice = ref('')
const busy = ref(false)
const newUser = ref({ username: '', real_name: '', dept_code: 'D07', post_code: 'P05', role_ids: [5] })

const userRows = computed(() => (users.data.value?.items || []).map((u) => ({
  id: u.id, username: u.username, real_name: u.real_name, emp_code: u.emp_code,
  dept_code: u.dept_code, post_code: u.post_code, status: u.status, roles: (u.roles || []).join(','),
})))

async function selectRole(row) {
  selectedRole.value = (roles.data.value?.items || []).find((r) => r.role_code === row.role_code) || null
  actionError.value = null
  if (selectedRole.value) {
    try {
      const data = await adminApi.rolePermissions(selectedRole.value.id)
      checkedPerms.value = data.perm_codes || []
    } catch { checkedPerms.value = selectedRole.value.perm_codes || [] }
  }
}

async function action(fn, text) {
  busy.value = true
  actionError.value = null
  notice.value = ''
  try { await fn(); notice.value = text }
  catch (e) { actionError.value = e instanceof ApiError ? e : new ApiError({ code: 7001, message: '操作失败' }) }
  finally { busy.value = false }
}

const savePerms = () => action(async () => {
  await adminApi.setRolePermissions(selectedRole.value.id, { perm_codes: checkedPerms.value })
  await roles.run()
}, '角色权限项已保存。')

const createUser = () => action(async () => {
  if (!newUser.value.username.trim() || !newUser.value.real_name.trim()) throw new ApiError({ code: 3001, message: '账号与姓名不能为空' })
  await adminApi.createUser({ ...newUser.value })
  await users.run()
  newUser.value.username = ''
  newUser.value.real_name = ''
}, '账号已创建；初始口令由系统生成，请通过安全渠道转交本人。')

const resetPassword = async (id) => {
  if (!(await confirmAction('重置该账号口令？初始口令不会返回前端。', '重置账号口令'))) return
  await action(() => authApi.resetPassword({ user_id: id }), '重置完成，请通过线下安全通道转交初始口令。')
}
const unlock = (id) => action(() => authApi.unlock(id), '账号已解锁。')

onMounted(() => { users.run(); roles.run(); permissions.run() })
</script>

<template>
  <div class="page">
    <PageHead title="用户、角色与权限项" description="按角色分配各功能的使用权限，页面入口随角色显示；没有权限的功能不会出现在菜单中。" />

    <StateBlock v-if="actionError" :error="actionError" style="margin-bottom: 16px" />
    <p v-if="notice" class="tag tag--ok" role="status" style="margin-bottom: 16px">{{ notice }}</p>

    <div class="page__grid">
      <section class="panel">
        <div class="panel__head"><div class="panel__title"><h2>账号</h2></div><span class="small muted">{{ users.data.value?.total || 0 }} 人</span></div>
        <div class="panel__body--flush">
          <DataTable :rows="userRows" />
          <div class="table-foot">
            <span>状态 1 启用 / 0 停用</span>
            <span class="inline-row">
              <button type="button" class="btn btn--quiet btn--sm" :disabled="busy" @click="resetPassword(userRows[0]?.id || 1)">重置首个账号口令</button>
              <button type="button" class="btn btn--quiet btn--sm" :disabled="busy" @click="unlock(userRows[0]?.id || 1)">解锁首个账号</button>
            </span>
          </div>
        </div>
        <div class="panel__body">
          <p class="receipt__label">新建账号</p>
          <div class="form-grid">
            <div class="field"><label for="new-username">登录账号</label><input id="new-username" v-model="newUser.username" class="input" name="username" autocomplete="off" spellcheck="false" placeholder="例如 zhangs…" /></div>
            <div class="field"><label for="new-realname">姓名</label><input id="new-realname" v-model="newUser.real_name" class="input" name="real_name" placeholder="例如 张三…" /></div>
          </div>
          <button type="button" class="btn btn--sm" style="margin-top: 8px" :disabled="busy" @click="createUser">创建账号</button>
        </div>
      </section>

      <section class="panel">
        <div class="panel__head"><div class="panel__title"><h2>角色与权限项</h2></div></div>
        <div class="panel__body--flush">
          <DataTable :rows="roles.data.value?.items || []" />
          <div class="panel__body">
            <div class="inline-row">
              <button v-for="r in roles.data.value?.items || []" :key="r.role_code" type="button" class="prompt-chip" @click="selectRole(r)">{{ r.role_code }} {{ r.role_name }}</button>
            </div>
            <template v-if="selectedRole">
              <p class="receipt__label" style="margin-top: 16px">{{ selectedRole.role_name }} · 内置 {{ selectedRole.is_builtin ? '是' : '否' }} · <StatusPill :value="selectedRole.status" /></p>
              <div class="inline-row" style="margin-top: 8px">
                <label v-for="p in permissions.data.value?.items || []" :key="p.perm_code" class="tag" style="cursor: pointer">
                  <input type="checkbox" name="perm_code" :value="p.perm_code" v-model="checkedPerms" :aria-label="`权限项 ${p.perm_name}`" /> {{ p.perm_name }} 
                </label>
              </div>
              <button type="button" class="btn btn--sm" style="margin-top: 12px" :disabled="busy" @click="savePerms">保存权限项</button>
            </template>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>
