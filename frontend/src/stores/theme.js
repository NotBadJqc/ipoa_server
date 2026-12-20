/** 深浅主题切换：localStorage 持久化。
 *  data-theme 驱动项目自定义 CSS 变量（首页艺术区块/品牌外壳）；
 *  html.dark class 驱动 Nuxt UI（Tailwind dark variant + --ui-* 令牌）。 */
import { reactive } from 'vue'

const KEY = 'ipoa-theme'

function systemDark() {
  return window.matchMedia?.('(prefers-color-scheme: dark)').matches ?? false
}

export const theme = reactive({
  mode: localStorage.getItem(KEY) || 'auto', // light | dark | auto
})

export function resolvedTheme() {
  if (theme.mode === 'auto') return systemDark() ? 'dark' : 'light'
  return theme.mode
}

export function applyTheme() {
  const mode = resolvedTheme()
  const el = document.documentElement
  el.setAttribute('data-theme', mode)
  el.classList.toggle('dark', mode === 'dark')
}

export function toggleTheme() {
  theme.mode = resolvedTheme() === 'dark' ? 'light' : 'dark'
  localStorage.setItem(KEY, theme.mode)
  applyTheme()
}

// 跟随系统变化（仅 auto 模式）
window.matchMedia?.('(prefers-color-scheme: dark)').addEventListener('change', () => {
  if (theme.mode === 'auto') applyTheme()
})
