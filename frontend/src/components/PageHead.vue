<script setup>
defineProps({
  title: { type: String, required: true },
  description: { type: String, default: '' },
  actions: { type: Boolean, default: false },
})
</script>

<template>
  <header class="page__head">
    <div>
      <h1>{{ title }}</h1>
      <p v-if="description" class="small muted" style="margin-top: 6px; max-width: 80ch">{{ description }}</p>
    </div>
    <div v-if="actions || $slots.actions" class="inline-row">
      <slot name="actions" />
    </div>
  </header>
</template>
