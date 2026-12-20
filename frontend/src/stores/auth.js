import { reactive } from 'vue'
import http from '../api/http'

const state = reactive({
  loaded: false,
  user: null,
  meta: null,
})

/** 根据后台配置动态切换 favicon；未配置时保留默认 /favicon.svg */
function applyFavicon(favicon) {
  const link = document.getElementById('dynamic-favicon')
  if (!link) return
  if (favicon) {
    link.href = favicon
    const ext = favicon.toLowerCase().split(/[?#]/)[0].split('.').pop()
    link.type = ext === 'ico' ? 'image/x-icon'
      : ext === 'png' ? 'image/png'
      : ext === 'webp' ? 'image/webp'
      : ext === 'gif' ? 'image/gif'
      : 'image/svg+xml'
  } else {
    link.href = '/favicon.svg'
    link.type = 'image/svg+xml'
  }
}

async function fetchMe() {
  try {
    state.user = await http.get('/api/auth/me')
  } catch {
    state.user = null
  }
  state.loaded = true
}

async function fetchMeta() {
  try {
    state.meta = await http.get('/api/public/meta')
    applyFavicon(state.meta?.favicon)
    if (state.meta?.site_name) document.title = `${state.meta.site_name}`
  } catch {
    state.meta = null
  }
}

async function logout() {
  try { await http.post('/api/auth/logout') } catch { /* ignore */ }
  state.user = null
}

export function useAuth() {
  return state
}

export { fetchMe, fetchMeta, logout, applyFavicon }
