<script setup>
defineProps({
  direction: { type: String, default: "horizontal" },
});
</script>

<template>
  <div :class="direction === 'vertical' ? 'chain-v' : 'chain-h'" aria-hidden="true"></div>
</template>
