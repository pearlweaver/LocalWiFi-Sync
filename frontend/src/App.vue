<script setup>
import { nextTick, onBeforeUnmount, onMounted, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import SiteHeader from "./components/SiteHeader.vue";
import SiteFooter from "./components/SiteFooter.vue";

const route = useRoute();
const router = useRouter();

function onForbidden() {
  router.push("/forbidden");
}

onMounted(() => window.addEventListener("api:forbidden", onForbidden));
onBeforeUnmount(() => window.removeEventListener("api:forbidden", onForbidden));

watch(
  () => route.fullPath,
  async () => {
    await nextTick();
    window.scrollTo({ top: 0, behavior: "auto" });
    const main = document.getElementById("main");
    if (main) {
      main.setAttribute("tabindex", "-1");
      main.focus({ preventScroll: true });
    }
  },
);
</script>

<template>
  <a class="skip-link" href="#main">Skip to content</a>
  <SiteHeader />
  <RouterView />
  <SiteFooter />
</template>
