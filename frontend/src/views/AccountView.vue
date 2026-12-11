<script setup>
import { computed, onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import FormField from "../components/FormField.vue";
import RingButton from "../components/RingButton.vue";
import ScallopedButton from "../components/ScallopedButton.vue";
import SectionHeader from "../components/SectionHeader.vue";
import StatePanel from "../components/StatePanel.vue";
import StatusPill from "../components/StatusPill.vue";
import { ApiError, apiRequest } from "../api/client";
import { changePassword, logout, session, sessionExpiredRedirect } from "../session/session";

const router = useRouter();

const networks = ref([]);
const networksState = ref("loading");
const networksError = ref("");

const currentPassword = ref("");
const newPassword = ref("");
const passwordErrors = ref({});
const passwordMessage = ref("");
const passwordBusy = ref(false);

const profile = computed(() => session.user || {});

const createdDate = computed(() => {
  const raw = profile.value.created_at;
  if (!raw) return "";
  const parsed = new Date(raw);
  if (Number.isNaN(parsed.getTime())) return raw;
  return parsed.toLocaleDateString(undefined, { year: "numeric", month: "long", day: "numeric" });
});

function pillTone(role) {
  return role === "admin" ? "gold" : "muted";
}

async function loadNetworks() {
  networksState.value = "loading";
  networksError.value = "";
  try {
    networks.value = await apiRequest("/networks");
    networksState.value = networks.value.length ? "list" : "empty";
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      await router.push(sessionExpiredRedirect("/account"));
      return;
    }
    networksError.value = error instanceof ApiError ? error.message : "The server did not answer.";
    networksState.value = "error";
  }
}

async function submitPassword() {
  passwordErrors.value = {};
  passwordMessage.value = "";
  passwordBusy.value = true;
  try {
    passwordMessage.value = await changePassword(currentPassword.value, newPassword.value);
    currentPassword.value = "";
    newPassword.value = "";
  } catch (error) {
    if (error instanceof ApiError && error.status === 401 && error.code !== "invalid_credentials") {
      await router.push(sessionExpiredRedirect("/account"));
      return;
    }
    if (error instanceof ApiError && error.code === "invalid_credentials") {
      passwordErrors.value = { currentPassword: error.message };
    } else if (error instanceof ApiError && error.fields) {
      passwordErrors.value = error.fields;
    } else if (error instanceof ApiError) {
      passwordMessage.value = error.message;
    } else {
      passwordMessage.value = "The server did not answer.";
    }
  } finally {
    passwordBusy.value = false;
  }
}

async function onLogout() {
  await logout();
  await router.push("/");
}

onMounted(loadNetworks);
</script>

<template>
  <main id="main">
    <section class="page-section">
      <div class="wrap">
        <div class="acct-top">
          <div>
            <SectionHeader title="ACCOUNT" id="account-title" :level="1" />
            <p>Signed in as {{ profile.email }}</p>
            <p class="acct-name">{{ profile.name }}</p>
            <p v-if="createdDate" class="acct-created">Member since {{ createdDate }}</p>
          </div>
          <div class="rings">
            <RingButton label="Log out" @click="onLogout">
              <template #icon>
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true" focusable="false">
                  <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
                  <polyline points="16 17 21 12 16 7" />
                  <line x1="21" y1="12" x2="9" y2="12" />
                </svg>
              </template>
            </RingButton>
          </div>
        </div>
      </div>
    </section>

    <section aria-labelledby="memberships-title">
      <div class="wrap">
        <SectionHeader title="NETWORKS" id="memberships-title" ribbon="Your memberships" />

        <div v-if="networksState === 'loading'" class="state-grid">
          <StatePanel state="loading" title="Loading networks" />
        </div>
        <div v-else-if="networksState === 'error'" class="state-grid">
          <StatePanel
            state="error"
            title="Couldn’t load networks"
            :message="networksError"
            action-label="Try again"
            @action="loadNetworks"
          />
        </div>
        <div v-else-if="networksState === 'empty'" class="state-grid">
          <StatePanel
            state="empty"
            title="No networks yet"
            message="Create or join a network and it will appear here with your role."
          />
        </div>
        <ul v-else class="membership-list">
          <li v-for="network in networks" :key="network.id" class="membership-row">
            <div>
              <h3>{{ network.name }}</h3>
              <p class="row-sub">
                {{ network.member_count }} {{ network.member_count === 1 ? "member" : "members" }}
                · {{ network.open_conflicts }} open
                {{ network.open_conflicts === 1 ? "conflict" : "conflicts" }}
              </p>
            </div>
            <StatusPill :tone="pillTone(network.role)">{{ network.role }}</StatusPill>
          </li>
        </ul>
      </div>
    </section>

    <section aria-labelledby="password-title">
      <div class="wrap">
        <div class="auth-shell">
          <h2 id="password-title"><span class="cap">C</span>HANGE PASSWORD</h2>
          <p class="auth-note">Use at least 12 characters for the new password.</p>

          <form novalidate @submit.prevent="submitPassword">
            <div class="auth-fields">
              <FormField
                id="current-password"
                v-model="currentPassword"
                label="Current password"
                type="password"
                autocomplete="current-password"
                :error="passwordErrors.currentPassword || passwordErrors.current_password"
                required
              />
              <FormField
                id="new-password"
                v-model="newPassword"
                label="New password"
                type="password"
                autocomplete="new-password"
                hint="At least 12 characters."
                :error="passwordErrors.newPassword || passwordErrors.new_password"
                required
              />
            </div>

            <p v-if="passwordMessage" class="form-status" role="status" aria-live="polite">
              {{ passwordMessage }}
            </p>

            <div class="auth-actions">
              <ScallopedButton type="submit" :disabled="passwordBusy">
                {{ passwordBusy ? "Saving…" : "Change password" }}
                <i aria-hidden="true">→</i>
              </ScallopedButton>
            </div>
          </form>
        </div>
      </div>
    </section>
  </main>
</template>
