<script setup>
defineProps({
  tone: { type: String, default: "gold" },
});
</script>

<template>
  <span class="pill" :class="{ alert: tone === 'alert', member: tone === 'muted' }">
    <slot />
  </span>
</template>
