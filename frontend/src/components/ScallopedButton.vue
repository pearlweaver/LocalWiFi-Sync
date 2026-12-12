<script setup>
import { ref } from "vue";

defineOptions({ inheritAttrs: false });

defineProps({
  type: { type: String, default: "button" },
  disabled: { type: Boolean, default: false },
});
defineEmits(["click"]);

const button = ref(null);

defineExpose({ focus: () => button.value?.focus() });
</script>

<template>
  <span class="btn-wrap">
    <button
      ref="button"
      v-bind="$attrs"
      class="btn scalloped"
      :type="type"
      :disabled="disabled"
      @click="$emit('click', $event)"
    >
      <slot />
    </button>
  </span>
</template>
