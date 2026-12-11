<template>
  <div class="perf">
    <div v-if="$slots.head" class="perf-head">
      <slot name="head" />
    </div>
    <slot />
  </div>
</template>
