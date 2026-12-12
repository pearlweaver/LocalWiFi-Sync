<script setup>
import { nextTick, onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import FormField from "../components/FormField.vue";
import RecordRow from "../components/RecordRow.vue";
import ScallopedButton from "../components/ScallopedButton.vue";
import StatePanel from "../components/StatePanel.vue";
import { ApiError, apiRequest } from "../api/client";
import { sessionExpiredRedirect } from "../session/session";

const router = useRouter();

const records = ref([]);
const listState = ref("loading");
const listError = ref("");

const drawerOpen = ref(false);
const title = ref("");
const phone = ref("");
const fieldErrors = ref({});
const formError = ref("");
const saving = ref(false);

const opener = ref(null);
const titleInput = ref(null);

async function loadRecords() {
  listState.value = "loading";
  listError.value = "";
  try {
    records.value = await apiRequest("/records");
    listState.value = records.value.length ? "list" : "empty";
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      await router.push(sessionExpiredRedirect("/records"));
      return;
    }
    listError.value = error instanceof ApiError ? error.message : "The server did not answer.";
    listState.value = "error";
  }
}

async function openDrawer() {
  drawerOpen.value = true;
  fieldErrors.value = {};
  formError.value = "";
  await nextTick();
  titleInput.value?.focus();
}

async function closeDrawer() {
  drawerOpen.value = false;
  await nextTick();
  opener.value?.$el?.querySelector("button")?.focus?.();
  opener.value?.focus?.();
}

async function save() {
  fieldErrors.value = {};
  formError.value = "";
  saving.value = true;
  const body = { title: title.value };
  if (phone.value) body.phone = phone.value;
  try {
    await apiRequest("/records", { method: "POST", body });
    title.value = "";
    phone.value = "";
    await closeDrawer();
    await loadRecords();
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      await router.push(sessionExpiredRedirect("/records"));
      return;
    }
    if (error instanceof ApiError && error.fields) {
      fieldErrors.value = error.fields;
    } else if (error instanceof ApiError) {
      formError.value = error.message;
    } else {
      formError.value = "The server did not answer.";
    }
  } finally {
    saving.value = false;
  }
}

onMounted(loadRecords);
</script>

<template>
  <main id="main">
    <div class="split">
      <div class="silver">
        <h1><span class="cap">R</span>ECORDS</h1>
        <span class="ribbon" style="margin: 0">Encrypted records</span>
        <span class="btn-wrap">
          <button
            id="open-record-drawer"
            ref="opener"
            class="btn scalloped"
            type="button"
            :aria-expanded="String(drawerOpen)"
            aria-controls="record-drawer"
            @click="openDrawer"
          >
            Add record
            <i aria-hidden="true">+</i>
          </button>
        </span>
      </div>

      <div class="rows">
        <div v-if="listState === 'loading'">
          <StatePanel state="loading" title="Loading records" />
        </div>
        <div v-else-if="listState === 'error'">
          <StatePanel
            state="error"
            title="Couldn’t load records"
            :message="listError"
            action-label="Try again"
            @action="loadRecords"
          />
        </div>
        <div v-else-if="listState === 'empty'">
          <StatePanel
            state="empty"
            title="No records yet"
            message="Saved records appear here, newest first."
          />
        </div>
        <ul v-else class="record-list">
          <RecordRow v-for="record in records" :key="record.id" :record="record" />
        </ul>
      </div>
    </div>

    <div class="wrap">
      <div v-show="drawerOpen" id="record-drawer" class="drawer">
        <div class="drawer-head">
          <h2>New encrypted record</h2>
          <button id="close-record-drawer" class="btn-ghost" type="button" @click="closeDrawer">Close</button>
        </div>
        <form id="record-form" novalidate @submit.prevent="save">
          <div class="drawer-row">
            <div class="drawer-fields-2">
              <FormField
                id="record-title"
                ref="titleInput"
                v-model="title"
                label="Title (1–200 chars)"
                :error="fieldErrors.title"
                required
              />
              <FormField
                id="record-phone"
                v-model="phone"
                label="Phone (optional, encrypted)"
                type="tel"
                hint="7 to 15 digits with an optional leading +."
                :error="fieldErrors.phone"
              />
            </div>
            <ScallopedButton type="submit" :disabled="saving">
              {{ saving ? "Saving…" : "Save record" }}
              <i aria-hidden="true">→</i>
            </ScallopedButton>
          </div>
          <p v-if="formError" class="form-status err" role="status" aria-live="polite">{{ formError }}</p>
        </form>
      </div>
    </div>
  </main>
</template>
