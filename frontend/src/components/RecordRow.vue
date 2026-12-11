<script>
export function maskPhone(phone) {
  if (!phone) return null;
  const value = String(phone);
  if (value.length <= 4) return value;
  const last4 = value.slice(-4);
  const prefix = value.startsWith("+") ? `+${value.slice(1, 2)} ` : "";
  return `${prefix}••• ••• ${last4}`;
}
</script>

<script setup>
import { computed } from "vue";

const props = defineProps({
  record: { type: Object, required: true },
});

const maskedPhone = computed(() => maskPhone(props.record.phone));
const badge = computed(() => (props.record.phone ? "FERNET" : "RECORD"));
const badgeNumber = computed(() => `#${String(props.record.id).padStart(2, "0")}`);
const date = computed(() => {
  const raw = props.record.created_at || "";
  return raw.slice(0, 10).replaceAll("-", ".");
});
</script>

<template>
  <li class="row">
    <div>
      <span class="date">{{ date }}</span>
      <h3>{{ record.title }}</h3>
      <p class="row-sub">
        Phone: {{ maskedPhone ?? "not provided" }}<template v-if="maskedPhone"> (encrypted at rest)</template>
      </p>
    </div>
    <span class="th"><span>{{ badge }}</span><small>{{ badgeNumber }}</small></span>
  </li>
</template>
