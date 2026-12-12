<script setup>
import { onMounted, ref } from "vue";
import SectionHeader from "./SectionHeader.vue";
import StatePanel from "./StatePanel.vue";
import { ApiError, apiRequest } from "../api/client";

const props = defineProps({
  networkId: { type: Number, required: true },
});
const emit = defineEmits(["changed"]);

const requests = ref([]);
const state = ref("loading");
const error = ref("");
const decisionError = ref("");
const deciding = ref(null);

function formatDate(value) {
  if (!value) return "";
  return value.slice(0, 10).replaceAll("-", ".");
}

async function loadRequests() {
  state.value = "loading";
  error.value = "";
  try {
    requests.value = await apiRequest(`/networks/${props.networkId}/admin/requests`);
    state.value = requests.value.length ? "list" : "empty";
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : "The server did not answer.";
    state.value = "error";
  }
}

async function decideRequest(request, approve) {
  deciding.value = request.id;
  decisionError.value = "";
  try {
    await apiRequest(`/networks/${props.networkId}/admin/requests/${request.id}`, {
      method: "POST",
      body: { approve },
    });
    emit("changed");
  } catch (err) {
    decisionError.value = err instanceof ApiError ? err.message : "The server did not answer.";
  } finally {
    await loadRequests();
    deciding.value = null;
  }
}

onMounted(loadRequests);
</script>

<template>
  <div class="detail-section">
    <SectionHeader title="REQUESTS" id="requests-title" :level="2" ribbon="Admin approval" />

    <div v-if="state === 'loading'" class="state-grid">
      <StatePanel state="loading" title="Loading requests" />
    </div>
    <div v-else-if="state === 'error'" class="state-grid">
      <StatePanel
        state="error"
        title="Couldn’t load requests"
        :message="error"
        action-label="Try again"
        @action="loadRequests"
      />
    </div>
    <div v-else-if="state === 'empty'" class="state-grid">
      <StatePanel state="empty" title="No pending requests" message="New requests to join appear here for approval." />
    </div>
    <ul v-else class="request-list">
      <li v-for="request in requests" :key="request.id" class="request-row">
        <div>
          <h3>{{ request.user_name }}</h3>
          <p class="network-meta">
            {{ request.user_email }} · Folder: {{ request.folder }} · {{ formatDate(request.created_at) }}
          </p>
        </div>
        <div class="network-card-actions">
          <button
            :id="`approve-request-${request.id}`"
            class="btn-ghost"
            type="button"
            :disabled="deciding === request.id"
            @click="decideRequest(request, true)"
          >
            Approve
          </button>
          <button
            :id="`deny-request-${request.id}`"
            class="btn-ghost"
            type="button"
            :disabled="deciding === request.id"
            @click="decideRequest(request, false)"
          >
            Deny
          </button>
        </div>
      </li>
    </ul>

    <p v-if="decisionError" class="form-status err" role="status" aria-live="polite">{{ decisionError }}</p>
  </div>
</template>
