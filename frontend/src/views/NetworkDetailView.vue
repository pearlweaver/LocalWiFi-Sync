<script setup>
import { onMounted, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import NetworkDetailsCard from "../components/NetworkDetailsCard.vue";
import NetworkMembers from "../components/NetworkMembers.vue";
import NetworkActivity from "../components/NetworkActivity.vue";
import NetworkRequests from "../components/NetworkRequests.vue";
import NetworkConflicts from "../components/NetworkConflicts.vue";
import SectionHeader from "../components/SectionHeader.vue";
import StatePanel from "../components/StatePanel.vue";
import { ApiError, apiRequest } from "../api/client";
import { sessionExpiredRedirect } from "../session/session";

const route = useRoute();
const router = useRouter();

const network = ref(null);
const pageState = ref("loading");
const pageError = ref("");

const members = ref([]);
const membersState = ref("loading");
const membersError = ref("");

const activityKey = ref(0);

async function loadMembers() {
  membersState.value = "loading";
  membersError.value = "";
  try {
    members.value = await apiRequest(`/networks/${route.params.id}/members`);
    membersState.value = members.value.length ? "list" : "empty";
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      await router.push(sessionExpiredRedirect(route.fullPath));
      return;
    }
    if (error instanceof ApiError && error.status === 403) return;
    membersError.value = error instanceof ApiError ? error.message : "The server did not answer.";
    membersState.value = "error";
  }
}

function onNetworkSaved(updated) {
  network.value = updated;
  activityKey.value += 1;
}

function onMemberRemoved() {
  loadDetails({ quiet: true });
}

async function loadDetails({ quiet = false } = {}) {
  activityKey.value += 1;
  if (!quiet) {
    pageState.value = "loading";
    pageError.value = "";
  }
  try {
    network.value = await apiRequest(`/networks/${route.params.id}`);
    pageState.value = "ready";
    await loadMembers();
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
          <NetworkDetailsCard :network="network" @saved="onNetworkSaved" />
          <NetworkMembers
            :network-id="Number(route.params.id)"
            :members="members"
            :state="membersState"
            :error="membersError"
            :is-admin="network.role === 'admin'"
            @retry="loadMembers"
            @removed="onMemberRemoved"
          />
          <NetworkActivity :network-id="Number(route.params.id)" :refresh-key="activityKey" />
          <NetworkRequests
            v-if="network.role === 'admin'"
            :network-id="Number(route.params.id)"
            @changed="loadDetails({ quiet: true })"
          />
          <NetworkConflicts
            v-if="network.role === 'admin'"
            :network-id="Number(route.params.id)"
            @changed="loadDetails({ quiet: true })"
          />
        </template>
      </div>
    </section>
  </main>
</template>
