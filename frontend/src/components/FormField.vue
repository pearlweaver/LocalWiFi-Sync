<script setup>
import { computed, ref } from "vue";

const props = defineProps({
  id: { type: String, required: true },
  label: { type: String, required: true },
  modelValue: { type: [String, Number], default: "" },
  error: { type: String, default: "" },
  hint: { type: String, default: "" },
  type: { type: String, default: "text" },
  autocomplete: { type: String, default: undefined },
  required: { type: Boolean, default: false },
});
defineEmits(["update:modelValue"]);

const message = computed(() => props.error || props.hint);
const messageId = computed(() => `${props.id}-msg`);
const inputEl = ref(null);

function focus() {
  inputEl.value?.focus();
}

defineExpose({ focus });
</script>

<template>
  <div class="field">
    <label :for="id">{{ label }}</label>
    <input
      ref="inputEl"
      :id="id"
      :type="type"
      :value="modelValue"
      :autocomplete="autocomplete"
      :required="required"
      :aria-invalid="error ? 'true' : undefined"
      :aria-describedby="message ? messageId : undefined"
      @input="$emit('update:modelValue', $event.target.value)"
    />
    <small v-if="message" :id="messageId" role="status" aria-live="polite" :class="{ err: error }">
      {{ message }}
    </small>
  </div>
</template>
