import { reactive } from 'vue'
import { DEFAULT_THEME, TOKEN_KEYS } from '../constants/themeTokens'

/**
 * 全站配色方案运行时：
 * 管理后台保存的色值在启动时拉取，并以 !important 注入 :root / 深色块，
 * 覆盖 Nuxt UI 运行时注入的默认调色板。未配置的令牌回落到 constants 中的默认值。
 */
const STYLE_ID = 'ipoa-theme-tokens'

export const themeColors = reactive({
  light: { ...DEFAULT_THEME.light },
  dark: { ...DEFAULT_THEME.dark },
  ready: false,
})

const COLOR_RE = /^(#[0-9a-fA-F]{3,8}|rgba?\(\s*[\d.]+\s*,\s*[\d.]+\s*,\s*[\d.]+\s*(,\s*[\d.]+\s*)?\))$/

export function isColorValue(v) {
  return typeof v === 'string' && COLOR_RE.test(v.trim())
}

function pickMode(src) {
  const out = {}
  if (src && typeof src === 'object') {
    for (const k of TOKEN_KEYS) {
      if (isColorValue(src[k])) out[k] = String(src[k]).trim()
    }
  }
  return out
}

/** 把 { light, dark } 规范化成完整色板（忽略未知键与非法值） */
export function normalizeTheme(raw) {
  const src = raw && typeof raw === 'object' ? raw : {}
  return {
    light: { ...DEFAULT_THEME.light, ...pickMode(src.light) },
    dark: { ...DEFAULT_THEME.dark, ...pickMode(src.dark) },
  }
}

function buildCss(colors) {
  const block = (mode) => TOKEN_KEYS
    .map((k) => `--${k}:${colors[mode][k]} !important;`)
    .join('')
  // 将功能色映射到 Nuxt UI 的状态调色板（toast 图标 / 描边使用这些变量），
  // 这样调整 success/danger/warn/info 时 toast 颜色同步变化
  const statusMap = (mode) =>
    `--ui-color-success-500:var(--success) !important;` +
    `--ui-color-error-500:var(--danger) !important;` +
    `--ui-color-info-500:var(--info) !important;` +
    `--ui-color-warning-500:var(--warn) !important;`
  return `:root{${block('light')}${statusMap('light')}}` +
    `:root[data-theme='dark'],html.dark{${block('dark')}${statusMap('dark')}}`
}

/** 立即应用配色（管理后台预览保存后调用） */
export function applyThemeColors(raw) {
  const normalized = normalizeTheme(raw)
  themeColors.light = normalized.light
  themeColors.dark = normalized.dark
  let el = document.getElementById(STYLE_ID)
  if (!el) {
    el = document.createElement('style')
    el.id = STYLE_ID
    document.head.appendChild(el)
  }
  el.textContent = buildCss(normalized)
}

/** 启动时拉取已保存的配色方案（失败则使用默认色板） */
export async function loadThemeColors() {
  try {
    const res = await fetch('/api/public/meta', { headers: { Accept: 'application/json' } })
    const json = await res.json()
    const raw = json?.data?.theme_colors
    if (raw) {
      const parsed = typeof raw === 'string' ? JSON.parse(raw) : raw
      applyThemeColors(parsed)
    } else {
      applyThemeColors(DEFAULT_THEME)
    }
  } catch {
    applyThemeColors(DEFAULT_THEME)
  }
  themeColors.ready = true
}
