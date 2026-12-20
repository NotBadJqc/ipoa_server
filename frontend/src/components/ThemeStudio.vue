<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import http from '../api/http'
import { useToast } from '../stores/toast'
import { THEME_GROUPS, DEFAULT_THEME, TOKEN_KEYS } from '../constants/themeTokens'
import { applyThemeColors, isColorValue, normalizeTheme } from '../stores/themeColors'

const toast = useToast()
const query = ref('')
const openGroups = reactive({})
const saving = ref(false)
const dirty = ref(false)
const applying = ref(false)
const fileInput = ref(null)

const draft = reactive({
  light: { ...DEFAULT_THEME.light },
  dark: { ...DEFAULT_THEME.dark },
})

const filteredGroups = computed(() => {
  const q = query.value.trim().toLowerCase()
  return THEME_GROUPS.map((g) => {
    const tokens = q
      ? g.tokens.filter((t) => t.label.toLowerCase().includes(q) || t.k.includes(q)
        || (t.desc || '').toLowerCase().includes(q))
      : g.tokens
    return { ...g, tokens }
  }).filter((g) => g.tokens.length)
})

function isOpen(g) {
  if (query.value.trim()) return true
  return openGroups[g.key] !== false
}
function toggleGroup(g) {
  openGroups[g.key] = !isOpen(g)
}

/* ---------- 颜色值工具 ---------- */
function toHex(v) {
  const s = String(v || '').trim()
  if (/^#[0-9a-fA-F]{6}/.test(s)) return s.slice(0, 7)
  if (/^#[0-9a-fA-F]{3}$/.test(s)) {
    return '#' + s.slice(1).split('').map((c) => c + c).join('')
  }
  const m = s.match(/rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)/i)
  if (m) return '#' + [1, 2, 3].map((i) => Number(m[i]).toString(16).padStart(2, '0')).join('')
  return '#ffffff'
}
function alphaOf(v) {
  const m = String(v || '').match(/,\s*([\d.]+)\s*\)\s*$/)
  return m ? m[1] : '1'
}
function hexToRgb(hex) {
  const h = hex.replace('#', '')
  return [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16) || 0)
}
function pick(mode, token, ev) {
  const hex = ev.target.value
  if (token.type === 'alpha') {
    const [r, g, b] = hexToRgb(hex)
    draft[mode][token.k] = `rgba(${r}, ${g}, ${b}, ${alphaOf(draft[mode][token.k])})`
  } else {
    draft[mode][token.k] = hex
  }
  dirty.value = true
}
function typeText(mode, token, ev) {
  const v = ev.target.value.trim()
  if (!isColorValue(v)) {
    ev.target.value = draft[mode][token.k]
    toast.error(`${token.label} 需要合法的颜色值（#RRGGBB 或 rgba(...)）`)
    return
  }
  draft[mode][token.k] = v
  dirty.value = true
}

/* ---------- 读取 / 保存 ---------- */
async function load() {
  try {
    const s = await http.get('/api/admin/settings')
    if (s && s.theme_colors) {
      const parsed = typeof s.theme_colors === 'string' ? JSON.parse(s.theme_colors) : s.theme_colors
      const normalized = normalizeTheme(parsed)
      Object.assign(draft.light, normalized.light)
      Object.assign(draft.dark, normalized.dark)
    }
  } catch (e) {
    toast.error(e.message)
  }
}
onMounted(load)

/** 只持久化与默认值不同的令牌，未改动的继续跟随默认色板升级 */
function diffPayload() {
  const diff = (mode) => {
    const out = {}
    for (const k of TOKEN_KEYS) {
      if (draft[mode][k] !== DEFAULT_THEME[mode][k]) out[k] = draft[mode][k]
    }
    return out
  }
  return { light: diff('light'), dark: diff('dark') }
}

async function save() {
  saving.value = true
  try {
    await http.post('/api/admin/settings', {
      theme_colors: JSON.stringify({ format: 'nbjcp', version: 1, ...diffPayload() }),
    })
    applyThemeColors(draft)
    dirty.value = false
    toast.success('配色方案已保存并生效')
  } catch (e) {
    toast.error(e.message)
  } finally {
    saving.value = false
  }
}

function resetDefault() {
  Object.assign(draft.light, DEFAULT_THEME.light)
  Object.assign(draft.dark, DEFAULT_THEME.dark)
  dirty.value = true
  toast.info('已恢复默认色板，记得保存')
}

/** 全站试穿：立即把当前草稿应用到页面（不保存，刷新后恢复） */
function applyGlobal() {
  applyThemeColors(draft)
  applying.value = true
  toast.info('已临时应用到全站，刷新页面可还原')
}

/* ---------- 导出 / 导入 .nbjcp ---------- */
function exportFile() {
  const data = {
    format: 'nbjcp',
    version: 1,
    name: 'IPOA 配色方案',
    exported_at: new Date().toISOString(),
    light: draft.light,
    dark: draft.dark,
  }
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  const d = new Date()
  const stamp = `${d.getFullYear()}${String(d.getMonth() + 1).padStart(2, '0')}${String(d.getDate()).padStart(2, '0')}-${String(d.getHours()).padStart(2, '0')}${String(d.getMinutes()).padStart(2, '0')}`
  a.href = url
  a.download = `ipoa-theme-${stamp}.nbjcp`
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(url)
  toast.success('已导出 .nbjcp 配色方案')
}

function triggerImport() {
  fileInput.value?.click()
}

async function importFile(ev) {
  const file = ev.target.files && ev.target.files[0]
  ev.target.value = ''
  if (!file) return
  if (file.size > 1024 * 1024) {
    toast.error('文件过大（上限 1MB）')
    return
  }
  try {
    const text = await file.text()
    const raw = JSON.parse(text)
    const src = raw.light || raw.dark ? raw
      : raw.tokens?.light || raw.tokens?.dark ? raw.tokens
      : raw.colors?.light || raw.colors?.dark ? raw.colors
      : null
    if (!src) throw new Error('不是有效的 .nbjcp 配色文件')
    const known = TOKEN_KEYS.filter((k) => isColorValue(src.light?.[k]) || isColorValue(src.dark?.[k]))
    if (!known.length) throw new Error('文件中没有可用的配色令牌')
    const normalized = normalizeTheme(src)
    Object.assign(draft.light, normalized.light)
    Object.assign(draft.dark, normalized.dark)
    dirty.value = true
    toast.success(`已导入配色方案（${known.length} 个令牌），确认后点击保存`)
  } catch (e) {
    toast.error(`导入失败：${e.message}`)
  }
}

/* ---------- 预览 ---------- */
function varsOf(mode) {
  const out = {}
  for (const k of TOKEN_KEYS) out[`--${k}`] = draft[mode][k]
  return out
}
</script>

<template>
  <section class="ts blur-in">
    <div class="ts-head">
      <div>
        <div class="brand-title">配色方案</div>
        <p class="ts-desc">
          调整全站所有元素类型的颜色（浅色 / 深色分别设置），右侧实时预览。
          支持导出、导入 <code>.nbjcp</code> 方案文件，保存后立即生效。
        </p>
      </div>
      <div class="ts-actions">
        <button class="ts-btn" type="button" @click="resetDefault">恢复默认</button>
        <button class="ts-btn" type="button" @click="exportFile">导出当前配色方案</button>
        <button class="ts-btn" type="button" @click="triggerImport">导入已有的配色方案</button>
        <button class="ts-btn" type="button" @click="applyGlobal">全站试穿</button>
        <button class="ts-btn ts-btn-primary" type="button" :disabled="saving" @click="save">
          {{ saving ? '保存中…' : '保存配色' }}
        </button>
        <input ref="fileInput" type="file" accept=".nbjcp,application/json" hidden @change="importFile" />
      </div>
    </div>

    <div class="ts-toolbar">
      <UInput
        v-model="query"
        placeholder="搜索颜色令牌（如 按钮 / canvas / primary）"
        icon="i-lucide-search"
        class="ts-search"
      />
      <span class="ts-count">{{ TOKEN_KEYS.length }} 个令牌 · 浅色 / 深色</span>
      <span v-if="dirty" class="ts-dirty">有未保存的修改</span>
      <span v-else-if="applying" class="ts-applied">已临时应用到全站</span>
    </div>

    <div class="ts-layout">
      <div class="ts-editors">
        <div v-for="g in filteredGroups" :key="g.key" class="ts-group">
          <button type="button" class="ts-group-head" @click="toggleGroup(g)">
            <UIcon :name="isOpen(g) ? 'i-lucide-chevron-down' : 'i-lucide-chevron-right'" class="ts-chev" />
            <span class="ts-group-name">{{ g.name }}</span>
            <span class="ts-group-desc">{{ g.desc }}</span>
            <span class="ts-group-num">{{ g.tokens.length }}</span>
          </button>
          <div v-show="isOpen(g)" class="ts-rows">
            <div class="ts-row ts-row-head">
              <span></span>
              <span>浅色</span>
              <span>深色</span>
            </div>
            <div v-for="t in g.tokens" :key="t.k" class="ts-row">
              <label class="ts-label" :title="`${t.desc}（--${t.k}）`">
                <span class="ts-name-row">
                  {{ t.label }}
                  <code class="ts-var">--{{ t.k }}</code>
                </span>
                <span class="ts-token-desc">{{ t.desc }}</span>
              </label>
              <div v-for="mode in ['light', 'dark']" :key="mode" class="ts-ctl">
                <span class="ts-swatch" :style="{ background: draft[mode][t.k] }"></span>
                <input
                  type="color"
                  class="ts-picker"
                  :value="toHex(draft[mode][t.k])"
                  :aria-label="`${t.label} ${mode === 'light' ? '浅色' : '深色'}`"
                  @input="pick(mode, t, $event)"
                />
                <input
                  class="ts-text"
                  :value="draft[mode][t.k]"
                  spellcheck="false"
                  @change="typeText(mode, t, $event)"
                />
              </div>
            </div>
          </div>
        </div>
      </div>

      <aside class="ts-preview">
        <div class="ts-preview-title">实时预览</div>
        <div class="pv" :style="varsOf('light')">
          <div class="pv-tag">浅色模式</div>
          <div class="pv-nav">
            <span class="pv-dot"></span>
            <span class="pv-nav-item on">首页</span>
            <span class="pv-nav-item">赛事规则</span>
          </div>
          <div class="pv-btns">
            <span class="pv-btn pv-primary">主要按钮</span>
            <span class="pv-btn pv-secondary">次要按钮</span>
            <span class="pv-btn pv-outline">描边按钮</span>
          </div>
          <div class="pv-texts">
            <div class="pv-h">标题文字</div>
            <div class="pv-p">正文内容示例，用于检查对比度。</div>
            <div class="pv-m">次要说明文字</div>
          </div>
          <div class="pv-card">
            <div class="pv-card-title">大容器</div>
            <div class="pv-inset">小容器 / 内嵌区域</div>
            <div class="pv-field">输入框示例</div>
            <span class="pv-badge">徽章</span>
          </div>
        </div>

        <div class="pv pv-dark" :style="varsOf('dark')">
          <div class="pv-tag">深色模式</div>
          <div class="pv-nav">
            <span class="pv-dot"></span>
            <span class="pv-nav-item on">首页</span>
            <span class="pv-nav-item">赛事规则</span>
          </div>
          <div class="pv-btns">
            <span class="pv-btn pv-primary">主要按钮</span>
            <span class="pv-btn pv-secondary">次要按钮</span>
            <span class="pv-btn pv-outline">描边按钮</span>
          </div>
          <div class="pv-texts">
            <div class="pv-h">标题文字</div>
            <div class="pv-p">正文内容示例，用于检查对比度。</div>
            <div class="pv-m">次要说明文字</div>
          </div>
          <div class="pv-card">
            <div class="pv-card-title">大容器</div>
            <div class="pv-inset">小容器 / 内嵌区域</div>
            <div class="pv-field">输入框示例</div>
            <span class="pv-badge">徽章</span>
          </div>
        </div>
      </aside>
    </div>
  </section>
</template>

<style scoped>
.ts { display: flex; flex-direction: column; gap: 14px; width: 100%; }
.ts-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; flex-wrap: wrap; }
.ts-desc { margin: 4px 0 0; color: var(--fg-muted); font-size: 13px; max-width: 620px; line-height: 1.65; }
.ts-desc code { background: var(--canvas-inset); border: 1px solid var(--border-muted); border-radius: 5px; padding: 0 5px; font-size: 12px; }
.ts-actions { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
.ts-btn {
  height: 34px; padding: 0 14px; border-radius: 999px; cursor: pointer;
  border: 1px solid var(--btn-outline-border); background-color: transparent; color: var(--btn-outline-fg);
  font-size: 13px; font-weight: 500; font-family: inherit;
  transition: background-color .18s ease, border-color .18s ease, color .18s ease;
}
.ts-btn:hover { background-image: linear-gradient(var(--md3-state-hover), var(--md3-state-hover)); }
.ts-btn-primary { background-color: var(--btn-primary-bg); border-color: transparent; color: var(--btn-primary-fg); }
.ts-btn-primary:hover { background-color: var(--btn-primary-bg-hover); background-image: none; }
.ts-btn:disabled { opacity: .6; cursor: not-allowed; }

.ts-toolbar { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.ts-search { max-width: 340px; width: 100%; }
.ts-count { font-size: 12.5px; color: var(--fg-subtle); }
.ts-dirty { font-size: 12.5px; color: var(--warn); }
.ts-applied { font-size: 12.5px; color: var(--accent); }

.ts-layout { display: grid; grid-template-columns: minmax(0, 1fr) 340px; gap: 18px; align-items: start; }
.ts-editors { display: flex; flex-direction: column; gap: 10px; min-width: 0; }

.ts-group { border: 1px solid var(--border-default); border-radius: var(--border-radius-large); background: var(--canvas-overlay); overflow: hidden; }
.ts-group-head {
  display: flex; align-items: center; gap: 8px; width: 100%; padding: 11px 14px;
  background-color: var(--canvas-inset); border: none; cursor: pointer; text-align: left; color: inherit;
  font-family: inherit;
}
.ts-group-head:hover { background-image: linear-gradient(var(--md3-state-hover), var(--md3-state-hover)); }
.ts-chev { width: 16px; height: 16px; color: var(--fg-muted); flex: 0 0 auto; }
.ts-group-name { font-size: 14px; font-weight: 600; }
.ts-group-desc { font-size: 12px; color: var(--fg-subtle); flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ts-group-num { font-size: 11.5px; color: var(--fg-subtle); border: 1px solid var(--border-muted); border-radius: 999px; padding: 1px 8px; }

.ts-rows { padding: 4px 14px 12px; }
.ts-row { display: grid; grid-template-columns: minmax(150px, 1.2fr) minmax(0, 1fr) minmax(0, 1fr); gap: 10px; align-items: center; padding: 5px 0; }
.ts-row-head { font-size: 11.5px; color: var(--fg-subtle); padding-bottom: 2px; }
.ts-label { display: flex; flex-direction: column; gap: 2px; font-size: 13px; color: var(--fg-default); min-width: 0; }
.ts-name-row { display: flex; align-items: center; gap: 6px; min-width: 0; }
.ts-token-desc { font-size: 11px; color: var(--fg-subtle); line-height: 1.45; }
.ts-var { font-size: 10.5px; color: var(--fg-subtle); font-family: ui-monospace, SFMono-Regular, Menlo, monospace; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ts-ctl { display: flex; align-items: center; gap: 6px; min-width: 0; }
.ts-swatch { width: 16px; height: 16px; border-radius: 5px; border: 1px solid var(--border-control); flex: 0 0 auto; }
.ts-picker { width: 26px; height: 26px; padding: 0; border: 1px solid var(--border-control); border-radius: 6px; background: transparent; cursor: pointer; flex: 0 0 auto; }
.ts-picker::-webkit-color-swatch-wrapper { padding: 2px; }
.ts-picker::-webkit-color-swatch { border: none; border-radius: 4px; }
.ts-text {
  flex: 1; min-width: 0; height: 28px; padding: 0 8px;
  border: 1px solid var(--border-control); border-radius: 6px;
  background: var(--md3-field-bg); color: var(--fg-default);
  font-size: 12px; font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
}
.ts-text:focus { outline: none; border-color: var(--accent); }

/* ---- 预览 ---- */
.ts-preview { position: sticky; top: 16px; display: flex; flex-direction: column; gap: 10px; }
.ts-preview-title { font-size: 13px; font-weight: 600; color: var(--fg-muted); }
.pv {
  border: 1px solid #bfc9c4; border-radius: var(--border-radius-large);
  padding: 14px; display: flex; flex-direction: column; gap: 11px;
  background: var(--canvas); color: var(--fg-default);
  color-scheme: light;
}
.pv-dark { border-color: #3f4946; color-scheme: dark; }
.pv-tag { font-size: 11px; color: var(--fg-subtle); letter-spacing: .04em; }
.pv-nav { display: flex; align-items: center; gap: 6px; padding: 6px; border-radius: 999px; background: var(--canvas-overlay); border: 1px solid var(--border-default); }
.pv-dot { width: 8px; height: 8px; border-radius: 3px; background: var(--accent); margin-left: 2px; }
.pv-nav-item { font-size: 11.5px; color: var(--fg-muted); padding: 3px 9px; border-radius: 999px; }
.pv-nav-item.on { background: var(--accent-subtle); color: var(--accent); font-weight: 600; }
.pv-btns { display: flex; gap: 7px; flex-wrap: wrap; }
.pv-btn { font-size: 11.5px; font-weight: 600; padding: 6px 12px; border-radius: 999px; border: 1px solid transparent; }
.pv-primary { background: var(--btn-primary-bg); color: var(--btn-primary-fg); }
.pv-secondary { background: var(--btn-secondary-bg); color: var(--btn-secondary-fg); }
.pv-outline { border-color: var(--btn-outline-border); color: var(--btn-outline-fg); background: transparent; }
.pv-texts { display: flex; flex-direction: column; gap: 3px; }
.pv-h { font-size: 15px; font-weight: 700; color: var(--fg-default); }
.pv-p { font-size: 12.5px; color: var(--fg-default); }
.pv-m { font-size: 11.5px; color: var(--fg-muted); }
.pv-card { border: 1px solid var(--border-default); border-radius: 12px; background: var(--canvas-overlay); padding: 10px; display: flex; flex-direction: column; gap: 7px; }
.pv-card-title { font-size: 12.5px; font-weight: 600; }
.pv-inset { background: var(--canvas-inset); border: 1px solid var(--border-muted); border-radius: 8px; padding: 6px 8px; font-size: 11.5px; color: var(--fg-muted); }
.pv-field { background: var(--md3-field-bg); border-bottom: 1px solid var(--border-control); border-radius: 8px 8px 0 0; padding: 6px 8px; font-size: 11.5px; color: var(--fg-subtle); }
.pv-badge { align-self: flex-start; font-size: 11px; padding: 2px 9px; border-radius: 999px; background: var(--accent-subtle); color: var(--accent); font-weight: 600; }

@media (max-width: 1100px) {
  .ts-layout { grid-template-columns: minmax(0, 1fr); }
  .ts-preview { position: static; display: grid; grid-template-columns: 1fr 1fr; }
}
@media (max-width: 720px) {
  .ts-preview { grid-template-columns: 1fr; }
  .ts-row { grid-template-columns: minmax(0, 1fr); }
  .ts-row-head { display: none; }
}
</style>
