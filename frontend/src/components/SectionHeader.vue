<script setup>
import { computed } from "vue";
import RibbonTag from "./RibbonTag.vue";

const props = defineProps({
  title: { type: String, required: true },
  id: { type: String, default: undefined },
  ribbon: { type: String, default: "" },
});

const initial = computed(() => props.title.charAt(0));
const rest = computed(() => props.title.slice(1));
</script>

<template>
  <div class="head-row">
    <h2 :id="id"><span class="cap">{{ initial }}</span>{{ rest }}</h2>
    <RibbonTag v-if="ribbon">{{ ribbon }}</RibbonTag>
    <slot name="aside" />
  </div>
</template>
