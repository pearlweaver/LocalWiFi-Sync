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

const discoverItems = ref([]);
const discoverState = ref("loading");
const discoverError = ref("");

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

const requestOpen = ref(false);
const requestTarget = ref(null);
const requestFolder = ref("");
const requestErrors = ref({});
const requestFormError = ref("");
const requesting = ref(false);
const requestOpener = ref(null);
const requestFolderInput = ref(null);

const joinOpen = ref(false);
const joinToken = ref("");
const joinFolder = ref("");
const joinErrors = ref({});
const joinFormError = ref("");
const joining = ref(false);
const joinOpener = ref(null);
const joinTokenInput = ref(null);

const requestsOpen = ref(false);
const requestsNetwork = ref(null);
const requests = ref([]);
const requestsState = ref("loading");
const requestsError = ref("");
const requestsTitle = ref(null);
const deciding = ref(null);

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

async function loadDiscover() {
  discoverState.value = "loading";
  discoverError.value = "";
  try {
    discoverItems.value = await apiRequest("/networks/discover");
    discoverState.value = discoverItems.value.length ? "list" : "empty";
  } catch (error) {
    if (handleAuthError(error)) return;
    discoverError.value = error instanceof ApiError ? error.message : "The server did not answer.";
    discoverState.value = "error";
  }
}

async function openCreate() {
  joinOpen.value = false;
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

async function openRequest(network) {
  requestTarget.value = network;
  requestFolder.value = "";
  requestErrors.value = {};
  requestFormError.value = "";
  requestOpen.value = true;
  await nextTick();
  requestFolderInput.value?.focus();
}

async function closeRequest() {
  requestOpen.value = false;
  await nextTick();
  requestOpener.value?.focus();
}

function applyError(error, errorsRef, formErrorRef) {
  if (error instanceof ApiError && error.fields) {
    errorsRef.value = error.fields;
  } else if (error instanceof ApiError && error.code === "folder_mismatch") {
    errorsRef.value = { folder: error.message };
  } else if (error instanceof ApiError) {
    formErrorRef.value = error.message;
  } else {
    formErrorRef.value = "The server did not answer.";
  }
}

async function submitRequest() {
  requestErrors.value = {};
  requestFormError.value = "";
  requesting.value = true;
  try {
    await apiRequest(`/networks/${requestTarget.value.id}/join-requests`, {
      method: "POST",
      body: { folder: requestFolder.value },
    });
    await closeRequest();
    await loadDiscover();
  } catch (error) {
    if (handleAuthError(error)) return;
    applyError(error, requestErrors, requestFormError);
  } finally {
    requesting.value = false;
  }
}

async function openJoin() {
  createOpen.value = false;
  joinToken.value = "";
  joinFolder.value = "";
  joinErrors.value = {};
  joinFormError.value = "";
  joinOpen.value = true;
  await nextTick();
  joinTokenInput.value?.focus();
}

async function closeJoin() {
  joinOpen.value = false;
  await nextTick();
  joinOpener.value?.focus();
}

async function submitJoin() {
  joinErrors.value = {};
  joinFormError.value = "";
  joining.value = true;
  try {
    await apiRequest("/networks/join", {
      method: "POST",
      body: { token: joinToken.value, folder: joinFolder.value },
    });
    await closeJoin();
    await Promise.all([loadNetworks(), loadDiscover()]);
  } catch (error) {
    if (handleAuthError(error)) return;
    applyError(error, joinErrors, joinFormError);
  } finally {
    joining.value = false;
  }
}

async function openRequests(network) {
  requestsNetwork.value = network;
  requestsOpen.value = true;
  await loadRequests();
  await nextTick();
  requestsTitle.value?.focus();
}

async function closeRequests() {
  const id = requestsNetwork.value?.id;
  requestsOpen.value = false;
  await nextTick();
  if (id) document.getElementById(`manage-requests-${id}`)?.focus();
}

async function loadRequests() {
  requestsState.value = "loading";
  requestsError.value = "";
  try {
    requests.value = await apiRequest(`/networks/${requestsNetwork.value.id}/admin/requests`);
    requestsState.value = requests.value.length ? "list" : "empty";
  } catch (error) {
    if (handleAuthError(error)) return;
    requestsError.value = error instanceof ApiError ? error.message : "The server did not answer.";
    requestsState.value = "error";
  }
}

async function decideRequest(request, approve) {
  deciding.value = request.id;
  try {
    await apiRequest(`/networks/${requestsNetwork.value.id}/admin/requests/${request.id}`, {
      method: "POST",
      body: { approve },
    });
    await loadRequests();
  } catch (error) {
    if (handleAuthError(error)) return;
    requestsError.value = error instanceof ApiError ? error.message : "The server did not answer.";
    requestsState.value = "error";
  } finally {
    deciding.value = null;
  }
}

onMounted(() => {
  loadNetworks();
  loadDiscover();
});
</script>

<template>
  <main id="main">
    <section class="page-section">
      <div class="wrap networks-page">
        <div class="networks-head">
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
            <button
              id="open-join-invite"
              ref="joinOpener"
              class="btn-ghost"
              type="button"
              :aria-expanded="String(joinOpen)"
              aria-controls="join-drawer"
              @click="openJoin"
            >
              Join by invite
            </button>
          </div>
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
              <button
                v-if="network.role === 'admin'"
                :id="`manage-requests-${network.id}`"
                class="btn-ghost"
                type="button"
                :aria-expanded="String(requestsOpen && requestsNetwork?.id === network.id)"
                aria-controls="requests-drawer"
                @click="openRequests(network)"
              >
                Requests
              </button>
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
        <div v-show="joinOpen" id="join-drawer" class="drawer">
          <div class="drawer-head">
            <h2>Join by invite</h2>
            <button class="btn-ghost" type="button" @click="closeJoin">Close</button>
          </div>
          <form id="join-form" novalidate @submit.prevent="submitJoin">
            <div class="drawer-fields-2">
              <FormField
                id="invite-token"
                ref="joinTokenInput"
                v-model="joinToken"
                label="Invite token"
                :error="joinErrors.token"
                required
              />
              <FormField
                id="join-folder"
                v-model="joinFolder"
                label="Your folder"
                hint="It must have the same folder name as the network folder."
                :error="joinErrors.folder"
                required
              />
            </div>
            <p v-if="joinFormError" class="form-status err" role="status" aria-live="polite">
              {{ joinFormError }}
            </p>
            <div class="auth-actions">
              <ScallopedButton type="submit" :disabled="joining">
                {{ joining ? "Joining…" : "Join network" }}
                <i aria-hidden="true">→</i>
              </ScallopedButton>
            </div>
          </form>
        </div>

        <div v-show="requestsOpen" id="requests-drawer" class="drawer">
          <div class="drawer-head">
            <h2 ref="requestsTitle" tabindex="-1">Requests for {{ requestsNetwork?.name }}</h2>
            <button class="btn-ghost" type="button" @click="closeRequests">Close</button>
          </div>
          <div v-if="requestsState === 'loading'">
            <StatePanel state="loading" title="Loading requests" />
          </div>
          <div v-else-if="requestsState === 'error'">
            <StatePanel
              state="error"
              title="Couldn’t load requests"
              :message="requestsError"
              action-label="Try again"
              @action="loadRequests"
            />
          </div>
          <div v-else-if="requestsState === 'empty'">
            <StatePanel state="empty" title="No pending requests" message="New requests to join appear here for approval." />
          </div>
          <ul v-else class="request-list">
            <li v-for="request in requests" :key="request.id" class="request-row">
              <div>
                <h3>{{ request.user_name }}</h3>
                <p class="network-meta">
                  {{ request.user_email }} · Folder: {{ request.folder }}
                </p>
              </div>
              <div class="network-card-actions">
                <button
                  :id="`approve-request-${request.id}`"
                  class="btn-ghost"
                  type="button"
                  :disabled="deciding === request.id"
                  :aria-label="`Approve ${request.user_name}`"
                  @click="decideRequest(request, true)"
                >
                  Approve
                </button>
                <button
                  :id="`deny-request-${request.id}`"
                  class="btn-ghost"
                  type="button"
                  :disabled="deciding === request.id"
                  :aria-label="`Deny ${request.user_name}`"
                  @click="decideRequest(request, false)"
                >
                  Deny
                </button>
              </div>
            </li>
          </ul>
        </div>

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

        <SectionHeader class="discover-head" title="DISCOVER" id="discover-title" :level="2" ribbon="Visible on this LAN" />
        <div v-if="discoverState === 'loading'" class="state-grid">
          <StatePanel state="loading" title="Looking for networks" />
        </div>
        <div v-else-if="discoverState === 'error'" class="state-grid">
          <StatePanel
            state="error"
            title="Couldn’t load discoverable networks"
            :message="discoverError"
            action-label="Try again"
            @action="loadDiscover"
          />
        </div>
        <div v-else-if="discoverState === 'empty'" class="state-grid">
          <StatePanel
            state="empty"
            title="No visible networks"
            message="Networks shared by others on this server appear here. Join a hidden one with an invite."
          />
        </div>
        <ul v-else class="network-list">
          <li v-for="item in discoverItems" :key="item.id" class="network-card">
            <div>
              <h3>{{ item.name }}</h3>
              <p v-if="item.description" class="network-description">{{ item.description }}</p>
              <p class="network-meta">
                Folder: {{ item.folder_name }}
                · {{ item.member_count }} {{ item.member_count === 1 ? "member" : "members" }}
              </p>
            </div>
            <div class="network-card-actions">
              <StatusPill v-if="item.requested" tone="gold">Pending</StatusPill>
              <button
                v-else
                :id="`request-join-${item.id}`"
                class="btn-ghost"
                type="button"
                @click="openRequest(item)"
              >
                Request to join
              </button>
            </div>
          </li>
        </ul>

        <div v-show="requestOpen" id="request-drawer" class="drawer">
          <div class="drawer-head">
            <h2>Request to join {{ requestTarget?.name }}</h2>
            <button class="btn-ghost" type="button" @click="closeRequest">Close</button>
          </div>
          <form id="request-form" novalidate @submit.prevent="submitRequest">
            <div class="drawer-fields-2">
              <FormField
                id="request-folder"
                ref="requestFolderInput"
                v-model="requestFolder"
                label="Your folder"
                :hint="`Must be named ${requestTarget?.folder_name ?? ''}, with the same files or none.`"
                :error="requestErrors.folder"
                required
              />
            </div>
            <p v-if="requestFormError" class="form-status err" role="status" aria-live="polite">
              {{ requestFormError }}
            </p>
            <div class="auth-actions">
              <ScallopedButton type="submit" :disabled="requesting">
                {{ requesting ? "Requesting…" : "Send request" }}
                <i aria-hidden="true">→</i>
              </ScallopedButton>
            </div>
          </form>
        </div>

      </div>
    </section>
  </main>
</template>
