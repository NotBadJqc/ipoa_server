<script setup>
/**
 * 新通知侧边划入弹窗层：固定于屏幕右侧，卡片从右缘滑入；
 * 点击卡片跳转通知链接并关闭，右上角可手动关闭。
 */
import { useRouter } from 'vue-router'
import { notifPopups, dismissNotifPopup } from '../stores/notifPopup'

const router = useRouter()

function onClick(p) {
  dismissNotifPopup(p.id)
  if (p.link) router.push(p.link)
}
</script>

<template>
  <Teleport to="body">
    <div class="npop-wrap" aria-live="polite">
      <TransitionGroup name="npop">
        <div
          v-for="p in notifPopups.items"
          :key="p.id"
          class="npop-item"
          role="status"
          @click="onClick(p)"
        >
          <span class="npop-ico">
            <UIcon name="i-lucide-bell" class="npop-ico-svg" />
          </span>
          <span class="npop-main">
            <span class="npop-title">{{ p.title }}</span>
            <span v-if="p.body" class="npop-body">{{ p.body }}</span>
          </span>
          <button class="npop-close" title="关闭" @click.stop="dismissNotifPopup(p.id)">
            <UIcon name="i-lucide-x" />
          </button>
        </div>
      </TransitionGroup>
    </div>
  </Teleport>
</template>

<style scoped>
.npop-wrap {
  position: fixed;
  top: 84px;
  right: 20px;
  z-index: 2400; /* 模态1500/弹出1600/加载2000 之上，toast 2500 之下 */
  display: flex;
  flex-direction: column;
  gap: 10px;
  width: min(340px, calc(100vw - 40px));
  pointer-events: none;
}
.npop-item {
  pointer-events: auto;
  display: flex;
  align-items: flex-start;
  gap: 10px;
  width: 100%;
  padding: 12px 14px;
  background: var(--canvas-overlay);
  border: 1px solid var(--border-default);
  border-radius: 12px;
  box-shadow: var(--shadow-lg);
  cursor: pointer;
  transition: border-color 0.2s ease, box-shadow 0.2s ease, background-color 0.2s ease;
}
.npop-item:hover { border-color: var(--accent); background-color: var(--canvas-subtle); }
.npop-ico {
  flex: 0 0 auto;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 30px;
  height: 30px;
  color: var(--accent);
  background: var(--canvas-inset);
  border: 1px solid var(--border-muted);
  border-radius: 9px;
}
.npop-ico-svg { width: 15px; height: 15px; }
.npop-main { flex: 1 1 auto; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.npop-title {
  font-size: 13.5px;
  font-weight: 700;
  color: var(--fg-default);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.npop-body {
  font-size: 12.5px;
  line-height: 1.5;
  color: var(--fg-muted);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.npop-close {
  flex: 0 0 auto;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  border: none;
  background: transparent;
  color: var(--fg-muted);
  border-radius: 6px;
  cursor: pointer;
}
.npop-close:hover { background: var(--canvas-subtle); color: var(--fg-default); }
.npop-close svg, .npop-close .icon { width: 13px; height: 13px; }

/* 右侧滑入（缓动无回弹）/ 滑出（渐隐右移），离场绝对定位保证其余卡片平滑补位 */
.npop-enter-active { transition: opacity 0.3s ease, transform 0.3s cubic-bezier(0.16, 1, 0.3, 1); }
.npop-leave-active {
  transition: opacity 0.25s ease, transform 0.25s ease;
  position: absolute;
  right: 0;
}
.npop-move { transition: transform 0.3s cubic-bezier(0.16, 1, 0.3, 1); }
.npop-enter-from { opacity: 0; transform: translateX(16px); }
.npop-leave-to { opacity: 0; transform: translateX(16px); }

@media (max-width: 720px) {
  .npop-wrap { top: 72px; right: 12px; }
}
@media (prefers-reduced-motion: reduce) {
  .npop-enter-active, .npop-leave-active, .npop-move { transition: none; }
  .npop-enter-from, .npop-leave-to { transform: none; filter: none; }
}
</style>
