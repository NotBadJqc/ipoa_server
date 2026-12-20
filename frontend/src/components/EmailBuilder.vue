<script setup>
/**
 * 可视化邮件构建器（群发邮件专用，移植自 WARFR）。
 *
 * 邮件 ≠ 网页：Gmail / Outlook / QQ 邮箱对 <style>、class、外联 CSS 支持极差，
 * 所有内置区块均为「table 布局 + 全内联样式」，getHtml() 产出可直接发送。
 *
 * - 左侧区块面板追加区块；画布内文字直接点击编辑（contenteditable）
 * - 选中区块后浮出工具条：上移 / 下移 / 复制 / 删除
 * - 双击按钮（链接）或图片可替换 URL
 * - 编辑 / 预览两种模式，桌面（600）/ 手机（360）两种画布宽度
 */
import { ref, onMounted } from 'vue'
import Modal from './Modal.vue'
import { useAuth } from '../stores/auth'

const BLUE = '#076b5b'
const auth = useAuth()

const props = defineProps({ modelValue: { type: String, default: '' } })
const emit = defineEmits(['update:modelValue'])

const canvasRef = ref(null)
const mode = ref('edit')
const device = ref('desktop')
const selected = ref(null)

// ---------------- 链接 / 图片 URL 编辑弹层 ----------------
const urlDialog = ref(false)
const urlKind = ref('link')
const urlTarget = ref(null)
const urlValue = ref('')
const urlError = ref('')

function siteName() {
  return auth.meta?.site_name || 'IPOA 赛事系统'
}
function favicon() {
  const f = auth.meta?.favicon || '/favicon.svg'
  return f.startsWith('http') ? f : `${location.origin}${f}`
}

/** 图片横幅占位（内联 SVG，编辑态可见；发送前应替换为真实图片 URL）。 */
function bannerPlaceholder() {
  const svg =
    `<svg xmlns="http://www.w3.org/2000/svg" width="600" height="240">` +
    `<rect width="600" height="240" fill="#e9efec"/>` +
    `<rect x="14" y="14" width="572" height="212" rx="10" fill="none" stroke="#a9dfd3" stroke-width="2" stroke-dasharray="8 6"/>` +
    `<text x="300" y="118" text-anchor="middle" font-family="sans-serif" font-size="18" fill="#076b5b">600 × 240</text>` +
    `<text x="300" y="146" text-anchor="middle" font-family="sans-serif" font-size="13" fill="#6f7976">双击图片替换为真实图片 URL</text>` +
    `</svg>`
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`
}

// ---------------- 区块定义（图标使用 lucide 图标名，UIcon 渲染） ----------------
const BLOCK_ICONS = {
  home: 'i-lucide-house',
  star: 'i-lucide-star',
  file: 'i-lucide-file',
  send: 'i-lucide-send',
  info: 'i-lucide-info',
  flag: 'i-lucide-circle-alert',
  database: 'i-lucide-database',
  gift: 'i-lucide-gift',
  image: 'i-lucide-image',
  more: 'i-lucide-minus',
  inbox: 'i-lucide-mail',
}

function blocks() {
  return [
    {
      key: 'brand', icon: 'home', label: '品牌栏',
      html: () => `
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin-bottom:16px;">
  <tr><td align="center" style="padding:2px 0 14px;">
    <table role="presentation" cellpadding="0" cellspacing="0"><tr>
      <td style="padding-right:8px;vertical-align:middle;">
        <img data-img src="${favicon()}" width="26" height="26" alt="logo" style="display:block;border:0;height:26px;width:26px;border-radius:6px;object-fit:contain;" />
      </td>
      <td data-edit style="font-size:16px;font-weight:700;color:#1f2328;vertical-align:middle;">${siteName()}</td>
    </tr></table>
  </td></tr>
  <tr><td style="border-top:1px solid #e4e8ec;font-size:0;line-height:0;">&nbsp;</td></tr>
</table>`,
    },
    {
      key: 'hero', icon: 'star', label: '主标题',
      html: () => `
<div style="padding:8px 0 4px;">
  <h1 data-edit style="margin:0 0 10px;font-size:22px;line-height:1.35;font-weight:700;color:#1f2328;">邮件主标题</h1>
  <p data-edit style="margin:0;font-size:14px;line-height:1.75;color:#57606a;">在这里写下开场介绍，告诉收件人这封邮件的主要内容。</p>
</div>`,
    },
    {
      key: 'text', icon: 'file', label: '正文段落',
      html: () => `
<p data-edit style="margin:14px 0;font-size:14px;line-height:1.8;color:#3d444d;">这是一段正文，点击即可直接编辑。支持换行，建议每段不超过 3 行。</p>`,
    },
    {
      key: 'button', icon: 'send', label: '按钮链接',
      html: () => `
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin:18px 0;">
  <tr><td align="center" style="padding:4px 0;">
    <a data-href href="${location.origin}" data-edit style="display:inline-block;background:${BLUE};color:#ffffff;font-size:14px;font-weight:600;text-decoration:none;padding:11px 28px;border-radius:8px;mso-padding-alt:0;">点击查看详情</a>
  </td></tr>
</table>`,
    },
    {
      key: 'notice', icon: 'info', label: '提示框',
      html: () => `
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#d9ece6;border:1px solid rgba(7,107,91,.25);border-radius:10px;margin:16px 0;">
  <tr><td data-edit style="padding:12px 14px;font-size:13px;line-height:1.7;color:#0a3069;">这是一条提示信息，用于补充说明注意事项。</td></tr>
</table>`,
    },
    {
      key: 'warn', icon: 'flag', label: '警告框',
      html: () => `
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#fff1d6;border:1px solid #f0c674;border-radius:10px;margin:16px 0;">
  <tr><td data-edit style="padding:12px 14px;font-size:13px;line-height:1.7;color:#7d4e00;">这是一条重要警告，例如截止时间、资格要求等。</td></tr>
</table>`,
    },
    {
      key: 'table', icon: 'database', label: '信息表格',
      html: () => {
        const row = (k, v) => `
<tr>
  <td data-edit style="padding:9px 12px;font-size:12.5px;color:#57606a;background:#f6f8fa;border-bottom:1px solid #eaeef2;white-space:nowrap;vertical-align:top;">${k}</td>
  <td data-edit style="padding:9px 12px;font-size:12.5px;color:#1f2328;border-bottom:1px solid #eaeef2;vertical-align:top;word-break:break-all;">${v}</td>
</tr>`
        return `
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border:1px solid #d0d7de;border-radius:10px;border-collapse:collapse;margin:16px 0;overflow:hidden;">
  ${row('项目一', '内容说明')}
  ${row('项目二', '内容说明')}
  ${row('项目三', '内容说明')}
</table>`
      },
    },
    {
      key: 'features', icon: 'gift', label: '三栏特性',
      html: () => {
        const col = (n) => `
<td width="33.33%" style="padding:0 6px;vertical-align:top;text-align:center;">
  <div data-edit style="width:38px;height:38px;border-radius:50%;background:#d9ece6;color:${BLUE};font-size:15px;font-weight:700;line-height:38px;margin:0 auto 8px;mso-line-height-rule:exactly;">${n}</div>
  <div data-edit style="font-size:13.5px;font-weight:600;color:#1f2328;margin-bottom:4px;">特性标题</div>
  <div data-edit style="font-size:12.5px;line-height:1.65;color:#57606a;">简短的特性描述文字。</div>
</td>`
        return `
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin:18px 0;">
  <tr>${col('1')}${col('2')}${col('3')}</tr>
</table>`
      },
    },
    {
      key: 'image', icon: 'image', label: '图片横幅',
      html: () => `
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin:16px 0;">
  <tr><td>
    <img data-img src="${bannerPlaceholder()}" alt="banner" style="display:block;width:100%;height:auto;border-radius:10px;border:0;" />
    <div data-edit style="font-size:12px;color:#8c959f;text-align:center;padding-top:6px;line-height:1.6;">图片说明文字（可选）</div>
  </td></tr>
</table>`,
    },
    {
      key: 'divider', icon: 'more', label: '分割线',
      html: () => `<hr style="border:0;border-top:1px solid #e4e8ec;margin:20px 0;" />`,
    },
    {
      key: 'footer', icon: 'inbox', label: '页脚',
      html: () => `
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin-top:18px;">
  <tr><td style="border-top:1px solid #e4e8ec;padding-top:14px;text-align:center;">
    <p data-edit style="margin:0 0 4px;font-size:12px;line-height:1.7;color:#8c959f;">${siteName()} · 赛事联系邮箱/QQ</p>
    <p data-edit style="margin:0;font-size:12px;line-height:1.7;color:#8c959f;">本邮件由系统自动发送，请勿直接回复。</p>
  </td></tr>
</table>`,
    },
  ]
}

// ---------------- 区块工具条 ----------------
function toolsHtml() {
  const btn = (act, label, path) => `
<button type="button" class="eb-tool" data-act="${act}" title="${label}" contenteditable="false">
  <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="${path}"/></svg>
</button>`
  return (
    '<div class="eb-tools" contenteditable="false">' +
    btn('up', '上移', 'M6 15l6-6 6 6') +
    btn('down', '下移', 'M6 9l6 6 6-6') +
    btn('dup', '复制', 'M9 9h9a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1h-9a1 1 0 0 1-1-1v-9a1 1 0 0 1 1-1ZM3 5h9v9M3 5v9h9') +
    btn('del', '删除', 'M3 6h18M8 6V4h8v2m-9 0v14h10V6') +
    '</div>'
  )
}

function makeBlock(def) {
  const wrap = document.createElement('div')
  wrap.setAttribute('data-block', def.key)
  wrap.innerHTML = def.html() + toolsHtml()
  return wrap
}

function defaultHtml() {
  const defs = blocks()
  const pick = (key) => defs.find((d) => d.key === key)
  return ['brand', 'hero', 'button', 'footer'].map((key) => {
    const d = pick(key)
    const w = document.createElement('div')
    w.setAttribute('data-block', d.key)
    w.innerHTML = d.html() + toolsHtml()
    return w.outerHTML
  }).join('')
}

// ---------------- 画布交互 ----------------
function refreshEditable() {
  const canvas = canvasRef.value
  if (!canvas) return
  canvas.querySelectorAll('[data-edit]').forEach((el) => {
    if (mode.value === 'edit') el.setAttribute('contenteditable', 'true')
    else el.removeAttribute('contenteditable')
  })
  if (mode.value === 'preview') selectBlock(null)
}

function selectBlock(el) {
  selected.value?.classList.remove('eb-sel')
  selected.value = el
  el?.classList.add('eb-sel')
}

function onCanvasClick(e) {
  if (mode.value !== 'edit') return
  e.preventDefault()
  const actEl = e.target.closest('[data-act]')
  if (actEl) { doAction(actEl); return }
  const block = e.target.closest('[data-block]')
  selectBlock(block)
}

function onCanvasDblClick(e) {
  if (mode.value !== 'edit') return
  const link = e.target.closest('[data-href]')
  const img = e.target.closest('[data-img]')
  if (link) { e.preventDefault(); openUrlDialog('link', link) }
  else if (img) { e.preventDefault(); openUrlDialog('image', img) }
}

function doAction(actEl) {
  const block = actEl.closest('[data-block]')
  if (!block) return
  const act = actEl.getAttribute('data-act')
  if (act === 'up' && block.previousElementSibling) {
    block.parentElement.insertBefore(block, block.previousElementSibling)
  } else if (act === 'down' && block.nextElementSibling) {
    block.parentElement.insertBefore(block.nextElementSibling, block)
  } else if (act === 'dup') {
    const copy = block.cloneNode(true)
    copy.classList.remove('eb-sel')
    block.after(copy)
    selectBlock(copy)
  } else if (act === 'del') {
    block.remove()
    selectBlock(null)
  }
  refreshEditable()
  sync()
}

function addBlock(def) {
  if (mode.value !== 'edit') mode.value = 'edit'
  const canvas = canvasRef.value
  if (!canvas) return
  const el = makeBlock(def)
  canvas.appendChild(el)
  refreshEditable()
  selectBlock(el)
  el.scrollIntoView({ behavior: 'smooth', block: 'center' })
  sync()
}

// ---------------- 链接 / 图片弹层 ----------------
function openUrlDialog(kind, el) {
  urlKind.value = kind
  urlTarget.value = el
  urlValue.value = el.getAttribute(kind === 'link' ? 'href' : 'src') || ''
  urlError.value = ''
  urlDialog.value = true
}

function saveUrl() {
  const v = urlValue.value.trim()
  const okLink = /^(#|https?:\/\/|mailto:|tel:)/i.test(v)
  const okImg = /^(https?:\/\/|data:image\/)/i.test(v)
  if (!v || (urlKind.value === 'link' ? !okLink : !okImg)) {
    urlError.value = '链接需以 http(s):// 开头；图片需为 http(s) 图片地址'
    return
  }
  if (urlTarget.value) {
    urlTarget.value.setAttribute(urlKind.value === 'link' ? 'href' : 'src', v)
  }
  urlDialog.value = false
  urlTarget.value = null
  sync()
}

// ---------------- 输出清理 ----------------
function sanitize(root) {
  root.querySelectorAll('script,iframe,object,embed,link,meta').forEach((el) => el.remove())
  root.querySelectorAll('*').forEach((el) => {
    for (const attr of Array.from(el.attributes)) {
      const n = attr.name.toLowerCase()
      if (n.startsWith('on')) el.removeAttribute(attr.name)
      if ((n === 'href' || n === 'src') && /^\s*(javascript|vbscript):/i.test(attr.value)) {
        el.removeAttribute(attr.name)
      }
    }
  })
}

/** 相对地址补绝对地址（邮件客户端没有站点上下文）。 */
function absolutize(root) {
  root.querySelectorAll('[href],[src]').forEach((el) => {
    for (const attr of ['href', 'src']) {
      const v = el.getAttribute(attr)
      if (!v || v.startsWith('#') || v.startsWith('http') || v.startsWith('data:') || v.startsWith('mailto:') || v.startsWith('tel:')) continue
      el.setAttribute(attr, v.startsWith('/') ? `${location.origin}${v}` : `${location.origin}/${v}`)
    }
  })
}

function getHtml() {
  const canvas = canvasRef.value
  if (!canvas) return ''
  const clone = canvas.cloneNode(true)
  clone.querySelectorAll('.eb-tools').forEach((el) => el.remove())
  clone.querySelectorAll('[data-block]').forEach((el) => {
    el.classList.remove('eb-sel')
    el.removeAttribute('data-block')
  })
  clone.querySelectorAll('[contenteditable]').forEach((el) => el.removeAttribute('contenteditable'))
  sanitize(clone)
  absolutize(clone)
  return clone.innerHTML.trim()
}

function getText() {
  const canvas = canvasRef.value
  if (!canvas) return ''
  let txt = canvas.innerHTML
    .replace(/<br\s*\/?>/gi, '\n')
    .replace(/<\/(p|div|tr|h[1-6]|td|th|li)>/gi, '\n')
    .replace(/<[^>]+>/g, '')
    .replace(/&nbsp;/g, ' ')
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/[ \t]+/g, ' ')
    .replace(/\n{2,}/g, '\n')
  return txt.trim()
}

let syncTimer = null
function sync() {
  if (syncTimer) window.clearTimeout(syncTimer)
  syncTimer = window.setTimeout(() => emit('update:modelValue', getHtml()), 250)
}

function setMode(m) {
  mode.value = m
  refreshEditable()
}

defineExpose({ getHtml, getText })

onMounted(() => {
  const canvas = canvasRef.value
  if (props.modelValue && props.modelValue.trim()) {
    canvas.innerHTML = props.modelValue
  } else {
    canvas.innerHTML = defaultHtml()
  }
  refreshEditable()
  sync()
})
</script>

<template>
  <div class="eb-root">
    <!-- 顶部工具条 -->
    <div class="eb-bar">
      <div class="eb-seg">
        <UButton
          size="xs"
          :color="mode === 'edit' ? 'primary' : 'neutral'"
          :variant="mode === 'edit' ? 'solid' : 'ghost'"
          icon="i-lucide-pencil"
          @click="setMode('edit')"
        >编辑</UButton>
        <UButton
          size="xs"
          :color="mode === 'preview' ? 'primary' : 'neutral'"
          :variant="mode === 'preview' ? 'solid' : 'ghost'"
          icon="i-lucide-eye"
          @click="setMode('preview')"
        >预览</UButton>
      </div>
      <div class="eb-seg">
        <UButton
          size="xs"
          :color="device === 'desktop' ? 'primary' : 'neutral'"
          :variant="device === 'desktop' ? 'solid' : 'ghost'"
          icon="i-lucide-monitor"
          @click="device = 'desktop'"
        >桌面</UButton>
        <UButton
          size="xs"
          :color="device === 'mobile' ? 'primary' : 'neutral'"
          :variant="device === 'mobile' ? 'solid' : 'ghost'"
          icon="i-lucide-smartphone"
          @click="device = 'mobile'"
        >手机</UButton>
      </div>
      <span class="eb-bar-hint muted">
        <UIcon name="i-lucide-info" class="eb-hint-ico" />
        点击文字直接编辑，双击按钮/图片改链接
      </span>
    </div>

    <div class="eb-main">
      <!-- 区块面板 -->
      <aside v-show="mode === 'edit'" class="eb-blocks">
        <div class="eb-blocks-title">添加区块</div>
        <UButton
          v-for="def in blocks()"
          :key="def.key"
          class="eb-block-btn justify-start"
          block
          size="sm"
          color="neutral"
          variant="outline"
          :icon="BLOCK_ICONS[def.icon]"
          @click="addBlock(def)"
        >
          {{ def.label }}
        </UButton>
      </aside>

      <!-- 画布舞台 -->
      <div class="eb-stage" :class="device">
        <div class="eb-paper" :data-mode="mode">
          <div
            ref="canvasRef"
            class="eb-canvas"
            :data-mode="mode"
            @click="onCanvasClick"
            @dblclick="onCanvasDblClick"
            @input="sync"
          />
        </div>
      </div>
    </div>

    <!-- 链接 / 图片 URL 弹层 -->
    <Modal :open="urlDialog" :title="urlKind === 'link' ? '设置链接地址' : '设置图片地址'" @close="urlDialog = false">
      <UFormField :label="urlKind === 'link' ? '跳转链接' : '图片 URL'">
        <UInput
          v-model="urlValue"
          class="w-full"
          :placeholder="urlKind === 'link' ? 'https://example.com/target' : 'https://example.com/banner.png'"
          @keyup.enter="saveUrl"
        />
      </UFormField>
      <UAlert v-if="urlError" color="error" variant="soft" icon="i-lucide-circle-x" class="eb-url-msg" :title="urlError" />
      <p v-else class="muted eb-url-hint">
        {{ urlKind === 'link' ? '支持 http(s)://、mailto:、tel: 与 #锚点' : '需为可公开访问的图片直链（http(s)://）' }}
      </p>
      <div class="eb-dialog-foot">
        <UButton color="neutral" variant="ghost" @click="urlDialog = false">取消</UButton>
        <UButton @click="saveUrl">确定</UButton>
      </div>
    </Modal>
  </div>
</template>

<style scoped>
.eb-root {
  border: 1px solid var(--border-muted, #d0d7de);
  border-radius: var(--border-radius-large);
  overflow: hidden;
  background: var(--canvas, #fff);
}
.eb-bar {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 12px;
  border-bottom: 1px solid var(--border-muted, #d0d7de);
  background: var(--canvas-subtle, #f6f8fa);
  flex-wrap: wrap;
}
.eb-seg {
  display: inline-flex;
  gap: 2px;
  padding: 2px;
  border: 1px solid var(--border-muted, #d0d7de);
  border-radius: 8px;
  background: var(--canvas, #fff);
}
.eb-bar-hint { font-size: 12px; margin-left: auto; display: inline-flex; align-items: center; gap: 5px; }
.eb-hint-ico { font-size: 13px; }

.eb-main { display: flex; min-height: 520px; max-height: 720px; }
.eb-blocks {
  flex: 0 0 168px;
  border-right: 1px solid var(--border-muted, #d0d7de);
  padding: 10px;
  overflow-y: auto;
  background: var(--canvas, #fff);
}
.eb-blocks-title {
  font-size: 12px;
  font-weight: 600;
  color: var(--fg-subtle, #57606a);
  margin: 2px 2px 8px;
}
.eb-block-btn {
  margin-bottom: 7px;
  border-radius: 8px;
  font-size: 12.5px;
}
.eb-block-btn:hover { border-color: var(--accent, #076b5b); color: var(--accent, #076b5b); }

.eb-url-msg { margin: 10px 0; }
.eb-url-hint { font-size: 12.5px; margin: 10px 0 4px; }
.eb-dialog-foot {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 16px;
}

.eb-stage {
  flex: 1 1 auto;
  overflow: auto;
  background: #eef1f4;
  padding: 22px 16px 40px;
  display: flex;
  justify-content: center;
  align-items: flex-start;
}
.eb-paper { width: 600px; max-width: 100%; transition: width .2s; }
.eb-stage.mobile .eb-paper { width: 360px; }
.eb-canvas {
  background: #ffffff;
  border-radius: 4px;
  box-shadow: 0 4px 18px rgba(31, 35, 40, .12);
  padding: 26px 26px 30px;
  min-height: 420px;
  color: #1f2328;
}
.eb-stage.mobile .eb-canvas { padding: 18px 16px 22px; }
@media (max-width: 720px) {
  .eb-main { flex-direction: column; max-height: none; }
  .eb-blocks {
    flex: none;
    border-right: 0;
    border-bottom: 1px solid var(--border-muted, #d0d7de);
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
  .eb-blocks-title { width: 100%; }
  .eb-block-btn { width: auto; margin-bottom: 0; }
}
</style>

<!-- 画布内动态插入的 DOM 不带 scoped 属性，内部样式必须用非 scoped 块，
     统一以 .eb-canvas 为前缀限定作用域，避免污染全局。 -->
<style>
.eb-canvas { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Noto Sans', Helvetica, Arial, 'PingFang SC', 'Microsoft YaHei', sans-serif; }
.eb-canvas[data-mode='edit'] [data-block] { position: relative; border-radius: 6px; transition: box-shadow .12s; }
.eb-canvas[data-mode='edit'] [data-block]:hover { box-shadow: inset 0 0 0 1px rgba(7,107,91,.35); }
.eb-canvas[data-mode='edit'] [data-block].eb-sel { box-shadow: inset 0 0 0 2px #076b5b; }

/* 区块悬浮工具条 */
.eb-canvas .eb-tools {
  position: absolute;
  top: -14px;
  right: 6px;
  display: none;
  gap: 2px;
  padding: 2px;
  background: #076b5b;
  border-radius: 7px;
  box-shadow: 0 2px 8px rgba(0,0,0,.25);
  z-index: 5;
}
.eb-canvas[data-mode='edit'] [data-block]:hover .eb-tools,
.eb-canvas[data-mode='edit'] [data-block].eb-sel .eb-tools { display: inline-flex; }
.eb-canvas .eb-tool {
  width: 22px;
  height: 22px;
  border: 0;
  padding: 0;
  background: transparent;
  color: #fff;
  border-radius: 5px;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}
.eb-canvas .eb-tool:hover { background: rgba(255,255,255,.22); }
.eb-canvas .eb-tool[data-act='del']:hover { background: #cf222e; }

/* 编辑态提示 */
.eb-canvas[data-mode='edit'] [data-edit]:focus { outline: 2px solid rgba(7,107,91,.5); outline-offset: 2px; border-radius: 3px; }
.eb-canvas[data-mode='edit'] [data-edit] { cursor: text; }
.eb-canvas[data-mode='edit'] [data-href] { cursor: pointer; }
.eb-canvas[data-mode='edit'] [data-img] { cursor: pointer; }
</style>
