<script setup>
import { computed } from "vue";
import RibbonTag from "./RibbonTag.vue";

const props = defineProps({
  title: { type: String, required: true },
  id: { type: String, default: undefined },
  ribbon: { type: String, default: "" },
  level: { type: Number, default: 2 },
});

const headingTag = computed(() => `h${props.level}`);
const initial = computed(() => props.title.charAt(0));
const rest = computed(() => props.title.slice(1));
</script>

<template>
  <div class="head-row">
    <component :is="headingTag" :id="id"><span class="cap">{{ initial }}</span>{{ rest }}</component>
    <RibbonTag v-if="ribbon">{{ ribbon }}</RibbonTag>
    <slot name="aside" />
  </div>
</template>
