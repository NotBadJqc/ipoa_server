<script setup>
/** 顶部渐进式模糊遮罩（WARFR TopBlur 同款）：
 * 固定在视口顶部，用 backdrop-filter 模糊滚动经过其身后的内容，
 * 多层叠加 + 垂直渐变 mask，模糊从顶部最强渐进衰减到底部为 0。 */
</script>

<template>
  <div class="top-blur" aria-hidden="true">
    <div class="tb-layer tb-1" />
    <div class="tb-layer tb-2" />
    <div class="tb-layer tb-3" />
    <div class="tb-layer tb-4" />
  </div>
</template>

<style scoped>
.top-blur {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  height: 96px;
  z-index: 800; /* 低于右上角胶囊(900)、高于页面内容 */
  pointer-events: none;
}
.tb-layer {
  position: absolute;
  inset: 0;
  -webkit-backdrop-filter: blur(2px);
  backdrop-filter: blur(2px);
}
.tb-1 {
  -webkit-backdrop-filter: blur(1px);
  backdrop-filter: blur(1px);
  -webkit-mask-image: linear-gradient(to bottom, #000 0%, #000 60%, transparent 100%);
  mask-image: linear-gradient(to bottom, #000 0%, #000 60%, transparent 100%);
}
.tb-2 {
  -webkit-backdrop-filter: blur(3px);
  backdrop-filter: blur(3px);
  -webkit-mask-image: linear-gradient(to bottom, #000 0%, #000 55%, transparent 78%);
  mask-image: linear-gradient(to bottom, #000 0%, #000 55%, transparent 78%);
}
.tb-3 {
  -webkit-backdrop-filter: blur(6px);
  backdrop-filter: blur(6px);
  -webkit-mask-image: linear-gradient(to bottom, #000 0%, #000 30%, transparent 55%);
  mask-image: linear-gradient(to bottom, #000 0%, #000 30%, transparent 55%);
}
.tb-4 {
  -webkit-backdrop-filter: blur(10px);
  backdrop-filter: blur(10px);
  -webkit-mask-image: linear-gradient(to bottom, #000 0%, #000 12%, transparent 34%);
  mask-image: linear-gradient(to bottom, #000 0%, #000 12%, transparent 34%);
}
@media (max-width: 720px) {
  .top-blur { height: 72px; }
}
</style>
