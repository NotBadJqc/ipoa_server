import { reactive } from 'vue'

/**
 * 全局操作结果提示 —— 底层为 Nuxt UI 的 useToast（UApp 提供 Toaster，顶部居中堆叠）。
 * Nuxt UI 的 useToast 依赖组件实例上下文，因此由 App.vue setup 调用 _bindToastApi 注入实例；
 * 对外保持原有 API：toast.success/error/info(msg) → id；toast.dismiss(id)。
 * 新通知到达的弹窗不走这里，见 stores/notifPopup.js（侧边划入）。
 */
export const toastState = reactive({ items: [], bursts: [] })
let seq = 0
let api = null

export function _bindToastApi(t) {
  api = t
}

const META = {
  success: { color: 'success', icon: 'i-lucide-circle-check' },
  error: { color: 'error', icon: 'i-lucide-circle-x' },
  info: { color: 'info', icon: 'i-lucide-info' },
}

function push(type, message) {
  const id = ++seq
  toastState.items.push({ id, type, message })
  const m = META[type] || META.info
  api?.add({ title: message, color: m.color, icon: m.icon, duration: 3500 })
  return id
}

function dismiss(id) {
  const i = toastState.items.findIndex((t) => t.id === id)
  if (i >= 0) toastState.items.splice(i, 1)
}

export function useToast() {
  return {
    success: (m) => push('success', m),
    error: (m) => push('error', m),
    info: (m) => push('info', m),
    dismiss,
    dismissBurst: () => {},
    items: toastState.items,
    bursts: toastState.bursts,
  }
}
