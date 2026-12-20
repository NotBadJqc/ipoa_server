import { ref } from 'vue'

/** 顶部加载条状态：路由切换 + 请求时显示顶部进度条（与 warfr 一致） */
export const loadingProgress = ref(0)
export const loadingActive = ref(false)

let timer = null

export function startLoading() {
  loadingActive.value = true
  loadingProgress.value = 8
  if (timer) window.clearInterval(timer)
  timer = window.setInterval(() => {
    // 缓慢逼近 90%，不到达以等待真正完成
    if (loadingProgress.value < 90) {
      loadingProgress.value += Math.max(0.5, (90 - loadingProgress.value) * 0.08)
    }
  }, 120)
}

export function finishLoading() {
  if (timer) {
    window.clearInterval(timer)
    timer = null
  }
  loadingProgress.value = 100
  window.setTimeout(() => {
    loadingActive.value = false
    loadingProgress.value = 0
  }, 260)
}
