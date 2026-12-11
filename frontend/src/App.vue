<script setup>
import { nextTick, watch } from "vue";
import { useRoute } from "vue-router";
import SiteHeader from "./components/SiteHeader.vue";
import SiteFooter from "./components/SiteFooter.vue";

const route = useRoute();

watch(
  () => route.fullPath,
  async () => {
    await nextTick();
    const main = document.getElementById("main");
    if (main) main.focus({ preventScroll: true });
    else window.scrollTo({ top: 0, behavior: "auto" });
  },
);
</script>

<template>
  <a class="skip-link" href="#main">Skip to content</a>
  <SiteHeader />
  <RouterView />
  <SiteFooter />
</template>
