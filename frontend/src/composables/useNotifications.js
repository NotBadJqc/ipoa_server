/**
 * 通知中心单例：模块级共享 notifs / unread / 详情弹窗状态，
 * WebSocket（/ws/notify，5s 重连）+ 30s 轮询兜底；
 * 新通知走侧边划入弹窗（stores/notifPopup，非 toast），seenUnreadIds 为双通道去重，首次加载只记录不弹。
 * App.vue（浮动胶囊）与 AccountLayout（DashboardNavbar）共用同一实例，WS 只连一次。
 */
import { ref, watch } from 'vue'
import http from '../api/http'
import { useAuth } from '../stores/auth'
import { useToast } from '../stores/toast'
import { pushNotifPopup } from '../stores/notifPopup'

const notifs = ref([])
const unread = ref(0)
const open = ref(false)
const detail = ref(null)

let router = null
let notifTimer = null
let ws = null
let started = false
const seenUnreadIds = new Set()
let firstFetchDone = false

function pushNotifyToast({ title, body = '', link = '' }) {
  pushNotifPopup({ title, body, link })
}

function connectWs(auth) {
  closeWs()
  try {
    const proto = location.protocol === 'https:' ? 'wss:' : 'ws:'
    ws = new WebSocket(`${proto}//${location.host}/ws/notify`)
    ws.onmessage = (ev) => {
      try {
        const msg = JSON.parse(ev.data)
        if (msg?.type === 'notify') fetchNotifs()
      } catch { /* ignore */ }
    }
    ws.onclose = () => {
      ws = null
      if (auth.user) setTimeout(() => connectWs(auth), 5000)
    }
  } catch { ws = null }
}

function closeWs() {
  if (ws) { try { ws.onclose = null; ws.close() } catch {} ws = null }
}

async function fetchNotifs() {
  const auth = useAuth()
  if (!auth.user) return
  try {
    const data = await http.get('/api/me/notifications')
    notifs.value = data.list || []
    unread.value = data.unread || 0
    if (firstFetchDone) {
      for (const n of notifs.value) {
        if (!n.read && !seenUnreadIds.has(n.id)) {
          seenUnreadIds.add(n.id)
          pushNotifyToast({ title: n.title, body: n.body || '', link: n.link || '' })
        }
      }
    } else {
      for (const n of notifs.value) if (!n.read) seenUnreadIds.add(n.id)
      firstFetchDone = true
    }
  } catch { /* 静默失败不打断页面 */ }
}

async function openNotif(n) {
  if (!n.read) {
    try { await http.post(`/api/me/notifications/${n.id}/read`) } catch {}
    fetchNotifs()
  }
  detail.value = n
}

function goNotifLink() {
  const n = detail.value
  detail.value = null
  open.value = false
  if (n?.link && router) router.push(n.link)
}

async function readAll() {
  const toast = useToast()
  try {
    await http.post('/api/me/notifications/read-all')
    await fetchNotifs()
  } catch (e) { toast.error(e.message) }
}

function fmtTime(s) {
  return (s || '').replace('T', ' ').slice(0, 16)
}

/** 在 App.vue setup 中启动一次（跟随登录态连接/清理） */
function startNotifications(r) {
  if (started) return
  started = true
  router = r
  const auth = useAuth()
  watch(open, (v) => { if (v) fetchNotifs() })
  watch(
    () => auth.user,
    (u) => {
      clearInterval(notifTimer)
      notifTimer = null
      if (u) {
        fetchNotifs()
        notifTimer = setInterval(fetchNotifs, 30000)
        connectWs(auth)
      } else {
        closeWs()
        notifs.value = []
        unread.value = 0
        seenUnreadIds.clear()
        firstFetchDone = false
      }
    },
    { immediate: true },
  )
}

export function useNotifications() {
  return {
    notifs, unread, open, detail,
    startNotifications, fetchNotifs, openNotif, goNotifLink, readAll, fmtTime,
  }
}
