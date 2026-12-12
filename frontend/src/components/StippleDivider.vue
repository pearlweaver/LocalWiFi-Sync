<script setup>
// Granular fade into the dark footer.
// The #stipple-grain filter generates fresh noise (no repeating tile) and keeps a dot only
// where noise + local density crosses a threshold. Density comes from the blurred wave
// shape in ornaments.css, so grain is sparse on the hill tops and solid at the footer.
</script>

<template>
  <div class="stipple-divider" aria-hidden="true">
    <svg class="stipple-defs" width="0" height="0" focusable="false">
      <filter id="stipple-grain" x="0" y="0" width="100%" height="100%" color-interpolation-filters="sRGB">
        <feTurbulence type="fractalNoise" baseFrequency="0.8" numOctaves="2" seed="11" result="noise" />
        <feColorMatrix in="noise" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  1 0 0 0 0" result="noiseAlpha" />
        <feComposite in="SourceAlpha" in2="noiseAlpha" operator="arithmetic" k1="0" k2="1" k3="1" k4="-0.5" result="sum" />
        <feComponentTransfer in="sum" result="dots">
          <feFuncA type="linear" slope="40" intercept="-20" />
        </feComponentTransfer>
        <feFlood flood-color="#141414" result="ink" />
        <feComposite in="ink" in2="dots" operator="in" />
      </filter>
    </svg>
    <div class="stipple-grain"></div>
  </div>
</template>