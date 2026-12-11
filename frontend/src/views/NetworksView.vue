<script setup>
import { nextTick, onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import FormField from "../components/FormField.vue";
import ScallopedButton from "../components/ScallopedButton.vue";
import SectionHeader from "../components/SectionHeader.vue";
import StatePanel from "../components/StatePanel.vue";
import StatusPill from "../components/StatusPill.vue";
import { ApiError, apiRequest } from "../api/client";
import { sessionExpiredRedirect } from "../session/session";

const router = useRouter();

const networks = ref([]);
const listState = ref("loading");
const listError = ref("");

const createOpen = ref(false);
const name = ref("");
const description = ref("");
const folder = ref("");
const visible = ref(true);
const createErrors = ref({});
const createFormError = ref("");
const creating = ref(false);
const createOpener = ref(null);
const createNameInput = ref(null);

function folderBasename(path) {
  if (!path) return "";
  return path.replaceAll("\\", "/").replace(/\/+$/, "").split("/").pop();
}

function handleAuthError(error) {
  if (error instanceof ApiError && error.status === 401) {
    router.push(sessionExpiredRedirect("/networks"));
    return true;
  }
  return false;
}

async function loadNetworks() {
  listState.value = "loading";
  listError.value = "";
  try {
    networks.value = await apiRequest("/networks");
    listState.value = networks.value.length ? "list" : "empty";
  } catch (error) {
    if (handleAuthError(error)) return;
    listError.value = error instanceof ApiError ? error.message : "The server did not answer.";
    listState.value = "error";
  }
}

async function openCreate() {
  createOpen.value = true;
  createErrors.value = {};
  createFormError.value = "";
  await nextTick();
  createNameInput.value?.focus();
}

async function closeCreate() {
  createOpen.value = false;
  await nextTick();
  createOpener.value?.focus();
}

async function submitCreate() {
  createErrors.value = {};
  createFormError.value = "";
  creating.value = true;
  const body = { name: name.value, folder: folder.value, visible: visible.value };
  if (description.value.trim()) body.description = description.value;
  try {
    await apiRequest("/networks", { method: "POST", body });
    name.value = "";
    description.value = "";
    folder.value = "";
    visible.value = true;
    await closeCreate();
    await loadNetworks();
  } catch (error) {
    if (handleAuthError(error)) return;
    if (error instanceof ApiError && error.fields) {
      createErrors.value = error.fields;
    } else if (error instanceof ApiError) {
      createFormError.value = error.message;
    } else {
      createFormError.value = "The server did not answer.";
    }
  } finally {
    creating.value = false;
  }
}

onMounted(loadNetworks);
</script>

<template>
  <main id="main">
    <section class="page-section">
      <div class="wrap">
        <SectionHeader title="NETWORKS" id="networks-title" :level="1" ribbon="Your memberships" />

        <div class="networks-actions">
          <ScallopedButton
            id="open-create-network"
            ref="createOpener"
            :aria-expanded="String(createOpen)"
            aria-controls="network-drawer"
            @click="openCreate"
          >
            Create network
            <i aria-hidden="true">+</i>
          </ScallopedButton>
        </div>

        <div v-if="listState === 'loading'" class="state-grid">
          <StatePanel state="loading" title="Loading networks" />
        </div>
        <div v-else-if="listState === 'error'" class="state-grid">
          <StatePanel
            state="error"
            title="Couldn’t load networks"
            :message="listError"
            action-label="Try again"
            @action="loadNetworks"
          />
        </div>
        <div v-else-if="listState === 'empty'" class="state-grid">
          <StatePanel
            state="empty"
            title="No networks yet"
            message="Create a network or join one with an invite and it will appear here."
          />
        </div>
        <ul v-else class="network-list">
          <li v-for="network in networks" :key="network.id" class="network-card">
            <div>
              <h3>{{ network.name }}</h3>
              <p v-if="network.description" class="network-description">{{ network.description }}</p>
              <p class="network-meta">
                Folder: {{ folderBasename(network.folder) || "not set" }}
                · {{ network.member_count }} {{ network.member_count === 1 ? "member" : "members" }}
                · {{ network.open_conflicts }} open
                {{ network.open_conflicts === 1 ? "conflict" : "conflicts" }}
                <template v-if="!network.visible"> · hidden</template>
              </p>
            </div>
            <div class="network-card-actions">
              <StatusPill :tone="network.role === 'admin' ? 'gold' : 'muted'">{{ network.role }}</StatusPill>
              <RouterLink
                v-if="network.role === 'admin'"
                class="btn-ghost"
                :to="`/networks/${network.id}/conflicts`"
              >
                Conflicts
              </RouterLink>
            </div>
          </li>
        </ul>

        <div v-show="createOpen" id="network-drawer" class="drawer">
          <div class="drawer-head">
            <h2>New network</h2>
            <button class="btn-ghost" type="button" @click="closeCreate">Close</button>
          </div>
          <form id="network-form" novalidate @submit.prevent="submitCreate">
            <div class="drawer-fields-2">
              <FormField
                id="network-name"
                ref="createNameInput"
                v-model="name"
                label="Name"
                :error="createErrors.name"
                required
              />
              <FormField
                id="network-description"
                v-model="description"
                label="Description (optional)"
                :error="createErrors.description"
              />
              <FormField
                id="network-folder"
                v-model="folder"
                label="Sync folder"
                hint="The folder shared on this network, for example /home/you/SyncShare."
                :error="createErrors.folder"
                required
              />
              <label class="checkbox-field" for="network-visible">
                <input id="network-visible" v-model="visible" type="checkbox" />
                <span>List this network publicly so others can request to join</span>
              </label>
            </div>
            <p v-if="createFormError" class="form-status err" role="status" aria-live="polite">
              {{ createFormError }}
            </p>
            <div class="auth-actions">
              <ScallopedButton type="submit" :disabled="creating">
                {{ creating ? "Creating…" : "Create network" }}
                <i aria-hidden="true">→</i>
              </ScallopedButton>
            </div>
          </form>
        </div>
      </div>
    </section>
  </main>
</template>
