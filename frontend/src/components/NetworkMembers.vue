<script setup>
import SectionHeader from "./SectionHeader.vue";
import StatePanel from "./StatePanel.vue";
import StatusPill from "./StatusPill.vue";

defineProps({
  members: { type: Array, required: true },
  state: { type: String, required: true },
  error: { type: String, default: "" },
  isAdmin: { type: Boolean, default: false },
});
defineEmits(["retry"]);

function formatDate(value) {
  if (!value) return "";
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return value;
  return parsed.toLocaleDateString(undefined, { year: "numeric", month: "long", day: "numeric" });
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
        <StatusPill :tone="member.role === 'admin' ? 'gold' : 'muted'">{{ member.role }}</StatusPill>
      </li>
    </ul>
  </div>
</template>
