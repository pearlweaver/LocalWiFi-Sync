<script setup>
import { ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import SectionHeader from "./SectionHeader.vue";
import StatePanel from "./StatePanel.vue";
import StatusPill from "./StatusPill.vue";
import { ApiError, apiRequest } from "../api/client";
import { session, sessionExpiredRedirect } from "../session/session";

const props = defineProps({
  networkId: { type: Number, required: true },
  members: { type: Array, required: true },
  state: { type: String, required: true },
  error: { type: String, default: "" },
  isAdmin: { type: Boolean, default: false },
});
const emit = defineEmits(["retry", "removed"]);

const route = useRoute();
const router = useRouter();

const pendingRemoval = ref(null);
const removing = ref(false);
const removalError = ref("");

function formatDate(value) {
  if (!value) return "";
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return value;
  return parsed.toLocaleDateString(undefined, { year: "numeric", month: "long", day: "numeric" });
}

function canRemove(member) {
  return props.isAdmin && member.user_id !== session.user?.id;
}

function askRemove(member) {
  pendingRemoval.value = member.user_id;
  removalError.value = "";
}

function cancelRemove() {
  pendingRemoval.value = null;
}

async function confirmRemove(member) {
  removing.value = true;
  removalError.value = "";
  try {
    await apiRequest(`/networks/${props.networkId}/members/${member.user_id}`, { method: "DELETE" });
    pendingRemoval.value = null;
    emit("removed");
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      await router.push(sessionExpiredRedirect(route.fullPath));
      return;
    }
    removalError.value = error instanceof ApiError ? error.message : "The server did not answer.";
  } finally {
    removing.value = false;
  }
}
</script>

<template>
  <div class="detail-section">
    <SectionHeader title="MEMBERS" id="members-title" :level="2" />

    <div v-if="state === 'loading'" class="state-grid">
      <StatePanel state="loading" title="Loading members" />
    </div>
    <div v-else-if="state === 'error'" class="state-grid">
      <StatePanel
        state="error"
        title="Couldn’t load members"
        :message="error"
        action-label="Try again"
        @action="$emit('retry')"
      />
    </div>
    <div v-else-if="state === 'empty'" class="state-grid">
      <StatePanel state="empty" title="No members" message="Members appear here once they join." />
    </div>
    <ul v-else class="member-list">
      <li v-for="member in members" :key="member.user_id" class="member-row">
        <div>
          <h3>{{ member.name }}</h3>
          <p v-if="isAdmin && member.email" class="network-meta">{{ member.email }}</p>
          <p class="network-meta">Joined {{ formatDate(member.joined_at) }}</p>
        </div>
        <div class="member-actions">
          <StatusPill :tone="member.role === 'admin' ? 'gold' : 'muted'">{{ member.role }}</StatusPill>
          <button
            v-if="canRemove(member)"
            :id="`remove-member-${member.user_id}`"
            class="btn-ghost"
            type="button"
            @click="askRemove(member)"
          >
            Remove
          </button>
        </div>
        <div v-if="pendingRemoval === member.user_id" class="member-confirm">
          <span>Remove {{ member.name }}?</span>
          <button
            :id="`confirm-remove-${member.user_id}`"
            class="btn-ghost"
            type="button"
            :disabled="removing"
            @click="confirmRemove(member)"
          >
            {{ removing ? "Removing…" : "Confirm" }}
          </button>
          <button
            :id="`cancel-remove-${member.user_id}`"
            class="btn-ghost"
            type="button"
            @click="cancelRemove"
          >
            Cancel
          </button>
        </div>
      </li>
    </ul>

    <p v-if="removalError" class="form-status err" role="status" aria-live="polite">{{ removalError }}</p>
  </div>
</template>
