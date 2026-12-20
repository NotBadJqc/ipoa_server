import { reactive } from 'vue'

/**
 * 新通知侧边划入弹窗（独立于全局 toast）：
 * 收到新通知时卡片从屏幕右侧滑入，6.5s 后自动滑出；
 * 仅用于通知到达提示，操作反馈仍走 toast。
 */
export const notifPopups = reactive({ items: [] })
let seq = 0
const timers = new Map()

export function dismissNotifPopup(id) {
  const i = notifPopups.items.findIndex((p) => p.id === id)
  if (i >= 0) notifPopups.items.splice(i, 1)
  const t = timers.get(id)
  if (t) { clearTimeout(t); timers.delete(id) }
}

export function pushNotifPopup({ title, body = '', link = '' }) {
  const id = ++seq
  notifPopups.items.push({ id, title, body, link })
  // 最多同时保留 4 条，最早的提前移除
  while (notifPopups.items.length > 4) dismissNotifPopup(notifPopups.items[0].id)
  timers.set(id, setTimeout(() => dismissNotifPopup(id), 6500))
  return id
}
