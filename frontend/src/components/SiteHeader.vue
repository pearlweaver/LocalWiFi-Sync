<script setup>
import { useRoute } from "vue-router";
import { session } from "../session/session";

const route = useRoute();

function current(path) {
  return route.path === path ? "page" : undefined;
}
</script>

<template>
  <header>
    <RouterLink class="brand" to="/" aria-label="LocalWiFi-Sync home">
      <svg class="brand-mark" viewBox="0 0 64 64" fill="none" aria-hidden="true" focusable="false">
        <circle cx="32" cy="32" r="29" stroke="#8C92A4" stroke-width="1.2" stroke-dasharray="2.5 2.5" />
        <circle cx="32" cy="32" r="24" stroke="#1A1A1A" stroke-width="1.6" />
        <path d="M18 18 A20 20 0 0 1 46 18" stroke="#D81B60" stroke-width="2" stroke-linecap="round" />
        <path d="M46 46 A20 20 0 0 1 18 46" stroke="#D81B60" stroke-width="2" stroke-linecap="round" />
        <circle cx="32" cy="8" r="3" fill="#D81B60" />
        <circle cx="53" cy="44" r="2.6" fill="#1A1A1A" />
        <circle cx="11" cy="44" r="2.6" fill="#1A1A1A" />
        <text x="32" y="38" text-anchor="middle" font-family="Playfair Display, Georgia, serif" font-weight="700" font-size="20" letter-spacing="-1" fill="#1A1A1A">L<tspan fill="#D81B60">W</tspan></text>
      </svg>
      <div class="brand-text">
        <small>LAN MESH SYNCHRONIZATION</small>
        <span>Local<b>WiFi</b>-Sync</span>
      </div>
    </RouterLink>

    <nav aria-label="Main">
      <RouterLink to="/" :aria-current="current('/')">HOME</RouterLink>
      <template v-if="session.user">
        <RouterLink to="/networks" :aria-current="current('/networks')">NETWORKS</RouterLink>
        <RouterLink to="/account" :aria-current="current('/account')">ACCOUNT</RouterLink>
      </template>
      <template v-else>
        <RouterLink to="/login" :aria-current="current('/login')">LOGIN</RouterLink>
        <RouterLink to="/register" :aria-current="current('/register')">REGISTER</RouterLink>
      </template>
    </nav>
  </header>
</template>
