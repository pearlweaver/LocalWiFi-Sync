<script setup>
import { computed, ref, watch } from "vue";

const props = defineProps({
  pulseKey: { type: Number, default: 0 },
});

const pulse = ref(null);

watch(
  () => props.pulseKey,
  () => {
    const node = pulse.value;
    if (!node) return;
    node.classList.remove("run");
    void node.getBoundingClientRect();
    node.classList.add("run");
  },
);

const meshPoints = computed(() =>
  Array.from({ length: 7 }, (_, index) => ({
    x: ((index + 0.5) / 7) * 100,
    y: 64 + (index % 2 === 0 ? 0 : 4),
    hot: index % 2 === 1,
  })),
);

const meshPath = computed(() =>
  meshPoints.value.map((point, index) => `${index ? "L" : "M"}${point.x} ${point.y}`).join(" "),
);
</script>

<template>
  <div class="hero">
    <div class="hero-outer">
      <span class="star-pin sp-tl" aria-hidden="true">✦</span>
      <span class="star-pin sp-tr" aria-hidden="true">✦</span>
      <span class="star-pin sp-bl" aria-hidden="true">✦</span>
      <span class="star-pin sp-br" aria-hidden="true">✦</span>
      <div class="chain-v cv-l" aria-hidden="true"></div>
      <div class="chain-v cv-r" aria-hidden="true"></div>

      <div class="hero-frame scalloped">
        <div class="panels" aria-hidden="true">
          <div>
            <svg class="panel-sil" viewBox="0 0 120 76" focusable="false">
              <rect x="14" y="2" width="92" height="58" rx="4" fill="currentColor" />
              <rect x="20" y="8" width="80" height="46" rx="1.5" fill="#1C1D22" opacity="0.35" />
              <rect x="2" y="62" width="116" height="9" rx="3" fill="currentColor" />
            </svg>
          </div>
          <div>
            <svg class="panel-sil" viewBox="0 0 120 106" focusable="false">
              <rect x="8" y="2" width="104" height="70" rx="5" fill="currentColor" />
              <rect x="14" y="8" width="92" height="58" rx="1.5" fill="#1C1D22" opacity="0.32" />
              <rect x="53" y="72" width="14" height="22" fill="currentColor" />
              <rect x="34" y="94" width="52" height="8" rx="4" fill="currentColor" />
            </svg>
          </div>
          <div>
            <svg class="panel-sil" viewBox="0 0 120 96" focusable="false">
              <rect x="38" y="2" width="44" height="92" rx="9" fill="currentColor" />
              <rect x="43" y="11" width="34" height="74" rx="3" fill="#1C1D22" opacity="0.32" />
              <rect x="53" y="5" width="14" height="3" rx="1.5" fill="#1C1D22" opacity="0.45" />
            </svg>
          </div>
          <div>
            <svg class="panel-sil" viewBox="0 0 120 104" focusable="false">
              <rect x="22" y="2" width="76" height="100" rx="7" fill="currentColor" />
              <rect x="28" y="9" width="64" height="86" rx="2" fill="#1C1D22" opacity="0.32" />
            </svg>
          </div>
          <div>
            <svg class="panel-sil" viewBox="0 0 120 120" focusable="false">
              <rect x="28" y="2" width="64" height="116" rx="3" fill="currentColor" />
              <path d="M36 14h48v10H36zm0 24h48v10H36zm0 24h48v10H36zm0 24h48v10H36z" fill="#1C1D22" opacity="0.35" />
              <circle cx="78" cy="106" r="3" fill="#FFFFFF" opacity="0.5" />
            </svg>
          </div>
          <div>
            <svg class="panel-sil" viewBox="0 0 120 68" focusable="false">
              <rect x="22" y="2" width="76" height="64" rx="5" fill="currentColor" />
              <rect x="30" y="10" width="60" height="18" rx="2" fill="#1C1D22" opacity="0.3" />
              <rect x="30" y="34" width="60" height="18" rx="2" fill="#1C1D22" opacity="0.3" />
              <circle cx="86" cy="59" r="2.5" fill="#FFFFFF" opacity="0.55" />
            </svg>
          </div>
          <div>
            <svg class="panel-sil" viewBox="0 0 120 62" focusable="false">
              <rect x="22" y="2" width="5" height="38" rx="2.5" transform="rotate(-8 24.5 40)" fill="currentColor" />
              <rect x="93" y="2" width="5" height="38" rx="2.5" transform="rotate(8 95.5 40)" fill="currentColor" />
              <rect x="10" y="38" width="100" height="22" rx="5" fill="currentColor" />
              <circle cx="96" cy="49" r="2.5" fill="#FFFFFF" opacity="0.55" />
              <path d="M22 46h40v6H22z" fill="#1C1D22" opacity="0.3" />
            </svg>
          </div>
        </div>

        <div class="fade"></div>
        <svg class="mesh" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true" focusable="false">
          <path class="mesh-line" :d="meshPath" vector-effect="non-scaling-stroke" />
          <path ref="pulse" class="mesh-pulse" :d="meshPath" pathLength="100" vector-effect="non-scaling-stroke" />
          <g class="mesh-dots">
            <circle
              v-for="(point, index) in meshPoints"
              :key="index"
              :cx="point.x"
              :cy="point.y"
              r="0.8"
              :class="{ hot: point.hot }"
            />
          </g>
        </svg>
        <div class="chain-h c1" aria-hidden="true"></div>

        <div class="emblem">
          <svg class="crest" viewBox="0 0 64 64" fill="none" aria-hidden="true" focusable="false">
            <circle cx="32" cy="32" r="29" stroke="#FFFFFF" stroke-opacity="0.45" stroke-width="1.2" stroke-dasharray="2.5 2.5" />
            <circle cx="32" cy="32" r="24" stroke="#FFFFFF" stroke-width="1.6" />
            <path d="M18 18 A20 20 0 0 1 46 18" stroke="#FF3B81" stroke-width="2.2" stroke-linecap="round" />
            <path d="M46 46 A20 20 0 0 1 18 46" stroke="#FF3B81" stroke-width="2.2" stroke-linecap="round" />
            <circle cx="32" cy="8" r="3" fill="#FF3B81" />
            <circle cx="53" cy="44" r="2.6" fill="#FFFFFF" />
            <circle cx="11" cy="44" r="2.6" fill="#FFFFFF" />
            <text x="32" y="38" text-anchor="middle" font-family="Playfair Display, Georgia, serif" font-weight="700" font-size="20" letter-spacing="-1" fill="#FFFFFF">L<tspan fill="#FF3B81">W</tspan></text>
          </svg>
          <h1 class="word">Local<em>WiFi</em>-Sync</h1>
          <span class="sub-pill">Mesh Folder · Zero Cloud</span>
        </div>
      </div>
    </div>

    <div class="title-row">
      <div class="chain-h" aria-hidden="true"></div>
      <div class="title-lock">
        <small>One folder on every laptop</small>
        <strong>On Your Own Network</strong>
      </div>
      <div class="chain-h" aria-hidden="true"></div>
    </div>

    <div class="hero-bar">
      <p class="tagline">
        <span class="peer-num">5</span>
        <span>online peers syncing on one local network (preview)</span>
      </p>
      <span class="lan-badge"><span class="dot"></span> LOCAL NETWORK · OFFLINE-CAPABLE</span>
    </div>
  </div>
</template>
