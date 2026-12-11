<script setup>
import { onBeforeUnmount, onMounted, ref } from "vue";
import PerforatedFrame from "./PerforatedFrame.vue";

const emit = defineEmits(["tick"]);

const initialRows = [
  { ts: "10:02:11", node: "bob-laptop", verb: "saved", target: "notes.txt (v5)", conflict: false },
  { ts: "10:02:11", node: "alice-pc", verb: "received", target: "notes.txt (v5)", conflict: false },
  { ts: "10:03:40", node: "report.md", verb: "conflict", target: "alice-pc / bob-laptop (base v4)", conflict: true },
  { ts: "10:04:02", node: "carol-pc", verb: "online", target: "192.168.1.24:9000", conflict: false },
];

const samples = [
  { node: "dave-air", verb: "received", target: "schema.sql (v2)", conflict: false },
  { node: "alice-pc", verb: "saved", target: "slides.pdf (v9)", conflict: false },
  { node: "budget.csv", verb: "conflict", target: "carol-pc / dave-air (base v3)", conflict: true },
  { node: "bob-laptop", verb: "verified", target: "checksum #48f1", conflict: false },
];

function prefersReducedMotion() {
  return window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches ?? false;
}

const rows = ref([...initialRows]);
const playing = ref(!prefersReducedMotion());
let sampleIndex = 0;
let timer = null;

function now() {
  return new Date().toTimeString().slice(0, 8);
}

function start() {
  if (timer) return;
  timer = setInterval(() => {
    const sample = samples[sampleIndex % samples.length];
    rows.value = [...rows.value, { ...sample, ts: now() }].slice(-4);
    sampleIndex += 1;
    emit("tick");
  }, 3200);
}

function stop() {
  if (!timer) return;
  clearInterval(timer);
  timer = null;
}

function toggle() {
  playing.value = !playing.value;
  if (playing.value) start();
  else stop();
}

onMounted(() => {
  if (playing.value) start();
});

onBeforeUnmount(stop);
</script>

<template>
  <PerforatedFrame role="region" aria-label="Sync activity stream preview">
    <template #head>
      <span>TCP :9000 · MESH ACTIVITY</span>
      <span>{{ playing ? "ACTIVE STREAM" : "❚❚ PAUSED" }}</span>
    </template>

    <div class="perf-lines">
      <div v-for="(row, index) in rows" :key="`${row.ts}-${index}`" class="log-row" :class="{ 'is-conflict': row.conflict }">
        <span class="ts">{{ row.ts }}</span>
        <span class="node">{{ row.node }}</span>
        <span class="verb">{{ row.verb }}</span>
        <span class="target">{{ row.target }}</span>
      </div>
    </div>

    <button
      class="play-btn"
      type="button"
      :aria-pressed="String(playing)"
      :aria-label="playing ? 'Pause sync log preview' : 'Play sync log preview'"
      @click="toggle"
    >
      <span><span class="cap">P</span>{{ playing ? "AUSE" : "LAY" }}</span>
      <span class="ring" aria-hidden="true">{{ playing ? "❚❚" : "▶" }}</span>
    </button>
  </PerforatedFrame>
</template>
