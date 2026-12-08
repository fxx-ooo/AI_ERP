<script setup>
import { useRoute } from 'vue-router'
const route = useRoute()
</script>

<template>
  <main id="main" class="page" style="max-width: 720px; padding-top: 12vh" tabindex="-1">
    <h1>当前角色没有该功能的权限</h1>
    <p class="muted" style="margin-top: 12px">如需使用，请联系管理员开通。</p>
    
    <div class="inline-row" style="margin-top: 24px">
      <router-link class="btn" to="/chat">返回对话工作台</router-link>
      <router-link class="btn btn--quiet" to="/demo">查看操作指引</router-link>
    </div>
  </main>
</template>
