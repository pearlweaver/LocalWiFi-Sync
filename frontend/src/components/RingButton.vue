<script setup>
defineProps({
  label: { type: String, required: true },
  tone: { type: String, default: "dark" },
});
defineEmits(["click"]);
</script>

<template>
  <button
    class="ring-btn"
    :class="{ m: tone === 'magenta' }"
    type="button"
    :aria-label="label"
    @click="$emit('click')"
  >
    <slot name="icon" />
    <span>{{ label }}</span>
  </button>
</template>
