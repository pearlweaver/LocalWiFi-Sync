<script setup>
import { onMounted, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import NetworkDetailsCard from "../components/NetworkDetailsCard.vue";
import SectionHeader from "../components/SectionHeader.vue";
import StatePanel from "../components/StatePanel.vue";
import { ApiError, apiRequest } from "../api/client";
import { sessionExpiredRedirect } from "../session/session";

const route = useRoute();
const router = useRouter();

const network = ref(null);
const pageState = ref("loading");
const pageError = ref("");

async function loadDetails() {
  pageState.value = "loading";
  pageError.value = "";
  try {
    network.value = await apiRequest(`/networks/${route.params.id}`);
    pageState.value = "ready";
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      await router.push(sessionExpiredRedirect(route.fullPath));
      return;
    }
    if (error instanceof ApiError && error.status === 403) return;
    pageError.value = error instanceof ApiError ? error.message : "The server did not answer.";
    pageState.value = "error";
  }
}

onMounted(loadDetails);
</script>

<template>
  <main id="main">
    <section class="page-section">
      <div class="wrap networks-page">
        <RouterLink class="back-link" to="/networks">← All networks</RouterLink>

        <div v-if="pageState === 'loading'" class="state-grid">
          <StatePanel state="loading" title="Loading network" />
        </div>
        <div v-else-if="pageState === 'error'" class="state-grid">
          <StatePanel
            state="error"
            title="Couldn’t load network"
            :message="pageError"
            action-label="Try again"
            @action="loadDetails"
          />
        </div>
        <template v-else-if="network">
          <div class="networks-head">
            <SectionHeader :title="network.name" id="network-detail-title" :level="1" :ribbon="network.role" />
          </div>
          <NetworkDetailsCard :network="network" @saved="network = $event" />
        </template>
      </div>
    </section>
  </main>
</template>
