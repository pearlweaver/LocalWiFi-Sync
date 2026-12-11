<script setup>
defineProps({
  state: { type: String, required: true },
  title: { type: String, required: true },
  message: { type: String, default: "" },
  actionLabel: { type: String, default: "" },
});
defineEmits(["action"]);
</script>

<template>
  <div
    class="state"
    :class="{ error: state === 'error' }"
    :role="state === 'error' ? 'alert' : 'status'"
    :aria-busy="state === 'loading' ? 'true' : undefined"
  >
    <span v-if="state === 'loading'" class="spinner" aria-hidden="true">✦</span>
    <span v-else class="state-ico" :class="{ err: state === 'error' }" aria-hidden="true">
      {{ state === "error" ? "!" : "✦" }}
    </span>
    <h3>{{ title }}</h3>
    <p v-if="message">{{ message }}</p>
    <div v-if="state === 'loading'" class="skel-list" aria-hidden="true">
      <span class="skel"></span>
      <span class="skel s2"></span>
      <span class="skel s3"></span>
    </div>
    <span v-if="state === 'loading'" class="state-sr">Loading, please wait.</span>
    <span v-if="actionLabel" class="btn-wrap">
      <button class="btn scalloped" type="button" @click="$emit('action')">
        {{ actionLabel }}
        <i aria-hidden="true">→</i>
      </button>
    </span>
  </div>
</template>
