<script setup>
import { onMounted, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import ScallopedButton from "../components/ScallopedButton.vue";
import SectionHeader from "../components/SectionHeader.vue";
import StatePanel from "../components/StatePanel.vue";
import { ApiError, apiRequest } from "../api/client";
import { sessionExpiredRedirect } from "../session/session";

const route = useRoute();
const router = useRouter();

const conflicts = ref([]);
const state = ref("loading");
const errorMessage = ref("");
const resolvingId = ref(null);

function shortHash(hash) {
  return hash ? `${hash.slice(0, 8)}…` : "";
}

function formatDate(value) {
  if (!value) return "";
  return value.slice(0, 10).replaceAll("-", ".");
}

async function loadConflicts() {
  state.value = "loading";
  errorMessage.value = "";
  try {
    conflicts.value = await apiRequest(`/networks/${route.params.id}/admin/conflicts`);
    state.value = conflicts.value.length ? "list" : "empty";
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      await router.push(sessionExpiredRedirect(route.fullPath));
      return;
    }
    errorMessage.value = error instanceof ApiError ? error.message : "The server did not answer.";
    state.value = "error";
  }
}

async function resolve(conflict, keep) {
  resolvingId.value = conflict.id;
  try {
    await apiRequest(`/networks/${route.params.id}/admin/conflicts/${conflict.id}/resolve`, {
      method: "POST",
      body: { keep },
    });
    await loadConflicts();
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      await router.push(sessionExpiredRedirect(route.fullPath));
      return;
    }
    errorMessage.value = error instanceof ApiError ? error.message : "The server did not answer.";
    state.value = "error";
  } finally {
    resolvingId.value = null;
  }
}

onMounted(loadConflicts);
</script>

<template>
  <main id="main">
    <section class="page-section">
      <div class="wrap">
        <SectionHeader title="CONFLICTS" id="conflicts-title" :level="1" ribbon="Admin resolution" />

        <div v-if="state === 'loading'" class="state-grid">
          <StatePanel state="loading" title="Loading conflicts" />
        </div>
        <div v-else-if="state === 'error'" class="state-grid">
          <StatePanel
            state="error"
            title="Couldn’t load conflicts"
            :message="errorMessage"
            action-label="Try again"
            @action="loadConflicts"
          />
        </div>
        <div v-else-if="state === 'empty'" class="state-grid">
          <StatePanel
            state="empty"
            title="No open conflicts"
            message="Every file in this network resolved cleanly."
          />
        </div>
        <div v-else class="conflict-stack">
          <article v-for="conflict in conflicts" :key="conflict.id" class="conflict-card">
            <div class="conflict-card-head">
              <div class="conflict-meta">
                <strong>{{ conflict.file_path }}</strong>
                · base version v{{ conflict.base_version }}
                · {{ formatDate(conflict.created_at) }}
              </div>
            </div>

            <div class="conflict-grid">
              <div class="conflict-pane">
                <div class="conflict-pane-top">
                  <h3>Main</h3>
                </div>
                <dl class="conflict-kv">
                  <dt>Node</dt>
                  <dd>{{ conflict.main.node_id }}</dd>
                  <dt>Hash</dt>
                  <dd>{{ shortHash(conflict.main.hash) }}</dd>
                </dl>
                <ScallopedButton
                  :id="`keep-main-${conflict.id}`"
                  :disabled="resolvingId === conflict.id"
                  @click="resolve(conflict, 'main')"
                >
                  Keep main
                  <i aria-hidden="true">→</i>
                </ScallopedButton>
              </div>

              <div class="conflict-pane">
                <div class="conflict-pane-top">
                  <h3>Other</h3>
                </div>
                <dl class="conflict-kv">
                  <dt>Node</dt>
                  <dd>{{ conflict.other.node_id }}</dd>
                  <dt>Hash</dt>
                  <dd>{{ shortHash(conflict.other.hash) }}</dd>
                </dl>
                <ScallopedButton
                  :id="`keep-other-${conflict.id}`"
                  :disabled="resolvingId === conflict.id"
                  @click="resolve(conflict, 'other')"
                >
                  Keep other
                  <i aria-hidden="true">→</i>
                </ScallopedButton>
              </div>
            </div>
          </article>
        </div>
      </div>
    </section>
  </main>
</template>
