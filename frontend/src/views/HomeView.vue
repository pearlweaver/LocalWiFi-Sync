<script setup>
import { ref } from "vue";
import ActivityPanel from "../components/ActivityPanel.vue";
import HeroStage from "../components/HeroStage.vue";
import { session } from "../session/session";

const pulseKey = ref(0);

function onTick() {
  pulseKey.value += 1;
}
</script>

<template>
  <main id="main">
    <HeroStage :pulse-key="pulseKey" />

    <section>
      <div class="wrap">
        <p class="lead">
          LocalWiFi-Sync keeps one shared folder identical on every laptop connected to the same Wi-Fi or hotspot.
          No internet is needed. When two people edit the same file, both versions are kept and an admin chooses
          which one stays.
        </p>
        <ActivityPanel @tick="onTick" />
      </div>
    </section>

    <section class="center">
      <div class="wrap">
        <div class="auth-actions" style="justify-content: center">
          <template v-if="session.user">
            <span class="btn-wrap">
              <RouterLink class="btn scalloped" to="/networks">
                Your networks
                <i aria-hidden="true">→</i>
              </RouterLink>
            </span>
            <RouterLink class="btn-ghost" to="/account">Your account</RouterLink>
          </template>
          <template v-else>
            <span class="btn-wrap">
              <RouterLink class="btn scalloped" to="/register">
                Register
                <i aria-hidden="true">→</i>
              </RouterLink>
            </span>
            <RouterLink class="btn-ghost" to="/login">Login</RouterLink>
          </template>
        </div>
      </div>
    </section>
  </main>
</template>
