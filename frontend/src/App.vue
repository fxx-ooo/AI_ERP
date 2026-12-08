<script setup>
import { computed, onMounted, onBeforeUnmount } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useSessionStore } from '@/stores/session.js'
import AppShell from '@/layout/AppShell.vue'

const route = useRoute()
const router = useRouter()
const store = useSessionStore()

const bare = computed(() => Boolean(route.meta.bare))

function onUnauthorized() {
  store.$reset()
  router.replace({ path: '/login', query: { reason: 'expired' } })
}

onMounted(() => window.addEventListener('api:unauthorized', onUnauthorized))
onBeforeUnmount(() => window.removeEventListener('api:unauthorized', onUnauthorized))
</script>

<template>
  <AppShell v-if="!bare">
    <router-view v-slot="{ Component }">
      <component :is="Component" />
    </router-view>
  </AppShell>
  <router-view v-else />
</template>
