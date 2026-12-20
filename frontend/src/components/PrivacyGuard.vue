<script setup>
/**
 * WACLOS 隐私遮蔽层（引擎接入点）。
 *
 * 浏览器没有被动的“正在被录屏 / 正在被截图”检测 API，因此 WACLOS 以可观测信号
 * 作为代理触发，覆盖旁观、投屏、录屏与截图（含 macOS Cmd+Shift+3/4/5 截图）的
 * 主要窃取窗口：
 *  1. 鼠标指针移出页面（relatedTarget 为 null）；
 *  2. 窗口失焦 / 页面不可见（切标签页、最小化、切到其他 App）；
 *  3. 焦点不在输入框时，按下键盘上的任意键；
 *  4. 鼠标右键、侧键（前进 / 后退键）同样触发，侧键同时拦截其默认导航行为。
 * 鼠标左键仅用于解除遮罩。
 *
 * 引擎接入页面同时禁用 F12、开发者工具快捷键与右键菜单。
 * 遮罩 pointer-events: none，不拦截任何用户操作；DOM 渲染层遮罩可被系统截图截获。
 */
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
import { useAuth } from '../stores/auth'

const auth = useAuth()

/** WACLOS 徽标固定使用 WARFR favicon（已复制为本站 /waclos-logo.svg） */
const WACLOS_LOGO = '/waclos-logo.svg'

const uid = `pg-${Math.random().toString(36).slice(2)}-${Date.now().toString(36)}`

const active = ref(false)
const popOpen = ref(false)

const features = computed(() => auth.meta?.waclos?.features || [
  'HTTPS（TLS）传输加密与 CSP/HSTS 全套隐私安全响应头',
  '手机号 / 邮箱 / IP 动态脱敏，完整 IP 仅本人显式查看',
  '口令 PBKDF2-SHA256 加盐哈希与一次性令牌化凭证',
  '滑块人机校验 + 登录失败锁定，拦截爬虫与撞库',
  '离屏 / 失焦 / 疑似录屏超高斯半径视觉遮蔽',
  '数据最小化采集，默认不收集多余信息',
])

function engage() { active.value = true }
function release() { active.value = false }

function isEditableFocused() {
  return isEditableEl(document.activeElement)
}

function isEditableEl(el) {
  if (!el) return false
  if (el.isContentEditable) return true
  return !!el.closest?.('input, textarea, select')
}

const EDITABLE_POINTER_WINDOW_MS = 800
let lastEditablePointerAt = 0
function markEditablePointer(e) {
  if (isEditableEl(e.target)) {
    lastEditablePointerAt = Date.now()
  }
}
function recentlyTouchedEditable() {
  return lastEditablePointerAt > 0 && Date.now() - lastEditablePointerAt < EDITABLE_POINTER_WINDOW_MS
}

function onDocMouseLeave(e) {
  if (!e.relatedTarget) engage()
}

function onVisibilityChange() {
  if (document.visibilityState !== 'visible') engage()
  else release()
}

function onKeydown(e) {
  const key = (e.key || '').toUpperCase()
  const mod = e.ctrlKey || e.metaKey

  if (popOpen.value && key === 'ESCAPE') {
    popOpen.value = false
    return
  }

  if (key === 'F12') {
    e.preventDefault()
    engage()
    return
  }
  if (mod && (key === 'I' || key === 'J' || key === 'C') && (e.shiftKey || e.altKey)) {
    e.preventDefault()
    engage()
    return
  }

  if (isEditableFocused() || isEditableEl(e.target) || recentlyTouchedEditable()) return
  engage()
}

function onMousedown(e) {
  markEditablePointer(e)
  if (e.button === 0) {
    release()
    return
  }
  engage()
  if (e.button !== 2) e.preventDefault()
}

function onContextMenu(e) {
  engage()
  e.preventDefault()
}

function onTouchMove(e) {
  for (let i = 0; i < e.changedTouches.length; i++) {
    const tch = e.changedTouches[i]
    if (
      tch.clientY < -10 || tch.clientY > window.innerHeight + 10 ||
      tch.clientX < -10 || tch.clientX > window.innerWidth + 10
    ) {
      engage()
      return
    }
  }
}

function onTouchCancel() {
  engage()
}

onMounted(() => {
  document.documentElement.addEventListener('mouseleave', onDocMouseLeave)
  document.documentElement.addEventListener('mouseenter', release)
  window.addEventListener('blur', engage)
  window.addEventListener('focus', release)
  document.addEventListener('visibilitychange', onVisibilityChange)
  window.addEventListener('keydown', onKeydown, true)
  window.addEventListener('mousedown', onMousedown, true)
  window.addEventListener('auxclick', onMousedown, true)
  window.addEventListener('contextmenu', onContextMenu, true)
  window.addEventListener('touchstart', markEditablePointer, { passive: true })
  window.addEventListener('touchmove', onTouchMove, { passive: true })
  window.addEventListener('touchcancel', onTouchCancel, { passive: true })
  window.addEventListener('pagehide', engage)
  window.addEventListener('pageshow', release)
  document.addEventListener('freeze', engage)
  document.addEventListener('resume', release)
})

onBeforeUnmount(() => {
  document.documentElement.removeEventListener('mouseleave', onDocMouseLeave)
  document.documentElement.removeEventListener('mouseenter', release)
  window.removeEventListener('blur', engage)
  window.removeEventListener('focus', release)
  document.removeEventListener('visibilitychange', onVisibilityChange)
  window.removeEventListener('keydown', onKeydown, true)
  window.removeEventListener('mousedown', onMousedown, true)
  window.removeEventListener('auxclick', onMousedown, true)
  window.removeEventListener('contextmenu', onContextMenu, true)
  window.removeEventListener('touchstart', markEditablePointer)
  window.removeEventListener('touchmove', onTouchMove)
  window.removeEventListener('touchcancel', onTouchCancel)
  window.removeEventListener('pagehide', engage)
  window.removeEventListener('pageshow', release)
  document.removeEventListener('freeze', engage)
  document.removeEventListener('resume', release)

  active.value = false
  popOpen.value = false
  document.querySelectorAll(`[data-pg-uid="${uid}"]`).forEach((el) => el.remove())
})
</script>

<template>
  <Teleport to="body">
    <div :data-pg-uid="uid" class="privacy-guard" :class="{ 'is-active': active }" aria-hidden="true">
      <div class="pg-blur"></div>
      <div class="pg-content">
        <img :src="WACLOS_LOGO" class="pg-logo" alt="" />
        <div class="pg-title">WACLOS 引擎正在全力保护您的隐私</div>
        <div class="pg-desc">检测到指针离屏、窗口失焦或截图录屏按键，页面内容已自动遮蔽；返回页面即可恢复显示。</div>
      </div>
    </div>
  </Teleport>

  <Teleport to="body">
    <UButton :data-pg-uid="uid" class="waclos-fab" color="neutral" variant="outline" size="sm" @click.stop="popOpen = !popOpen">
      <img :src="WACLOS_LOGO" class="wb-icon" alt="" />
      <span>WACLOS 引擎将全力保护您的隐私</span>
    </UButton>
  </Teleport>

  <Teleport to="body">
    <Transition name="waclos-pop">
      <div v-if="popOpen" :data-pg-uid="uid" class="waclos-pop-wrap">
        <div class="waclos-pop-mask" @click="popOpen = false"></div>
        <div class="waclos-pop" @click.stop>
          <div class="wp-head">
            <img :src="WACLOS_LOGO" class="wp-logo" alt="" />
            <div class="wp-head-text">
              <div class="wp-name">
                WACLOS
                <span class="wp-ver">v{{ auth.meta?.waclos?.version || '1.0.0' }}</span>
              </div>
              <div class="wp-full">WARFR Confidential Layer & Obfuscation Shield</div>
            </div>
          </div>
          <p class="wp-desc">WACLOS（WARFR Confidential Layer & Obfuscation Shield，沃盾机密层与混淆护盾）是 WARFR 自主研发的一款 Python 用户隐私保护引擎，深度内嵌于平台的每一次请求与页面渲染。引擎以“数据最小化、传输加密、全程脱敏、离屏遮蔽”为核心设计原则。</p>
          <ul class="wp-features">
            <li v-for="(f, i) in features" :key="i">
              <UIcon name="i-lucide-circle-check" class="wp-check" />
              <span>{{ f }}</span>
            </li>
          </ul>
          <div class="wp-foot">WARFR 自研 Python 用户隐私保护引擎</div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.privacy-guard {
  position: fixed;
  inset: 0;
  z-index: 99999;
  pointer-events: none;
  overflow: hidden;
  opacity: 0;
  visibility: hidden;
  transition: opacity 0.3s ease, visibility 0s linear 0.3s;
}
.privacy-guard.is-active {
  opacity: 1;
  visibility: visible;
  transition: opacity 0.12s ease, visibility 0s;
}

.pg-blur {
  position: absolute;
  inset: -40px;
  opacity: 0;
  background:
    radial-gradient(1200px 600px at 50% -10%, rgba(7, 107, 91, 0.14), transparent 70%),
    rgba(246, 248, 250, 0.62);
  -webkit-backdrop-filter: blur(0px) saturate(1) brightness(1);
  backdrop-filter: blur(0px) saturate(1) brightness(1);
  transition:
    -webkit-backdrop-filter 0.3s ease,
    backdrop-filter 0.3s ease,
    opacity 0.3s ease;
}
.privacy-guard.is-active .pg-blur {
  opacity: 1;
  -webkit-backdrop-filter: blur(64px) saturate(0.4) brightness(1.06);
  backdrop-filter: blur(64px) saturate(0.4) brightness(1.06);
  transition:
    -webkit-backdrop-filter 0.16s cubic-bezier(0.2, 0.7, 0.3, 1),
    backdrop-filter 0.16s cubic-bezier(0.2, 0.7, 0.3, 1),
    opacity 0.12s ease;
}

.pg-content {
  position: relative;
  height: 100%;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  padding: 24px;
  opacity: 0;
  transform: translateY(8px) scale(0.97);
  transition: opacity 0.2s ease, transform 0.2s ease;
}
.privacy-guard.is-active .pg-content {
  opacity: 1;
  transform: none;
  transition:
    opacity 0.34s ease 0.22s,
    transform 0.4s cubic-bezier(0.22, 0.61, 0.36, 1) 0.22s;
}

.pg-logo {
  width: 72px;
  height: 72px;
  object-fit: contain;
}

.pg-title {
  margin-top: 18px;
  font-size: 17px;
  font-weight: 700;
  color: #1f2328;
  letter-spacing: 0.01em;
}

.pg-desc {
  margin-top: 8px;
  max-width: 380px;
  font-size: 12.5px;
  line-height: 1.7;
  color: #57606a;
}

/* 右下角：WACLOS 隐私保护浮窗（UButton 外观覆写为胶囊） */
.waclos-fab {
  position: fixed;
  right: 18px;
  bottom: 16px;
  z-index: 50;
  height: auto;
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 6px 13px;
  border: 1px solid var(--border-muted, #d0d7de);
  border-radius: 999px;
  background: var(--canvas, rgba(255, 255, 255, 0.92));
  color: var(--fg-default, #1f2328);
  box-shadow: 0 2px 12px rgba(31, 35, 40, 0.08);
  font-size: 12.5px;
  line-height: 1.4;
  white-space: nowrap;
}
.waclos-fab:hover {
  background: var(--canvas, #fff);
  border-color: var(--accent, #076b5b);
  color: var(--accent, #076b5b);
}
.wb-icon { width: 18px; height: 18px; object-fit: contain; }

/* WACLOS 详情弹层 */
.waclos-pop-wrap { position: fixed; inset: 0; z-index: 9000; }
.waclos-pop-mask { position: absolute; inset: 0; background: transparent; }
.waclos-pop {
  position: absolute;
  right: 18px;
  bottom: 58px;
  width: 330px;
  max-width: calc(100vw - 36px);
  padding: 18px;
  border: 1px solid var(--border-muted, #d0d7de);
  border-radius: var(--border-radius-large);
  background: var(--canvas, #fff);
  box-shadow: 0 16px 48px rgba(31, 35, 40, 0.18);
}
.wp-head { display: flex; align-items: center; gap: 11px; }
.wp-logo { width: 36px; height: 36px; flex: none; object-fit: contain; }
.wp-name { font-size: 14.5px; font-weight: 700; color: var(--fg-default, #1f2328); }
.wp-ver {
  margin-left: 4px;
  font-size: 11px;
  font-weight: 500;
  color: var(--fg-subtle, #57606a);
  background: var(--canvas-subtle, #eaeef2);
  border-radius: 999px;
  padding: 1px 7px;
}
.wp-full { font-size: 11px; color: var(--fg-subtle, #57606a); margin-top: 2px; line-height: 1.4; }
.wp-desc { margin: 12px 0 10px; font-size: 12.5px; line-height: 1.75; color: var(--fg-default, #1f2328); }
.wp-features { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 7px; }
.wp-features li { display: flex; align-items: flex-start; gap: 7px; font-size: 12.5px; line-height: 1.5; color: var(--fg-default, #1f2328); }
.wp-check { margin-top: 2px; flex: none; font-size: 13px; color: var(--accent, #076b5b); }
.wp-foot {
  margin-top: 13px;
  padding-top: 10px;
  border-top: 1px solid var(--border-muted, #d0d7de);
  font-size: 11px;
  color: var(--fg-subtle, #57606a);
  text-align: center;
}
.waclos-pop-enter-active,
.waclos-pop-leave-active { transition: opacity 0.22s ease; }
.waclos-pop-enter-active .waclos-pop,
.waclos-pop-leave-active .waclos-pop { transition: opacity 0.22s ease, transform 0.22s ease; }
.waclos-pop-enter-from,
.waclos-pop-leave-to { opacity: 0; }
.waclos-pop-enter-from .waclos-pop,
.waclos-pop-leave-to .waclos-pop { opacity: 0; transform: translateY(8px) scale(0.98); }
</style>
