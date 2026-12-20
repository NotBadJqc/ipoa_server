<script setup>
/** 登录 / 注册：本地账户；warfr OAuth 仅用于绑定到本地账户。 */
import { computed, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import http from '../api/http'
import { useAuth } from '../stores/auth'
import { useToast } from '../stores/toast'
import PrivacyGuard from '../components/PrivacyGuard.vue'

const auth = useAuth()
const route = useRoute()
const router = useRouter()
const toast = useToast()

const mode = ref('login') // login | register
const modeOptions = [
  { label: '登录', value: 'login' },
  { label: '注册', value: 'register' },
]
const loading = ref(false)
const form = reactive({ username: '', password: '', email: '' })
/** 从 OAuth 回调带回来：需要先登录/注册本地账户再完成绑定 */
const pendingBind = computed(() => route.query.bind === 'warfr')

/* 等高线背景：程序化生成有机闭合等高线圈（地形图风格），三层视差随鼠标偏移 */
const mx = ref(0)
const my = ref(0)

/** 生成一条平滑闭合的"等高线"：极坐标取点 + 低频正弦扰动 + 中点二次贝塞尔平滑 */
function blobPath(cx, cy, r, seed) {
  const n = 12
  const pts = []
  for (let i = 0; i < n; i++) {
    const a = (i / n) * Math.PI * 2
    const rr = r * (1 + 0.15 * Math.sin(a * 3 + seed) + 0.07 * Math.sin(a * 5 + seed * 1.7) + 0.04 * Math.cos(a * 2 + seed * 0.6))
    pts.push([cx + rr * Math.cos(a), cy + rr * Math.sin(a)])
  }
  let d = ''
  for (let i = 0; i <= n; i++) {
    const p = pts[i % n]
    const q = pts[(i + 1) % n]
    const m = `${((p[0] + q[0]) / 2).toFixed(1)},${((p[1] + q[1]) / 2).toFixed(1)}`
    d += i === 0 ? `M${m}` : ` Q${p[0].toFixed(1)},${p[1].toFixed(1)} ${m}`
  }
  return `${d} Z`
}

/** 一组同心等高线圈：同一 seed 保证圈与圈自然嵌套 */
function ringGroup(cx, cy, r, seed, count = 5, step = 0.21) {
  const out = []
  for (let k = 0; k < count; k++) {
    const rr = r * (1 - step * k)
    if (rr > 12) out.push(blobPath(cx, cy, rr, seed))
  }
  return out
}

const CONTOUR_LAYERS = [
  {
    cls: 'layer-a', depth: 20, width: 1.1,
    paths: [
      ...ringGroup(265, 250, 300, 1.3, 6),
      ...ringGroup(1175, 665, 330, 4.1, 6),
    ],
  },
  {
    cls: 'layer-b', depth: 36, width: 1,
    paths: [
      ...ringGroup(1170, 195, 195, 2.7, 5),
      ...ringGroup(255, 720, 185, 5.9, 5),
      ...ringGroup(720, 455, 430, 0.8, 4, 0.26),
    ],
  },
  {
    cls: 'layer-c', depth: 54, width: 1,
    paths: [
      ...ringGroup(700, 110, 105, 3.3, 4),
      ...ringGroup(790, 800, 95, 6.8, 4),
      ...ringGroup(1420, 440, 150, 2.1, 4),
    ],
  },
]

function onBgMove(e) {
  mx.value = (e.clientX / window.innerWidth) * 2 - 1
  my.value = (e.clientY / window.innerHeight) * 2 - 1
}
function onBgLeave() { mx.value = 0; my.value = 0 }
function layerStyle(depth) {
  return { transform: `translate3d(${mx.value * depth}px, ${my.value * depth}px, 0)` }
}

function redirectTarget() {
  const r = route.query.redirect
  return typeof r === 'string' && r.startsWith('/') ? r : '/account/me'
}

// Nuxt UI UForm 内部已对原生 submit 做 preventDefault
async function submit() {
  if (loading.value) return
  loading.value = true
  try {
    const url = mode.value === 'login' ? '/api/auth/local-login' : '/api/auth/register'
    const user = await http.post(url, {
      username: form.username,
      password: form.password,
      email: form.email,
    })
    auth.user = user
    toast.success(mode.value === 'login' ? '登录成功' : '注册成功，已自动登录')
    if (pendingBind.value) {
      try {
        const bound = await http.post('/api/auth/warfr-bind')
        auth.user = bound
        toast.success('warfr 账号绑定成功')
      } catch (e) {
        toast.error(e.message || 'warfr 绑定失败，可在个人中心重试')
      }
    }
    router.replace(redirectTarget())
  } catch (e) {
    toast.error(e.message)
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="login-page" @mousemove="onBgMove" @mouseleave="onBgLeave">
    <div
      v-for="layer in CONTOUR_LAYERS"
      :key="layer.cls"
      class="contour-layer"
      :class="layer.cls"
      :style="layerStyle(layer.depth)"
      aria-hidden="true"
    >
      <svg viewBox="0 0 1440 900" preserveAspectRatio="xMidYMid slice">
        <path v-for="(d, j) in layer.paths" :key="j" :d="d" fill="none" stroke="currentColor" :stroke-width="layer.width" />
      </svg>
    </div>

    <div class="login-card glass blur-in">
      <div class="brand-row">
        <img :src="auth.meta?.logo || '/favicon.svg'" alt="IPOA" class="brand-logo" />
        <div>
          <div class="brand-name">{{ auth.meta?.site_name || 'IPOA 赛事系统' }}</div>
          <div class="brand-sub">Infinite PowerPoint OS Awards</div>
        </div>
      </div>

      <URadioGroup v-model="mode" :items="modeOptions" orientation="horizontal" variant="card" class="seg" />

      <UAlert
        v-if="pendingBind"
        class="bind-notice"
        color="info"
        icon="i-lucide-link"
        title="请先登录或注册本地账户，完成后将自动绑定你的 warfr 账号"
      />

      <UForm :state="form" class="login-form" @submit="submit">
        <UFormField label="用户名">
          <UInput
            v-model="form.username"
            size="lg"
            autocomplete="username"
            placeholder="2-24 位字母、数字或中文"
            icon="i-lucide-user"
            class="w-full"
          />
        </UFormField>
        <UFormField v-if="mode === 'register'">
          <template #label>
            邮箱 <span class="muted label-extra">（选填，用于通知）</span>
          </template>
          <UInput
            v-model="form.email"
            size="lg"
            type="email"
            autocomplete="email"
            placeholder="you@example.com"
            icon="i-lucide-mail"
            class="w-full"
          />
        </UFormField>
        <UFormField label="密码">
          <UInput
            v-model="form.password"
            size="lg"
            type="password"
            :autocomplete="mode === 'login' ? 'current-password' : 'new-password'"
            placeholder="6-64 位"
            icon="i-lucide-lock"
            class="w-full"
          />
        </UFormField>
        <UButton
          type="submit"
          block
          size="lg"
          :loading="loading"
          class="login-submit"
        >
          {{ loading ? '请稍候…' : (mode === 'login' ? '登录' : '注册并登录') }}
        </UButton>
      </UForm>

      <div class="divider"><span>或</span></div>

      <a href="/api/auth/login" class="oauth-entry">
        <img v-if="auth.meta?.oauth_icon" :src="auth.meta.oauth_icon" alt="" class="oauth-ico" />
        <UIcon v-else name="i-lucide-link" class="oauth-ico oauth-ico-svg" />
        <span>绑定 warfr 账号</span>
      </a>
      <p class="oauth-tip">warfr 账号仅用于绑定，需先注册/登录本地账户</p>
    </div>

    <!-- WACLOS 隐私引擎（仅覆盖登录页） -->
    <PrivacyGuard />
  </div>
</template>

<style scoped>
.login-page {
  position: relative;
  min-height: calc(100vh - 0px);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 40px 20px;
  overflow: hidden;
}
.contour-layer {
  position: absolute;
  inset: -90px;
  pointer-events: none;
  transition: transform 1s cubic-bezier(0.16, 1, 0.3, 1);
  will-change: transform;
}
.contour-layer svg { width: 100%; height: 100%; display: block; }
.layer-a { color: rgba(7, 107, 91, 0.13); }
.layer-b { color: rgba(7, 107, 91, 0.09); }
.layer-c { color: rgba(7, 107, 91, 0.06); }
:root[data-theme='dark'] .layer-a { color: rgba(68, 147, 248, 0.16); }
:root[data-theme='dark'] .layer-b { color: rgba(68, 147, 248, 0.11); }
:root[data-theme='dark'] .layer-c { color: rgba(68, 147, 248, 0.07); }
.login-card {
  position: relative;
  width: 100%;
  max-width: 400px;
  padding: 30px 30px 24px;
  border-radius: var(--border-radius-large);
  box-shadow: var(--shadow-lg);
}
.brand-row { display: flex; align-items: center; gap: 12px; margin-bottom: 20px; }
.brand-logo { width: 40px; height: 40px; border-radius: var(--border-radius-large); }
.brand-name { font-size: 17px; font-weight: 700; }
.brand-sub { font-size: 11.5px; color: var(--fg-subtle); margin-top: 1px; }

/* 登录 / 注册分段控件：两段等宽 */
.seg { width: 100%; margin-bottom: 20px; }
.seg :deep(fieldset) { width: 100%; }
.seg :deep(fieldset > div) { display: flex; width: 100%; gap: 8px; }
.seg :deep(fieldset label) { flex: 1; justify-content: center; font-weight: 600; }

.bind-notice { margin-bottom: 16px; }
.label-extra { font-weight: 400; }

.login-form { display: flex; flex-direction: column; gap: 16px; }
.login-submit { margin-top: 4px; height: 40px; font-weight: 600; }

.divider {
  display: flex; align-items: center; gap: 12px;
  margin: 20px 0 16px;
  color: var(--fg-subtle);
  font-size: 12px;
}
.divider::before, .divider::after {
  content: '';
  flex: 1;
  height: 1px;
  background: var(--border-muted);
}
.oauth-entry {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 6px 0 2px;
  color: var(--fg-muted);
  font-size: 13.5px;
  font-weight: 600;
  text-decoration: none;
  transition: color 0.25s;
}
.oauth-entry:hover { color: var(--accent); }
.oauth-ico { width: 18px; height: 18px; border-radius: 5px; object-fit: cover; }
.oauth-ico-svg { object-fit: contain; border-radius: 0; }
.oauth-tip {
  margin: 8px 0 0;
  text-align: center;
  font-size: 12px;
  color: var(--fg-subtle);
}
</style>
