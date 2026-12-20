import { createApp } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'
// Nuxt UI Vue 插件（@nuxt/ui/vite 提供的虚拟模块：自动注册组件/图标/head 等）
import ui from '@nuxt/ui/vue-plugin'
import App from './App.vue'
import { useAuth, fetchMe } from './stores/auth'
// MiSans 全站字体（按需分片加载）
import 'misans/lib/Normal/MiSans-Regular.min.css'
import 'misans/lib/Normal/MiSans-Medium.min.css'
import 'misans/lib/Normal/MiSans-Demibold.min.css'
import 'misans/lib/Normal/MiSans-Bold.min.css'
import { applyTheme } from './stores/theme'
import { loadThemeColors } from './stores/themeColors'
import { startLoading, finishLoading } from './composables/loadingBar'
// Tailwind v4 + Nuxt UI 基础样式，随后是项目自定义令牌（首页/外壳仍在使用）
import './assets/main.css'
import './styles/global.css'
applyTheme()

const routes = [
  { path: '/', name: 'home', component: () => import('./views/Home.vue'), meta: { title: '首页' } },
  { path: '/rules', name: 'rules', component: () => import('./views/Rules.vue'), meta: { title: '赛事规则' } },
  { path: '/works', name: 'works', component: () => import('./views/Works.vue'), meta: { title: '作品与投票' } },
  { path: '/results', name: 'results', component: () => import('./views/Results.vue'), meta: { title: '结果公示' } },
  { path: '/login', name: 'login', component: () => import('./views/Login.vue'), meta: { title: '登录' } },
  { path: '/review/room', name: 'review-room', component: () => import('./views/ReviewRoom.vue'), meta: { title: '审核', requiresAuth: true, role: 'reviewer' } },
  {
    path: '/account',
    component: () => import('./layouts/AccountLayout.vue'),
    children: [
      { path: 'me', name: 'me', component: () => import('./views/Me.vue'), meta: { title: '个人中心', requiresAuth: true } },
      { path: 'review', name: 'review', component: () => import('./views/Review.vue'), meta: { title: '审核中心', requiresAuth: true, role: 'reviewer' } },
      { path: 'admin', name: 'admin', component: () => import('./views/Admin.vue'), meta: { title: '赛事管理', requiresAuth: true, role: 'admin' } },
    ],
  },
  // 旧路径兼容
  { path: '/me', redirect: '/account/me' },
  { path: '/review', redirect: '/account/review' },
  { path: '/admin', redirect: '/account/admin' },
  { path: '/:pathMatch(.*)*', redirect: '/' },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior() { return { top: 0 } },
})

const ROLE_WEIGHT = { user: 0, reviewer: 1, admin: 2, superadmin: 3 }

router.beforeEach(async (to) => {
  startLoading()
  const auth = useAuth()
  if (!auth.loaded) await fetchMe()
  if (to.meta.requiresAuth && !auth.user) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }
  if (to.meta.role && auth.user) {
    if (ROLE_WEIGHT[auth.user.role] < ROLE_WEIGHT[to.meta.role]) return { name: 'home' }
  }
  document.title = to.meta.title ? `${to.meta.title} · IPOA` : 'IPOA 赛事系统'
  return true
})

router.afterEach(() => {
  finishLoading()
})

// 先挂 router 再挂 Nuxt UI 插件（内部会探测 vue-router 用于 ULink 等组件）
// 配色方案需在首屏渲染前注入，避免默认蓝绿闪一下
async function bootstrap() {
  await loadThemeColors()
  createApp(App).use(router).use(ui).mount('#app')
}
bootstrap()
