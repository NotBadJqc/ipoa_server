﻿﻿﻿﻿﻿﻿<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useToast as useNuxtToast } from '@nuxt/ui/composables/useToast'
import { zh_cn as zhCn } from '@nuxt/ui/locale'
import LoadingBar from './components/LoadingBar.vue'
import TopBlur from './components/TopBlur.vue'
import Modal from './components/Modal.vue'
import NotifPopups from './components/NotifPopups.vue'
import { useToast, _bindToastApi } from './stores/toast'
import { useAuth, fetchMe, fetchMeta, logout } from './stores/auth'
import { theme, resolvedTheme, toggleTheme } from './stores/theme'
import { useNotifications } from './composables/useNotifications'

// 将 Nuxt UI 的 useToast 实例注入全局适配层（须在 setup 上下文中获取）
_bindToastApi(useNuxtToast())

const auth = useAuth()
const route = useRoute()
const router = useRouter()
const toast = useToast()

const isHome = computed(() => route.path === '/')
const isAccount = computed(() => route.path.startsWith('/account'))
/** 登录/注册页：纯净全屏，不显示导航与页尾 */
const isAuthPage = computed(() => route.path === '/login')
/** 与 warfr 一致：登录态 + 站点信息就绪前不渲染导航/页尾/内容，彻底避免页尾、导航先于页面内容出现 */
const ready = ref(false)
const siteName = computed(() => auth.meta?.site_name || 'IPOA')
const hasLogo = computed(() => Boolean(auth.meta?.logo))
const isDark = computed(() => resolvedTheme() === 'dark')

/* ---------------- 头像下拉菜单（UDropdownMenu） ---------------- */
const avatarInitial = computed(() =>
  (auth.user?.display_name || auth.user?.username || '?').charAt(0).toUpperCase(),
)
const menuItems = computed(() => {
  const u = auth.user
  if (!u) return []
  const pages = [
    { label: '首页', icon: 'i-lucide-house', onSelect: () => router.push('/') },
    { label: '个人中心', icon: 'i-lucide-user', onSelect: () => router.push('/account/me') },
    { label: '作品与投票', icon: 'i-lucide-image', onSelect: () => router.push('/works') },
  ]
  if (u.can_review) pages.push({ label: '审核中心', icon: 'i-lucide-square-pen', onSelect: () => router.push('/account/review') })
  if (u.can_manage) pages.push({ label: '赛事管理', icon: 'i-lucide-settings', onSelect: () => router.push('/account/admin') })
  return [
    [{ label: u.display_name || u.username, type: 'label', icon: 'i-lucide-circle-user' }],
    pages,
    [{ label: '退出登录', icon: 'i-lucide-log-out', color: 'error', onSelect: () => doLogout() }],
  ]
})

/* ---------------- 通知中心（单例 composable，与 AccountLayout 共用） ---------------- */
const {
  notifs, unread, open: notifOpen, detail: notifDetail,
  startNotifications, openNotif, goNotifLink, readAll, fmtTime,
} = useNotifications()

onMounted(async () => {
  startNotifications(router)
  await Promise.allSettled([auth.loaded ? Promise.resolve() : fetchMe(), fetchMeta()])
  ready.value = true
  if (route.query.needLogin) {
    toast.info('请先登录')
    router.replace({ query: {} })
  }
  if (route.query.auth_error) {
    toast.error(String(route.query.auth_error))
    router.replace({ query: {} })
  }
})

async function doLogout() {
  await logout()
  toast.success('已退出登录')
  router.push('/')
}
</script>

<template>
  <UApp :locale="zhCn" :toaster="{ position: 'top-center', ui: { viewport: 'z-[2500]' } }">
  <NotifPopups />
  <div class="app-shell" :class="{ 'is-home': isHome, 'is-account': isAccount, 'is-auth': isAuthPage }">
    <template v-if="ready">
    <!-- 左上角浮动品牌（非侧边栏/登录页面显示） -->
    <RouterLink v-if="!isAccount && !isAuthPage" to="/" class="brand-float glass">
      <img v-if="hasLogo" :src="auth.meta.logo" alt="logo" class="brand-logo" />
      <span v-else class="brand-logo-fallback">I</span>
      <span v-if="!hasLogo" class="brand-name">IPOA</span>
    </RouterLink>

    <!-- 顶部居中主导航（非侧边栏/登录页面显示） -->
    <nav v-if="!isAccount && !isAuthPage" class="mainnav glass">
      <RouterLink to="/" exact-active-class="router-link-active">首页</RouterLink>
      <RouterLink to="/rules">赛事规则</RouterLink>
      <RouterLink to="/works">作品与投票</RouterLink>
      <RouterLink to="/results">结果公示</RouterLink>
    </nav>

    <!-- 右上角悬浮胶囊：主题 + 通知（UPopover）+ 头像菜单（UDropdownMenu）；侧边栏区/登录页隐藏（已收进 DashboardNavbar 与侧边栏） -->
    <div v-if="!isAccount && !isAuthPage" class="capsule glass">
      <button class="pill-btn" :title="isDark ? '切换为浅色' : '切换为深色'" @click="toggleTheme">
        <UIcon :name="isDark ? 'i-lucide-moon' : 'i-lucide-sun'" class="pill-ico" />
      </button>

      <UPopover
        v-if="auth.user"
        v-model:open="notifOpen"
        :content="{ align: 'end', sideOffset: 6 }"
        :ui="{ content: 'p-0 w-[420px] max-w-[92vw]' }"
      >
        <button class="pill-btn notif-btn" title="通知中心">
          <UIcon name="i-lucide-bell" class="pill-ico" />
          <span v-if="unread" class="notif-dot">{{ unread > 99 ? '99+' : unread }}</span>
        </button>
        <template #content>
          <div class="nc-panel" @click.stop>
            <div class="nc-head">
              <div class="nc-title">
                通知中心 <span class="nc-tag">WebSocket</span>
                <span v-if="unread" class="nc-count">{{ unread }} 条未读</span>
              </div>
              <UButton v-if="unread" variant="ghost" size="xs" @click="readAll">全部已读</UButton>
            </div>
            <div class="nc-list">
              <div v-if="!notifs.length" class="nc-empty muted">暂无通知</div>
              <div
                v-for="n in notifs.slice(0, 8)"
                :key="n.id"
                class="nc-card"
                :class="{ unread: !n.read }"
                @click="openNotif(n)"
              >
                <span class="nc-dot" :class="{ on: !n.read }"></span>
                <span class="nc-card-main">
                  <span class="nc-card-title">{{ n.title }}</span>
                  <span class="nc-card-line muted">{{ n.body || '—' }}</span>
                </span>
                <UIcon name="i-lucide-chevron-right" class="nc-chevron" />
              </div>
            </div>
          </div>
        </template>
      </UPopover>

      <UDropdownMenu v-if="auth.user" :items="menuItems" :content="{ align: 'end', sideOffset: 6 }">
        <button class="avatar-btn">
          <img v-if="auth.user.avatar" :src="auth.user.avatar" alt="avatar" />
          <span v-else class="avatar-fallback">{{ avatarInitial }}</span>
        </button>
      </UDropdownMenu>
      <UButton v-else size="sm" icon="i-lucide-log-in" @click="router.push('/login')">
        登录 / 注册
      </UButton>
    </div>

    <main class="app-main">
      <RouterView v-slot="{ Component }">
        <Transition name="page" mode="out-in">
          <component :is="Component" :key="route.matched[0]?.path || route.path" />
        </Transition>
      </RouterView>
    </main>

    <!-- 页尾（Rivulet 风格：云雾流体 + 多列链接；登录页隐藏） -->
    <footer v-if="!isAccount && !isAuthPage" class="site-footer">
      <div class="foot-flow flow-a" aria-hidden="true"></div>
      <div class="foot-flow flow-b" aria-hidden="true"></div>
      <div class="foot-flow flow-c" aria-hidden="true"></div>

      <div class="container">
        <div class="foot-top">
          <div class="foot-brand">
            <img v-if="hasLogo" :src="auth.meta.logo" class="foot-logo" alt="" />
            <span v-else class="foot-logo-mark">I</span>
            <div class="foot-brand-txt">
              <b>{{ siteName }}</b>
              <span class="muted">IPOA</span>
            </div>
          </div>
          <div class="foot-socials">
            <a class="foot-soc" href="mailto:ipoa@nbjqc.cn" title="联系邮箱">
              <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/></svg>
            </a>
          </div>
        </div>
      </div>

      <div class="container">
        <div class="foot-cols">
          <div class="foot-col about">
            <h5>关于赛事</h5>
            <p class="muted">由 iLab 社群联盟与 POCD 工作室联盟联合主办的公益在线赛事，孵化 PPT OS 设计领域的创意人才与优质作品。</p>
            <div class="foot-mini-links">
              <RouterLink to="/rules">赛事规则</RouterLink>
              <RouterLink to="/results">结果公示</RouterLink>
            </div>
          </div>
          <div class="foot-col">
            <h5>赛事</h5>
            <RouterLink to="/works">作品与投票</RouterLink>
            <RouterLink to="/results">结果公示</RouterLink>
            <RouterLink to="/rules">评分标准</RouterLink>
          </div>
          <div class="foot-col">
            <h5>平台与服务</h5>
            <RouterLink to="/account/me">个人中心</RouterLink>
            <RouterLink to="/login">登录 / 注册</RouterLink>
            <RouterLink to="/rules">赛事规则</RouterLink>
          </div>
          <div class="foot-col">
            <h5>技术支持</h5>
            <span class="muted">第三方账号绑定服务</span>
            <span class="muted">Nuxt UI 组件库</span>
            <span class="muted">AI 初评 by DeepSeek</span>
          </div>
          <div class="foot-col">
            <h5>联系方式</h5>
            <a href="mailto:ipoa@nbjqc.cn">
              <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/></svg>
              ipoa@nbjqc.cn
            </a>
          </div>
        </div>
      </div>

      <div class="container">
        <div class="foot-base">
          <span class="muted">© {{ new Date().getFullYear() }} {{ siteName }} · iLab 社群联盟 × POCD 工作室联盟</span>
          <nav class="foot-legal">
            <RouterLink to="/rules">赛事规则</RouterLink>
            <RouterLink to="/works">作品</RouterLink>
            <RouterLink to="/results">公示</RouterLink>
          </nav>
        </div>
      </div>
    </footer>
    </template>

    <!-- 通知详情弹窗 -->
    <Modal
      :open="!!notifDetail"
      :title="notifDetail ? notifDetail.title : ''"
      @close="notifDetail = null"
    >
      <div class="nc-detail-time muted">{{ notifDetail ? fmtTime(notifDetail.created_at) : '' }}</div>
      <div class="nc-detail-body">{{ notifDetail?.body || '—' }}</div>
      <div v-if="notifDetail?.link" class="nc-detail-foot">
        <UButton size="sm" @click="goNotifLink">查看详情</UButton>
      </div>
    </Modal>

    <!-- 渐进模糊条：dashboard 布局的 navbar 常驻视口顶部且不随滚动消失，TopBlur 会一直虚化 navbar，故侧边栏区域不渲染 -->
    <TopBlur v-if="!isAuthPage && !isAccount" />
    <LoadingBar />
  </div>
  </UApp>
</template>

<style>
.app-shell { min-height: 100vh; display: flex; flex-direction: column; }

/* ---------------- 左上角浮动品牌 ---------------- */
.brand-float {
  position: fixed;
  top: 12px;
  left: 16px;
  z-index: 900;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  height: 46px;
  padding: 0 14px;
  border-radius: 999px;
  border: 1px solid var(--border-muted);
  box-shadow: var(--shadow-sm);
  text-decoration: none !important;
  animation: popIn 0.5s cubic-bezier(0.16, 1, 0.3, 1) both;
}
.brand-logo { height: 26px; width: auto; max-width: 96px; border-radius: 6px; object-fit: contain; }
.brand-logo-fallback {
  width: 24px; height: 24px; border-radius: 7px;
  display: flex; align-items: center; justify-content: center;
  background: linear-gradient(135deg, #076b5b, #43b09c);
  color: #fff; font-weight: 700; font-size: 13px;
}
.brand-name { font-size: 15px; font-weight: 700; letter-spacing: 0.4px; color: var(--fg-default); }

/* ---------------- 顶部居中主导航 ---------------- */
.mainnav {
  position: fixed;
  top: 12px;
  left: 50%;
  transform: translateX(-50%);
  z-index: 900;
  display: inline-flex;
  align-items: center;
  gap: 2px;
  height: 46px;
  padding: 0 8px;
  border-radius: 999px;
  border: 1px solid var(--border-muted);
  box-shadow: var(--shadow-sm);
  animation: popIn 0.5s cubic-bezier(0.16, 1, 0.3, 1) 60ms both;
}
.mainnav a {
  padding: 7px 14px;
  border-radius: 999px;
  color: var(--fg-muted);
  font-size: 13.5px;
  font-weight: 500;
  text-decoration: none !important;
  transition: color 0.15s ease, background-color 0.15s ease;
  white-space: nowrap;
}
.mainnav a:hover { color: var(--fg-default); background: var(--canvas-subtle); }
.mainnav a.router-link-active { color: var(--accent); background: var(--accent-subtle); }

/* ---------------- 右上角胶囊（warfr TopCapsule） ---------------- */
.capsule {
  position: fixed;
  top: 12px;
  right: 16px;
  z-index: 900;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 46px;
  padding: 6px 8px;
  border-radius: 999px;
  border: 1px solid var(--border-muted);
  box-shadow: var(--shadow-sm);
  animation: popIn 0.5s cubic-bezier(0.16, 1, 0.3, 1) 120ms both;
}
@keyframes popIn {
  from { opacity: 0; transform: translateY(-10px) scale(0.96); filter: blur(8px); }
  to { opacity: 1; transform: translateY(0) scale(1); filter: blur(0); }
}
.mainnav { transform-origin: top center; }
@keyframes popInCenter {
  from { opacity: 0; transform: translateX(-50%) translateY(-10px) scale(0.96); filter: blur(8px); }
  to { opacity: 1; transform: translateX(-50%) translateY(0) scale(1); filter: blur(0); }
}
.mainnav { animation-name: popInCenter; }

/* 胶囊内小圆按钮（主题切换/通知铃铛，warfr TopCapsule 风格） */
.pill-btn {
  width: 34px; height: 34px;
  border-radius: 50%;
  border: none;
  background: transparent;
  color: var(--fg-muted);
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: background-color 0.15s ease, color 0.15s ease;
  position: relative;
}
.pill-btn:hover { background: var(--canvas-subtle); color: var(--fg-default); }
.pill-ico { font-size: 18px; width: 18px; height: 18px; }

/* 通知中心（warfr NotificationCenter 卡片风格） */
.notif-dot {
  position: absolute;
  top: -2px;
  right: -2px;
  min-width: 16px;
  height: 16px;
  padding: 0 4px;
  border-radius: 999px;
  background: var(--danger);
  color: #fff;
  font-size: 10px;
  font-weight: 700;
  line-height: 16px;
  text-align: center;
  pointer-events: none;
}
.nc-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 14px;
  border-bottom: 1px solid var(--border-muted);
}
.nc-title { font-weight: 700; font-size: 14px; display: flex; align-items: center; gap: 8px; }
.nc-count { font-size: 11px; font-weight: 600; color: var(--accent); }
.nc-tag {
  font-size: 10px; font-weight: 600; padding: 1px 6px; border-radius: 99px;
  background: var(--accent-subtle); color: var(--accent); vertical-align: 2px; margin-left: 2px;
}

/* 通知面板内卡片列表（弹出层本身由 UPopover 承载） */
.nc-list { max-height: 400px; overflow: auto; padding: 10px; display: flex; flex-direction: column; gap: 8px; }
.nc-empty { padding: 26px 10px; text-align: center; font-size: 13px; }
.nc-card {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 12px;
  border: 1px solid var(--border-muted);
  border-radius: 12px;
  background: var(--canvas);
  text-align: left;
  cursor: pointer;
  transition: border-color 0.15s ease, transform 0.12s ease;
}
.nc-card:hover { border-color: var(--accent); }
.nc-card:active { transform: scale(0.99); }
.nc-card.unread { border-color: color-mix(in srgb, var(--accent) 40%, transparent); background: color-mix(in srgb, var(--accent-subtle) 45%, var(--canvas)); }
.nc-dot {
  flex: 0 0 8px;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: transparent;
}
.nc-dot.on { background: var(--accent); }
.nc-card-main { display: flex; flex-direction: column; gap: 2px; min-width: 0; flex: 1; }
.nc-card-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--fg-default);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.nc-card-line {
  font-size: 12px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.nc-chevron { flex: 0 0 auto; font-size: 14px; color: var(--fg-subtle); }

/* 弹窗内的通知详情排版 */
.nc-detail-time { font-size: 12px; margin-bottom: 10px; }
.nc-detail-body {
  font-size: 14px;
  line-height: 1.6;
  color: var(--fg-default);
  white-space: pre-wrap;
  word-break: break-word;
}
.nc-detail-foot { margin-top: 18px; display: flex; justify-content: flex-end; }

.avatar-btn {
  width: 34px; height: 34px;
  border-radius: 50%;
  border: 1px solid var(--border-muted);
  overflow: hidden;
  cursor: pointer;
  padding: 0;
  background: var(--accent-subtle);
  display: block;
}
.avatar-btn img { width: 100%; height: 100%; object-fit: cover; display: block; }
.avatar-fallback {
  display: flex; align-items: center; justify-content: center;
  width: 100%; height: 100%;
  color: var(--accent); font-weight: 700; font-size: 14px;
}

/* ---------------- 主区域留白 ---------------- */
.app-main { flex: 1 1 auto; position: relative; padding-top: 76px; }
.app-shell.is-home .app-main { padding-top: 0; }
.app-shell.is-account .app-main { padding-top: 0; }
.app-shell.is-auth .app-main { padding-top: 0; }

/* ---------------- 页尾（Rivulet 风格：云雾流体 + 多列） ---------------- */
.site-footer {
  position: relative;
  border-top: 1px solid var(--border-muted);
  padding: 52px 0 48px;
  margin-top: 96px;
  overflow: hidden;
}
/* 云雾流体背景 */
.foot-flow {
  position: absolute;
  border-radius: 50%;
  filter: blur(70px);
  pointer-events: none;
  z-index: 0;
}
.flow-a {
  width: 520px; height: 380px;
  background: radial-gradient(circle, rgba(7, 107, 91, 0.16), transparent 70%);
  bottom: -140px; left: -80px;
  animation: footFlowA 16s ease-in-out infinite alternate;
}
.flow-b {
  width: 460px; height: 340px;
  background: radial-gradient(circle, rgba(67, 176, 156, 0.13), transparent 70%);
  bottom: -120px; right: -60px;
  animation: footFlowB 20s ease-in-out infinite alternate;
}
.flow-c {
  width: 380px; height: 260px;
  background: radial-gradient(circle, rgba(132, 214, 194, 0.12), transparent 70%);
  bottom: -60px; left: 40%;
  animation: footFlowA 24s ease-in-out infinite alternate-reverse;
}
@keyframes footFlowA {
  from { transform: translate(0, 0) scale(1); }
  to { transform: translate(50px, -26px) scale(1.12); }
}
@keyframes footFlowB {
  from { transform: translate(0, 0) scale(1); }
  to { transform: translate(-46px, -20px) scale(1.08); }
}

.site-footer .container { position: relative; z-index: 1; }

/* 顶部品牌行 */
.foot-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
  flex-wrap: wrap;
  padding-bottom: 56px;
}
.foot-brand { display: flex; align-items: center; gap: 10px; }
.foot-logo { height: 34px; width: auto; max-width: 150px; object-fit: contain; border-radius: 7px; }
.foot-logo-mark {
  width: 34px; height: 34px; border-radius: 9px;
  background: var(--accent-subtle); color: var(--accent);
  display: inline-flex; align-items: center; justify-content: center;
  font-weight: 800; font-size: 16px;
}
.foot-brand-txt { display: flex; flex-direction: column; }
.foot-brand-txt b { font-size: 15px; }
.foot-brand-txt .muted { font-size: 11px; letter-spacing: 0.04em; }
.foot-socials { display: flex; gap: 10px; }
.foot-soc {
  width: 34px; height: 34px; border-radius: 50%;
  display: inline-flex; align-items: center; justify-content: center;
  border: 1px solid var(--border-default);
  background: var(--glass-bg);
  color: var(--fg-muted);
  transition: color 0.2s, border-color 0.2s, transform 0.2s;
}
.foot-soc:hover { color: var(--accent); border-color: var(--accent); transform: translateY(-2px); }

/* 多列链接 */
.foot-cols {
  display: grid;
  grid-template-columns: 1.6fr 1fr 1fr 1fr 1.2fr;
  gap: 36px;
  padding: 34px 0 64px;
}
.foot-col { display: flex; flex-direction: column; gap: 11px; font-size: 13.5px; }
.foot-col h5 {
  margin: 0 0 6px;
  font-size: 13px;
  font-weight: 700;
  color: var(--fg-default);
}
.foot-col p { margin: 0; font-size: 12.5px; line-height: 1.8; }
.foot-col a { color: var(--fg-muted); text-decoration: none; display: inline-flex; align-items: center; gap: 6px; }
.foot-col a:hover { color: var(--accent); }
.foot-col .arr { font-style: normal; font-size: 12px; opacity: 0.7; }
.foot-mini-links { display: flex; gap: 14px; margin-top: 8px; }

/* 底部版权行 */
.foot-base {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
  border-top: 1px solid var(--border-muted);
  padding-top: 28px;
  margin-top: 52px;
  font-size: 12px;
}
.foot-legal { display: flex; gap: 20px; }
.foot-legal a { color: var(--fg-muted); text-decoration: none; }
.foot-legal a:hover { color: var(--accent); }

@media (max-width: 860px) {
  .foot-cols { grid-template-columns: 1fr 1fr; gap: 20px; }
  .foot-col.about { grid-column: 1 / -1; }
}

@media (max-width: 860px) {
  .mainnav { top: auto; bottom: 14px; } /* 移动端主导航挪到底部，避免与品牌/胶囊挤压 */
  .app-main { padding-top: 68px; }
  .app-shell.is-home .app-main, .app-shell.is-account .app-main, .app-shell.is-auth .app-main { padding-top: 0; }
  .brand-name { display: none; }
}
</style>
