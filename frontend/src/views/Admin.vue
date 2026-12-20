<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import http, { upload } from '../api/http'
import { useAuth, fetchMeta } from '../stores/auth'
import { useToast } from '../stores/toast'
import AiBlock from '../components/AiBlock.vue'
import Modal from '../components/Modal.vue'
import EmailBuilder from '../components/EmailBuilder.vue'
import ToolSelect from '../components/ToolSelect.vue'
import SwitchToggle from '../components/SwitchToggle.vue'
import Skeleton from '../components/Skeleton.vue'
import ThemeStudio from '../components/ThemeStudio.vue'

const auth = useAuth()
const toast = useToast()
const route = useRoute()
const router = useRouter()

const TAB_KEYS = ['stats', 'users', 'settings', 'site', 'theme', 'notify', 'mail', 'subs', 'assign', 'results', 'awards']
const tab = ref(typeof route.query.tab === 'string' && TAB_KEYS.includes(route.query.tab) ? route.query.tab : 'stats')
// 无 tab 参数时把默认选项卡写回 URL，保证侧边栏选中态可匹配
if (route.query.tab !== tab.value) router.replace({ query: { ...route.query, tab: tab.value } })
watch(() => route.query.tab, (t) => {
  if (typeof t === 'string' && TAB_KEYS.includes(t) && t !== tab.value) switchTab(t, true)
})
const stats = ref(null)
const users = ref([])
const settings = reactive({
  stage: 'submission', submission_deadline: '', prelim_deadline: '', vote_deadline: '',
  stage_submission_start: '', stage_submission_end: '',
  stage_preliminary_start: '', stage_preliminary_end: '',
  stage_vote_start: '', stage_vote_end: '',
  stage_final_start: '', stage_final_end: '',
  stage_publicize_start: '', stage_publicize_end: '',
  announcement: '', ai_enabled: '1', ai_standard: '', site_name: '', site_desc: '', site_base_url: '',
  rules_content: '',
  deepseek_api_key: '', deepseek_key_set: false, site_logo: '', site_favicon: '', oauth_icon: '',
  warfr_base_url: '', warfr_client_id: '', warfr_client_secret: '', warfr_secret_set: false,
  smtp_enabled: '0', smtp_host: '', smtp_port: '465', smtp_security: 'ssl',
  smtp_user: '', smtp_pass: '', smtp_from_addr: '', smtp_from_name: '', smtp_pass_set: false,
})
const brandUploading = reactive({ logo: false, favicon: false, oauth_icon: false })
const logoInput = ref(null)
const faviconInput = ref(null)
const oauthInput = ref(null)
const smtpTestTo = ref('')
const smtpTesting = ref(false)
const notify = reactive({ title: '', body: '', link: '', user_id: '', sending: false })
const subs = ref([])
const awardResults = ref(null)
const subDetail = ref(null)
const savingSettings = ref(false)
const pageLoading = ref(false)

const STAGES = [
  { key: 'submission', name: '报名及作品提交' },
  { key: 'preliminary', name: '作品初审' },
  { key: 'vote', name: '复审及人气投票' },
  { key: 'final', name: '终审' },
  { key: 'publicize', name: '结果公示' },
  { key: 'ended', name: '已结束' },
]
const SCHEDULE_STAGES = STAGES.filter((s) => s.key !== 'ended')
const STAGE_OPTIONS = STAGES.map((s) => ({ label: s.name, value: s.key }))
const ROLES = [
  { key: 'user', name: '参赛选手' },
  { key: 'reviewer', name: '审核员' },
  { key: 'admin', name: '管理员' },
  { key: 'superadmin', name: '超级管理员' },
]
const ROLE_OPTIONS = ROLES.map((r) => ({ label: r.name, value: r.key }))
const AUDIENCE_OPTIONS = [
  { label: '全部用户（有邮箱）', value: 'all' },
  { label: '指定用户', value: 'specific' },
]
const SMTP_SECURITY_OPTIONS = [
  { label: 'SSL（默认端口 465）', value: 'ssl' },
  { label: 'STARTTLS（默认端口 587）', value: 'starttls' },
  { label: '无加密（默认端口 587）', value: 'none' },
]
const STATUS_MAP = {
  submitted: '待初审', prelim_passed: '过初审', prelim_failed: '未过初审', disqualified: '取消资格',
}
const REVIEW_TAG_DEFS = [
  { key: 'prelim', name: '初审', cls: 'tag-prelim' },
  { key: 'review', name: '复审', cls: 'tag-review' },
  { key: 'final', name: '终审', cls: 'tag-final' },
]
// 审核阶段标记选中时的 UBadge 配色（视图层常量）
const STAGE_TAG_COLOR = { prelim: 'info', review: 'secondary', final: 'warning' }
const STATUS_COLORS = {
  submitted: 'warning', prelim_passed: 'success', prelim_failed: 'error', disqualified: 'neutral',
}
// UTable 列配置（TanStack：accessorKey 直接取字段；自定义单元格列用 id + #id-cell 插槽）
const userColumns = [
  { id: 'user', header: '用户' },
  { id: 'role', header: '身份', meta: { class: { th: 'w-[140px]' } } },
  { id: 'reviewTags', header: '审核标记', meta: { class: { th: 'w-[220px]' } } },
  { id: 'newcomer', header: '新成员', meta: { class: { th: 'w-[90px] text-center', td: 'text-center' } } },
  { id: 'banned', header: '状态', meta: { class: { th: 'w-[96px]' } } },
  { id: 'ops', header: '操作', meta: { class: { th: 'w-[96px] text-right', td: 'text-right' } } },
]
const subColumns = [
  { id: 'title', header: '作品', meta: { class: { th: 'w-[250px]' } } },
  { accessorKey: 'author', header: '作者', meta: { class: { th: 'w-[120px]' } } },
  { id: 'status', header: '状态', meta: { class: { th: 'w-[104px]' } } },
  { id: 'ai', header: 'AI', meta: { class: { th: 'w-[96px]' } } },
  { id: 'scores', header: '得分', meta: { class: { th: 'w-[170px]' } } },
  { id: 'award', header: '奖项（手动微调）' },
]
const resultColumns = [
  { id: 'title', header: '作品', meta: { class: { th: 'w-[210px]' } } },
  { accessorKey: 'author', header: '作者', meta: { class: { th: 'w-[100px]' } } },
  { id: 'status', header: '状态', meta: { class: { th: 'w-[100px]' } } },
  { id: 'prelim', header: '初审', meta: { class: { th: 'w-[150px]' } } },
  { id: 'review', header: '复审', meta: { class: { th: 'w-[150px]' } } },
  { id: 'final', header: '终审', meta: { class: { th: 'w-[150px]' } } },
  { id: 'total', header: '总分', meta: { class: { th: 'w-[110px]' } } },
  { id: 'ops', header: '操作', meta: { class: { th: 'w-[84px] text-right', td: 'text-right' } } },
]
const awardColumns = [
  { id: 'idx', header: '#', meta: { class: { th: 'w-[60px]' } } },
  { accessorKey: 'title', header: '作品' },
  { accessorKey: 'author', header: '作者', meta: { class: { th: 'w-[140px]' } } },
  { id: 'final', header: '终审得分', meta: { class: { th: 'w-[120px]' } } },
  { id: 'award', header: '奖项', meta: { class: { th: 'w-[180px]' } } },
]
const assignOverview = ref(null)
const assignBusy = reactive({ prelim: false, review: false, final: false })
const autoAllBusy = ref(false)

/* ---------------- 通用确认弹窗（替代原组件库的 Modal.confirm） ---------------- */
const confirmBox = reactive({ open: false, title: '', content: '', okText: '确定', danger: false, busy: false, action: null })
function openConfirm({ title, content, okText = '确定', danger = false, onOk }) {
  Object.assign(confirmBox, { open: true, title, content, okText, danger, busy: false, action: onOk })
}
async function runConfirm() {
  if (!confirmBox.action) return
  confirmBox.busy = true
  try { await confirmBox.action() } finally {
    confirmBox.busy = false
    confirmBox.open = false
  }
}

// ---------------- 审核结果管理 ----------------
const RESULT_STAGES = [
  { key: 'prelim', label: '初审' },
  { key: 'review', label: '复审' },
  { key: 'final', label: '终审' },
]
const results = ref([])
const resultEdit = ref(null) // 正在管理的作品（审核结果）
const scoreForms = reactive({}) // `${stage}:${reviewer_id}` -> { dims:{}, comment }
const scoreSaving = ref('')
const resultBusy = ref(false)
const scoreStandard = ref(null)
const reviewers = ref([]) // 可评审用户（含阶段标记）
const assignSaving = ref('') // 正在指派的阶段 key

async function loadReviewers() {
  try { reviewers.value = await http.get('/api/admin/reviewers') }
  catch (e) { toast.error(e.message) }
}

/** 某阶段可选评委（带有该阶段标记） */
function stageReviewers(stageKey) {
  return reviewers.value.filter((r) => (r.review_stages || []).includes(stageKey))
}

/** 手动指派审核员：选择后立即生效（替换该阶段现有分配）。value 由 USelect update:model-value 直接给出 */
async function assignReviewer(s, stageKey, value) {
  const reviewerId = Number(value)
  if (!reviewerId) return
  assignSaving.value = stageKey
  try {
    await http.post('/api/admin/review-assign', { sub_id: s.id, stage: stageKey, reviewer_id: reviewerId })
    const rv = reviewers.value.find((r) => r.id === reviewerId)
    toast.success(`已将${RESULT_STAGES.find((t) => t.key === stageKey)?.label}指派给 ${rv?.display_name || rv?.username}`)
    await loadResults()
    const fresh = results.value.find((r) => r.id === s.id)
    if (fresh && resultEdit.value?.id === s.id) resultEdit.value = fresh
  } catch (e) {
    toast.error(e.message)
    await loadResults()
    const fresh = results.value.find((r) => r.id === s.id)
    if (fresh && resultEdit.value?.id === s.id) resultEdit.value = fresh
  } finally { assignSaving.value = '' }
}

async function loadResults() {
  try {
    const [r] = await Promise.all([
      http.get('/api/admin/review-results'),
      reviewers.value.length ? Promise.resolve() : loadReviewers(),
    ])
    results.value = r
  } catch (e) { toast.error(e.message) } finally { pageLoading.value = false }
}

function stageDimsDefs(stage, workType) {
  const std = scoreStandard.value
  if (!std) return []
  if (stage === 'prelim') return std.prelim_dims || []
  if (stage === 'review') return workType === 'adapt' ? (std.adapt_dims || []) : (std.original_dims || [])
  return [{ key: 'vba', name: 'VBA 附加分', max: std.vba_max ?? 10 }]
}

async function openResultEdit(s) {
  resultEdit.value = s
  if (!scoreStandard.value) {
    try { scoreStandard.value = await http.get('/api/public/scoring-standard') } catch { /* ignore */ }
  }
  // 按已有评分初始化编辑表单
  for (const st of RESULT_STAGES) {
    for (const sc of s.scores[st.key]) {
      scoreForms[`${st.key}:${sc.reviewer_id}`] = { dims: { ...sc.dims }, comment: sc.comment }
    }
  }
}

async function saveResultScore(stage, reviewerId) {
  const s = resultEdit.value
  const f = scoreForms[`${stage}:${reviewerId}`]
  if (!s || !f) return
  scoreSaving.value = `${stage}:${reviewerId}`
  try {
    await http.post(`/api/admin/review-results/${s.id}/score`, {
      stage, reviewer_id: reviewerId, dims: f.dims, comment: f.comment,
    })
    toast.success('评分已更新')
    await loadResults()
    const fresh = results.value.find((r) => r.id === s.id)
    if (fresh) openResultEdit(fresh)
  } catch (e) { toast.error(e.message) } finally { scoreSaving.value = '' }
}

function rollbackResult(s, stage) {
  const label = RESULT_STAGES.find((t) => t.key === stage)?.label
  openConfirm({
    title: `退回${label}环节`,
    content: `确定把《${s.title}》退回${label}环节吗？该环节及之后环节的评分将被清空，评委需重新评审。`,
    okText: '退回',
    danger: true,
    onOk: async () => {
      resultBusy.value = true
      try {
        await http.post(`/api/admin/review-results/${s.id}/rollback`, { stage })
        toast.success(`已退回${label}环节`)
        resultEdit.value = null
        await loadResults()
      } catch (e) { toast.error(e.message) } finally { resultBusy.value = false }
    },
  })
}
const isSuper = computed(() => ['superadmin'].includes(auth.user?.role))

async function loadStats() {
  try { stats.value = await http.get('/api/admin/stats') } catch (e) { toast.error(e.message) } finally { pageLoading.value = false }
}
async function loadUsers() {
  try { users.value = await http.get('/api/admin/users') } catch (e) { toast.error(e.message) } finally { pageLoading.value = false }
}
async function loadSettings() {
  try {
    const s = await http.get('/api/admin/settings')
    Object.assign(settings, s)
  } catch (e) { toast.error(e.message) } finally { pageLoading.value = false }
}
async function loadSubs() {
  try { subs.value = await http.get('/api/admin/submissions') } catch (e) { toast.error(e.message) } finally { pageLoading.value = false }
}

function switchTab(k, fromRoute = false) {
  tab.value = k
  if (!fromRoute) router.replace({ query: { ...route.query, tab: k } })
  pageLoading.value = true
  if (k === 'stats') loadStats()
  if (k === 'users') loadUsers()
  if (k === 'settings') loadSettings()
  if (k === 'subs') loadSubs()
  if (k === 'mail') loadUsers()
  if (k === 'assign') loadAssignments()
  if (k === 'results') loadResults()
}
onMounted(() => { fetchMeta(); switchTab(tab.value, true) })
onBeforeUnmount(stopMailPolling)

async function setRole(u, role) {
  try {
    await http.post(`/api/admin/users/${u.id}/role`, { role })
    toast.success(`已将 ${u.display_name || u.username} 设为 ${ROLES.find((r) => r.key === role)?.name}`)
    loadUsers()
  } catch (e) { toast.error(e.message) }
}

async function toggleBan(u) {
  try {
    await http.post(`/api/admin/users/${u.id}/ban`, { banned: !u.is_banned })
    toast.success(u.is_banned ? '已解除封禁' : '已封禁')
    loadUsers()
  } catch (e) { toast.error(e.message) }
}

/** 切换用户的审核阶段标记（初审/复审/终审审核员） */
async function toggleReviewTag(u, stage) {
  const cur = new Set(u.review_stages || [])
  if (cur.has(stage)) cur.delete(stage); else cur.add(stage)
  const stages = REVIEW_TAG_DEFS.map((d) => d.key).filter((k) => cur.has(k))
  try {
    const updated = await http.post(`/api/admin/users/${u.id}/review-stages`, { stages })
    Object.assign(u, updated)
  } catch (e) { toast.error(e.message) }
}

async function loadAssignments() {
  try { assignOverview.value = await http.get('/api/admin/review-assignments') }
  catch (e) { toast.error(e.message) }
}

async function autoAssign(stage, reset) {
  assignBusy[stage] = true
  try {
    const r = await http.post('/api/admin/review-assignments/auto', { stage, reset: !!reset })
    assignOverview.value = { ...(assignOverview.value || {}), [stage]: r.overview }
    if (reset) toast.success(`已重新随机分配：新分配 ${r.assigned} 件`)
    else toast.success(`自动分配完成：新分配 ${r.assigned} 件，已有分配 ${r.already} 件`)
    if (r.skipped?.length) {
      toast.error(`${r.skipped.length} 件作品无法分配（评委不足或需回避）`)
    }
  } catch (e) { toast.error(e.message) } finally { assignBusy[stage] = false }
}

async function autoAssignAll(reset) {
  autoAllBusy.value = true
  try {
    const r = await http.post('/api/admin/review-assignments/auto-all', { reset: !!reset })
    assignOverview.value = r.overview
    const total = r.prelim.assigned + r.review.assigned + r.final.assigned
    if (reset) toast.success(`全流程重新分配完成：共 ${total} 件`)
    else toast.success(`全自动分配完成：共 ${total} 件`)
  } catch (e) { toast.error(e.message) } finally { autoAllBusy.value = false }
}

/** 评审分配 Tab 手动指派：将某作品某阶段分配给指定评委（替换该阶段现有分配） */
const manualAssignBusy = ref('') // `${stage}-${sub_id}` 标记正在指派的行
async function manualAssignRow(ov, it, value) {
  const reviewerId = Number(value)
  if (!reviewerId) return
  manualAssignBusy.value = `${ov.stage}-${it.submission_id}`
  try {
    await http.post('/api/admin/review-assign', { sub_id: it.submission_id, stage: ov.stage, reviewer_id: reviewerId })
    const rv = ov.reviewers.find((r) => r.id === reviewerId)
    toast.success(`已将「${it.title}」的${ov.label}指派给 ${rv?.name || '所选评委'}`)
    await loadAssignments()
  } catch (e) { toast.error(e.message) } finally { manualAssignBusy.value = '' }
}

async function saveSettings() {
  savingSettings.value = true
  try {
    await http.post('/api/admin/settings', { ...settings })
    toast.success('设置已保存')
    fetchMeta()
  } catch (e) { toast.error(e.message) } finally { savingSettings.value = false }
}

/** 上传 Logo / Favicon（后端落盘并直接写入站点设置） */
async function uploadBrand(kind, ev) {
  const file = ev.target.files && ev.target.files[0]
  ev.target.value = ''
  if (!file) return
  if (file.size > 2 * 1024 * 1024) {
    toast.error('图片不能超过 2MB')
    return
  }
  const fd = new FormData()
  fd.append('kind', kind)
  fd.append('file', file)
  brandUploading[kind] = true
  try {
    const r = await upload('/api/admin/brand-upload', fd)
    settings[kind === 'logo' ? 'site_logo' : kind === 'favicon' ? 'site_favicon' : 'oauth_icon'] = r.url
    await fetchMeta()
    toast.success({ logo: 'Logo 已更新', favicon: 'Favicon 已更新', oauth_icon: '第三方登录图标已更新' }[kind])
  } catch (e) {
    toast.error(e.message)
  } finally {
    brandUploading[kind] = false
  }
}

async function removeBrand(kind) {
  const key = kind === 'logo' ? 'site_logo' : kind === 'favicon' ? 'site_favicon' : 'oauth_icon'
  settings[key] = ''
  try {
    await http.post('/api/admin/settings', { ...settings })
    await fetchMeta()
    toast.success('已恢复默认')
  } catch (e) { toast.error(e.message) }
}

async function smtpTest() {
  if (!smtpTestTo.value.trim()) { toast.error('请填写测试收件邮箱'); return }
  smtpTesting.value = true
  try {
    await http.post('/api/admin/smtp-test', { to: smtpTestTo.value.trim() })
    toast.success('测试邮件已发送')
  } catch (e) { toast.error(e.message) }
  finally { smtpTesting.value = false }
}

async function broadcastNotify() {
  const title = notify.title.trim()
  if (!title) { toast.error('请填写通知标题'); return }
  notify.sending = true
  try {
    const r = await http.post('/api/admin/notify', {
      title,
      body: notify.body.trim(),
      link: notify.link.trim(),
      user_id: notify.user_id.trim() || undefined,
    })
    toast.success(`已发送给 ${r.sent} 位用户`)
    notify.title = ''; notify.body = ''; notify.link = ''; notify.user_id = ''
  } catch (e) { toast.error(e.message) }
  finally { notify.sending = false }
}

/* ---------------- 群发邮件（可视化编辑器） ---------------- */
const builderRef = ref(null)
const builderKey = ref(0)
const mailForm = reactive({
  subject: '',
  body: '',
  audience: 'all', // all | specific
  userQuery: '',
  selectedIds: [],
})
const mailSending = ref(false)
const mailError = ref('')
const mailResult = ref('')
const mailProgress = ref(null)
let mailPollTimer = null

/** 可选收件人：未封禁且有邮箱 */
const mailableUsers = computed(() => users.value.filter((u) => u.email && !u.is_banned))
const filteredMailUsers = computed(() => {
  const q = mailForm.userQuery.trim().toLowerCase()
  if (!q) return mailableUsers.value
  return mailableUsers.value.filter(
    (u) =>
      (u.display_name || u.username || '').toLowerCase().includes(q) ||
      (u.username || '').toLowerCase().includes(q) ||
      (u.email || '').toLowerCase().includes(q),
  )
})

function toggleMailUser(id) {
  const i = mailForm.selectedIds.indexOf(id)
  if (i >= 0) mailForm.selectedIds.splice(i, 1)
  else mailForm.selectedIds.push(id)
}
function toggleAllFiltered() {
  const ids = filteredMailUsers.value.map((u) => u.id)
  const allChosen = ids.every((id) => mailForm.selectedIds.includes(id))
  if (allChosen) mailForm.selectedIds = mailForm.selectedIds.filter((id) => !ids.includes(id))
  else mailForm.selectedIds = Array.from(new Set([...mailForm.selectedIds, ...ids]))
}

async function sendBroadcast() {
  mailError.value = ''
  mailResult.value = ''
  const html = builderRef.value?.getHtml() || mailForm.body
  const text = builderRef.value?.getText() || ''
  mailForm.body = html
  if (!mailForm.subject.trim()) { mailError.value = '请填写邮件主题'; return }
  if (!html.trim() || !text.trim()) { mailError.value = '邮件正文不能为空（至少包含一段文字）'; return }
  if (mailForm.audience === 'specific' && !mailForm.selectedIds.length) {
    mailError.value = '请至少选择一位收件人'
    return
  }
  mailSending.value = true
  mailProgress.value = null
  try {
    const r = await http.post('/api/admin/broadcast', {
      subject: mailForm.subject.trim(),
      body: html,
      audience: mailForm.audience,
      user_ids: mailForm.audience === 'specific' ? mailForm.selectedIds : undefined,
    })
    mailResult.value = `已开始向 ${r.total} 位收件人发送，可在下方查看实时进度。`
    toast.success(`群发任务已启动（${r.total} 封）`)
    mailForm.subject = ''
    mailForm.body = ''
    mailForm.selectedIds = []
    builderKey.value += 1
    startMailPolling(r.job_id)
  } catch (e) {
    mailError.value = e.message
    toast.error(e.message)
    mailSending.value = false
  }
}

function startMailPolling(jobId) {
  mailProgress.value = { total: 0, sent: 0, failed: 0, percent: 0, done: false }
  stopMailPolling()
  const tick = async () => {
    try {
      const p = await http.get('/api/admin/broadcast/progress', { job_id: jobId })
      mailProgress.value = p
      if (p.done) {
        stopMailPolling()
        mailSending.value = false
        toast.success(`群发完成：成功 ${p.sent} / ${p.total}${p.failed ? `，失败 ${p.failed}` : ''}`)
      }
    } catch {
      stopMailPolling()
      mailSending.value = false
    }
  }
  tick()
  mailPollTimer = window.setInterval(tick, 1000)
}
function stopMailPolling() {
  if (mailPollTimer) {
    window.clearInterval(mailPollTimer)
    mailPollTimer = null
  }
}

async function saveAward(s) {
  try {
    await http.post(`/api/admin/submissions/${s.id}/award`, { award: s.award || null })
    toast.success('奖项已更新')
  } catch (e) { toast.error(e.message) }
}

function computeAwards() {
  openConfirm({
    title: '自动核算奖项',
    content: '将按终审得分自动分配奖项（会清空现有奖项后重新计算），继续？',
    okText: '开始核算',
    onOk: async () => {
      try {
        awardResults.value = await http.post('/api/admin/compute-awards')
        toast.success('奖项核算完成')
      } catch (e) { toast.error(e.message) }
    },
  })
}

async function openSub(s) {
  try {
    subDetail.value = await http.get(`/api/review/submissions/${s.id}`)
  } catch (e) { toast.error(e.message) }
}

/* ---- 编辑作品信息 ---- */
const subEdit = ref(null)
const editForm = ref({})
function openSubEdit(s) {
  editForm.value = {
    title: s.title || '',
    download_link: s.download_link || '',
    intro: s.intro || '',
    qq: s.qq || '',
    version: s.version || '',
    finish_date: s.finish_date || '',
    tool: s.tool || 'PowerPoint',
    has_vba: !!s.has_vba,
    adapt_from: s.adapt_from || '',
    judge_comment: s.judge_comment || '',
  }
  subEdit.value = s
}
const savingEdit = ref(false)
async function saveEdit() {
  savingEdit.value = true
  try {
    await http.post(`/api/admin/submissions/${subEdit.value.id}`, editForm.value)
    await http.post(`/api/admin/submissions/${subEdit.value.id}/comment`, { judge_comment: editForm.value.judge_comment })
    toast.success('作品信息已更新')
    subEdit.value = null
    loadSubs()
  } catch (e) { toast.error(e.message) }
  finally { savingEdit.value = false }
}

/** 删除作品（连同评分、分配与投票记录） */
const deletingSub = ref(0)
function deleteSub(s) {
  openConfirm({
    title: '删除作品',
    content: `确定删除作品《${s.title}》吗？该作品的全部评分、评审分配与投票记录将一并清除，且不可恢复。`,
    okText: '删除',
    danger: true,
    onOk: async () => {
      deletingSub.value = s.id
      try {
        await http.post(`/api/admin/submissions/${s.id}/delete`)
        toast.success(`已删除作品《${s.title}》`)
        await loadSubs()
      } catch (e) { toast.error(e.message) } finally { deletingSub.value = 0 }
    },
  })
}

function fmtSize(n) {
  if (!n) return ''
  if (n > 1024 * 1024) return (n / 1024 / 1024).toFixed(1) + ' MB'
  return Math.round(n / 1024) + ' KB'
}
</script>

<template>
  <div class="admin-page">
    <div class="page-head blur-in">
      <h2>赛事管理</h2>
      <p class="muted">用户角色、赛程控制、AI 配置与奖项核算</p>
    </div>

    <!-- 选项卡由侧边栏子导航切换，页面内不再显示 -->

    <!-- 统计 -->
    <section v-if="tab === 'stats'" class="blur-in">
      <div class="stat-grid">
        <template v-if="!stats">
          <div v-for="i in 9" :key="i" class="card stat-card"><Skeleton /></div>
        </template>
        <template v-else>
          <div class="card stat-card"><div class="stat-num">{{ stats.users }}</div><div class="stat-label">注册用户</div></div>
          <div class="card stat-card"><div class="stat-num">{{ stats.total }}</div><div class="stat-label">提交总数</div></div>
          <div class="card stat-card"><div class="stat-num">{{ stats.submitted }}</div><div class="stat-label">待初审</div></div>
          <div class="card stat-card"><div class="stat-num ok">{{ stats.prelim_passed }}</div><div class="stat-label">过初审</div></div>
          <div class="card stat-card"><div class="stat-num bad">{{ stats.prelim_failed }}</div><div class="stat-label">未过初审</div></div>
          <div class="card stat-card"><div class="stat-num bad">{{ stats.disqualified }}</div><div class="stat-label">取消资格</div></div>
          <div class="card stat-card"><div class="stat-num">{{ stats.original }}</div><div class="stat-label">原创作品</div></div>
          <div class="card stat-card"><div class="stat-num">{{ stats.adapt }}</div><div class="stat-label">改编作品</div></div>
          <div class="card stat-card"><div class="stat-num">{{ stats.votes }}</div><div class="stat-label">总票数</div></div>
        </template>
      </div>
      <div class="card tip-card">
        当前阶段：<b>{{ STAGES.find((s) => s.key === stats?.stage)?.name || stats?.stage }}</b>
      </div>
    </section>

    <!-- 用户 -->
    <section v-else-if="tab === 'users'" class="blur-in">
      <div class="card table-card">
        <UTable
          :columns="userColumns"
          :data="users"
          :loading="pageLoading"
        >
          <template #user-cell="{ row: { original: record } }">
            <div class="row user-cell">
              <UAvatar :src="record.avatar || undefined" :text="(record.display_name || record.username).charAt(0).toUpperCase()" size="sm" class="mini-avatar" />
              <div>
                <b>{{ record.display_name || record.username }}</b>
                <span class="muted table-sub">@{{ record.username }}</span>
              </div>
            </div>
          </template>
          <template #role-cell="{ row: { original: record } }">
            <USelect
              :model-value="record.role"
              :items="ROLE_OPTIONS"
              size="sm"
              class="role-select"
              :disabled="record.role === 'superadmin' && !isSuper"
              @update:model-value="(v) => setRole(record, v)"
            />
          </template>
          <template #reviewTags-cell="{ row: { original: record } }">
            <div v-if="['reviewer','admin','superadmin'].includes(record.role)" class="tag-toggle-group">
              <UBadge
                v-for="t in REVIEW_TAG_DEFS"
                :key="t.key"
                class="tag-chip"
                :class="t.cls"
                size="sm"
                variant="soft"
                :color="(record.review_stages || []).includes(t.key) ? STAGE_TAG_COLOR[t.key] : 'neutral'"
                :title="`${t.name}审核员：参与该阶段作品的随机分配`"
                @click="toggleReviewTag(record, t.key)"
              >{{ t.name }}</UBadge>
            </div>
            <span v-else class="muted">—</span>
          </template>
          <template #newcomer-cell="{ row: { original: record } }">
            <UBadge size="sm" variant="soft" :color="record.is_newcomer ? 'info' : 'neutral'">{{ record.is_newcomer ? '是' : '否' }}</UBadge>
          </template>
          <template #banned-cell="{ row: { original: record } }">
            <UBadge size="sm" variant="soft" :color="record.is_banned ? 'error' : 'success'">{{ record.is_banned ? '已封禁' : '正常' }}</UBadge>
          </template>
          <template #ops-cell="{ row: { original: record } }">
            <UButton
              size="xs"
              variant="ghost"
              :color="record.is_banned ? 'neutral' : 'error'"
              :disabled="record.id === auth.user?.id"
              @click="toggleBan(record)"
            >{{ record.is_banned ? '解封' : '封禁' }}</UButton>
          </template>
        </UTable>
      </div>
    </section>

    <!-- 配色方案 -->
    <section v-else-if="tab === 'theme'" class="blur-in">
      <ThemeStudio />
    </section>

    <!-- 赛程设置 -->
    <section v-else-if="tab === 'settings'" class="blur-in">
      <div class="card form-card">
        <div class="brand-title" style="margin-bottom:4px">赛程设置</div>
        <p class="muted form-desc">
          填写各阶段开始与结束时间，首页赛程时间轴与赛事实况按此展示；提交、初审、人气投票的强制截止以对应阶段结束时间为准。
        </p>
        <div class="form-stack">
          <div class="stage-window-grid">
            <div v-for="st in SCHEDULE_STAGES" :key="st.key" class="stage-window-row">
              <div class="sw-name">{{ st.name }}</div>
              <UFormField label="开始时间">
                <UInput
                  v-model="settings['stage_' + st.key + '_start']"
                  type="datetime-local"
                  class="w-full"
                />
              </UFormField>
              <UFormField label="结束时间">
                <UInput
                  v-model="settings['stage_' + st.key + '_end']"
                  type="datetime-local"
                  class="w-full"
                />
              </UFormField>
            </div>
          </div>

          <USeparator class="my-4" />

          <div class="form-grid">
            <UFormField class="narrow" label="当前阶段（手动切换全站流程）">
              <USelect v-model="settings.stage" :items="STAGE_OPTIONS" class="w-full" />
            </UFormField>
          </div>
          <UButton color="primary" icon="i-lucide-save" :loading="savingSettings" @click="saveSettings">
            保存设置
          </UButton>
        </div>
      </div>
    </section>

    <!-- 站点设置（综合） -->
    <section v-else-if="tab === 'site'" class="blur-in">
      <div class="card form-card">
        <div class="brand-title" style="margin-bottom:4px">站点设置</div>
        <p class="muted form-desc">站点信息、品牌标识、邮件通知（SMTP）与 AI 评分等综合设置。</p>
        <div class="form-stack">
          <div class="form-grid">
            <UFormField label="站点名称">
              <UInput v-model="settings.site_name" class="w-full" />
            </UFormField>
            <UFormField label="站点描述">
              <UInput v-model="settings.site_desc" class="w-full" />
            </UFormField>
            <UFormField label="基础 URL（对外访问地址）">
              <UInput v-model="settings.site_base_url" class="w-full" placeholder="https://ipoa.example.com（留空自动跟随请求）" />
            </UFormField>
          </div>

          <!-- 品牌标识：Logo / Favicon -->
          <div class="brand-block">
            <div class="brand-title">品牌标识</div>
            <div class="brand-grid">
              <div class="brand-box">
                <div class="brand-preview">
                  <img v-if="settings.site_logo" :src="settings.site_logo" alt="logo 预览" />
                  <span v-else class="brand-preview-fallback">{{ (settings.site_name || 'I').charAt(0) }}</span>
                </div>
                <div class="brand-meta">
                  <b>导航栏 / 侧边栏 Logo</b>
                  <span class="muted">建议透明底 PNG / SVG，高度约 32px；配置后将隐藏站点文字名</span>
                  <div class="brand-actions">
                    <input
                      ref="logoInput"
                      type="file"
                      class="hidden"
                      accept="image/png,image/jpeg,image/webp,image/gif,image/svg+xml,image/x-icon"
                      @change="(e) => uploadBrand('logo', e)"
                    />
                    <UButton size="sm" :loading="brandUploading.logo" @click="logoInput?.click()">上传 Logo</UButton>
                    <UButton v-if="settings.site_logo" size="sm" color="error" @click="removeBrand('logo')">恢复默认</UButton>
                  </div>
                </div>
              </div>
              <div class="brand-box">
                <div class="brand-preview favicon-preview">
                  <img v-if="settings.site_favicon" :src="settings.site_favicon" alt="favicon 预览" />
                  <img v-else src="/favicon.svg" alt="favicon 默认" />
                </div>
                <div class="brand-meta">
                  <b>浏览器 Favicon</b>
                  <span class="muted">支持 ICO / PNG / SVG，建议 64×64 以上方形图，2MB 以内</span>
                  <div class="brand-actions">
                    <input
                      ref="faviconInput"
                      type="file"
                      class="hidden"
                      accept="image/png,image/jpeg,image/webp,image/gif,image/svg+xml,image/x-icon,.ico"
                      @change="(e) => uploadBrand('favicon', e)"
                    />
                    <UButton size="sm" :loading="brandUploading.favicon" @click="faviconInput?.click()">上传 Favicon</UButton>
                    <UButton v-if="settings.site_favicon" size="sm" color="error" @click="removeBrand('favicon')">恢复默认</UButton>
                  </div>
                </div>
              </div>
              <div class="brand-box">
                <div class="brand-preview favicon-preview">
                  <img v-if="settings.oauth_icon" :src="settings.oauth_icon" alt="oauth 图标预览" />
                  <UIcon v-else name="i-lucide-link" class="oauth-fallback-icon" />
                </div>
                <div class="brand-meta">
                  <b>第三方登录入口图标</b>
                  <span class="muted">展示在登录页 OAuth 入口，建议 64×64 方形透明底</span>
                  <div class="brand-actions">
                    <input
                      ref="oauthInput"
                      type="file"
                      class="hidden"
                      accept="image/png,image/jpeg,image/webp,image/gif,image/svg+xml"
                      @change="(e) => uploadBrand('oauth_icon', e)"
                    />
                    <UButton size="sm" :loading="brandUploading.oauth_icon" @click="oauthInput?.click()">上传图标</UButton>
                    <UButton v-if="settings.oauth_icon" size="sm" color="error" @click="removeBrand('oauth_icon')">恢复默认</UButton>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <!-- WARFR OAuth 登录 -->
          <div class="brand-block">
            <div class="brand-title">WARFR OAuth 登录</div>
            <p class="muted form-hint">留空时使用后端环境变量（backend/.env）中的配置。修改后立即生效，无需重启。</p>
            <div class="form-grid">
              <UFormField label="WARFR 服务地址">
                <UInput v-model="settings.warfr_base_url" class="w-full" placeholder="http://127.0.0.1:5001" />
              </UFormField>
              <UFormField label="Client ID">
                <UInput v-model="settings.warfr_client_id" class="w-full" placeholder="wr-…" />
              </UFormField>
              <UFormField>
                <template #label>
                  Client Secret
                  <UBadge size="sm" variant="soft" :color="settings.warfr_secret_set ? 'success' : 'neutral'" class="label-tag">{{ settings.warfr_secret_set ? '已配置' : '未配置' }}</UBadge>
                </template>
                <UInput v-model="settings.warfr_client_secret" type="password" class="w-full" placeholder="ws-…（留空不修改）" />
              </UFormField>
            </div>
          </div>

          <!-- SMTP 设置 -->
          <div class="brand-block">
            <div class="brand-title">邮件通知（SMTP）</div>
            <div class="form-grid">
              <UFormField class="narrow">
                <UCheckbox
                  :model-value="settings.smtp_enabled === '1'"
                  label="启用 SMTP 邮件通知"
                  @update:model-value="(v) => (settings.smtp_enabled = v ? '1' : '0')"
                />
              </UFormField>
              <UFormField label="SMTP 服务器">
                <UInput v-model="settings.smtp_host" class="w-full" placeholder="smtp.example.com" />
              </UFormField>
              <UFormField label="加密方式">
                <USelect v-model="settings.smtp_security" :items="SMTP_SECURITY_OPTIONS" class="w-full" />
              </UFormField>
              <UFormField label="端口（留空用默认）">
                <UInput v-model="settings.smtp_port" class="w-full" placeholder="465 / 587" />
              </UFormField>
              <UFormField label="登录账号">
                <UInput v-model="settings.smtp_user" class="w-full" placeholder="user@example.com" />
              </UFormField>
              <UFormField>
                <template #label>
                  密码
                  <UBadge size="sm" variant="soft" :color="settings.smtp_pass_set ? 'success' : 'neutral'" class="label-tag">{{ settings.smtp_pass_set ? '已配置' : '未配置' }}</UBadge>
                </template>
                <UInput v-model="settings.smtp_pass" type="password" class="w-full" placeholder="留空不修改" />
              </UFormField>
              <UFormField label="发件人地址（留空用登录账号）">
                <UInput v-model="settings.smtp_from_addr" class="w-full" placeholder="noreply@example.com" />
              </UFormField>
              <UFormField label="发件人名称（留空用站点名称）">
                <UInput v-model="settings.smtp_from_name" class="w-full" placeholder="IPOA 赛事系统" />
              </UFormField>
            </div>
            <div class="smtp-test-row">
              <UInput v-model="smtpTestTo" class="smtp-test-input" placeholder="测试收件邮箱" />
              <UButton size="sm" icon="i-lucide-send" :loading="smtpTesting" @click="smtpTest">
                发送测试邮件
              </UButton>
            </div>
          </div>

          <UFormField label="公告（展示在首页）">
            <UTextarea v-model="settings.announcement" class="w-full" :rows="2" autoresize :maxrows="8" />
          </UFormField>

          <!-- 赛事规则内容 -->
          <div class="brand-block">
            <div class="brand-title">赛事规则内容</div>
            <p class="muted form-hint">支持 Markdown 语法（# 标题、## 小节、- 列表、**粗体**）。留空则显示默认规则页。</p>
            <UTextarea
              v-model="settings.rules_content"
              class="rules-textarea w-full"
              :rows="14"
              placeholder="# 赛事规则&#10;&#10;## 一、参赛要求&#10;&#10;- 条目一&#10;- 条目二&#10;&#10;**留空则显示默认规则页**"
            />
          </div>
          <UFormField>
            <UCheckbox
              :model-value="settings.ai_enabled === '1'"
              label="启用 DeepSeek AI 自动评分（提交作品后后台运行）"
              @update:model-value="(v) => (settings.ai_enabled = v ? '1' : '0')"
            />
          </UFormField>
          <div class="form-grid">
            <UFormField class="narrow">
              <template #label>
                DeepSeek API Key
                <UBadge size="sm" variant="soft" :color="settings.deepseek_key_set ? 'success' : 'neutral'" class="label-tag">{{ settings.deepseek_key_set ? '已配置' : '未配置' }}</UBadge>
              </template>
              <UInput v-model="settings.deepseek_api_key" type="password" class="w-full" placeholder="sk-…（留空不修改）" />
            </UFormField>
          </div>
          <UFormField label="覆盖 AI 评分标准文本（留空使用内置标准）">
            <UTextarea v-model="settings.ai_standard" class="w-full" :rows="4" autoresize :maxrows="12" placeholder="留空使用 gz/评分标准 内置文本" />
          </UFormField>
          <UButton color="primary" icon="i-lucide-save" :loading="savingSettings" @click="saveSettings">
            保存设置
          </UButton>
        </div>
      </div>
    </section>

    <!-- 通知广播 -->
    <section v-else-if="tab === 'notify'" class="blur-in">
      <div class="card form-card">
        <div class="brand-title" style="margin-bottom:4px">发送站内通知</div>
        <p class="muted form-desc">
          留空用户 ID 则广播给所有用户；实时推送（WebSocket）+ 邮件（SMTP 已开启时）。
        </p>
        <div class="form-stack">
          <div class="form-grid">
            <UFormField label="标题">
              <UInput v-model="notify.title" class="w-full" placeholder="例：初审结果已公布" />
            </UFormField>
            <UFormField label="跳转链接（选填）">
              <UInput v-model="notify.link" class="w-full" placeholder="/results" />
            </UFormField>
            <UFormField label="指定用户 ID（选填）">
              <UInput v-model="notify.user_id" class="w-full" placeholder="留空广播" />
            </UFormField>
          </div>
          <UFormField label="内容">
            <UTextarea v-model="notify.body" class="w-full" :rows="4" autoresize :maxrows="12" placeholder="通知正文…" />
          </UFormField>
          <UButton color="primary" :loading="notify.sending" @click="broadcastNotify">
            发送通知
          </UButton>
        </div>
      </div>
    </section>

    <!-- 邮件群发 -->
    <section v-else-if="tab === 'mail'" class="blur-in">
      <div class="card form-card">
        <div class="brand-title" style="margin-bottom:4px">群发邮件</div>
        <p class="muted form-desc">
          使用可视化编辑器排版邮件，仅发送给已绑定邮箱且未被封禁的用户；发送同时会下发一条站内通知。需先在「站点设置」配置 SMTP。
        </p>
        <div class="form-stack">
          <!-- 收件人范围 -->
          <div class="form-grid">
            <UFormField label="收件人范围">
              <USelect v-model="mailForm.audience" :items="AUDIENCE_OPTIONS" class="w-full" />
            </UFormField>
            <UFormField label="邮件主题">
              <UInput v-model="mailForm.subject" class="w-full" placeholder="例：IPOA 初审结果已公布" />
            </UFormField>
          </div>

          <!-- 指定用户选择器 -->
          <UFormField v-if="mailForm.audience === 'specific'" label="指定收件人">
            <div class="picker-head">
              <UInput v-model="mailForm.userQuery" class="picker-search" icon="i-lucide-search" placeholder="搜索昵称 / 用户名 / 邮箱" />
              <UButton size="sm" @click="toggleAllFiltered">全选 / 反选</UButton>
              <span class="muted picker-count">已选 {{ mailForm.selectedIds.length }} 人</span>
            </div>
            <div class="user-list">
              <div
                v-for="u in filteredMailUsers"
                :key="u.id"
                class="user-row"
                :class="{ on: mailForm.selectedIds.includes(u.id) }"
                @click="toggleMailUser(u.id)"
              >
                <UCheckbox
                  :model-value="mailForm.selectedIds.includes(u.id)"
                  @click.stop
                  @update:model-value="() => toggleMailUser(u.id)"
                />
                <span class="ur-name">{{ u.display_name || u.username }}</span>
                <span class="muted ur-sub">@{{ u.username }}</span>
                <span class="muted ur-mail">{{ u.email }}</span>
              </div>
              <UEmpty v-if="!filteredMailUsers.length" icon="i-lucide-inbox" title="没有匹配的用户" />
            </div>
          </UFormField>

          <!-- 可视化编辑器 -->
          <UFormField label="邮件正文">
            <EmailBuilder
              :key="builderKey"
              ref="builderRef"
              :model-value="mailForm.body"
              @update:model-value="mailForm.body = $event"
            />
          </UFormField>

          <UAlert v-if="mailError" color="error" variant="soft" icon="i-lucide-circle-x" class="mail-alert" :title="mailError" />
          <UAlert v-if="mailResult" color="success" variant="soft" icon="i-lucide-circle-check" class="mail-alert" :title="mailResult" />

          <!-- 实时进度 -->
          <div v-if="mailProgress" class="progress-box">
            <div class="progress-top">
              <span>
                {{ mailProgress.done
                  ? `发送完成：成功 ${mailProgress.sent} / ${mailProgress.total}${mailProgress.failed ? `，失败 ${mailProgress.failed}` : ''}`
                  : `正在发送 ${mailProgress.sent + mailProgress.failed} / ${mailProgress.total} …` }}
              </span>
              <span class="muted">{{ mailProgress.percent }}%</span>
            </div>
            <div class="bar"><div class="bar-fill" :class="{ done: mailProgress.done }" :style="{ width: mailProgress.percent + '%' }"></div></div>
          </div>

          <UButton color="primary" :loading="mailSending" @click="sendBroadcast">
            发送群发邮件
          </UButton>
        </div>
      </div>
    </section>

    <!-- 提交管理 -->
    <section v-else-if="tab === 'subs'" class="blur-in">
      <div class="card table-card">
        <div v-if="pageLoading" class="skel-pad"><Skeleton variant="table" :rows="6" /></div>
        <UTable
          v-else
          :columns="subColumns"
          :data="subs"
        >
          <template #title-cell="{ row: { original: s } }">
            <div class="sub-title-cell">
              <UButton variant="link" color="neutral" size="sm" class="sub-title-link" @click="openSub(s)">{{ s.title }}</UButton>
              <UBadge size="sm" variant="soft" :color="s.work_type === 'adapt' ? 'warning' : 'info'">{{ s.work_type === 'adapt' ? '改编' : '原创' }}</UBadge>
              <UBadge v-if="s.has_vba" size="sm" variant="soft" color="secondary">VBA</UBadge>
            </div>
          </template>
          <template #status-cell="{ row: { original: s } }">
            <UBadge size="sm" variant="soft" :color="STATUS_COLORS[s.status]">{{ STATUS_MAP[s.status] }}</UBadge>
          </template>
          <template #ai-cell="{ row: { original: s } }">
            <span class="muted ai-mini">{{ s.ai?.status === 'done' ? `${Number(s.ai.score).toFixed(1)} 分` : { pending: '排队', running: '评分中', failed: '失败' }[s.ai?.status] || '—' }}</span>
          </template>
          <template #scores-cell="{ row: { original: s } }">
            <span class="muted">初 {{ s.prelim_total != null ? Number(s.prelim_total).toFixed(1) : '—' }} / 终 {{ s.final_total != null ? Number(s.final_total).toFixed(1) : '—' }}</span>
          </template>
          <template #award-cell="{ row: { original: s } }">
            <div class="award-row">
              <UInput v-model="s.award" size="sm" class="award-input" placeholder="如：一等奖、人气之星" />
              <UButton size="xs" @click="saveAward(s)">保存</UButton>
              <UButton size="xs" @click="openSubEdit(s)">编辑</UButton>
              <UButton size="xs" color="error" :loading="deletingSub === s.id" @click="deleteSub(s)">删除</UButton>
            </div>
          </template>
        </UTable>
      </div>
    </section>

    <!-- 评审分配 -->
    <section v-else-if="tab === 'assign'" class="blur-in">
      <div class="card tip-card assign-intro">
        <div>
          <b>随机自动分配规则</b>
          <p class="muted" style="margin:6px 0 0">
            先在「用户管理」给评委打上「初审 / 复审 / 终审审核员」标记；系统在对应阶段的候选作品中随机分配，并自动负载均衡。
            同一件作品的三个阶段<b>不会分配给同一位评委</b>。终审候选为「复审已出分」的作品。
          </p>
        </div>
        <div class="assign-all-actions">
          <UButton color="primary" :loading="autoAllBusy" @click="autoAssignAll(false)">
            全自动分配
          </UButton>
          <UButton :loading="autoAllBusy" @click="autoAssignAll(true)">清空重分</UButton>
        </div>
      </div>

      <div v-if="!assignOverview" class="card muted">加载分配数据…</div>
      <div v-else class="assign-grid">
        <div v-for="ov in [assignOverview.prelim, assignOverview.review, assignOverview.final]" :key="ov.stage" class="card assign-card">
          <div class="assign-head">
            <div>
              <span class="stage-dot" :class="'dot-' + ov.stage"></span>
              <b>{{ ov.label }}评审</b>
            </div>
            <div class="assign-actions">
              <UButton
                size="sm"
                color="primary"
                :loading="assignBusy[ov.stage]"
                :disabled="!ov.reviewers.length"
                @click="autoAssign(ov.stage, false)"
              >自动分配</UButton>
              <UButton
                size="sm"
                :loading="assignBusy[ov.stage]"
                @click="autoAssign(ov.stage, true)"
              >清空重分</UButton>
            </div>
          </div>
          <div class="assign-meta muted">
            候选作品 <b>{{ ov.eligible_total }}</b> 件 · 该阶段评委 <b>{{ ov.reviewers.length }}</b> 人 ·
            已分配 <b>{{ ov.assigned_works }}/{{ ov.eligible_total }}</b> · 已评 <b>{{ ov.scored_slots }}/{{ ov.total_slots }}</b>
          </div>
          <div v-if="!ov.reviewers.length" class="assign-warn">该阶段还没有评委，请先在用户管理中打标记</div>
          <div v-else-if="!ov.items.length" class="muted assign-empty">当前阶段暂无符合条件的作品</div>
          <div v-else class="assign-list">
            <div v-for="it in ov.items" :key="it.submission_id" class="assign-row">
              <span class="assign-title">{{ it.title }}</span>
              <UBadge v-if="!it.reviewers.length" size="sm" variant="soft" color="error">未分配</UBadge>
              <span v-else class="assign-rvs">
                <span v-for="rv in it.reviewers" :key="rv.id" class="mini-rv">
                  {{ rv.name }}
                  <i v-if="rv.total != null" class="rv-scored">✓ {{ rv.total }}</i>
                  <i v-else class="rv-pending">待评</i>
                </span>
              </span>
              <USelect
                :items="ov.reviewers.map((r) => ({ label: r.name, value: r.id }))"
                size="sm"
                class="assign-pick"
                :loading="manualAssignBusy === `${ov.stage}-${it.submission_id}`"
                :placeholder="manualAssignBusy === `${ov.stage}-${it.submission_id}` ? '指派中…' : '手动指派…'"
                @update:model-value="(v) => manualAssignRow(ov, it, v)"
              />
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- 审核结果管理 -->
    <section v-else-if="tab === 'results'" class="blur-in">
      <div class="card tip-card assign-intro">
        <div>
          <b>审核结果管理</b>
          <p class="muted" style="margin:6px 0 0">
            查看每件作品三个环节的评分明细，可直接<b>修改任意评委的分数与评语</b>；也可以把作品<b>退回指定环节</b>重新评审（该环节及之后环节的评分将被清空，评委收到通知后重审）。
          </p>
        </div>
      </div>
      <div class="card table-card mt-4">
        <div v-if="pageLoading" class="skel-pad"><Skeleton variant="table" :rows="5" /></div>
        <UTable
          v-else
          :columns="resultColumns"
          :data="results"
        >
          <template #title-cell="{ row: { original: s } }">
            <div class="sub-title-cell">
              <b>{{ s.title }}</b>
              <UBadge size="sm" variant="soft" :color="s.work_type === 'adapt' ? 'warning' : 'info'">{{ s.work_type === 'adapt' ? '改编' : '原创' }}</UBadge>
            </div>
          </template>
          <template #status-cell="{ row: { original: s } }">
            <UBadge size="sm" variant="soft" :color="STATUS_COLORS[s.status]">{{ STATUS_MAP[s.status] }}</UBadge>
          </template>
          <template #prelim-cell="{ row: { original: s } }">
            <template v-if="s.scores.prelim.length">
              <div v-for="sc in s.scores.prelim" :key="sc.reviewer_id" class="rs-score">
                <span class="rs-name">{{ sc.reviewer_name }}</span>
                <b>{{ sc.total }}</b>
                <UBadge size="sm" variant="soft" :color="sc.verdict === 'pass' ? 'success' : 'error'">{{ sc.verdict === 'pass' ? '过' : '拒' }}</UBadge>
              </div>
            </template>
            <span v-else class="muted">—</span>
          </template>
          <template #review-cell="{ row: { original: s } }">
            <template v-if="s.scores.review.length">
              <div v-for="sc in s.scores.review" :key="sc.reviewer_id" class="rs-score">
                <span class="rs-name">{{ sc.reviewer_name }}</span>
                <b>{{ sc.total }}</b>
              </div>
            </template>
            <span v-else class="muted">—</span>
          </template>
          <template #final-cell="{ row: { original: s } }">
            <template v-if="s.scores.final.length">
              <div v-for="sc in s.scores.final" :key="sc.reviewer_id" class="rs-score">
                <span class="rs-name">{{ sc.reviewer_name }}</span>
                <b>+{{ sc.total }}</b>
              </div>
            </template>
            <span v-else class="muted">—</span>
          </template>
          <template #total-cell="{ row: { original: s } }">
            <b v-if="s.final_total != null">{{ s.final_total }}</b>
            <span v-else-if="s.review_total != null" class="muted">复审 {{ s.review_total }}</span>
            <span v-else-if="s.prelim_total != null" class="muted">初审 {{ s.prelim_total }}</span>
            <span v-else class="muted">—</span>
          </template>
          <template #ops-cell="{ row: { original: s } }">
            <UButton size="xs" color="primary" @click="openResultEdit(s)">管理</UButton>
          </template>
          <template #empty>
            <UEmpty icon="i-lucide-inbox" title="暂无作品" />
          </template>
        </UTable>
      </div>
    </section>

    <!-- 奖项核算 -->
    <section v-else class="blur-in">
      <div class="card tip-card">
        <p>按<b>通过初审作品总数</b>自动计算名额：一等奖 10%、二等奖 10%、三等奖 20%、优秀奖 60%（向上取整，各至少 1 名）；同时标记<b>人气之星</b>（票数最高）与<b>黑马突围</b>（新成员最高分）。</p>
        <UButton color="primary" @click="computeAwards">开始核算</UButton>
      </div>
      <div v-if="awardResults" class="card table-card mt-4">
        <UTable
          :columns="awardColumns"
          :data="awardResults"
        >
          <template #idx-cell="{ row }">{{ row.index + 1 }}</template>
          <template #final-cell="{ row: { original: s } }">
            <b class="text-success">{{ s.final_total != null ? Number(s.final_total).toFixed(1) : '—' }}</b>
          </template>
          <template #award-cell="{ row: { original: s } }">
            <UBadge v-if="s.award" color="warning" variant="soft">{{ s.award }}</UBadge>
            <span v-else class="muted">—</span>
          </template>
        </UTable>
      </div>
    </section>

    <!-- 编辑作品信息 -->
    <Modal :open="!!subEdit" :title="subEdit ? `编辑作品：${subEdit.title}` : ''" wide @close="subEdit = null">
      <template v-if="subEdit">
        <div>
          <div class="form-grid">
            <UFormField label="作品标题">
              <UInput v-model="editForm.title" class="w-full" />
            </UFormField>
            <UFormField label="下载链接">
              <UInput v-model="editForm.download_link" class="w-full" placeholder="网盘链接" />
            </UFormField>
            <UFormField label="版本">
              <UInput v-model="editForm.version" class="w-full" placeholder="v1.0" />
            </UFormField>
            <UFormField label="完成日期">
              <UInput v-model="editForm.finish_date" type="date" class="w-full" />
            </UFormField>
            <UFormField label="制作工具">
              <ToolSelect v-model="editForm.tool" />
            </UFormField>
            <UFormField label="是否含有 VBA 高级功能">
              <div class="vba-edit-row">
                <SwitchToggle v-model="editForm.has_vba" />
                <span class="muted">{{ editForm.has_vba ? '含 VBA（宏/加载项/自动化）' : '不含 VBA' }}</span>
              </div>
            </UFormField>
            <UFormField label="QQ">
              <UInput v-model="editForm.qq" class="w-full" />
            </UFormField>
            <UFormField label="改编自（改编作品）">
              <UInput v-model="editForm.adapt_from" class="w-full" placeholder="原创作品留空" />
            </UFormField>
            <UFormField label="评委意见（获奖作品展示）">
              <UTextarea v-model="editForm.judge_comment" class="w-full" :rows="3" autoresize :maxrows="8" placeholder="录入评委意见，将在结果公示页展示" />
            </UFormField>
          </div>
          <div class="row mt-4 modal-actions">
            <UButton color="neutral" variant="ghost" @click="subEdit = null">取消</UButton>
            <UButton color="primary" :loading="savingEdit" @click="saveEdit">保存修改</UButton>
          </div>
        </div>
      </template>
    </Modal>

    <!-- 提交详情（只读） -->
    <Modal :open="!!subDetail" :title="subDetail ? `作品：${subDetail.title}` : ''" wide @close="subDetail = null">
      <template v-if="subDetail">
        <div class="d-meta">
          <UBadge size="sm" variant="soft" :color="subDetail.work_type === 'adapt' ? 'warning' : 'info'">{{ subDetail.work_type === 'adapt' ? '改编' : '原创' }}</UBadge>
          <span v-if="subDetail.adapt_from" class="muted">改编自：{{ subDetail.adapt_from }}</span>
          <span class="muted">{{ subDetail.author }} · {{ subDetail.version }} · 工具：{{ subDetail.tool }}</span>
          <UBadge v-if="subDetail.has_vba" size="sm" variant="soft" color="secondary">含 VBA 高级功能</UBadge>
          <span v-if="subDetail.qq" class="muted">QQ：{{ subDetail.qq }}</span>
        </div>
        <AiBlock :ai="subDetail.ai" class="mt-4" />
        <div class="d-shots mt-4">
          <img v-for="s in subDetail.screenshots" :key="s" :src="s" alt="" loading="lazy" />
        </div>
        <p class="d-intro mt-4">{{ subDetail.intro }}</p>
        <a v-if="subDetail.download_link" :href="subDetail.download_link" target="_blank" rel="noopener" class="d-link">{{ subDetail.download_link }}</a>
        <a v-if="subDetail.file_path" :href="`/files/${subDetail.file_path}`" target="_blank" rel="noopener" class="d-link">下载作品文件（{{ subDetail.file_name }}，{{ fmtSize(subDetail.file_size) }}）</a>
      </template>
    </Modal>

    <!-- 审核结果编辑弹窗 -->
    <Modal :open="!!resultEdit" :title="resultEdit ? `审核结果：${resultEdit.title}` : ''" wide @close="resultEdit = null">
      <template v-if="resultEdit">
        <div class="rs-modal-meta muted">
          {{ resultEdit.author }} · {{ STATUS_MAP[resultEdit.status] }} ·
          初审 {{ resultEdit.prelim_total ?? '—' }} / 复审 {{ resultEdit.review_total ?? '—' }} / 终审 {{ resultEdit.final_total ?? '—' }}
          <span v-if="resultEdit.vba_bonus">（VBA +{{ resultEdit.vba_bonus }}）</span>
        </div>
        <div v-for="st in RESULT_STAGES" :key="st.key" class="rs-stage">
          <div class="rs-stage-head">
            <b><span class="stage-dot" :class="'dot-' + st.key"></span>{{ st.label }}环节</b>
            <UButton
              size="xs"
              color="error"
              class="rs-rollback"
              :loading="resultBusy"
              @click="rollbackResult(resultEdit, st.key)"
            >退回{{ st.label }}</UButton>
          </div>
          <!-- 指派审核员 -->
          <div class="rs-assign">
            <span class="rs-assign-cur">
              当前负责：
              <template v-if="resultEdit.assignments?.[st.key]?.length">
                <b v-for="a in resultEdit.assignments[st.key]" :key="a.reviewer_id" style="margin-right:6px">{{ a.reviewer_name }}</b>
              </template>
              <b v-else>未分配</b>
            </span>
            <USelect
              :model-value="undefined"
              size="sm"
              class="rs-assign-select"
              :items="stageReviewers(st.key).map((rv) => ({ label: `${rv.display_name || rv.username}${resultEdit.assignments?.[st.key]?.some((a) => a.reviewer_id === rv.id) ? '（当前）' : ''}`, value: rv.id }))"
              :disabled="assignSaving === st.key"
              :placeholder="assignSaving === st.key ? '指派中…' : '指派审核员…'"
              @update:model-value="(v) => assignReviewer(resultEdit, st.key, v)"
            />
            <span v-if="!stageReviewers(st.key).length" class="muted">暂无带「{{ st.label }}审核员」标记的评委</span>
          </div>
          <div v-if="!resultEdit.scores[st.key].length" class="muted rs-none">该环节暂无评分</div>
          <div v-for="sc in resultEdit.scores[st.key]" :key="sc.reviewer_id" class="rs-editor">
            <div class="rs-editor-head">
              <b>{{ sc.reviewer_name }}</b>
              <span class="muted" style="font-size:12px">当前 {{ sc.total }} 分 · {{ sc.updated_at }}</span>
            </div>
            <div class="rs-dims">
              <div v-for="d in stageDimsDefs(st.key, resultEdit.work_type)" :key="d.key" class="rs-dim">
                <span>{{ d.name }}<i class="muted">/{{ d.max }}</i></span>
                <UInputNumber
                  v-model="scoreForms[`${st.key}:${sc.reviewer_id}`].dims[d.key]"
                  :min="0"
                  :max="d.max"
                  :step="0.5"
                  size="sm"
                  class="rs-dim-input"
                />
              </div>
            </div>
            <UTextarea
              v-model="scoreForms[`${st.key}:${sc.reviewer_id}`].comment"
              :rows="2"
              autoresize
              :maxrows="6"
              placeholder="评语"
              class="rs-comment w-full"
            />
            <div class="rs-editor-foot">
              <UButton
                size="sm"
                color="primary"
                :loading="scoreSaving === `${st.key}:${sc.reviewer_id}`"
                @click="saveResultScore(st.key, sc.reviewer_id)"
              >保存该评委评分</UButton>
            </div>
          </div>
        </div>
      </template>
    </Modal>

    <!-- 通用确认弹窗 -->
    <Modal :open="confirmBox.open" :title="confirmBox.title" @close="confirmBox.open = false">
      <p class="confirm-text">{{ confirmBox.content }}</p>
      <div class="row mt-4 modal-actions">
        <UButton color="neutral" variant="ghost" :disabled="confirmBox.busy" @click="confirmBox.open = false">取消</UButton>
        <UButton :color="confirmBox.danger ? 'error' : 'primary'" :loading="confirmBox.busy" @click="runConfirm">{{ confirmBox.okText }}</UButton>
      </div>
    </Modal>
  </div>
</template>

<style scoped>
.admin-page { width: 100%; }
.page-head h2 { margin: 0 0 4px; }
.page-head p { margin: 0 0 18px; font-size: 13.5px; }

.stat-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 12px; }
.stat-card { padding: 16px 18px; display: flex; flex-direction: column; gap: 3px; }
.stat-num { font-size: 26px; font-variant-numeric: tabular-nums; line-height: 1.2; }
.stat-label { font-size: 12.5px; color: var(--fg-muted); }
.stat-num.ok { color: var(--success); }
.stat-num.bad { color: var(--danger); }
.tip-card { padding: 16px 20px; margin-top: 16px; font-size: 13.5px; display: flex; flex-direction: column; align-items: flex-start; gap: 12px; }
.tip-card p { margin: 0; line-height: 1.7; }

.table-card { overflow-x: auto; padding: 12px 16px; }
.table-sub { display: block; font-size: 11.5px; }
.user-cell { display: flex; align-items: center; gap: 8px; min-width: 0; }
.mini-avatar { flex: none; }
.role-select { width: 130px; }
.ai-mini { font-size: 12.5px; }
.sub-title-cell { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.sub-title-link { padding: 0; font-weight: 600; }
.award-row { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.award-input { width: 170px; }
.form-card { padding: 22px 24px; }
.form-stack { display: flex; flex-direction: column; gap: 16px; }
/* 直接子级按钮不拉伸（flex 列默认 stretch 会把保存/发送按钮拉满宽） */
.form-stack > button { align-self: flex-start; }
.form-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 14px; }
.form-grid .narrow { max-width: 340px; }
.form-desc { font-size: 12.5px; margin: 0 0 14px; }
.form-hint { font-size: 12px; margin: 0 0 10px; }
.label-tag { margin-left: 6px; }
.modal-actions { gap: 10px; justify-content: flex-end; }
.confirm-text { margin: 0; font-size: 13.5px; line-height: 1.7; }
.mail-alert { margin-bottom: 12px; }
.smtp-test-row { display: flex; align-items: center; gap: 10px; margin-top: 4px; flex-wrap: wrap; }
.smtp-test-input { width: 260px; max-width: 100%; }
.brand-actions { display: flex; align-items: center; gap: 8px; margin-top: 6px; flex-wrap: wrap; }
.hidden { display: none; }
.oauth-fallback-icon { width: 28px; height: 28px; color: var(--fg-subtle); }

/* 赛程设置：各阶段起止时间 */
.stage-window-grid { display: flex; flex-direction: column; gap: 10px; margin-bottom: 14px; }
.stage-window-row {
  display: grid; grid-template-columns: 150px 1fr 1fr; gap: 0 14px;
  align-items: end; padding: 10px 14px;
  border: 1px solid var(--border-muted); border-radius: var(--border-radius-large); background: var(--canvas-subtle);
}
.stage-window-row .sw-name {
  font-size: 13px; font-weight: 600; color: var(--fg-default);
  align-self: center; padding-bottom: 2px;
}
@media (max-width: 720px) {
  .stage-window-row { grid-template-columns: 1fr 1fr; }
  .stage-window-row .sw-name { grid-column: 1 / -1; padding-bottom: 0; }
}

/* 品牌标识上传 */
.brand-block {
  margin: 8px 0 18px;
  padding: 16px;
  border: 1px solid var(--border-muted);
  border-radius: var(--border-radius-large);
  background: var(--canvas-subtle);
}
.brand-title { font-size: 13.5px; font-weight: 600; margin-bottom: 12px; }
.brand-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 14px; }
.brand-box {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 14px;
  border: 1px solid var(--border-default);
  border-radius: var(--border-radius-large);
  background: var(--canvas-inset);
}
.brand-preview {
  flex: 0 0 auto;
  width: 64px;
  height: 64px;
  border-radius: var(--border-radius-large);
  border: 1px solid var(--border-muted);
  background:
    linear-gradient(45deg, #f0f2f5 25%, transparent 25%, transparent 75%, #f0f2f5 75%),
    linear-gradient(45deg, #f0f2f5 25%, #fff 25%, #fff 75%, #f0f2f5 75%);
  background-size: 14px 14px;
  background-position: 0 0, 7px 7px;
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
}
.brand-preview img { max-width: 100%; max-height: 100%; object-fit: contain; }
.brand-preview-fallback {
  width: 34px; height: 34px; border-radius: 9px;
  display: flex; align-items: center; justify-content: center;
  background: linear-gradient(135deg, #076b5b, #43b09c);
  color: #fff; font-weight: 700; font-size: 17px;
}
.favicon-preview { border-radius: var(--border-radius-large); }
.favicon-preview img { width: 40px; height: 40px; }
.brand-meta { display: flex; flex-direction: column; gap: 4px; min-width: 0; }
.brand-meta b { font-size: 13.5px; }
.brand-meta .muted { font-size: 12px; line-height: 1.6; }
.d-meta { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; font-size: 13px; }
.d-shots { display: grid; grid-template-columns: repeat(auto-fill, minmax(180px, 1fr)); gap: 8px; }
.d-shots img { width: 100%; border-radius: 8px; border: 1px solid var(--border-muted); }
.d-intro { white-space: pre-wrap; font-size: 13.5px; line-height: 1.7; }
.d-link { display: block; font-size: 13px; word-break: break-all; margin-top: 6px; }

/* 群发邮件收件人选择器 */
.picker-head { display: flex; align-items: center; gap: 10px; margin-bottom: 8px; flex-wrap: wrap; }
.picker-search { flex: 1; min-width: 200px; }
.picker-count { font-size: 12.5px; white-space: nowrap; }
.user-list {
  max-height: 280px; overflow-y: auto;
  border: 1px solid var(--border-muted); border-radius: var(--border-radius-large); background: var(--canvas-inset);
}
.user-row {
  display: flex; align-items: center; gap: 10px; padding: 9px 14px; cursor: pointer;
  border-bottom: 1px solid var(--border-muted); font-size: 13.5px;
}
.user-row:last-child { border-bottom: none; }
.user-row:hover { background: var(--canvas-subtle); }
.user-row.on { background: var(--accent-subtle, rgba(7,107,91,.08)); }
.ur-name { font-weight: 600; }
.ur-sub { font-size: 12px; }
.ur-mail { margin-left: auto; font-size: 12.5px; word-break: break-all; }

/* 群发进度 */
.progress-box { margin: 4px 0 14px; }
.progress-top { display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px; font-size: 13.5px; gap: 12px; }
.bar { width: 100%; height: 8px; border-radius: 999px; background: var(--canvas-inset); overflow: hidden; }
.bar-fill { height: 100%; background: var(--accent); border-radius: 999px; transition: width 0.4s ease; }
.bar-fill.done { background: var(--success); }

/* VBA 开关行 */
.vba-edit-row { display: flex; align-items: center; gap: 10px; min-height: 36px; flex-wrap: wrap; font-size: 13px; }

/* 审核阶段标记小开关 */
.tag-toggle-group { display: flex; gap: 5px; flex-wrap: wrap; }
.tag-chip { cursor: pointer; }
.tag-chip:hover { opacity: 0.85; }

/* 评审分配管理 */
.assign-intro b { font-size: 14px; }
.assign-intro { display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; flex-wrap: wrap; }
.assign-all-actions { display: flex; gap: 8px; flex: none; }
.assign-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 14px; align-items: start; }
.assign-card { padding: 16px; }
.assign-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
.assign-head > div:first-child { display: flex; align-items: center; gap: 8px; font-size: 15px; }
.assign-actions { display: flex; gap: 8px; }
.stage-dot { width: 9px; height: 9px; border-radius: 50%; display: inline-block; }
.dot-prelim { background: var(--accent); }
.dot-review { background: #8250df; }
.dot-final { background: #bf8700; }
.assign-meta { font-size: 12.5px; margin: 10px 0 6px; }
.assign-warn { font-size: 12.5px; color: var(--danger); background: color-mix(in srgb, var(--danger) 8%, transparent); border-radius: 8px; padding: 8px 10px; }
.assign-empty { font-size: 12.5px; padding: 8px 0; }
.assign-list { display: flex; flex-direction: column; gap: 6px; max-height: 320px; overflow-y: auto; margin-top: 6px; }
.assign-row { display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 7px 10px; border-radius: 8px; background: var(--canvas-inset); font-size: 13px; }
.assign-title { font-weight: 600; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.assign-rvs { display: flex; gap: 5px; flex-wrap: wrap; justify-content: flex-end; flex: none; }
.assign-pick { width: 130px; flex: none; }
.mini-rv { font-size: 11.5px; background: var(--canvas-inset); border: 1px solid var(--border-muted); border-radius: 999px; padding: 2px 8px; white-space: nowrap; }
.rv-scored { color: var(--success); font-style: normal; margin-left: 3px; }
.rv-pending { color: var(--fg-muted); font-style: normal; margin-left: 3px; }
.skel-pad { padding: 4px; }

/* 审核结果管理 */
.rs-score { display: flex; align-items: center; gap: 6px; font-size: 12.5px; padding: 2px 0; }
.rs-name { color: var(--fg-muted); }
.rs-modal-meta { margin-bottom: 14px; font-size: 13px; }
.rs-stage { border: 1px solid var(--border-default); border-radius: var(--border-radius-large); padding: 12px 14px; margin-bottom: 12px; }
.rs-stage-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 10px; gap: 10px; }
.rs-none { font-size: 13px; padding: 6px 0; }
.rs-editor { background: var(--canvas-inset); border-radius: 8px; padding: 10px 12px; margin-bottom: 10px; }
.rs-editor-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px; gap: 10px; }
.rs-dims { display: grid; grid-template-columns: repeat(auto-fill, minmax(180px, 1fr)); gap: 8px 14px; margin-bottom: 8px; }
.rs-dim { display: flex; align-items: center; justify-content: space-between; gap: 8px; font-size: 12.5px; }
.rs-dim i { font-style: normal; font-size: 11px; }
.rs-dim-input { width: 110px; flex: none; }
.rs-comment { margin-bottom: 2px; }
.rs-editor-foot { display: flex; justify-content: flex-end; margin-top: 8px; }

/* 赛事规则编辑 */
.rules-textarea { font-family: ui-monospace, SFMono-Regular, Consolas, 'Courier New', monospace; font-size: 13px; line-height: 1.7; }

/* 指派审核员 */
.rs-assign { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-bottom: 10px; padding: 8px 10px; border-radius: 8px; background: var(--canvas-subtle); font-size: 12.5px; }
.rs-assign-cur { color: var(--fg-muted); }
.rs-assign-cur b { color: var(--fg-default); font-weight: 600; }
.rs-assign-select { width: 200px; max-width: 100%; flex: none; }
</style>
