<script setup>
import { computed } from "vue";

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
</script>

<template>
  <div class="field">
    <label :for="id">{{ label }}</label>
    <input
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
