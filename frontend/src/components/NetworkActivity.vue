<script setup>
import { onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import PerforatedFrame from "./PerforatedFrame.vue";
import { ApiError, apiRequest } from "../api/client";
import { sessionExpiredRedirect } from "../session/session";

const props = defineProps({
  networkId: { type: Number, required: true },
  refreshKey: { type: Number, default: 0 },
});

const route = useRoute();
const router = useRouter();

const events = ref([]);
const state = ref("loading");
const error = ref("");

const VERBS = {
  network_created: "created the network",
  network_updated: "edited the network",
  invite_created: "created an invite",
  join_requested: "requested to join",
  request_approved: "approved",
  request_denied: "denied",
  member_joined: "joined",
  member_removed: "removed",
  conflict_resolved: "resolved a conflict on",
};

function verb(row) {
  return VERBS[row.kind] || row.kind;
}

function target(row) {
  if (row.kind === "request_approved" || row.kind === "request_denied") {
    return row.subject_name ? `${row.subject_name}'s request` : "";
  }
  if (row.kind === "member_removed") return row.subject_name || "";
  return row.detail || "";
}

function time(value) {
  if (!value) return "";
  return value.slice(11, 19);
}

async function loadActivity() {
  state.value = "loading";
  error.value = "";
  try {
    events.value = await apiRequest(`/networks/${props.networkId}/activity`);
    state.value = events.value.length ? "list" : "empty";
  } catch (err) {
    if (err instanceof ApiError && err.status === 401) {
      await router.push(sessionExpiredRedirect(route.fullPath));
      return;
    }
    error.value = err instanceof ApiError ? err.message : "The server did not answer.";
    state.value = "error";
  }
}

watch(() => props.refreshKey, loadActivity);
onMounted(loadActivity);
</script>

<template>
  <div class="detail-section activity-log">
    <PerforatedFrame role="region" aria-label="Network activity log">
      <template #head>
        <span>NETWORK ACTIVITY</span>
        <span>{{ state === "list" ? `${events.length} EVENTS` : "LOG" }}</span>
      </template>

      <p v-if="state === 'loading'" class="perf-note" role="status" aria-busy="true">Loading activity…</p>
      <div v-else-if="state === 'error'" class="perf-note" role="alert">
        <span>{{ error }}</span>
        <button class="btn-ghost" type="button" @click="loadActivity">Try again</button>
      </div>
      <p v-else-if="state === 'empty'" class="perf-note">No activity yet.</p>
      <div v-else class="perf-lines">
        <div
          v-for="row in events"
          :key="row.id"
          class="log-row"
          :class="{ 'is-conflict': row.kind === 'conflict_resolved' }"
        >
          <span class="ts">{{ time(row.created_at) }}</span>
          <span class="node">{{ row.actor_name || "system" }}</span>
          <span class="verb">{{ verb(row) }}</span>
          <span class="target">{{ target(row) }}</span>
        </div>
      </div>
    </PerforatedFrame>
  </div>
</template>
