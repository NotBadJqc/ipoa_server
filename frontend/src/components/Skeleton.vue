<script setup>
/** 通用骨架屏：纯 CSS 实现（无组件库依赖），保持 variant/rows/width 调用约定。
 *  variant: text | card | list | table */
defineProps({
  variant: { type: String, default: 'text' },
  rows: { type: Number, default: 3 },
  width: { type: String, default: '' },
})

const TEXT_WIDTHS = ['100%', '92%', '96%', '88%', '94%', '90%']
const CARD_WIDTHS = ['40%', '90%', '70%']
const LIST_WIDTHS = ['35%', '80%']
</script>

<template>
  <div class="sk-wrap" aria-hidden="true">
    <template v-if="variant === 'text'">
      <div
        v-for="i in rows"
        :key="i"
        class="sk-block sk-line"
        :style="{ width: TEXT_WIDTHS[(i - 1) % TEXT_WIDTHS.length] }"
      />
    </template>
    <template v-else-if="variant === 'card'">
      <div class="sk-block sk-card-thumb" />
      <div
        v-for="(w, i) in CARD_WIDTHS"
        :key="i"
        class="sk-block sk-line"
        :style="{ width: w }"
      />
    </template>
    <template v-else-if="variant === 'list'">
      <div v-for="i in rows" :key="i" class="sk-list-item">
        <div class="sk-block sk-avatar" />
        <div class="sk-list-body">
          <div
            v-for="(w, j) in LIST_WIDTHS"
            :key="j"
            class="sk-block sk-line"
            :style="{ width: w }"
          />
        </div>
        <div class="sk-block sk-btn" />
      </div>
    </template>
    <template v-else-if="variant === 'table'">
      <div v-for="i in rows" :key="i" class="sk-row">
        <div v-for="j in 5" :key="j" class="sk-block sk-line sk-cell" />
      </div>
    </template>
    <template v-else>
      <div class="sk-block sk-line" :style="width ? { width } : undefined" />
    </template>
  </div>
</template>

<style scoped>
.sk-wrap { display: block; width: 100%; }
.sk-block {
  position: relative;
  overflow: hidden;
  background: var(--canvas-subtle, #e9efec);
  border-radius: 6px;
}
.sk-block::after {
  content: '';
  position: absolute;
  inset: 0;
  transform: translateX(-100%);
  background: linear-gradient(
    90deg,
    transparent,
    var(--canvas-inset, rgba(255, 255, 255, 0.55)),
    transparent
  );
  animation: sk-shimmer 1.4s ease-in-out infinite;
}
@keyframes sk-shimmer {
  100% { transform: translateX(100%); }
}
.sk-line {
  height: 14px;
  margin: 7px 0;
}
.sk-card-thumb {
  display: block;
  width: 100%;
  height: 120px;
  margin-bottom: 14px;
  border-radius: 8px;
}
.sk-list-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 4px;
}
.sk-avatar {
  flex: none;
  width: 32px;
  height: 32px;
  border-radius: 50%;
}
.sk-list-body { flex: 1; min-width: 0; }
.sk-btn { flex: none; width: 60px; height: 30px; border-radius: 6px; }
.sk-row {
  display: flex;
  gap: 12px;
  padding: 12px 0;
  border-bottom: 1px solid var(--border-muted, #eaeef2);
}
.sk-cell { flex: 1; }
</style>
