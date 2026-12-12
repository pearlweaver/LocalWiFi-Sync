<script setup>
import { computed, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import FormField from "./FormField.vue";
import ScallopedButton from "./ScallopedButton.vue";
import StatusPill from "./StatusPill.vue";
import { ApiError, apiRequest } from "../api/client";
import { sessionExpiredRedirect } from "../session/session";

const props = defineProps({
  network: { type: Object, required: true },
});
const emit = defineEmits(["saved"]);

const route = useRoute();
const router = useRouter();

const isAdmin = computed(() => props.network.role === "admin");

const editing = ref(false);
const name = ref("");
const description = ref("");
const visible = ref(true);
const errors = ref({});
const formError = ref("");
const saving = ref(false);

function formatDate(value) {
  if (!value) return "";
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return value;
  return parsed.toLocaleDateString(undefined, { year: "numeric", month: "long", day: "numeric" });
}

function openEdit() {
  name.value = props.network.name;
  description.value = props.network.description || "";
  visible.value = props.network.visible;
  errors.value = {};
  formError.value = "";
  editing.value = true;
}

function closeEdit() {
  editing.value = false;
}

async function save() {
  errors.value = {};
  formError.value = "";
  saving.value = true;
  try {
    const updated = await apiRequest(`/networks/${props.network.id}`, {
      method: "PATCH",
      body: { name: name.value, description: description.value.trim() || null, visible: visible.value },
    });
    emit("saved", updated);
    editing.value = false;
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      await router.push(sessionExpiredRedirect(route.fullPath));
      return;
    }
    if (error instanceof ApiError && error.fields) {
      errors.value = error.fields;
    } else if (error instanceof ApiError) {
      formError.value = error.message;
    } else {
      formError.value = "The server did not answer.";
    }
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <div class="detail-section">
    <div class="detail-card">
      <div class="detail-card-head">
        <h2>Details</h2>
        <StatusPill :tone="network.visible ? 'gold' : 'muted'">{{ network.visible ? "visible" : "hidden" }}</StatusPill>
      </div>
      <dl class="detail-kv">
        <dt>Folder</dt>
        <dd>{{ network.folder }}</dd>
        <dt>Description</dt>
        <dd>{{ network.description || "No description" }}</dd>
        <dt>Members</dt>
        <dd>{{ network.member_count }}</dd>
        <dt>Open conflicts</dt>
        <dd>{{ network.open_conflicts }}</dd>
        <dt>Created</dt>
        <dd>{{ formatDate(network.created_at) }}</dd>
        <dt>Your role</dt>
        <dd>{{ network.role }}</dd>
      </dl>

      <div v-if="isAdmin" class="detail-actions">
        <button v-show="!editing" id="edit-network" class="btn-ghost" type="button" @click="openEdit">
          Edit details
        </button>
      </div>
    </div>

    <form v-if="editing" id="edit-network-form" class="drawer detail-form" novalidate @submit.prevent="save">
      <div class="drawer-head">
        <h2>Edit network</h2>
        <button class="btn-ghost" type="button" @click="closeEdit">Cancel</button>
      </div>
      <div class="drawer-fields-2">
        <FormField id="edit-network-name" v-model="name" label="Name" :error="errors.name" required />
        <FormField
          id="edit-network-description"
          v-model="description"
          label="Description (optional)"
          :error="errors.description"
        />
      </div>
      <p class="network-meta">Folder: {{ network.folder }} · not editable</p>
      <label class="checkbox-field" for="edit-network-visible">
        <input id="edit-network-visible" v-model="visible" type="checkbox" />
        <span>List this network publicly so others can request to join</span>
      </label>
      <p v-if="formError" class="form-status err" role="status" aria-live="polite">{{ formError }}</p>
      <div class="auth-actions">
        <ScallopedButton type="submit" :disabled="saving">
          {{ saving ? "Saving…" : "Save changes" }}
          <i aria-hidden="true">→</i>
        </ScallopedButton>
      </div>
    </form>
  </div>
</template>
