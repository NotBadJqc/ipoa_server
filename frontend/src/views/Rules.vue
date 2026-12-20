<script setup>
import { computed, onMounted, ref } from 'vue'
import http from '../api/http'
import { useAuth } from '../stores/auth'
import { useToast } from '../stores/toast'

const auth = useAuth()
const toast = useToast()
const isAdmin = computed(() => !!auth.user?.can_manage)

const tab = ref('charter')
const tabs = [
  { label: '参赛章程', value: 'charter' },
  { label: '评分标准', value: 'scoring' },
  { label: '提交协议', value: 'agree' },
  { label: '常见问题', value: 'faq' },
]

const std = ref(null)
const customRules = ref('')

onMounted(async () => {
  try { std.value = await http.get('/api/public/scoring-standard') } catch { /* ignore */ }
  try {
    const meta = await http.get('/api/public/meta')
    customRules.value = (meta?.rules_content || '').trim()
  } catch { /* ignore */ }
})

/* ---------------- 管理员页内编辑规则 ---------------- */
const editing = ref(false)
const draft = ref('')
const saving = ref(false)

function startEdit() {
  draft.value = customRules.value || DEFAULT_RULES_MD
  editing.value = true
}
async function saveRules() {
  saving.value = true
  try {
    await http.post('/api/admin/settings', { rules_content: draft.value })
    customRules.value = draft.value.trim()
    editing.value = false
    toast.success('赛事规则已更新')
  } catch (e) { toast.error(e.message) } finally { saving.value = false }
}

/* 紧凑 Markdown → HTML（只处理标题、粗体、列表、引用、水平线、段落） */
function _esc(s) {
  return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
}
function _inline(s) {
  return _esc(s).replace(/\*\*(.+?)\*\*/g, '<b>$1</b>').replace(/`([^`]+)`/g, '<code>$1</code>')
}
function renderMd(src) {
  const lines = src.replace(/\r\n/g, '\n').split('\n')
  const out = []
  let list = null
  const closeList = () => {
    if (list) { out.push(list.type === 'ul' ? '</ul>' : '</ol>'); list = null }
  }
  for (const raw of lines) {
    const line = raw.trimEnd()
    const trimmed = line.trimStart()
    if (!trimmed) { closeList(); continue }
    const m = trimmed.match(/^(#{1,3})\s+(.*)/)
    if (m) {
      closeList()
      const lv = Math.min(m[1].length + 1, 4)
      out.push(`<h${lv} class="md-h md-h${m[1].length}">${_inline(m[2])}</h${lv}>`)
      continue
    }
    if (/^(---+|\*\*\*+)$/.test(trimmed)) { closeList(); out.push('<hr class="md-hr">'); continue }
    if (/^[-•]\s/.test(trimmed)) {
      if (!list || list.type !== 'ul') { closeList(); out.push('<ul class="md-list">'); list = { type: 'ul' } }
      out.push(`<li>${_inline(trimmed.replace(/^[-•]\s+/, ''))}</li>`)
      continue
    }
    const olm = trimmed.match(/^\d+[.、]\s+(.*)/)
    if (olm) {
      if (!list || list.type !== 'ol') { closeList(); out.push('<ol class="md-list">'); list = { type: 'ol' } }
      out.push(`<li>${_inline(olm[1])}</li>`)
      continue
    }
    if (/^>\s?/.test(trimmed)) {
      closeList()
      out.push(`<blockquote class="md-q">${_inline(trimmed.replace(/^>\s?/, ''))}</blockquote>`)
      continue
    }
    closeList()
    out.push(`<p>${_inline(trimmed)}</p>`)
  }
  closeList()
  return out.join('\n')
}
const customHtml = computed(() => renderMd(customRules.value))
const draftHtml = computed(() => renderMd(draft.value))

/* 默认规则的 Markdown 版：管理员首次编辑时预填，与下方默认四 Tab 内容保持一致 */
const DEFAULT_RULES_MD = `# 参赛章程

## 一、赛事简介

IPOA（Infinite PowerPoint OS Awards）是一项以「用 PowerPoint 模拟操作系统界面」为核心的创意设计赛事。参赛者需使用 PowerPoint 及兼容演示工具，原创设计或改编重塑一个系统界面作品，从视觉、动画、交互多维度比拼设计功力。

## 二、参赛要求

- 使用 warfr 账号授权登录本系统即可参赛，首次参赛者自动标记为新成员（可参与黑马突围奖评选）。
- 每位参赛者 / 每支队伍最多提交 **1 件**作品；提交截止前可无限次修改，以最后一次交稿为准。
- 作品分为**原创**与**改编**两类：原创作品需为完全自行设计的系统界面；改编作品需基于已存在的系统 / 界面进行再设计，并在提交时注明原型作品。
- 作品须包含：作品名、下载链接或作品文件、至少 1 张截图、作品介绍、联系 QQ 号。
- 严禁抄袭、盗用他人作品；含违规低俗内容将被取消资格。

## 三、赛程与晋级

- **报名及作品提交**：登录提交作品，截止后锁定。
- **作品初审**：评委按通用基础评分（50 分制）打分；**基础评分不超过 20 分的作品不予通过**，不进入下一阶段。
- **复审及人气投票**：通过初审的作品进入分类特色评分，同时开放人气投票。
- **终审**：最终得分 = 初审平均分 + 分类特色分 + VBA 附加分，封顶 100 分。
- **结果公示**：按终审得分排出奖项名单并公示。

## 四、奖项设置

- 一等奖 10%、二等奖 10%、三等奖 20%、优秀奖 60% —— 均按通过初审的作品总数**向上取整**计算名额，各奖项至少 1 名。
- **人气之星**（1 名）：投票阶段得票最高者；**黑马突围**（1 名）：新成员中终审得分最高者。可与综合奖项叠加。

---

# 评分标准

总分 100 = 通用基础评分 50 + 分类特色评分 50，VBA 附加最高 10 分（加分后不超过 100）。
评分原则：基础分保底线（技术完成度与制作规范性），分类分定高下（设计策略与内容合理性）。

## 一、通用基础评分（50 分 · 所有作品必评）

- **合规性与完整性**（10 分）：内容合规无抄袭侵权；作品提交完整、资料齐全；无违规低俗元素。10 页以下且无完整操作逻辑链 ≤5 分且基础总分 ≤10；提交不完整 6-8 分；完成度高 9 分及以上。
- **一致性与设计系统**（10 分）：全局色彩/字体/间距/圆角/阴影统一规范；组件与布局全局统一且有合理变体；图标插画风格统一。
- **视觉语言与基础**（10 分）：配色和谐、功能色准确、对比度达标；字体层级清晰；对齐精确、间距有系统节奏；图标插画质量高且风格协调。
- **动画设计**（10 分）：动画有意义、引导视线；时长恰当、缓动自然；同类动效统一；动效精致流畅贴合界面风格。
- **交互设计与可用性**（10 分）：跳转正确无死胡同；反馈即时；演示顺序符合习惯；同类组件交互全局一致。

> ⚠ 通用基础评分 ≤ 20 分的作品不予通过，不进入下一阶段评分。

## 二、分类特色评分（50 分）

### 原创作品

- **设计创意与新颖性**（20 分）：设计理念独特、有个人风格；视觉形式新颖；创意贴合主题落地自然。
- **界面还原适配性**（15 分）：贴合真实系统界面布局逻辑与元素规范；元素设计规范、尺寸比例合理；页面切换与动画精准模拟系统交互流程无逻辑断层。
- **界面实用性**（15 分）：功能定位清晰、贴合真实系统实用需求；无多余无效设计元素；整体呈现简洁实用无违和感。

### 改编作品

- **原作系统理解与保留度**（15 分）：精准理解原作核心布局、功能逻辑、视觉特色；保留核心识别元素；改编基于合理设计思考。
- **改编创意与合理性**（20 分）：改编思路新颖、不局限原作框架；与真实系统需求有效结合不脱节；较原作有优化提升。
- **整体融合度**（15 分）：改编元素与保留元素风格比例统一、无割裂；动画交互与原作逻辑匹配、过渡自然；整体无生硬拼接感。

## 三、VBA 附加分（最高 10 分 · 不实现不扣分）

VBA 功能与 PPT 模拟的系统界面高度适配：无法运行或与主题无关 0 分；可运行但效果基础、关联性弱 1-4 分；含 1 项贴合系统的实用功能、交互基本流畅 5-7 分；功能完整且含 2 项及以上实用功能、交互流畅 8-10 分。

---

# 作品提交协议

1. 我确认所提交作品由本人（本队）独立完成，拥有完整著作权，不存在抄袭、盗用等侵权行为。
2. 我授权赛事主办方在赛事展示、公示、宣传等非商业用途范围内使用作品名称、截图与介绍。
3. 作品内容遵守法律法规与公序良俗，不包含违规低俗元素。
4. 同一作品已 / 将在 warfr 登记的，需保证两边信息一致；以 warfr 作品快捷提交时，提交信息将自动带入。
5. 违反上述条款的，主办方有权取消参赛或获奖资格并公示。

---

# 常见问题

## 谁可以参赛？

拥有 warfr 账号的用户均可参赛。首次参赛的选手为「新成员」，可参与黑马突围奖评选。

## 可以提交几件作品？

每位参赛者 / 每支队伍最多提交 1 件作品；在提交截止前可以无限次修改，系统保留最后一次交稿为最终版本。

## 作品文件有什么要求？

支持 .pptx / .pptm / .ppsm / .potx / .key / .zip / .7z，单文件不超过 200MB；也可以填写外部下载链接。需至少上传 1 张作品截图用于展示与 AI 评分。

## AI 评分会影响最终结果吗？

AI 建议分与评语仅作为评审参考，展示在审核端的「AI 建议」方块中；最终得分由审核员依据评分标准独立给出。

## 投票规则是什么？

投票阶段每位用户每日限投 1 票，全程最多 3 票，同一作品不可重复投票。得票最高者获「人气之星」。`

const prelimDims = [
  { name: '合规性与完整性', max: 10, hint: '内容合规无抄袭侵权；作品提交完整、资料齐全；无违规低俗元素。10 页以下且无完整操作逻辑链 ≤5 分且基础总分 ≤10；提交不完整 6-8 分；完成度高 9 分及以上。' },
  { name: '一致性与设计系统', max: 10, hint: '全局色彩/字体/间距/圆角/阴影统一规范；组件与布局全局统一且有合理变体；图标插画风格统一。评判依据为组件参数是否有据可循。' },
  { name: '视觉语言与基础', max: 10, hint: '配色和谐、功能色准确、对比度达标；字体层级清晰；对齐精确、间距有系统节奏；图标插画质量高且风格协调。' },
  { name: '动画设计', max: 10, hint: '动画有意义、引导视线；时长恰当、缓动自然；同类动效统一；动效精致流畅贴合界面风格。' },
  { name: '交互设计与可用性', max: 10, hint: '跳转正确无死胡同；反馈即时；演示顺序符合习惯；同类组件交互全局一致。' },
]
const originalDims = [
  { name: '设计创意与新颖性', max: 20, hint: '设计理念独特、有个人风格；视觉形式新颖；创意贴合主题落地自然。是否在系统界面领域提出差异化方案，而非单纯配色好看。' },
  { name: '界面还原适配性', max: 15, hint: '贴合真实系统界面布局逻辑与元素规范；元素设计规范、尺寸比例合理；页面切换与动画精准模拟系统交互流程无逻辑断层。' },
  { name: '界面实用性', max: 15, hint: '功能定位清晰、贴合真实系统实用需求；无多余无效设计元素；整体呈现简洁实用无违和感。' },
]
const adaptDims = [
  { name: '原作系统理解与保留度', max: 15, hint: '精准理解原作核心布局、功能逻辑、视觉特色；保留核心识别元素（核心按钮、菜单布局、主色调）；改编基于合理设计思考。' },
  { name: '改编创意与合理性', max: 20, hint: '改编思路新颖、不局限原作框架；与真实系统需求有效结合不脱节；较原作有优化提升。' },
  { name: '整体融合度', max: 15, hint: '改编元素与保留元素风格比例统一、无割裂；动画交互与原作逻辑匹配、过渡自然；整体无生硬拼接感。' },
]
const faqs = [
  { q: '谁可以参赛？', a: '拥有 warfr 账号的用户均可参赛。首次参赛的选手为「新成员」，可参与黑马突围奖评选。' },
  { q: '可以提交几件作品？', a: '每位参赛者 / 每支队伍最多提交 1 件作品；在提交截止前可以无限次修改，系统保留最后一次交稿为最终版本。' },
  { q: '如何快速提交 warfr 中的作品？', a: '进入个人中心，点击「从 warfr 导入作品」，选择已登记的作品后系统会自动填充标题、介绍与截图，确认后一键提交。' },
  { q: '作品文件有什么要求？', a: '支持 .pptx / .pptm / .ppsm / .potx / .key / .zip / .7z，单文件不超过 200MB；也可以填写外部下载链接。需至少上传 1 张作品截图用于展示与 AI 评分。' },
  { q: 'AI 评分会影响最终结果吗？', a: 'AI 建议分与评语仅作为评审参考，展示在审核端的「AI 建议」方块中；最终得分由审核员依据评分标准独立给出。' },
  { q: '投票规则是什么？', a: '投票阶段每位用户每日限投 1 票，全程最多 3 票，同一作品不可重复投票。得票最高者获「人气之星」。' },
]
</script>

<template>
  <div class="container rules-page">
    <!-- 管理员：编辑规则入口 -->
    <div v-if="isAdmin && !editing" class="rules-adminbar">
      <UButton size="sm" variant="soft" icon="i-lucide-pen" @click="startEdit">编辑规则</UButton>
    </div>

    <!-- 编辑模式：Markdown 编辑 + 实时预览 -->
    <div v-if="editing" class="rules-editor">
      <div class="rules-editor-bar">
        <b>编辑赛事规则</b>
        <span class="rules-editor-tip">Markdown 语法；清空内容并保存可恢复默认规则页</span>
        <span class="rules-editor-actions">
          <UButton size="sm" color="neutral" variant="soft" @click="editing = false">取消</UButton>
          <UButton size="sm" :loading="saving" @click="saveRules">保存</UButton>
        </span>
      </div>
      <div class="rules-editor-grid">
        <UTextarea v-model="draft" class="rules-edit-area" :rows="26" placeholder="# 参赛章程 …" />
        <article class="rules-doc rules-edit-preview" v-html="draftHtml"></article>
      </div>
    </div>

    <template v-else>
    <!-- 自定义规则（管理员编辑后整页替换） -->
    <article v-if="customRules" class="rules-doc" v-html="customHtml"></article>
    <template v-else>
      <UTabs v-model="tab" :items="tabs" variant="pill" class="rule-tabs blur-in" />

      <!-- 章程 -->
      <section v-show="tab === 'charter'" class="rule-body">
        <section class="rule-sec">
          <h3>一、赛事简介</h3>
          <p>IPOA（Infinite PowerPoint OS Awards）是一项以「用 PowerPoint 模拟操作系统界面」为核心的创意设计赛事。参赛者需使用 PowerPoint 及兼容演示工具，原创设计或改编重塑一个系统界面作品，从视觉、动画、交互多维度比拼设计功力。</p>
        </section>
        <section class="rule-sec">
          <h3>二、参赛要求</h3>
          <ul>
            <li>使用 warfr 账号授权登录本系统即可参赛，首次参赛者自动标记为新成员（可参与黑马突围奖评选）。</li>
            <li>每位参赛者 / 每支队伍最多提交 <b>1 件</b>作品；提交截止前可无限次修改，以最后一次交稿为准。</li>
            <li>作品分为<b>原创</b>与<b>改编</b>两类：原创作品需为完全自行设计的系统界面；改编作品需基于已存在的系统 / 界面进行再设计，并在提交时注明原型作品。</li>
            <li>作品须包含：作品名、下载链接或作品文件、至少 1 张截图、作品介绍、联系 QQ 号。</li>
            <li>严禁抄袭、盗用他人作品；含违规低俗内容将被取消资格。</li>
          </ul>
        </section>
        <section class="rule-sec">
          <h3>三、赛程与晋级</h3>
          <ul>
            <li><b>报名及作品提交</b>：登录提交作品，截止后锁定。</li>
            <li><b>作品初审</b>：评委按通用基础评分（50 分制）打分；<b>基础评分不超过 20 分的作品不予通过</b>，不进入下一阶段。</li>
            <li><b>复审及人气投票</b>：通过初审的作品进入分类特色评分，同时开放人气投票。</li>
            <li><b>终审</b>：最终得分 = 初审平均分 + 分类特色分 + VBA 附加分，封顶 100 分。</li>
            <li><b>结果公示</b>：按终审得分排出奖项名单并公示。</li>
          </ul>
        </section>
        <section class="rule-sec">
          <h3>四、奖项设置</h3>
          <ul>
            <li>一等奖 10%、二等奖 10%、三等奖 20%、优秀奖 60% —— 均按通过初审的作品总数<b>向上取整</b>计算名额，各奖项至少 1 名。</li>
            <li><b>人气之星</b>（1 名）：投票阶段得票最高者；<b>黑马突围</b>（1 名）：新成员中终审得分最高者。可与综合奖项叠加。</li>
          </ul>
        </section>
      </section>

      <!-- 评分标准 -->
      <section v-show="tab === 'scoring'" class="rule-body">
        <section class="rule-sec">
          <h3>评分构成</h3>
          <p class="muted">总分 100 = 通用基础评分 50 + 分类特色评分 50，VBA 附加最高 10 分（加分后不超过 100）。<br />评分原则：基础分保底线（技术完成度与制作规范性），分类分定高下（设计策略与内容合理性）。</p>
        </section>
        <section class="rule-sec">
          <h3>一、通用基础评分（50 分 · 所有作品必评）</h3>
          <div v-for="d in prelimDims" :key="d.name" class="dim">
            <div class="dim-head"><b>{{ d.name }}</b><UBadge color="primary" variant="soft" size="sm">{{ d.max }} 分</UBadge></div>
            <p class="muted">{{ d.hint }}</p>
          </div>
          <p class="text-danger passline">⚠ 通用基础评分 ≤ 20 分的作品不予通过，不进入下一阶段评分。</p>
        </section>
        <section class="rule-sec">
          <h3>二、分类特色评分（50 分）</h3>
          <h4>原创作品</h4>
          <div v-for="d in originalDims" :key="d.name" class="dim">
            <div class="dim-head"><b>{{ d.name }}</b><UBadge color="primary" variant="soft" size="sm">{{ d.max }} 分</UBadge></div>
            <p class="muted">{{ d.hint }}</p>
          </div>
          <h4>改编作品</h4>
          <div v-for="d in adaptDims" :key="d.name" class="dim">
            <div class="dim-head"><b>{{ d.name }}</b><UBadge color="primary" variant="soft" size="sm">{{ d.max }} 分</UBadge></div>
            <p class="muted">{{ d.hint }}</p>
          </div>
        </section>
        <section class="rule-sec">
          <h3>三、VBA 附加分（最高 10 分 · 不实现不扣分）</h3>
          <p class="muted">VBA 功能与 PPT 模拟的系统界面高度适配：无法运行或与主题无关 0 分；可运行但效果基础、关联性弱 1-4 分；含 1 项贴合系统的实用功能、交互基本流畅 5-7 分；功能完整且含 2 项及以上实用功能、交互流畅 8-10 分。</p>
        </section>
      </section>

      <!-- 提交协议 -->
      <section v-show="tab === 'agree'" class="rule-body">
        <section class="rule-sec">
          <h3>作品提交协议</h3>
          <ol>
            <li>我确认所提交作品由本人（本队）独立完成，拥有完整著作权，不存在抄袭、盗用等侵权行为。</li>
            <li>我授权赛事主办方在赛事展示、公示、宣传等非商业用途范围内使用作品名称、截图与介绍。</li>
            <li>作品内容遵守法律法规与公序良俗，不包含违规低俗元素。</li>
            <li>同一作品已 / 将在 warfr 登记的，需保证两边信息一致；以 warfr 作品快捷提交时，提交信息将自动带入。</li>
            <li>违反上述条款的，主办方有权取消参赛或获奖资格并公示。</li>
          </ol>
        </section>
      </section>

      <!-- FAQ -->
      <section v-show="tab === 'faq'" class="rule-body">
        <section v-for="f in faqs" :key="f.q" class="rule-sec">
          <h3>{{ f.q }}</h3>
          <p class="muted">{{ f.a }}</p>
        </section>
      </section>
    </template>
    </template>
  </div>
</template>

<style scoped>
.rules-page { padding-top: 36px; max-width: 860px; }
.rules-page:has(.rules-editor) { max-width: 1280px; }
.rule-tabs { margin-bottom: 24px; }

/* 管理员编辑入口 + 编辑模式 */
.rules-adminbar { display: flex; justify-content: flex-end; margin-bottom: 10px; }
.rules-editor { max-width: none; }
.rules-editor-bar { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; margin-bottom: 12px; }
.rules-editor-bar b { font-size: 15px; }
.rules-editor-tip { font-size: 12px; color: var(--fg-muted); flex: 1 1 auto; }
.rules-editor-actions { display: flex; gap: 8px; flex: none; }
.rules-editor-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; align-items: stretch; }
.rules-edit-area { width: 100%; }
.rules-edit-area :deep(textarea) { font-family: var(--font-mono); font-size: 13px; line-height: 1.7; }
.rules-edit-preview {
  border: 1px solid var(--border-default);
  border-radius: 12px;
  padding: 18px 22px;
  background: var(--canvas-overlay);
  max-height: 640px;
  overflow: auto;
}
@media (max-width: 860px) {
  .rules-editor-grid { grid-template-columns: 1fr; }
  .rules-edit-preview { max-height: 400px; }
}

.rule-body { display: flex; flex-direction: column; gap: 10px; }

/* 标题装饰：方块点 + 渐变下划线 */
.rule-sec {
  padding: 26px 0 6px;
  border-top: 1px solid var(--border-muted);
}
.rule-sec:first-child { border-top: none; padding-top: 6px; }
.rule-sec h3, .rule-sec h4 {
  position: relative;
  display: flex;
  align-items: center;
  gap: 12px;
  font-size: 16px;
  padding-bottom: 10px;
  margin-bottom: 12px;
  color: var(--fg-default);
}
.rule-sec h3::before, .rule-sec h4::before {
  content: '';
  flex: 0 0 auto;
  width: 10px;
  height: 10px;
  border-radius: 3px;
  background: var(--accent);
  box-shadow: 0 0 0 4px var(--accent-subtle);
}
.rule-sec h3::after, .rule-sec h4::after {
  content: '';
  position: absolute;
  left: 0;
  bottom: 0;
  height: 3px;
  width: 64px;
  border-radius: 2px;
  background: linear-gradient(90deg, var(--accent), color-mix(in srgb, var(--accent) 20%, transparent));
}
.rule-sec h4 { font-size: 14px; margin-top: 18px; margin-bottom: 10px; }

.rule-sec p, .rule-sec li { font-size: 14px; line-height: 1.8; }
.rule-sec ul, .rule-sec ol { padding-left: 20px; margin: 0; }

.dim { padding: 10px 0; border-top: 1px solid var(--border-muted); }
.dim:first-of-type { border-top: none; }
.dim-head { display: flex; justify-content: space-between; align-items: center; gap: 10px; }
.dim p { margin: 4px 0 0; font-size: 13px; line-height: 1.7; }
.passline { font-weight: 600; margin-bottom: 0; }

/* Markdown 自定义规则渲染 */
.rules-doc {
  padding: 10px 0 40px;
  max-width: 860px;
}
.rules-doc :deep(h2), .rules-doc :deep(h3), .rules-doc :deep(h4) {
  position: relative;
  display: flex;
  align-items: center;
  gap: 12px;
  padding-bottom: 10px;
  margin: 28px 0 14px 0;
  color: var(--fg-default);
}
.rules-doc :deep(h2) { font-size: 18px; }
.rules-doc :deep(h3) { font-size: 16px; }
.rules-doc :deep(h4) { font-size: 14px; }
.rules-doc :deep(h2)::before, .rules-doc :deep(h3)::before, .rules-doc :deep(h4)::before {
  content: '';
  flex: 0 0 auto;
  width: 10px;
  height: 10px;
  border-radius: 3px;
  background: var(--accent);
  box-shadow: 0 0 0 4px var(--accent-subtle);
}
.rules-doc :deep(h2)::after, .rules-doc :deep(h3)::after, .rules-doc :deep(h4)::after {
  content: '';
  position: absolute;
  left: 0;
  bottom: 0;
  height: 3px;
  width: 64px;
  border-radius: 2px;
  background: linear-gradient(90deg, var(--accent), color-mix(in srgb, var(--accent) 20%, transparent));
}
.rules-doc :deep(p) { font-size: 14px; line-height: 1.8; margin: 0 0 14px; }
.rules-doc :deep(ul), .rules-doc :deep(ol) { padding-left: 20px; margin: 0 0 14px; font-size: 14px; line-height: 1.8; }
.rules-doc :deep(li) { margin: 4px 0; }
.rules-doc :deep(blockquote) {
  margin: 0 0 14px;
  padding: 10px 16px;
  border-left: 3px solid var(--accent);
  background: var(--canvas-subtle);
  border-radius: 0 8px 8px 0;
  font-size: 14px;
  line-height: 1.8;
  color: var(--fg-muted);
}
.rules-doc :deep(hr) {
  border: none;
  height: 1px;
  background: var(--border-muted);
  margin: 22px 0;
}
.rules-doc :deep(code) {
  background: var(--canvas-subtle);
  padding: 1px 5px;
  border-radius: 4px;
  font-size: 13px;
  font-family: ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace;
}
</style>
