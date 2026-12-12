<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";

const props = defineProps({
  pulseKey: { type: Number, default: 0 },
});

const frame = ref(null);
const pulse = ref(null);
const size = ref({ w: 0, h: 0 });
let observer = null;

function measure() {
  const el = frame.value;
  if (!el) return;
  const rect = el.getBoundingClientRect();
  size.value = { w: rect.width, h: rect.height };
}

function runPulse() {
  const node = pulse.value;
  if (!node) return;
  node.classList.remove("run");
  void node.getBoundingClientRect();
  node.classList.add("run");
}

watch(() => props.pulseKey, runPulse);

onMounted(() => {
  measure();
  runPulse();
  if (typeof ResizeObserver !== "undefined" && frame.value) {
    observer = new ResizeObserver(measure);
    observer.observe(frame.value);
  } else {
    window.addEventListener("resize", measure);
  }
});

onBeforeUnmount(() => {
  observer?.disconnect();
  window.removeEventListener("resize", measure);
});

const meshPoints = computed(() => {
  const { w, h } = size.value;
  return Array.from({ length: 7 }, (_, index) => ({
    x: ((index + 0.5) / 7) * w,
    y: h * 0.64,
    hot: index % 2 === 1,
  }));
});

const meshPath = computed(() =>
  meshPoints.value.map((point, index) => `${index ? "L" : "M"}${point.x} ${point.y}`).join(" "),
);

const meshViewBox = computed(() => `0 0 ${size.value.w} ${size.value.h}`);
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

      <div ref="frame" class="hero-frame scalloped">
        <div class="panels" aria-hidden="true">
          <div v-for="index in 7" :key="index"></div>
        </div>

        <div class="fade"></div>
        <svg class="mesh" :viewBox="meshViewBox" aria-hidden="true" focusable="false">
          <path class="mesh-line" :d="meshPath" />
          <path ref="pulse" class="mesh-pulse" :d="meshPath" pathLength="100" />
          <g class="mesh-dots">
            <circle
              v-for="(point, index) in meshPoints"
              :key="index"
              :cx="point.x"
              :cy="point.y"
              r="4"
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
