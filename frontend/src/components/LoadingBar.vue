<script setup>
import { loadingActive, loadingProgress } from '../composables/loadingBar'
</script>

<template>
  <div class="topbar" :class="{ active: loadingActive }">
    <div class="bar" :style="{ width: loadingProgress + '%' }" />
  </div>
</template>

<style scoped>
.topbar {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  height: 3px;
  z-index: 2000;
  opacity: 0;
  transition: opacity 0.2s ease;
  pointer-events: none;
}
.topbar.active {
  opacity: 1;
}
.bar {
  height: 100%;
  background: linear-gradient(90deg, var(--accent), var(--accent-hover));
  box-shadow: 0 0 8px var(--accent);
  transition: width 0.2s ease;
}
</style>
