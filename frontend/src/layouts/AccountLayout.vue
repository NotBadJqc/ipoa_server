﻿﻿<script setup>
/** 账户区布局：严格对齐 Nuxt UI 官方 Dashboard 模板。
 * UDashboardGroup(unit=rem) + 可折叠/可拖拽 UDashboardSidebar（bg-elevated/25）
 * + UDashboardPanel/Navbar；导航用「当前模块 trigger 展开子项 + 次级链接 mt-auto」结构。
 * 子选项卡通过路由 query(tab) 同步；移动端侧栏自动变为 slideover（导航栏汉堡按钮打开）。
 * 通知/主题/用户菜单收进官方位（Navbar #right、Sidebar footer），App 浮动胶囊在本区域隐藏。 */
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuth, logout } from '../stores/auth'
import { useToast } from '../stores/toast'
import { resolvedTheme, toggleTheme } from '../stores/theme'
import { useNotifications } from '../composables/useNotifications'

const auth = useAuth()
const router = useRouter()
const route = useRoute()
const toast = useToast()

const siteName = computed(() => auth.meta?.site_name || 'IPOA')
const hasLogo = computed(() => Boolean(auth.meta?.logo))
const displayName = computed(() => auth.user?.display_name || auth.user?.username || '用户')
const avatarInitial = computed(() => displayName.value.charAt(0).toUpperCase())

const MODULES = [
  {
    key: 'me', to: '/account/me', label: '个人中心', icon: 'i-lucide-user',
    roles: () => true,
    subs: [
      { key: 'overview', label: '数据概览' },
      { key: 'submission', label: '我的作品' },
      { key: 'profile', label: '基本信息' },
    ],
  },
  {
    key: 'review', to: '/account/review', label: '审核中心', icon: 'i-lucide-square-pen',
    roles: () => auth.user?.can_review,
    subs: [
      { key: 'prelim', label: '作品初审', stage: 'prelim' },
      { key: 'review', label: '作品复审', stage: 'review' },
      { key: 'final', label: '作品终审', stage: 'final' },
    ],
  },
  {
    key: 'admin', to: '/account/admin', label: '赛事管理', icon: 'i-lucide-settings',
    roles: () => auth.user?.can_manage,
    subs: [
      { key: 'stats', label: '数据统计' },
      { key: 'users', label: '用户管理' },
      { key: 'assign', label: '评审分配' },
      { key: 'results', label: '审核结果' },
      { key: 'settings', label: '赛程设置' },
      { key: 'site', label: '站点设置' },
      { key: 'theme', label: '配色方案' },
      { key: 'notify', label: '通知广播' },
      { key: 'mail', label: '邮件群发' },
      { key: 'subs', label: '作品管理' },
      { key: 'awards', label: '奖项核算' },
    ],
  },
]

const modules = computed(() => MODULES.filter((m) => m.roles()).map((m) => {
  if (!m.subs?.some((s) => s.stage)) return m
  const tags = auth.user?.review_stages || []
  const subs = m.subs.filter((s) => tags.includes(s.stage))
  return { ...m, subs: subs.length ? subs : m.subs }
}))
const activeModule = computed(() => modules.value.find((m) => route.path.startsWith(m.to)) || null)
const activeSub = computed(() => {
  const t = route.query.tab
  return typeof t === 'string' ? t : activeModule.value?.subs?.[0]?.key || ''
})
const activeSubLabel = computed(() =>
  activeModule.value?.subs?.find((s) => s.key === activeSub.value)?.label || '')
const navbarTitle = computed(() =>
  activeSubLabel.value ? `${activeModule.value?.label || ''} · ${activeSubLabel.value}` : (route.meta.title || ''))

function subTo(mod, sub) {
  return { path: mod.to, query: { tab: sub.key } }
}

/* 主导航：当前模块为 trigger（默认展开子项），其他模块可点直达第一个子项 */
const primaryNav = computed(() =>
  modules.value.map((m) => {
    const isActive = activeModule.value?.key === m.key
    return {
      label: m.label,
      icon: m.icon,
      type: isActive ? 'trigger' : undefined,
      defaultOpen: isActive,
      to: isActive ? undefined : subTo(m, m.subs[0]),
      children: m.subs.map((s) => ({
        label: s.label,
        to: subTo(m, s),
        exact: true,
        exactQuery: 'partial',
      })),
    }
  }),
)

/* 次级导航：官方模板第二组（mt-auto），回到前台页面 */
const secondaryNav = [[
  { label: '网站首页', icon: 'i-lucide-house', to: '/' },
  { label: '作品与投票', icon: 'i-lucide-image', to: '/works' },
  { label: '赛事规则', icon: 'i-lucide-book-open', to: '/rules' },
  { label: '结果公示', icon: 'i-lucide-trophy', to: '/results' },
]]

/* ---------------- 主题 / 通知 / 用户菜单（官方位） ---------------- */
const isDark = computed(() => resolvedTheme() === 'dark')
function onToggleTheme() {
  toggleTheme()
  toast.success(isDark.value ? '已切换为浅色模式' : '已切换为深色模式')
}

const { notifs, unread, open: notifOpen, openNotif, readAll, fmtTime } = useNotifications()
const notifCount = computed(() => (unread.value > 99 ? '99+' : String(unread.value)))

const userItems = computed(() => {
  const u = auth.user
  if (!u) return []
  return [
    [{ label: displayName.value, type: 'label' }],
    [
      { label: '基本信息', icon: 'i-lucide-user-round', to: { path: '/account/me', query: { tab: 'profile' } } },
      { label: '我的作品', icon: 'i-lucide-image', to: { path: '/account/me', query: { tab: 'submission' } } },
    ],
    [
      {
        label: '外观',
        icon: 'i-lucide-sun-moon',
        children: [
          { label: '浅色', icon: 'i-lucide-sun', type: 'checkbox', checked: !isDark.value, onSelect: (e) => { e.preventDefault(); if (isDark.value) onToggleTheme() } },
          { label: '深色', icon: 'i-lucide-moon', type: 'checkbox', checked: isDark.value, onSelect: (e) => { e.preventDefault(); if (!isDark.value) onToggleTheme() } },
        ],
      },
    ],
    [{ label: '退出登录', icon: 'i-lucide-log-out', color: 'error', onSelect: doLogout }],
  ]
})

const loggingOut = ref(false)
async function doLogout() {
  if (loggingOut.value) return
  loggingOut.value = true
  try {
    await logout()
    toast.success('已退出登录')
    router.push('/')
  } finally {
    loggingOut.value = false
  }
}
</script>

<template>
  <UDashboardGroup unit="rem" class="min-h-screen">
    <UDashboardSidebar
      id="primary"
      collapsible
      resizable
      class="ipoa-side bg-elevated/25"
      :ui="{ footer: 'lg:border-t lg:border-default' }"
    >
      <!-- 品牌（官方 TeamsMenu 位） -->
      <template #header="{ collapsed }">
        <RouterLink to="/" class="group flex w-full items-center gap-2.5 rounded-md no-underline">
          <img
            v-if="hasLogo"
            :src="auth.meta.logo"
            alt="logo"
            :class="collapsed ? 'size-8 shrink-0 object-contain' : 'h-8 w-auto max-w-[180px] object-contain'"
          />
          <span
            v-else
            class="flex size-8 shrink-0 items-center justify-center rounded-md bg-primary/10 text-sm font-bold text-primary ring-1 ring-inset ring-primary/25"
          >
            {{ siteName.charAt(0) }}
          </span>
          <span v-if="!collapsed && !hasLogo" class="truncate text-sm font-semibold text-highlighted">
            {{ siteName }}
          </span>
        </RouterLink>
      </template>

      <template #default="{ collapsed }">
        <UNavigationMenu
          :collapsed="collapsed"
          :items="primaryNav"
          orientation="vertical"
          color="neutral"
          tooltip
          popover
        />
        <UNavigationMenu
          :collapsed="collapsed"
          :items="secondaryNav"
          orientation="vertical"
          color="neutral"
          tooltip
          popover
          class="mt-auto"
        />
      </template>

      <!-- 用户（官方 UserMenu 位） -->
      <template #footer="{ collapsed }">
        <UDropdownMenu
          :items="userItems"
          :content="{ align: 'center', collisionPadding: 12 }"
          :ui="{ content: collapsed ? 'w-48' : 'w-(--reka-dropdown-menu-trigger-width)' }"
        >
          <UButton
            color="neutral"
            variant="ghost"
            block
            :square="collapsed"
            :label="collapsed ? undefined : displayName"
            trailing-icon="i-lucide-chevrons-up-down"
            class="data-[state=open]:bg-elevated"
            :ui="{ trailingIcon: 'text-dimmed' }"
          >
            <template #leading>
              <UAvatar
                :src="auth.user?.avatar || undefined"
                :alt="displayName"
                :text="avatarInitial"
                size="sm"
              />
            </template>
          </UButton>
        </UDropdownMenu>
      </template>
    </UDashboardSidebar>

    <UDashboardPanel>
      <template #header>
        <UDashboardNavbar :title="navbarTitle">
          <template #leading>
            <UDashboardSidebarCollapse class="max-lg:hidden" />
          </template>
          <template #right>
            <!-- 主题切换 -->
            <UButton
              color="neutral"
              variant="ghost"
              square
              :icon="isDark ? 'i-lucide-sun' : 'i-lucide-moon'"
              :title="isDark ? '切换为浅色' : '切换为深色'"
              @click="onToggleTheme"
            />
            <!-- 通知中心 -->
            <UPopover
              v-model:open="notifOpen"
              :content="{ align: 'end', sideOffset: 8, collisionPadding: 12 }"
              :ui="{ content: 'p-0 w-[380px] max-w-[94vw]' }"
            >
              <UChip v-if="unread" color="error" inset size="sm" :content="notifCount">
                <UButton color="neutral" variant="ghost" square icon="i-lucide-bell" label="通知中心" />
              </UChip>
              <UButton v-else color="neutral" variant="ghost" square icon="i-lucide-bell" label="通知中心" />
              <template #content>
                <div class="flex items-center justify-between border-b border-default px-4 py-3">
                  <span class="text-sm font-semibold text-highlighted">通知中心</span>
                  <UButton v-if="unread" color="neutral" variant="ghost" size="xs" label="全部已读" @click="readAll" />
                </div>
                <div class="max-h-96 overflow-y-auto p-1.5">
                  <div v-if="!notifs.length" class="py-12 text-center text-sm text-muted">暂无通知</div>
                  <button
                    v-for="n in notifs.slice(0, 8)"
                    :key="n.id"
                    type="button"
                    class="flex w-full items-start gap-3 rounded-lg px-3 py-2.5 text-left transition-colors hover:bg-elevated/60"
                    @click="openNotif(n)"
                  >
                    <span
                      class="mt-1.5 size-1.5 shrink-0 rounded-full"
                      :class="n.read ? 'bg-transparent ring-1 ring-default' : 'bg-error'"
                    />
                    <span class="min-w-0 flex-1">
                      <span class="flex items-center justify-between gap-2">
                        <span class="truncate text-sm font-medium text-highlighted">{{ n.title }}</span>
                        <span class="shrink-0 text-xs text-dimmed">{{ fmtTime(n.created_at).slice(5) }}</span>
                      </span>
                      <span class="mt-0.5 line-clamp-2 block text-xs leading-relaxed text-muted">{{ n.body || '—' }}</span>
                    </span>
                  </button>
                </div>
              </template>
            </UPopover>
          </template>
        </UDashboardNavbar>
      </template>
      <template #body>
        <RouterView v-slot="{ Component }">
          <Transition name="side-page" mode="out-in" :duration="{ enter: 340, leave: 240 }">
            <component :is="Component" :key="$route.name" />
          </Transition>
        </RouterView>
      </template>
    </UDashboardPanel>
  </UDashboardGroup>
</template>

<style scoped>
/* 侧边栏底色：浅色 #d5dbd8 / 深色 #0e1513（覆盖 UDashboardSidebar 的 bg-elevated/25） */
:deep(.ipoa-side) { background-color: var(--sidebar-bg); }

/* 侧边栏链接悬停不带下划线（base 层 a:hover 规则在此禁用；非分层 scoped 样式优先级更高） */
:deep(.ipoa-side a),
:deep(.ipoa-side a:hover) { text-decoration: none; }

/* 当前选项卡：选中态主题色文字 + 浅色底胶囊（覆盖 neutral 的默认激活色） */
:deep(.ipoa-side a[data-active]),
:deep(.ipoa-side button[data-active]) { color: var(--accent); }
:deep(.ipoa-side a[data-active])::before,
:deep(.ipoa-side button[data-active])::before { background-color: var(--accent-subtle); }

/* 导航栏标题与收起侧边栏按钮垂直居中：清除全局 h1 下边距对 flex 居中的偏移 */
:deep([data-slot='left'] [data-slot='title']) { margin: 0; }

.side-page-enter-active,
.side-page-leave-active {
  transition: opacity 0.24s cubic-bezier(0.16, 1, 0.3, 1), transform 0.24s cubic-bezier(0.16, 1, 0.3, 1), filter 0.24s ease;
}
.side-page-enter-from { opacity: 0; transform: translateY(12px); filter: blur(6px); }
.side-page-leave-to { opacity: 0; transform: translateY(-8px); filter: blur(4px); }
</style>
