<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useAuth, fetchMeta } from '../stores/auth'
import http from '../api/http'

const auth = useAuth()

/** v-reveal：进入视口时追加 .is-in，触发板块标题模糊升起 + 参考线生长入场动效 */
const vReveal = {
  mounted(el) {
    if (!('IntersectionObserver' in window)) { el.classList.add('is-in'); return }
    const io = new IntersectionObserver(
      (entries) => {
        for (const e of entries) {
          if (e.isIntersecting) { e.target.classList.add('is-in'); io.unobserve(e.target) }
        }
      },
      { threshold: 0.35 },
    )
    io.observe(el)
    el.__revealIo = io
  },
  unmounted(el) { el.__revealIo?.disconnect() },
}

const STAGES = [
  { key: 'submission', name: '报名及作品提交', desc: '登录并提交作品，截止前可反复修改', deadlineKey: 'submission_deadline', icon: ['M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4', 'M17 8l-5-5-5 5', 'M12 3v12'] },
  { key: 'preliminary', name: '作品初审', desc: '通用基础评分（5×10 分），未过 20 分止步于此', deadlineKey: 'prelim_deadline', icon: ['M11 19a8 8 0 1 0 0-16 8 8 0 0 0 0 16z', 'M21 21l-4.35-4.35'] },
  { key: 'vote', name: '复审与人气投票', desc: '分类特色评分 + 每人 3 票人气之星投票', deadlineKey: 'vote_deadline', icon: ['M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1-1.1a5.5 5.5 0 0 0-7.8 7.8l1 1L12 21l7.8-7.6 1-1a5.5 5.5 0 0 0 0-7.8z'] },
  { key: 'final', name: '终审', desc: '初审均分 + 分类分 + VBA 附加，满分 100', deadlineKey: '', icon: ['M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z', 'm9 12 2 2 4-4'] },
  { key: 'publicize', name: '结果公示', desc: '奖项名单公示与全部入围作品展示', deadlineKey: '', icon: ['m3 11 18-5v12L3 14v-3z', 'M11.6 16.8a3 3 0 1 1-5.8-1.6'] },
]

const AWARDS = [
  {
    name: '一等奖', pct: '10%', ratio: 0.1, tone: 'gold', tag: '等级奖', quotaLabel: '名额占比 · 向上取整',
    desc: '终审总分排名最前的作品，代表本届赛事的最高综合荣誉，是视觉、动画与交互全方位的标杆。',
    chips: ['至少 1 名', '可与特别奖叠加'],
    details: [
      { k: '名额计算', v: '通过初审作品总数 × 10%，向上取整，至少 1 名' },
      { k: '评选方式', v: '按终审总分排序：初审均分 + 分类特色分 + VBA 附加分，封顶 100 分' },
      { k: '叠加规则', v: '可同时获得人气之星、黑马突围' },
    ],
  },
  {
    name: '二等奖', pct: '10%', ratio: 0.1, tone: 'silver', tag: '等级奖', quotaLabel: '名额占比 · 向上取整',
    desc: '紧随一等奖之后的优秀作品梯队，设计策略与制作完成度俱佳。',
    chips: ['至少 1 名', '可与特别奖叠加'],
    details: [
      { k: '名额计算', v: '通过初审作品总数 × 10%，向上取整，至少 1 名' },
      { k: '评选方式', v: '按终审总分排序，位于一等奖之后' },
      { k: '叠加规则', v: '可同时获得人气之星、黑马突围' },
    ],
  },
  {
    name: '三等奖', pct: '20%', ratio: 0.2, tone: 'bronze', tag: '等级奖', quotaLabel: '名额占比 · 向上取整',
    desc: '表现亮眼的作品梯队，覆盖面更广的创作肯定。',
    chips: ['至少 1 名', '可与特别奖叠加'],
    details: [
      { k: '名额计算', v: '通过初审作品总数 × 20%，向上取整，至少 1 名' },
      { k: '评选方式', v: '按终审总分排序，位于二等奖之后' },
      { k: '叠加规则', v: '可同时获得人气之星、黑马突围' },
    ],
  },
  {
    name: '优秀奖', pct: '60%', ratio: 0.6, tone: 'blue', tag: '等级奖', quotaLabel: '名额占比 · 向上取整',
    desc: '其余通过初审的作品均获优秀奖，是每一届赛事坚实的中坚力量。',
    chips: ['至少 1 名', '可与特别奖叠加'],
    details: [
      { k: '名额计算', v: '通过初审作品总数 × 60%，向上取整，覆盖其余全部通过初审的作品' },
      { k: '评选方式', v: '通过初审（通用基础评分 > 20 分）即具备获奖资格' },
      { k: '叠加规则', v: '可同时获得人气之星、黑马突围' },
    ],
  },
  {
    name: '人气之星', pct: '1 名', ratio: 1, tone: 'purple', tag: '特别奖', quotaLabel: '固定名额',
    desc: '复审与人气投票阶段得票最高的作品，由社区观众一票一票选出的口碑之作。',
    chips: ['唯一名额', '可与等级奖叠加'],
    details: [
      { k: '评选方式', v: '复审与人气投票阶段得票最高者' },
      { k: '投票规则', v: '每位用户每日限投 1 票，全程最多 3 票，同一作品不可重复投票' },
      { k: '叠加规则', v: '可与一 / 二 / 三等奖、优秀奖同时获得' },
    ],
  },
  {
    name: '黑马突围', pct: '1 名', ratio: 1, tone: 'purple', tag: '特别奖', quotaLabel: '固定名额',
    desc: '首次参赛新成员中终审得分最高的作品，专为新人设立的突围荣誉。',
    chips: ['仅 1 名', '可与等级奖叠加'],
    details: [
      { k: '评选方式', v: '首次参赛的新成员中，终审得分最高者' },
      { k: '新成员资格', v: '首次报名参赛的账号，即自动标记为新成员' },
      { k: '叠加规则', v: '可与一 / 二 / 三等奖、优秀奖同时获得' },
    ],
  },
]

const FLOAT_ICONS = [
  { x: '8%', y: '20%', s: 26, dur: 7, delay: 0, rot: -12, d: '<rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/><rect x="10" y="10" width="4" height="4"/>' },
  { x: '16%', y: '66%', s: 30, dur: 9, delay: 1.2, rot: 8, d: '<circle cx="5.5" cy="6" r="2.2"/><circle cx="18.5" cy="6" r="2.2"/><circle cx="12" cy="18" r="2.2"/><path d="M7.3 7 10.5 16M16.7 7 13.5 16M7.7 6h8.6"/>' },
  { x: '86%', y: '24%', s: 24, dur: 8, delay: 0.6, rot: 14, d: '<path d="M13 2 4.5 13.5H11L9.5 22 19 10h-6.5z"/>' },
  { x: '78%', y: '68%', s: 28, dur: 10, delay: 2, rot: -8, d: '<path d="M5 3l14 7.2-6.2 1.8L9 18z"/><path d="M13 12l5 5"/>' },
  { x: '27%', y: '13%', s: 20, dur: 6.5, delay: 1.8, rot: 18, d: '<path d="M12 3l2.5 5.6 6 .6-4.5 4 1.3 5.9L12 16.2 6.7 19l1.3-5.9-4.5-4 6-.6z"/>' },
  { x: '68%', y: '12%', s: 22, dur: 7.5, delay: 0.9, rot: -16, d: '<path d="M8 4 3 12l5 8M16 4l5 8-5 8"/>' },
  { x: '35%', y: '82%', s: 24, dur: 8.5, delay: 2.6, rot: 10, d: '<rect x="3" y="4" width="18" height="14" rx="2"/><path d="M10 9l4 3-4 3z"/><path d="M8 21h8"/>' },
  { x: '92%', y: '52%', s: 22, dur: 7, delay: 1.5, rot: -6, d: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/>' },
]

const stageIndex = computed(() => {
  const s = auth.meta?.stage || 'submission'
  const i = STAGES.findIndex((x) => x.key === s)
  return s === 'ended' ? STAGES.length : i
})
const stageLabel = computed(() => {
  if (!auth.meta) return ''
  if (auth.meta.stage === 'ended') return '赛事已结束'
  return auth.meta.stage_labels?.[auth.meta.stage] || ''
})
const stageState = (i) => (i < stageIndex.value ? 'passed' : i === stageIndex.value ? 'active' : 'todo')
/** 赛程进度 0~1（用于实况进度条与时间轴填充） */
const stagePct = computed(() => Math.min(1, Math.max(0, stageIndex.value) / (STAGES.length - 1)))
function fmtStageTime(v, withTime) {
  const d = new Date(v)
  if (Number.isNaN(d.getTime())) return ''
  const day = `${d.getFullYear()}.${String(d.getMonth() + 1).padStart(2, '0')}.${String(d.getDate()).padStart(2, '0')}`
  return withTime ? `${day} ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}` : day
}
/** 阶段时间展示：优先赛程设置的起止窗口（A – B），仅结束时显示「截止」 */
function stageDeadline(st) {
  const w = auth.meta?.stage_windows?.[st.key]
  const s = w?.start ? fmtStageTime(w.start, false) : ''
  const e = w?.end ? fmtStageTime(w.end, false) : ''
  if (s && e) return `${s} – ${e}`
  if (s) return `${s} 起`
  if (e) return `截止 ${e}`
  // 回退旧截止字段（未填写起止窗口时）
  if (!st.deadlineKey || !auth.meta?.[st.deadlineKey]) return ''
  return `截止 ${fmtStageTime(auth.meta[st.deadlineKey], true) || '23:59'}`
}

const deadline = computed(() => {
  const m = { submission: 'submission_deadline', preliminary: 'prelim_deadline', vote: 'vote_deadline' }
  const k = m[auth.meta?.stage]
  return k && auth.meta?.[k] ? auth.meta[k] : ''
})
const now = ref(Date.now())
let timer = null
let liveTimer = null

/* 赛事实况：公开作品数据（投票数、展示数），30s 轮询刷新 */
const liveWorks = ref(null)
async function fetchLive() {
  try { liveWorks.value = await http.get('/api/public/works') } catch { liveWorks.value = liveWorks.value || [] }
}
const stats = computed(() => {
  const works = liveWorks.value || []
  return {
    passed: auth.meta?.total_submissions ?? works.length,
    votes: works.reduce((s, w) => s + (w.votes || 0), 0),
    works: works.length,
  }
})
const topWorks = computed(() =>
  [...(liveWorks.value || [])].sort((a, b) => (b.votes || 0) - (a.votes || 0)).slice(0, 3),
)

/* 奖项环形比例图：按 ratio 计算 stroke-dasharray 分段 */
const ringSegs = computed(() => {
  const R = 42
  const C = 2 * Math.PI * R
  const tones = ['gold', 'silver', 'bronze', 'blue']
  let acc = 0
  return AWARDS.slice(0, 4).map((aw, i) => {
    const len = aw.ratio * C
    const seg = { dash: len.toFixed(2), gap: (C - len).toFixed(2), off: (-acc * C).toFixed(2), tone: tones[i] }
    acc += aw.ratio
    return seg
  })
})

/* 赛事实况 WebSocket：/ws/live 公开频道，数据变更即时推送；断线 5s 重连，30s 轮询兜底 */
let liveWs = null
function connectLiveWs() {
  closeLiveWs()
  try {
    const proto = location.protocol === 'https:' ? 'wss:' : 'ws:'
    liveWs = new WebSocket(`${proto}//${location.host}/ws/live`)
    liveWs.onmessage = (ev) => {
      try {
        const msg = JSON.parse(ev.data)
        if (msg?.type === 'live') { fetchLive(); fetchMeta() }
      } catch { /* ignore */ }
    }
    liveWs.onclose = () => {
      liveWs = null
      setTimeout(connectLiveWs, 5000)
    }
  } catch { liveWs = null }
}
function closeLiveWs() {
  if (liveWs) { try { liveWs.onclose = null; liveWs.close() } catch {} liveWs = null }
}

/* ---------------- 奖项章节专属滚动吸附（easeOutExpo 丝滑缓动） ----------------
   仅当滚动位置进入奖项章节（总览页 + 6 个奖项详情页）时接管滚轮；
   章节边界处放行（第一页向上 / 最后一页向下正常离开）；
   键盘 / 拖动滚动条 / 触屏惯性则通过 scroll 落定后归位。 */
let snapAnimating = false
let snapRaf = 0
let settleTimer = 0

function snapSections() {
  return [...document.querySelectorAll('.snap-sec')]
}
function nearestSnapIdx(y) {
  const secs = snapSections()
  let best = 0
  let bd = Infinity
  secs.forEach((s, i) => {
    const d = Math.abs(s.offsetTop - y)
    if (d < bd) { bd = d; best = i }
  })
  return best
}
function smoothScrollTo(target) {
  cancelAnimationFrame(snapRaf)
  const start = window.scrollY
  const dist = target - start
  if (Math.abs(dist) < 2) return
  const reduce = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
  const dur = reduce ? 200 : 950
  const t0 = performance.now()
  snapAnimating = true
  const ease = (t) => (t >= 1 ? 1 : 1 - Math.pow(2, -10 * t)) // easeOutExpo：快起慢落
  const step = (now) => {
    const t = Math.min(1, (now - t0) / dur)
    window.scrollTo(0, Math.round(start + dist * ease(t)))
    if (t < 1) snapRaf = requestAnimationFrame(step)
    else snapAnimating = false
  }
  snapRaf = requestAnimationFrame(step)
}
function onSnapWheel(e) {
  const secs = snapSections()
  if (!secs.length) return
  const y = window.scrollY
  const vh = window.innerHeight
  const first = secs[0].offsetTop
  const last = secs[secs.length - 1].offsetTop
  // 仅吸附区附近接管：从上方接近总览页 或 正处于章节内部
  if (y < first - vh * 0.6 || y > last + vh * 0.4) return
  const dir = e.deltaY > 0 ? 1 : -1
  // 边界放行：最后一页继续向下、第一页（已对齐）继续向上
  if (dir > 0 && y >= last - 2) return
  if (dir < 0 && y <= first + 2) return
  let idx
  if (y < first - 2) idx = 0
  else idx = Math.min(secs.length - 1, Math.max(0, nearestSnapIdx(y) + dir))
  e.preventDefault()
  if (snapAnimating) return
  smoothScrollTo(secs[idx].offsetTop)
}
function onSnapScroll() {
  if (snapAnimating) return
  clearTimeout(settleTimer)
  settleTimer = setTimeout(() => {
    const secs = snapSections()
    if (!secs.length) return
    const y = window.scrollY
    const first = secs[0].offsetTop
    const last = secs[secs.length - 1].offsetTop
    // 严格处于章节内部才归位
    if (y <= first + 2 || y >= last - 2) return
    const idx = nearestSnapIdx(y)
    if (Math.abs(secs[idx].offsetTop - y) > 2) smoothScrollTo(secs[idx].offsetTop)
  }, 180)
}

onMounted(() => {
  fetchMeta()
  fetchLive()
  connectLiveWs()
  timer = setInterval(() => (now.value = Date.now()), 1000)
  liveTimer = setInterval(fetchLive, 30000)
  startFluid()
  window.addEventListener('wheel', onSnapWheel, { passive: false })
  window.addEventListener('scroll', onSnapScroll, { passive: true })
})
onUnmounted(() => {
  clearInterval(timer)
  clearInterval(liveTimer)
  stopFluid()
  closeLiveWs()
  clearTimeout(settleTimer)
  cancelAnimationFrame(snapRaf)
  window.removeEventListener('wheel', onSnapWheel)
  window.removeEventListener('scroll', onSnapScroll)
})

const countdown = computed(() => {
  if (!deadline.value) return null
  const t = new Date(deadline.value).getTime() - now.value
  if (Number.isNaN(t) || t <= 0) return null
  return {
    d: Math.floor(t / 86400000),
    h: Math.floor((t % 86400000) / 3600000),
    m: Math.floor((t % 3600000) / 60000),
    s: Math.floor((t % 60000) / 1000),
  }
})
const canSubmit = computed(() => (auth.meta?.stage || 'submission') === 'submission')

/* 像素流体：3px 色块 + 3px 空隙（每格 6 CSS px，只填左上 1 个 canvas px）；
   三大块蓝色流体：低频波形聚成大块区域，三个蓝色层级 */
const bannerRef = ref(null)
const canvasRef = ref(null)
let rafId = 0, fluidCtx = null, gw = 0, gh = 0
const CELL = 6
const mouse = { x: -999, y: -999, active: false }
const PALETTE_LIGHT = [
  [9, 105, 218], [80, 146, 230], [164, 203, 247],
]
const PALETTE_DARK = [
  [68, 147, 248], [31, 111, 235], [22, 52, 96],
]

function resizeFluid() {
  const host = bannerRef.value
  const cv = canvasRef.value
  if (!host || !cv) return
  const w = host.clientWidth
  const h = host.clientHeight
  gw = Math.max(8, Math.ceil(w / CELL))
  gh = Math.max(8, Math.ceil(h / CELL))
  cv.width = gw * 2
  cv.height = gh * 2
  fluidCtx = cv.getContext('2d')
}

function draw(ms) {
  const ctx = fluidCtx
  if (!ctx) { rafId = requestAnimationFrame(draw); return }
  const dark = document.documentElement.getAttribute('data-theme') === 'dark'
  const pal = dark ? PALETTE_DARK : PALETTE_LIGHT
  const t = ms / 1000
  const img = ctx.createImageData(gw * 2, gh * 2)
  const data = img.data
  const rw = gw * 2
  for (let y = 0; y < gh; y++) {
    for (let x = 0; x < gw; x++) {
      // 低频波叠加：波峰形成三大块聚集区域
      let v =
        Math.sin(x * 0.13 + t * 0.7) +
        Math.sin(y * 0.16 - t * 0.5) +
        Math.sin((x + y) * 0.09 + t * 0.38) +
        Math.sin(Math.hypot(x - gw * 0.6, y - gh * 0.45) * 0.11 - t * 0.5)
      v /= 4
      if (mouse.active) {
        const d2 = (x - mouse.x) ** 2 + (y - mouse.y) ** 2
        v += 0.95 * Math.exp(-d2 / 40) * (0.75 + 0.25 * Math.sin(t * 4))
      }

      let c = null
      if (v > 0.52) c = pal[0]
      else if (v > 0.18) c = pal[1]
      else if (v > -0.18) c = pal[2]
      if (!c) continue

      // 每格只画左上 1 个 canvas px（= 3 CSS px 色块），保留 3px 空隙
      const i = (y * 2 * rw + x * 2) * 4
      data[i] = c[0]; data[i + 1] = c[1]; data[i + 2] = c[2]; data[i + 3] = 255
    }
  }
  ctx.putImageData(img, 0, 0)
  rafId = requestAnimationFrame(draw)
}

function pointerMove(e) {
  const rect = bannerRef.value?.getBoundingClientRect()
  if (!rect) return
  mouse.x = (e.clientX - rect.left) / CELL
  mouse.y = (e.clientY - rect.top) / CELL
  mouse.active = true
}
function pointerLeave() { mouse.active = false }

function startFluid() {
  resizeFluid()
  window.addEventListener('resize', resizeFluid)
  bannerRef.value?.addEventListener('pointermove', pointerMove)
  bannerRef.value?.addEventListener('pointerleave', pointerLeave)
  const reduce = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
  if (reduce) {
    rafId = requestAnimationFrame((ms) => { draw(ms); cancelAnimationFrame(rafId) })
  } else {
    rafId = requestAnimationFrame(draw)
  }
}
function stopFluid() {
  cancelAnimationFrame(rafId)
  window.removeEventListener('resize', resizeFluid)
  bannerRef.value?.removeEventListener('pointermove', pointerMove)
  bannerRef.value?.removeEventListener('pointerleave', pointerLeave)
}
</script>

<template>
  <div class="home">
    <!-- ============ 全屏 Banner ============ -->
    <section ref="bannerRef" class="banner">
      <canvas ref="canvasRef" class="fluid-canvas"></canvas>
      <div class="fluid-mask"></div>
      <!-- 等高线层 -->
      <svg class="contour" viewBox="0 0 1440 400" preserveAspectRatio="none" aria-hidden="true">
        <path d="M0,300 Q180,220 360,260 T720,200 T1080,260 T1440,200 L1440,400 L0,400 Z" fill="none" stroke="rgba(7,107,91,0.08)" stroke-width="1"/>
        <path d="M0,340 Q240,280 480,320 T960,260 T1440,300 L1440,400 L0,400 Z" fill="none" stroke="rgba(7,107,91,0.06)" stroke-width="1"/>
      </svg>

      <div class="grid-lines" aria-hidden="true">
        <i v-for="n in 11" :key="n"></i>
      </div>
      <span class="anno anno-tl" aria-hidden="true">IPOA · 2026</span>
      <span class="anno anno-tr" aria-hidden="true">SCALE 1:1 · PIXEL FLUID</span>

      <!-- 散乱漂浮图标 -->
      <span
        v-for="(ic, i) in FLOAT_ICONS"
        :key="i"
        class="float-ico"
        :style="{
          left: ic.x, top: ic.y, width: ic.s + 'px', height: ic.s + 'px',
          '--dur': ic.dur + 's', '--delay': ic.delay + 's', '--rot': ic.rot + 'deg',
        }"
        aria-hidden="true"
      >
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"
          stroke-linecap="round" stroke-linejoin="round" v-html="ic.d"></svg>
      </span>

      <div class="container banner-inner">
        <div class="hero-badge blur-in">
          <span class="hero-stage-tag">赛事进行中 · {{ stageLabel }}</span>
        </div>

        <!-- 标题：Infinite 左 / PowerPoint OS 蓝框选柄 中 / Awards 右 -->
        <h1 class="hero-title blur-in d1">
          <span class="ht-l">Infinite</span>
          <span class="ht-c">
            <span class="sel-box">
              <span class="sel-txt">PowerPoint <mark class="sel-mark">OS</mark></span>
              <i class="sel-handle h-tl"></i><i class="sel-handle h-tr"></i>
              <i class="sel-handle h-bl"></i><i class="sel-handle h-br"></i>
              <svg class="sel-cursor" viewBox="0 0 24 24" aria-hidden="true">
                <path d="M5 3l14 7.2-6.2 1.8L9 18z" fill="#fff" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/>
                <path d="M13 12l5 5" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
              </svg>
            </span>
          </span>
          <span class="ht-r">Awards</span>
        </h1>

        <p class="hero-desc blur-in d2">
          无限演示 PPT OS 创意设计大赛（IPOA）由 iLab 社群联盟与 POCD 工作室联盟联合主办，
          系公益在线赛事，旨在为圈内创作者提供设计交流与展示平台。
        </p>
        <div class="hero-cta blur-in d3">
          <RouterLink v-if="!auth.user" to="/login" custom v-slot="{ navigate }">
            <button class="hero-btn hero-btn-primary" @click="navigate">登录 / 注册参赛</button>
          </RouterLink>
          <RouterLink v-else-if="canSubmit" to="/account/me" custom v-slot="{ navigate }">
            <button class="hero-btn hero-btn-primary" @click="navigate">提交 / 管理我的作品</button>
          </RouterLink>
          <RouterLink v-else to="/works" custom v-slot="{ navigate }">
            <button class="hero-btn hero-btn-primary" @click="navigate">浏览参赛作品</button>
          </RouterLink>
          <RouterLink to="/rules" custom v-slot="{ navigate }">
            <button class="hero-btn hero-btn-outline" @click="navigate">阅读赛事规则</button>
          </RouterLink>
        </div>

        <div v-if="countdown" class="countdown glass blur-in d4">
          <span class="cd-label">{{ stageLabel }}截止倒计时</span>
          <div class="cd-cells">
            <div class="cd-cell"><b>{{ countdown.d }}</b><i>天</i></div>
            <div class="cd-cell"><b>{{ String(countdown.h).padStart(2, '0') }}</b><i>时</i></div>
            <div class="cd-cell"><b>{{ String(countdown.m).padStart(2, '0') }}</b><i>分</i></div>
            <div class="cd-cell"><b>{{ String(countdown.s).padStart(2, '0') }}</b><i>秒</i></div>
          </div>
        </div>

        <div v-if="auth.meta?.announcement" class="announce glass blur-in d4">
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 11l18-7-7 18-2.5-7.5z"/></svg>
          <span>{{ auth.meta.announcement }}</span>
        </div>

        <div class="scroll-hint" aria-hidden="true">
          <span>SCROLL</span>
          <i></i>
        </div>
      </div>
    </section>

    <!-- ============ 赛事实况 · 赛程安排（合并板块） ============ -->
    <section class="container section schedule-sec">
      <div class="wsec sec-block" v-reveal>
        <div class="wsec-main">
          <span class="wsec-kicker">
            <i class="wsec-pixels" aria-hidden="true"></i>
            <b>01</b><span>Live &amp; Schedule</span>
          </span>
          <h2 class="wsec-txt">赛事实况 · 赛程安排</h2>
        </div>
        <span class="wsec-rule" aria-hidden="true"></span>
        <span class="wsec-tail muted">实时 WebSocket 数据 · 五个阶段依次推进</span>
      </div>

      <div class="live-panel">
        <!-- 左侧：核心指标 -->
        <div class="live-kpi">
          <div class="kpi-cell">
            <div class="kpi-num">{{ stats.passed }}</div>
            <div class="kpi-label muted">已通过初审作品</div>
          </div>
          <div class="kpi-cell">
            <div class="kpi-num">{{ stats.votes }}</div>
            <div class="kpi-label muted">累计人气投票</div>
          </div>
          <div class="kpi-cell">
            <div class="kpi-num">{{ stats.works }}</div>
            <div class="kpi-label muted">展示作品数</div>
          </div>
        </div>

        <!-- 中间：进度轴 -->
        <div class="live-rail">
          <div class="rail-bg" aria-hidden="true"></div>
          <div class="rail-fill" :style="{ width: `${stagePct * 100}%` }" aria-hidden="true"></div>
          <div class="rail-steps">
            <div v-for="(st, i) in STAGES" :key="st.key" class="rstep" :class="stageState(i)">
              <span class="rstep-dot"></span>
              <span class="rstep-name">{{ st.name }}</span>
            </div>
          </div>
        </div>

        <!-- 右侧：人气 TOP3 -->
        <div class="live-top">
          <div class="live-top-head">
            <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9H4.5a2.5 2.5 0 0 1 0-5H6M18 9h1.5a2.5 2.5 0 0 0 0-5H18M4 22h16M10 14.66V17c0 .55-.47.98-.97 1.21C7.85 18.75 7 20.24 7 22M14 14.66V17c0 .55.47.98.97 1.21C16.15 18.75 17 20.24 17 22"/><circle cx="12" cy="9" r="5"/><path d="M12 2v2M12 16v2M2 9h2M22 9h2"/></svg>
            人气榜 TOP3
          </div>
          <div v-if="!topWorks.length" class="muted live-empty">暂无投票数据</div>
          <div v-for="(w, i) in topWorks" :key="w.id" class="live-rank">
            <span class="rank-idx" :class="'r' + (i + 1)">{{ i + 1 }}</span>
            <span class="rank-name">{{ w.title }}</span>
            <span class="rank-votes">{{ w.votes }} 票</span>
          </div>
        </div>
      </div>

      <!-- 阶段赛道：顶部进度轨 + 五列大编号阶段卡 -->
      <div class="st-track">
        <!-- 顶部进度轨：五个停靠点与下方卡片列居中对齐 -->
        <div class="st-rail" aria-hidden="true">
          <i class="st-rail-fill" :style="{ width: `${stagePct * 100}%` }"></i>
          <span
            v-for="(st, i) in STAGES"
            :key="st.key"
            class="st-rail-dot"
            :class="stageState(i)"
            :style="{ left: `${((i + 0.5) / STAGES.length) * 100}%` }"
          ></span>
        </div>

        <div class="stage-grid">
          <div
            v-for="(st, i) in STAGES"
            :key="st.key"
            class="stage-card"
            :class="stageState(i)"
          >
            <span class="st-ghost" aria-hidden="true">{{ String(i + 1).padStart(2, '0') }}</span>
            <div class="st-top">
              <span class="st-ico">
                <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                  <path v-for="(d, di) in st.icon" :key="di" :d="d" />
                </svg>
              </span>
              <span class="st-chip">
                {{ stageState(i) === 'passed' ? '已完成' : stageState(i) === 'active' ? '进行中' : '待开始' }}
              </span>
            </div>
            <b class="st-name">{{ st.name }}</b>
            <p class="muted">{{ st.desc }}</p>
            <span v-if="stageDeadline(st)" class="st-date">
              <svg viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/></svg>
              {{ stageDeadline(st) }}
            </span>
            <span v-else class="st-date st-date-empty">随赛事推进公布</span>
          </div>
        </div>
      </div>
    </section>

    <!-- ============ 奖项设置 · 总览页：环形比例图 + 荣誉梯队介绍 ============ -->
    <section class="container section snap-sec">
      <div class="wsec sec-block" v-reveal>
        <div class="wsec-main">
          <span class="wsec-kicker">
            <i class="wsec-pixels" aria-hidden="true"></i>
            <b>02</b><span>Awards</span>
          </span>
          <h2 class="wsec-txt">奖项设置</h2>
        </div>
        <span class="wsec-rule" aria-hidden="true"></span>
        <span class="wsec-tail muted">荣誉梯队，特别奖项可叠加</span>
      </div>

      <div class="award-wrap">
        <!-- 左侧：环形比例图 + 名额估算 -->
        <div class="award-chart">
          <div class="ring-chart">
            <svg viewBox="0 0 100 100" class="ring-svg" aria-hidden="true">
              <circle cx="50" cy="50" r="42" class="ring-track" />
              <g class="ring-segs">
                <circle
                  v-for="(aw, i) in ringSegs"
                  :key="i"
                  cx="50" cy="50" r="42"
                  class="ring-seg"
                  :style="{ strokeDasharray: `${aw.dash} ${aw.gap}`, strokeDashoffset: aw.off }"
                />
              </g>
            </svg>
            <div class="ring-center">
              <div class="ring-total">{{ stats.passed }}</div>
              <div class="ring-sub muted">预计名额基数</div>
            </div>
          </div>
          <div class="ring-legend">
            <div v-for="(aw, i) in AWARDS.slice(0,4)" :key="aw.name" class="rl-row">
              <span class="rl-dot" :class="aw.tone"></span>
              <span class="rl-name">{{ aw.name }}</span>
              <span class="rl-pct">{{ aw.pct }}</span>
              <span class="rl-est muted">≈ {{ Math.max(1, Math.ceil(stats.passed * aw.ratio)) }} 名</span>
            </div>
          </div>
        </div>

        <!-- 右侧：荣誉梯队介绍 -->
        <div class="award-intro">
          <span class="ai-kicker">AWARDS · 6 项荣誉</span>
          <h3>四档等级奖 + 两项特别奖</h3>
          <p>
            等级奖按通过初审的作品总数向上取整计算名额，覆盖全部通过初审的作品；
            人气之星与黑马突围为特别奖，由投票与新人赛道分别产生，均可与等级奖叠加获得。
          </p>
          <div class="ai-chips">
            <span class="ai-chip">等级奖 4 档</span>
            <span class="ai-chip">特别奖 2 项</span>
            <span class="ai-chip">名额向上取整</span>
            <span class="ai-chip">奖项可叠加</span>
          </div>
          <span class="ai-scroll" aria-hidden="true">
            <i></i>SCROLL · 向下查看每个奖项的详细介绍
          </span>
        </div>
      </div>
      <p class="muted note">* 各等级奖名额按通过初审的作品总数向上取整计算，且各至少 1 名；同一作品可叠加特别奖项。</p>
    </section>

    <!-- ============ 奖项详情：每个奖项独占一页 ============ -->
    <section
      v-for="(aw, i) in AWARDS"
      :key="aw.name"
      class="snap-sec award-page"
      :class="'tone-' + aw.tone"
    >
      <span class="awp-ghost" aria-hidden="true">{{ String(i + 1).padStart(2, '0') }}</span>
      <div class="awp-deco" aria-hidden="true"></div>
      <div class="container awp-inner">
        <div class="awp-main">
          <span class="awp-idx">AWARD {{ String(i + 1).padStart(2, '0') }} / 06 · {{ aw.tag }}</span>
          <h3 class="awp-name">{{ aw.name }}</h3>
          <div class="awp-quota">
            <b>{{ aw.pct }}</b>
            <span class="muted">{{ aw.quotaLabel }}</span>
          </div>
          <p class="awp-desc">{{ aw.desc }}</p>
          <div class="awp-chips">
            <span v-for="c in aw.chips" :key="c" class="awp-chip">{{ c }}</span>
          </div>
        </div>
        <div class="awp-side">
          <div class="awp-ico" aria-hidden="true">
            <svg v-if="aw.tone === 'gold'" viewBox="0 0 24 24" width="30" height="30" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9H4.5a2.5 2.5 0 0 1 0-5H6M18 9h1.5a2.5 2.5 0 0 0 0-5H18M4 22h16M10 14.66V17c0 .55-.47.98-.97 1.21C7.85 18.75 7 20.24 7 22M14 14.66V17c0 .55.47.98.97 1.21C16.15 18.75 17 20.24 17 22"/><circle cx="12" cy="9" r="5"/></svg>
            <svg v-else-if="aw.tone === 'silver'" viewBox="0 0 24 24" width="30" height="30" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9H4.5a2.5 2.5 0 0 1 0-5H6M18 9h1.5a2.5 2.5 0 0 0 0-5H18M4 22h16M10 14.66V17c0 .55-.47.98-.97 1.21C7.85 18.75 7 20.24 7 22M14 14.66V17c0 .55.47.98.97 1.21C16.15 18.75 17 20.24 17 22"/><circle cx="12" cy="9" r="5"/><path d="M12 6v6M12 12l3-2"/></svg>
            <svg v-else-if="aw.tone === 'bronze'" viewBox="0 0 24 24" width="30" height="30" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9H4.5a2.5 2.5 0 0 1 0-5H6M18 9h1.5a2.5 2.5 0 0 0 0-5H18M4 22h16M10 14.66V17c0 .55-.47.98-.97 1.21C7.85 18.75 7 20.24 7 22M14 14.66V17c0 .55.47.98.97 1.21C16.15 18.75 17 20.24 17 22"/><circle cx="12" cy="9" r="5"/><path d="M9 8.5 11 10l-2 1.5"/></svg>
            <svg v-else-if="aw.tone === 'blue'" viewBox="0 0 24 24" width="30" height="30" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M22 12h-4l-3 9L9 3l-3 9H2"/></svg>
            <svg v-else-if="aw.name === '人气之星'" viewBox="0 0 24 24" width="30" height="30" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1-1.1a5.5 5.5 0 0 0-7.8 7.8l1 1L12 21l7.8-7.6 1-1a5.5 5.5 0 0 0 0-7.8z"/></svg>
            <svg v-else viewBox="0 0 24 24" width="30" height="30" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M13 2 4.5 13.5H11L9.5 22 19 10h-6.5z"/></svg>
          </div>
          <div class="awp-detail">
            <div class="awp-detail-head">奖项细则</div>
            <div v-for="d in aw.details" :key="d.k" class="awp-row">
              <span class="awp-k">{{ d.k }}</span>
              <span class="awp-v">{{ d.v }}</span>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- ============ 评分速览 ============ -->
    <section class="container section">
      <div class="wsec sec-block" v-reveal>
        <div class="wsec-main">
          <span class="wsec-kicker">
            <i class="wsec-pixels" aria-hidden="true"></i>
            <b>03</b><span>Scoring</span>
          </span>
          <h2 class="wsec-txt">评分体系速览</h2>
        </div>
        <span class="wsec-rule" aria-hidden="true"></span>
        <span class="wsec-tail">
          <RouterLink to="/rules" custom v-slot="{ navigate }">
            <button class="hero-btn hero-btn-outline hero-btn-sm" @click="navigate">查看完整规则</button>
          </RouterLink>
        </span>
      </div>
      <div class="score-cards">
        <div class="score-card">
          <b>50<span>分</span></b>
          <h4>通用基础评分</h4>
          <span class="muted">合规完整 / 一致性 / 视觉语言 / 动画 / 交互，各 10 分。不超过 20 分不予通过。</span>
        </div>
        <div class="score-card">
          <b>50<span>分</span></b>
          <h4>分类特色评分</h4>
          <span class="muted">原创：创意 20 / 还原 15 / 实用 15；改编：理解 15 / 创意 20 / 融合 15。</span>
        </div>
        <div class="score-card">
          <b>+10<span>分</span></b>
          <h4>VBA 附加分</h4>
          <span class="muted">VBA 功能与模拟系统界面高度适配可获附加分，加分后总分不超过 100。</span>
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped>
/* ================= Banner ================= */
.banner {
  position: relative;
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  background: var(--canvas);
}
.fluid-canvas {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  image-rendering: pixelated;
  image-rendering: crisp-edges;
}
.fluid-mask {
  position: absolute;
  inset: 0;
  pointer-events: none;
  background:
    radial-gradient(120% 80% at 50% 42%, color-mix(in srgb, var(--canvas) 55%, transparent), color-mix(in srgb, var(--canvas) 92%, transparent) 88%),
    linear-gradient(180deg, color-mix(in srgb, var(--canvas) 35%, transparent), color-mix(in srgb, var(--canvas) 75%, transparent));
}
.contour {
  position: absolute;
  left: 0;
  width: 100%;
  height: 320px;
  pointer-events: none;
  bottom: -20px;
}

/* 参考线 */
.grid-lines {
  position: absolute;
  inset: 0;
  max-width: 1160px;
  margin: 0 auto;
  display: flex;
  justify-content: space-between;
  padding: 0 20px;
  pointer-events: none;
}
.grid-lines i {
  width: 1px;
  height: 100%;
  background: linear-gradient(180deg, transparent, color-mix(in srgb, var(--accent) 10%, transparent) 18%, color-mix(in srgb, var(--accent) 10%, transparent) 82%, transparent);
}
.anno {
  position: absolute;
  font-size: 10.5px;
  letter-spacing: 2.5px;
  color: var(--fg-subtle);
  font-family: Consolas, Menlo, monospace;
  text-transform: uppercase;
  pointer-events: none;
  opacity: 0.75;
}
.anno-tl { top: 96px; left: 28px; }
.anno-tr { top: 96px; right: 28px; }

/* 散乱漂浮图标 */
.float-ico {
  position: absolute;
  color: var(--accent);
  opacity: 0.4;
  pointer-events: none;
  transform: rotate(var(--rot));
  animation: icoFloat var(--dur) ease-in-out var(--delay) infinite alternate;
  z-index: 1;
}
.float-ico svg { width: 100%; height: 100%; }
@keyframes icoFloat {
  from { transform: translateY(0) rotate(var(--rot)); }
  to { transform: translateY(-14px) rotate(calc(var(--rot) + 6deg)); }
}

.container.banner-inner {
  position: relative;
  z-index: 2;
  text-align: center;
  padding: 120px clamp(20px, 5vw, 64px) 90px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 20px;
}
.hero-badge { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; justify-content: center; }
.hero-count {
  font-size: 12.5px;
  font-family: Consolas, Menlo, monospace;
  letter-spacing: 1px;
  color: var(--fg-muted);
  padding: 3px 12px;
  border-radius: 999px;
  background: var(--glass-bg);
  border: 1px solid var(--border-muted);
}

/* 标题：Infinite 左 / PowerPoint OS 蓝框选柄 中 / Awards 右 */
.hero-title {
  margin: 0;
  font-weight: 700;
  letter-spacing: -1.5px;
  display: flex;
  align-items: center;
  gap: 16px;
  flex-wrap: wrap;
  justify-content: center;
}
.ht-l, .ht-r {
  font-size: clamp(32px, 6vw, 64px);
  line-height: 1.12;
  color: var(--fg-default);
}
.ht-c { font-size: clamp(36px, 7.5vw, 78px); line-height: 1.1; }
/* 标题后方的常驻彩虹光晕——与 toast 彩虹光晕同款，常驻不消失 */
@property --ha {
  syntax: '<angle>';
  initial-value: 0deg;
  inherits: false;
}
.sel-box {
  position: relative;
  display: inline-block;
  padding: 2px 12px 6px;
  border: 1.5px dashed var(--accent);
  border-radius: 3px;
  color: var(--accent);
  animation: selGlow 2.6s ease-in-out infinite alternate;
}
.sel-box::before {
  content: '';
  position: absolute;
  left: 50%; top: 50%;
  width: 140%;
  height: 220%;
  z-index: -1;
  border-radius: 48% 52% 55% 45% / 62% 55% 45% 38%;
  background: conic-gradient(
    from var(--ha),
    #f7a8c3, #f8c896, #e8e79a, #96dfb8, #93c6f5, #c3a8f0, #f7a8c3
  );
  /* 与 toast 光晕（.op-halo）一致：blur 26px、透明度 0.46、hue 2.4s；流动放慢为 4.5s */
  filter: blur(26px);
  opacity: 0.46;
  transform: translate(-50%, -50%);
  animation: pptHaloFlow 4.5s ease-in-out infinite, pptHaloHue 2.4s linear infinite;
  pointer-events: none;
}
/* 深色模式适配：色板不变，加大模糊半径、略降不透明度，贴合暗色底 */
:root[data-theme='dark'] .sel-box::before {
  filter: blur(34px);
  opacity: 0.34;
}
@keyframes pptHaloFlow {
  0%   { transform: translate(-50%, -50%) rotate(-8deg) scale(1, .96);   border-radius: 48% 52% 55% 45% / 62% 55% 45% 38%; }
  30%  { transform: translate(-50%, -50%) rotate(6deg) scale(1.07, .9); border-radius: 58% 42% 46% 54% / 46% 62% 38% 54%; }
  60%  { transform: translate(-50%, -50%) rotate(-5deg) scale(.94, 1.06); border-radius: 44% 56% 52% 48% / 56% 44% 60% 40%; }
  100% { transform: translate(-50%, -50%) rotate(-8deg) scale(1, .96);   border-radius: 48% 52% 55% 45% / 62% 55% 45% 38%; }
}
@keyframes pptHaloHue { to { --ha: 360deg; } }
.sel-mark {
  background: var(--accent);
  color: var(--btn-primary-fg);
  padding: 0 6px;
  border-radius: 2px;
}
@keyframes selGlow {
  from {
    box-shadow: 0 0 10px rgba(7,107,91,0.18), 0 0 24px rgba(7,107,91,0.10);
    text-shadow: 0 0 10px rgba(7,107,91,0.25);
  }
  to   {
    box-shadow: 0 0 20px rgba(7,107,91,0.42), 0 0 52px rgba(7,107,91,0.22);
    text-shadow: 0 0 18px rgba(7,107,91,0.55);
  }
}
.sel-handle {
  position: absolute;
  width: 9px;
  height: 9px;
  background: var(--canvas);
  border: 1.5px solid var(--accent);
  border-radius: 2px;
  z-index: 2;
}
.h-tl { top: -5px; left: -5px; }
.h-tr { top: -5px; right: -5px; }
.h-bl { bottom: -5px; left: -5px; }
.h-br { bottom: -5px; right: -5px; }
.sel-cursor {
  position: absolute;
  right: -14px;
  bottom: -26px;
  width: 30px;
  height: 30px;
  color: var(--fg-default);
  filter: drop-shadow(0 2px 4px rgba(0,0,0,0.25));
  animation: cursorNudge 3.2s ease-in-out infinite;
}
@keyframes cursorNudge {
  0%, 100% { transform: translate(0, 0); }
  50% { transform: translate(4px, -5px); }
}

.hero-desc {
  max-width: 600px;
  color: var(--fg-muted);
  font-size: 15px;
  line-height: 1.9;
  margin: 0;
}
.hero-cta { display: flex; gap: 12px; flex-wrap: wrap; justify-content: center; margin-top: 4px; }

/* 阶段标签（原 a-tag orange/small 样式） */
.hero-stage-tag {
  display: inline-flex;
  align-items: center;
  padding: 2px 10px;
  border-radius: 10px;
  font-size: 12px;
  font-weight: 600;
  color: #d46b08;
  background: #fff7e8;
  border: 1px solid #ffd591;
}
:root[data-theme='dark'] .hero-stage-tag {
  color: #f5a623;
  background: rgba(245, 166, 35, 0.12);
  border-color: rgba(245, 166, 35, 0.32);
}

/* Hero 按钮（原 a-button shape=round size=large） */
.hero-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  height: 36px;
  padding: 0 20px;
  border-radius: 999px;
  border: 1px solid transparent;
  background: transparent;
  font-size: 14px;
  font-weight: 500;
  color: var(--fg-default);
  cursor: pointer;
  white-space: nowrap;
  transition: background-color 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease;
}
.hero-btn-primary {
  background-color: var(--accent);
  color: var(--btn-primary-fg);
  box-shadow: var(--md3-elev1);
}
.hero-btn-primary:hover { background-color: var(--accent-hover); background-image: none; box-shadow: var(--md3-elev2); }
.hero-btn-outline { border-color: var(--btn-outline-border); color: var(--btn-outline-fg); }
.hero-btn-outline:hover { background-image: linear-gradient(var(--md3-state-hover), var(--md3-state-hover)); }
.hero-btn-sm { height: 28px; padding: 0 15px; font-size: 13px; }
.blur-in.d1 { animation-delay: 90ms; }
.blur-in.d2 { animation-delay: 180ms; }
.blur-in.d3 { animation-delay: 270ms; }
.blur-in.d4 { animation-delay: 360ms; }

.countdown {
  display: flex;
  align-items: center;
  gap: 18px;
  padding: 14px 24px;
  border-radius: var(--border-radius-large);
  margin-top: 4px;
}
.cd-label { font-weight: 600; font-size: 13px; }
.cd-cells { display: flex; gap: 16px; }
.cd-cell { display: flex; align-items: baseline; gap: 3px; }
.cd-cell b { font-size: 24px; font-variant-numeric: tabular-nums; color: var(--accent); }
.cd-cell i { font-style: normal; font-size: 12px; color: var(--fg-muted); }
.announce {
  display: flex; align-items: center; gap: 8px;
  padding: 10px 20px; border-radius: 999px; font-size: 13.5px;
  color: var(--warn);
}
.scroll-hint {
  position: absolute;
  bottom: 26px;
  left: 50%;
  transform: translateX(-50%);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  font-size: 10px;
  letter-spacing: 3px;
  color: var(--fg-subtle);
  font-family: Consolas, Menlo, monospace;
}
.scroll-hint i {
  width: 1px;
  height: 34px;
  background: linear-gradient(180deg, var(--accent), transparent);
  animation: scrollLine 1.8s ease-in-out infinite;
}
@keyframes scrollLine {
  0% { transform: scaleY(0); transform-origin: top; }
  45% { transform: scaleY(1); transform-origin: top; }
  55% { transform: scaleY(1); transform-origin: bottom; }
  100% { transform: scaleY(0); transform-origin: bottom; }
}

/* ================= 区段通用 ================= */
.section { margin-top: 84px; position: relative; }
.sec-block { margin-bottom: 36px; }
.note { font-size: 12.5px; margin-top: 14px; }

/* ================= 赛事实况 ================= */
.live-panel {
  background: var(--canvas-overlay);
  border: 1px solid var(--border-muted);
  border-radius: var(--border-radius-large);
  box-shadow: var(--md3-elev1);
  display: grid;
  grid-template-columns: 200px 1fr 220px;
  gap: 20px;
  padding: 20px;
}
.live-kpi { display: flex; flex-direction: column; gap: 12px; }
.kpi-cell { padding: 10px 12px; border-radius: 10px; background: var(--canvas-inset); }
.kpi-num { font-size: 24px; font-weight: 700; color: var(--accent); font-variant-numeric: tabular-nums; }
.kpi-label { font-size: 12px; }

.live-rail { position: relative; padding: 12px 0; }
.rail-bg {
  position: absolute;
  left: 0; right: 0; top: 18px;
  height: 4px;
  border-radius: 999px;
  background: var(--canvas-inset);
}
.rail-fill {
  position: absolute;
  left: 0; top: 18px;
  height: 4px;
  border-radius: 999px;
  background: linear-gradient(90deg, var(--accent), #8250df);
  transition: width 0.6s cubic-bezier(0.16, 1, 0.3, 1);
}
.rail-steps { position: relative; display: flex; justify-content: space-between; }
.rstep { display: flex; flex-direction: column; align-items: center; gap: 6px; flex: 1; }
.rstep-dot {
  width: 12px; height: 12px; border-radius: 50%;
  background: var(--canvas);
  border: 2px solid var(--border-default);
  transition: all 0.3s;
}
.rstep.passed .rstep-dot { background: var(--success); border-color: var(--success); }
.rstep.active .rstep-dot {
  background: var(--accent);
  border-color: var(--accent);
  box-shadow: 0 0 0 4px var(--accent-subtle);
}
.rstep-name { font-size: 11.5px; color: var(--fg-muted); text-align: center; }
.rstep.active .rstep-name { color: var(--accent); font-weight: 600; }

.live-top { display: flex; flex-direction: column; gap: 8px; }
.live-top-head {
  display: flex; align-items: center; gap: 6px;
  font-size: 12.5px; font-weight: 600; color: var(--fg-muted);
  padding-bottom: 6px; border-bottom: 1px solid var(--border-muted);
}
.live-empty { font-size: 13px; text-align: center; padding: 20px 0; }
.live-rank { display: flex; align-items: center; gap: 8px; font-size: 13px; }
.rank-idx {
  width: 20px; height: 20px; border-radius: 6px;
  display: inline-flex; align-items: center; justify-content: center;
  font-size: 11px; font-weight: 700;
  background: var(--canvas-inset); color: var(--fg-subtle);
}
.rank-idx.r1 { background: linear-gradient(135deg, #d4a017, #f0c14b); color: #fff; }
.rank-idx.r2 { background: color-mix(in srgb, var(--fg-subtle) 20%, transparent); color: var(--fg-default); }
.rank-idx.r3 { background: color-mix(in srgb, #ba6f3d 22%, transparent); color: #ba6f3d; }
.rank-name { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.rank-votes { font-variant-numeric: tabular-nums; color: var(--fg-muted); flex: 0 0 auto; }

/* ================= 赛程安排（阶段赛道） ================= */
.st-track { position: relative; margin-top: 26px; }
.st-rail {
  position: relative;
  height: 3px;
  border-radius: 999px;
  background: var(--canvas-inset);
  margin: 6px 0 30px;
}
.st-rail-fill {
  position: absolute;
  left: 0; top: 0; bottom: 0;
  border-radius: 999px;
  background: linear-gradient(90deg, var(--accent), #8250df);
  transition: width 0.6s cubic-bezier(0.16, 1, 0.3, 1);
}
.st-rail-dot {
  position: absolute;
  top: 50%;
  transform: translate(-50%, -50%);
  width: 11px; height: 11px; border-radius: 50%;
  background: var(--canvas);
  border: 2px solid var(--border-default);
  transition: all 0.3s;
}
.st-rail-dot.passed { background: var(--success); border-color: var(--success); }
.st-rail-dot.active {
  background: var(--accent);
  border-color: var(--accent);
  box-shadow: 0 0 0 5px var(--accent-subtle), 0 0 16px var(--accent);
}
.stage-grid { display: grid; grid-template-columns: repeat(5, 1fr); gap: 12px; }
.stage-card {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-height: 196px;
  padding: 18px 16px 16px;
  border: 1px solid var(--border-default);
  border-radius: var(--border-radius-large);
  background: var(--canvas-overlay);
  overflow: hidden;
  transition: border-color 0.25s, box-shadow 0.25s;
}
.st-ghost {
  position: absolute;
  top: -8px;
  right: 8px;
  font-size: 64px;
  font-weight: 800;
  line-height: 1;
  color: transparent;
  -webkit-text-stroke: 1.5px color-mix(in srgb, var(--fg-subtle) 22%, transparent);
  pointer-events: none;
  user-select: none;
  font-variant-numeric: tabular-nums;
}
.stage-card.active {
  border-color: var(--accent);
  box-shadow: 0 0 0 3px var(--accent-subtle), 0 14px 34px -14px color-mix(in srgb, var(--accent) 50%, transparent);
}
.stage-card.active .st-ghost { -webkit-text-stroke-color: color-mix(in srgb, var(--accent) 45%, transparent); }
.stage-card.todo { opacity: 0.72; }
.st-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.st-ico {
  width: 40px; height: 40px; border-radius: 10px;
  display: flex; align-items: center; justify-content: center;
  background: var(--canvas-inset);
  color: var(--fg-muted);
  flex: 0 0 auto;
}
.stage-card.passed .st-ico { background: color-mix(in srgb, var(--success) 12%, transparent); color: var(--success); }
.stage-card.active .st-ico {
  background: var(--accent);
  color: var(--btn-primary-fg);
  box-shadow: 0 6px 16px -6px color-mix(in srgb, var(--accent) 60%, transparent);
}
.st-chip { font-size: 11px; font-weight: 600; padding: 2px 9px; border-radius: 999px; white-space: nowrap; }
.stage-card.passed .st-chip { background: color-mix(in srgb, var(--success) 10%, transparent); color: var(--success); }
.stage-card.active .st-chip { background: var(--accent-subtle); color: var(--accent); }
.stage-card.todo .st-chip { background: var(--canvas-inset); color: var(--fg-subtle); }
.st-name { font-size: 15px; }
.stage-card p { font-size: 12.5px; line-height: 1.7; margin: 0; flex: 1; }
.st-date {
  display: inline-flex; align-items: center; gap: 5px;
  font-size: 11.5px; font-family: Consolas, Menlo, monospace;
  color: var(--fg-muted);
}
.st-date-empty { opacity: 0.55; }

/* ================= 奖项设置 · 总览页 ================= */
.award-wrap {
  display: grid;
  grid-template-columns: 320px 1fr;
  gap: 40px;
  align-items: center;
}
.award-intro { display: flex; flex-direction: column; gap: 14px; }
.ai-kicker {
  font-family: Consolas, Menlo, monospace;
  font-size: 12px;
  letter-spacing: 2.5px;
  font-weight: 600;
  color: var(--accent);
}
.award-intro h3 { font-size: clamp(24px, 3vw, 32px); margin: 0; letter-spacing: -0.5px; }
.award-intro p { color: var(--fg-muted); font-size: 14px; line-height: 1.9; margin: 0; max-width: 480px; }
.ai-chips { display: flex; gap: 8px; flex-wrap: wrap; }
.ai-chip {
  font-size: 12px; font-weight: 600;
  padding: 4px 12px; border-radius: 999px;
  background: var(--canvas-inset);
  color: var(--fg-muted);
  border: 1px solid var(--border-muted);
}
.ai-scroll {
  margin-top: 12px;
  display: inline-flex;
  align-items: center;
  gap: 10px;
  font-family: Consolas, Menlo, monospace;
  font-size: 11px;
  letter-spacing: 2px;
  color: var(--fg-subtle);
}
.ai-scroll i {
  width: 1px; height: 26px;
  background: linear-gradient(180deg, var(--accent), transparent);
  animation: scrollLine 1.8s ease-in-out infinite;
}

/* ================= 奖项详情页（每个奖项独占一页） ================= */
.award-page {
  position: relative;
  min-height: 100vh;
  display: flex;
  align-items: center;
  overflow: hidden;
  padding: 90px 0;
}
.award-page.tone-gold { --tone: #d4a017; }
.award-page.tone-silver { --tone: #8b949e; }
.award-page.tone-bronze { --tone: #ba6f3d; }
.award-page.tone-blue { --tone: var(--accent); }
.award-page.tone-purple { --tone: #8250df; }
.awp-ghost {
  position: absolute;
  right: -2%;
  top: 50%;
  transform: translateY(-50%);
  font-size: clamp(200px, 34vw, 440px);
  font-weight: 800;
  line-height: 1;
  color: transparent;
  -webkit-text-stroke: 2px color-mix(in srgb, var(--tone) 16%, transparent);
  pointer-events: none;
  user-select: none;
  font-variant-numeric: tabular-nums;
}
.awp-deco {
  position: absolute;
  inset: 0;
  pointer-events: none;
  background:
    radial-gradient(52% 60% at 82% 18%, color-mix(in srgb, var(--tone) 9%, transparent), transparent 70%),
    radial-gradient(40% 50% at 8% 88%, color-mix(in srgb, var(--tone) 6%, transparent), transparent 70%);
}
.awp-inner {
  position: relative;
  display: grid;
  grid-template-columns: 1.15fr 0.85fr;
  gap: 56px;
  align-items: center;
  width: 100%;
}
.awp-idx {
  font-family: Consolas, Menlo, monospace;
  font-size: 12px;
  letter-spacing: 2.5px;
  font-weight: 600;
  color: var(--tone);
}
.awp-name { font-size: clamp(44px, 6vw, 72px); margin: 12px 0 8px; letter-spacing: -1px; }
.awp-quota { display: flex; align-items: baseline; gap: 10px; margin-bottom: 16px; }
.awp-quota b { font-size: clamp(34px, 4vw, 48px); color: var(--tone); font-variant-numeric: tabular-nums; line-height: 1; }
.awp-desc { font-size: 15px; line-height: 1.9; color: var(--fg-muted); max-width: 520px; margin: 0 0 20px; }
.awp-chips { display: flex; gap: 8px; flex-wrap: wrap; }
.awp-chip {
  font-size: 12px; font-weight: 600;
  padding: 4px 12px; border-radius: 999px;
  color: var(--tone);
  background: color-mix(in srgb, var(--tone) 10%, transparent);
  border: 1px solid color-mix(in srgb, var(--tone) 24%, transparent);
}
.awp-side { display: flex; flex-direction: column; gap: 16px; align-items: flex-start; }
.awp-ico {
  width: 64px; height: 64px; border-radius: var(--border-radius-large);
  display: flex; align-items: center; justify-content: center;
  color: var(--tone);
  background: color-mix(in srgb, var(--tone) 10%, transparent);
  border: 1px solid color-mix(in srgb, var(--tone) 22%, transparent);
}
.awp-detail {
  width: 100%;
  background: var(--canvas-overlay);
  border: 1px solid var(--border-muted);
  border-radius: var(--border-radius-large);
  box-shadow: var(--md3-elev1);
  padding: 6px 22px;
}
.awp-detail-head {
  font-size: 12px;
  letter-spacing: 2px;
  font-family: Consolas, Menlo, monospace;
  color: var(--fg-subtle);
  padding: 14px 0 10px;
  border-bottom: 1px dashed var(--border-muted);
}
.awp-row { display: flex; gap: 16px; padding: 13px 0; border-bottom: 1px dashed var(--border-muted); }
.awp-row:last-child { border-bottom: none; }
.awp-k { flex: 0 0 76px; font-size: 12.5px; font-weight: 600; color: var(--tone); padding-top: 1px; }
.awp-v { font-size: 13px; line-height: 1.7; color: var(--fg-muted); }
.award-chart {
  background: var(--canvas-overlay);
  border: 1px solid var(--border-muted);
  border-radius: var(--border-radius-large);
  box-shadow: var(--md3-elev1);
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding: 20px;
}
.ring-chart { position: relative; width: 180px; margin: 0 auto; }
.ring-svg { width: 100%; height: auto; transform: rotate(-90deg); }
.ring-track { fill: none; stroke: var(--canvas-inset); stroke-width: 10; }
.ring-seg { fill: none; stroke-width: 10; stroke-linecap: butt; transition: stroke-dasharray 0.6s, stroke-dashoffset 0.6s; }
.ring-seg[data-tone="gold"], .ring-seg:nth-child(1) { stroke: #d4a017; }
.ring-seg:nth-child(2) { stroke: #8b949e; }
.ring-seg:nth-child(3) { stroke: #ba6f3d; }
.ring-seg:nth-child(4) { stroke: var(--accent); }
.ring-center {
  position: absolute; inset: 0;
  display: flex; flex-direction: column;
  align-items: center; justify-content: center;
}
.ring-total { font-size: 30px; font-weight: 700; color: var(--fg-default); font-variant-numeric: tabular-nums; }
.ring-sub { font-size: 12px; }
.ring-legend { display: flex; flex-direction: column; gap: 8px; }
.rl-row { display: flex; align-items: center; gap: 8px; font-size: 13px; }
.rl-dot { width: 10px; height: 10px; border-radius: 3px; flex: 0 0 auto; }
.rl-dot.gold { background: #d4a017; }
.rl-dot.silver { background: #8b949e; }
.rl-dot.bronze { background: #ba6f3d; }
.rl-dot.blue { background: var(--accent); }
.rl-name { flex: 1; }
.rl-pct { font-weight: 600; font-variant-numeric: tabular-nums; }
.rl-est { font-size: 12px; }

/* ================= 评分卡 ================= */
.score-cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 14px; }
.score-card {
  background: var(--canvas-overlay);
  border: 1px solid var(--border-muted);
  border-radius: 10px;
  box-shadow: var(--md3-elev1);
  padding: 22px;
}
.score-card b { font-size: 32px; color: var(--accent); }
.score-card b span { font-size: 14px; color: var(--fg-muted); margin-left: 4px; }
.score-card h4 { margin: 4px 0; }
.score-card .muted { font-size: 13px; line-height: 1.7; }

/* ============ 吸附点（.snap-sec 仅供 JS 定位，吸附由 JS 缓动实现） ============ */
.section.snap-sec {
  min-height: 100vh;
  margin-top: 0;
  padding-block: 84px;
  display: flex;
  flex-direction: column;
  justify-content: center;
}

/* ================= 响应式 ================= */
@media (max-width: 860px) {
  .grid-lines { display: none; }
  .anno-tl, .anno-tr { top: 74px; }
  .float-ico { display: none; }
  .live-panel { grid-template-columns: 1fr; }
  .live-kpi { flex-direction: row; }
  .kpi-cell { flex: 1; }
  .stage-grid { grid-template-columns: 1fr; }
  .stage-card { min-height: 0; }
  .st-ghost { font-size: 42px; top: 0; right: 12px; }
  .award-wrap { grid-template-columns: 1fr; }
  .award-chart { max-width: 360px; margin: 0 auto; width: 100%; }
  .award-page { min-height: auto; padding: 56px 0; }
  .awp-inner { grid-template-columns: 1fr; gap: 28px; }
  .awp-ghost { font-size: 100px; top: -20px; right: 0; transform: none; }
  .hero-title { flex-direction: column; gap: 6px; }
  .ht-l, .ht-r, .ht-c { font-size: clamp(26px, 9vw, 52px) !important; }
  .wsec-tail { display: none; }
  .container.banner-inner { padding: 110px 18px 80px; }
  .contour { height: 200px; }
  .section.snap-sec { min-height: 0; padding-block: 56px; }
}
</style>
