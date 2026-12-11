<script setup>
defineProps({
  type: { type: String, default: "button" },
  disabled: { type: Boolean, default: false },
});
defineEmits(["click"]);
</script>

<template>
  <span class="btn-wrap">
    <button
      class="btn scalloped"
      :type="type"
      :disabled="disabled"
      @click="$emit('click', $event)"
    >
      <slot />
    </button>
  </span>
</template>
