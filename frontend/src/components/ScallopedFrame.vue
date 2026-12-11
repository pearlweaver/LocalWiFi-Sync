<script setup>
defineProps({
  tag: { type: String, default: "div" },
});
</script>

<template>
  <component :is="tag" class="scalloped">
    <slot />
  </component>
</template>
