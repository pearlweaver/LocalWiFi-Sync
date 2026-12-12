<script setup>
import { useRoute } from "vue-router";
import { session } from "../session/session";
import ChainRule from "./ChainRule.vue";
import StippleDivider from "./StippleDivider.vue";

const route = useRoute();

function current(path) {
  return route.path === path ? "page" : undefined;
}
</script>

<template>
  <StippleDivider />
  <footer>
    <div class="fmark" aria-hidden="true">LocalWiFi-Sync</div>
    <div class="wrap">
      <div class="f1">
        <div class="flogo">
          <svg class="flogo-mark" viewBox="0 0 64 64" fill="none" aria-hidden="true" focusable="false">
            <circle cx="32" cy="32" r="29" stroke="#8C92A4" stroke-width="1.2" stroke-dasharray="2.5 2.5" />
            <circle cx="32" cy="32" r="24" stroke="#FFFFFF" stroke-width="1.6" />
            <path d="M18 18 A20 20 0 0 1 46 18" stroke="#D81B60" stroke-width="2.2" stroke-linecap="round" />
            <path d="M46 46 A20 20 0 0 1 18 46" stroke="#D81B60" stroke-width="2.2" stroke-linecap="round" />
            <circle cx="32" cy="8" r="3" fill="#D81B60" />
            <circle cx="53" cy="44" r="2.6" fill="#FFFFFF" />
            <circle cx="11" cy="44" r="2.6" fill="#FFFFFF" />
            <text x="32" y="38" text-anchor="middle" font-family="Playfair Display, Georgia, serif" font-weight="700" font-size="20" letter-spacing="-1" fill="#FFFFFF">L<tspan fill="#D81B60">W</tspan></text>
          </svg>
          <div>
            Local<em>WiFi</em>-Sync
            <small>Peer-to-Peer LAN Folder Sync</small>
          </div>
        </div>
        <nav class="fnav" aria-label="Footer">
          <RouterLink to="/" :aria-current="current('/')">Home<small>Overview</small></RouterLink>
          <RouterLink to="/networks" :aria-current="current('/networks')">Networks<small>Memberships</small></RouterLink>
          <template v-if="session.user">
            <RouterLink to="/account" :aria-current="current('/account')">Account<small>Memberships</small></RouterLink>
          </template>
        </nav>
      </div>

      <div class="f2">
        <div>MIT License · LocalWiFi-Sync</div>
        <div class="f2-links">
          <a href="https://github.com/pearlweaver/LocalWiFi-Sync" target="_blank" rel="noreferrer">GitHub Repository</a>
          <a href="https://github.com/pearlweaver/LocalWiFi-Sync/blob/main/docs/API.md" target="_blank" rel="noreferrer">API Documentation</a>
        </div>
      </div>
    </div>
    <ChainRule />
  </footer>
</template>