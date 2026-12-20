<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import http, { upload } from '../api/http'
import { useAuth, fetchMe, fetchMeta } from '../stores/auth'
import { useToast } from '../stores/toast'
import AiBlock from '../components/AiBlock.vue'
import Modal from '../components/Modal.vue'
import ToolSelect from '../components/ToolSelect.vue'
import Skeleton from '../components/Skeleton.vue'

const auth = useAuth()
const toast = useToast()
const route = useRoute()
const router = useRouter()

/** 子页：overview 数据概览 / submission 我的作品 / profile 基本信息 */
const TAB_KEYS = ['overview', 'submission', 'profile']
const tab = ref(typeof route.query.tab === 'string' && TAB_KEYS.includes(route.query.tab) ? route.query.tab : 'overview')
// 无 tab 参数时把默认选项卡写回 URL，保证侧边栏选中态可匹配
if (route.query.tab !== tab.value) router.replace({ query: { ...route.query, tab: tab.value } })
watch(() => route.query.tab, (t) => {
  if (typeof t === 'string' && TAB_KEYS.includes(t)) tab.value = t
})
function goTab(k) {
  router.replace({ query: { ...route.query, tab: k } })
}

const sub = ref(null)
const loading = ref(true)
const formEditing = ref(false) // 已提交作品的修改表单默认收起
const warfrWorks = ref([])
const showWarfr = ref(false)
const loadingWarfr = ref(false)
const shotUploading = ref(false)
const workUploading = ref(false) // 提交进度
const progress = ref(0)
const submitting = ref(false)
const pickedId = ref(null)

const form = reactive({
  title: '', work_type: 'original', adapt_from: '', version: 'v1.0',
  finish_date: '', tool: 'PowerPoint', has_vba: false, download_link: '',
  intro: '', qq: '', agree: false,
})
const vbaOptions = [
  { label: '不含 VBA', value: false },
  { label: '含 VBA 高级功能', value: true },
]
const shots = ref([])        // 截图 URL 列表
const workFile = ref(null)   // 新选的作品文件
const workFileName = ref('') // 已有文件名（服务端）
const warfrWorkId = ref(null)

const stage = computed(() => auth.meta?.stage || 'submission')
const canSubmit = computed(() => stage.value === 'submission')

const STATUS_MAP = {
  submitted: { text: '待初审', color: 'warning' },
  prelim_passed: { text: '已通过初审', color: 'success' },
  prelim_failed: { text: '未通过初审', color: 'error' },
  disqualified: { text: '已取消资格', color: 'error' },
}

const WORK_TYPE_OPTIONS = [
  { label: '原创作品', value: 'original' },
  { label: '改编作品', value: 'adapt' },
]

async function loadMine() {
  try {
    const d = await http.get('/api/me/submission')
    sub.value = d
    if (d) fillForm(d)
    else maybeRestoreDraft()
  } catch (e) {
    toast.error(e.message)
  } finally {
    loading.value = false
  }
}

/* ---- 作品表单草稿 localStorage 持久化（仅无已提交作品时启用） ---- */
const DRAFT_KEY = 'ipoa_submission_draft'
const DRAFT_FIELDS = ['title', 'work_type', 'adapt_from', 'version', 'finish_date', 'tool', 'has_vba', 'download_link', 'intro', 'qq', 'agree']
const hasDraft = ref(false)
let draftTimer = null
let draftRestored = false

function readDraft() {
  try {
    const raw = localStorage.getItem(DRAFT_KEY)
    return raw ? JSON.parse(raw) : null
  } catch { return null }
}

function saveDraft() {
  if (sub.value) return // 已有提交作品（编辑场景）不写草稿
  const d = {}
  for (const k of DRAFT_FIELDS) d[k] = form[k]
  localStorage.setItem(DRAFT_KEY, JSON.stringify(d))
  hasDraft.value = true
}

watch(form, () => {
  if (sub.value) return
  clearTimeout(draftTimer)
  draftTimer = setTimeout(saveDraft, 500)
})

function maybeRestoreDraft() {
  if (sub.value || formEditing.value || draftRestored) return
  const d = readDraft()
  if (!d) return
  draftRestored = true
  for (const k of DRAFT_FIELDS) {
    if (d[k] !== undefined) form[k] = d[k]
  }
  hasDraft.value = true
  toast.info('已恢复上次未完成的草稿')
}

function clearDraft(silent = false) {
  localStorage.removeItem(DRAFT_KEY)
  hasDraft.value = false
  if (!silent) toast.success('草稿已清空')
}

watch(tab, (t) => {
  if (t === 'submission' && !sub.value) maybeRestoreDraft()
})

function fillForm(d) {
  form.title = d.title || ''
  form.work_type = d.work_type || 'original'
  form.adapt_from = d.adapt_from || ''
  form.version = d.version || 'v1.0'
  form.finish_date = d.finish_date || ''
  form.tool = d.tool || 'PowerPoint'
  form.has_vba = !!d.has_vba
  form.download_link = d.download_link || ''
  form.intro = d.intro || ''
  form.qq = d.qq || auth.user?.qq || ''
  form.agree = !!d.agree
  shots.value = [...(d.screenshots || [])]
  workFileName.value = d.file_name || ''
}

onMounted(() => {
  fetchMeta()
  hasDraft.value = !!readDraft()
  if (auth.user) { loadMine(); qqForm.value = auth.user.qq || ''; resetProfileForm() }
  else loading.value = false
})

// ---------- warfr 快捷提交 ----------
async function openWarfr() {
  if (!auth.user?.warfr_bound) {
    toast.info('请先在基本信息页绑定 warfr 账号')
    return
  }
  showWarfr.value = true
  if (warfrWorks.value.length) return
  loadingWarfr.value = true
  try {
    warfrWorks.value = await http.get('/api/me/warfr-works')
  } catch (e) {
    toast.error(e.message)
  } finally {
    loadingWarfr.value = false
  }
}

function pickWork(w) {
  pickedId.value = w.id
  warfrWorkId.value = w.id
  form.title = w.title || ''
  form.work_type = w.work_type || 'original'
  form.adapt_from = ''
  form.version = w.version || 'v1.0'
  form.intro = w.description || ''
  form.download_link = w.download_url || ''
  shots.value = [...(w.screenshots || [])]
  if (!form.qq) form.qq = auth.user?.qq || ''
  showWarfr.value = false
  toast.success('已带入 warfr 作品信息，请确认并补充后提交')
}

// ---------- 截图上传 ----------
async function onShotsPick(e) {
  const files = Array.from(e.target.files || [])
  e.target.value = ''
  if (!files.length) return
  if (shots.value.length + files.length > 9) {
    toast.error('最多上传 9 张截图')
    return
  }
  shotUploading.value = true
  for (const f of files) {
    try {
      const fd = new FormData()
      fd.append('file', f)
      const d = await upload('/api/works/upload-screenshot', fd)
      shots.value.push(d.url)
    } catch (err) {
      toast.error(err.message)
    }
  }
  shotUploading.value = false
}

function removeShot(i) {
  shots.value.splice(i, 1)
}

// ---------- 提交 ----------
async function submitWork() {
  if (!form.title.trim()) return toast.error('请填写作品名')
  if (form.work_type === 'adapt' && !form.adapt_from.trim()) return toast.error('改编作品请填写原型作品')
  if (!form.download_link.trim() && !workFile.value && !workFileName.value) return toast.error('请填写下载链接或上传作品文件')
  if (!shots.value.length) return toast.error('请至少上传 1 张截图')
  if (!form.intro.trim()) return toast.error('请填写作品介绍')
  if (!/^\d{5,12}$/.test(form.qq.trim())) return toast.error('请填写正确的 QQ 号')
  if (!form.agree) return toast.error('请先阅读并同意作品提交协议')

  const fd = new FormData()
  fd.append('title', form.title.trim())
  fd.append('work_type', form.work_type)
  fd.append('adapt_from', form.adapt_from.trim())
  fd.append('version', form.version.trim())
  fd.append('finish_date', form.finish_date)
  fd.append('tool', form.tool)
  fd.append('has_vba', form.has_vba ? '1' : '0')
  fd.append('download_link', form.download_link.trim())
  fd.append('screenshots', JSON.stringify(shots.value))
  fd.append('intro', form.intro.trim())
  fd.append('qq', form.qq.trim())
  fd.append('agree', form.agree ? '1' : '0')
  if (warfrWorkId.value && !sub.value) fd.append('warfr_work_id', String(warfrWorkId.value))
  if (workFile.value) fd.append('file', workFile.value)

  submitting.value = true
  workUploading.value = true
  progress.value = 0
  try {
    const d = await upload('/api/works', fd, (p) => (progress.value = p))
    sub.value = d
    fillForm(d)
    clearDraft(true) // 提交成功后清除草稿
    workFile.value = null
    workFileName.value = d.file_name || workFileName.value
    workUploading.value = false
    formEditing.value = false // 保存成功后收起修改表单
    toast.success('提交成功！AI 正在评分，请稍候刷新查看')
    window.scrollTo({ top: 0, behavior: 'smooth' })
  } catch (e) {
    workUploading.value = false
    toast.error(e.message)
  } finally {
    submitting.value = false
  }
}

function fmtSize(n) {
  if (!n) return ''
  if (n > 1024 * 1024) return (n / 1024 / 1024).toFixed(1) + ' MB'
  return Math.round(n / 1024) + ' KB'
}

/* ---- 账号信息 / 常用功能 ---- */
const qqForm = ref('')
const qqSaving = ref(false)
async function saveQq() {
  qqSaving.value = true
  try {
    await http.post('/api/me/qq', { qq: qqForm.value })
    auth.user.qq = qqForm.value
    toast.success('QQ 已更新')
  } catch (e) { toast.error(e.message) }
  finally { qqSaving.value = false }
}
function fmtDate(s) {
  return (s || '').replace('T', ' ').slice(0, 10)
}

/* ---- 基本信息编辑 ---- */
const profileSaving = ref(false)
const profileForm = reactive({
  display_name: '',
  email: '',
  qq: ''
})
function resetProfileForm() {
  profileForm.display_name = auth.user?.display_name || ''
  profileForm.email = auth.user?.email || ''
  profileForm.qq = auth.user?.qq || ''
}
async function saveProfile() {
  profileSaving.value = true
  try {
    await http.post('/api/me/profile', {
      display_name: profileForm.display_name.trim(),
      email: profileForm.email.trim(),
      qq: profileForm.qq.trim()
    })
    auth.user.display_name = profileForm.display_name.trim()
    auth.user.email = profileForm.email.trim() || auth.user.email
    auth.user.qq = profileForm.qq.trim()
    toast.success('基本信息已更新')
  } catch (e) { toast.error(e.message) }
  finally { profileSaving.value = false }
}

/* ---- 第三方账号（warfr 绑定/解绑） ---- */
const unbinding = ref(false)
const showUnbindConfirm = ref(false)
function unbindWarfr() {
  showUnbindConfirm.value = true
}
async function doUnbindWarfr() {
  unbinding.value = true
  try {
    await http.post('/api/auth/warfr-unbind')
    await fetchMe()
    showUnbindConfirm.value = false
    toast.success('已解绑 warfr 账号')
  } catch (e) {
    toast.error(e.message)
  } finally {
    unbinding.value = false
  }
}
function goWarfrAuth() {
  // warfr OAuth 整页跳转：未设密码时后端会以 400 提示先设置本地密码
  window.location.href = '/api/auth/login'
}

/* ---- 登录密码（设置 / 修改） ---- */
const pwdForm = reactive({ old_password: '', password: '', confirm: '' })
const pwdSaving = ref(false)
async function savePassword() {
  if (pwdForm.password.length < 6 || pwdForm.password.length > 64) return toast.error('密码长度需为 6-64 位')
  if (pwdForm.password !== pwdForm.confirm) return toast.error('两次输入的新密码不一致')
  pwdSaving.value = true
  try {
    await http.post('/api/auth/set-password', {
      password: pwdForm.password,
      old_password: pwdForm.old_password,
    })
    const wasSet = !!auth.user.has_password
    auth.user.has_password = true
    pwdForm.old_password = pwdForm.password = pwdForm.confirm = ''
    toast.success(wasSet ? '密码已修改' : '密码设置成功')
  } catch (e) { toast.error(e.message) }
  finally { pwdSaving.value = false }
}
</script>

<template>
  <div class="me-page">
    <!-- 未登录 -->
    <div v-if="!auth.user" class="card login-card blur-in">
      <h3>参赛请先登录</h3>
      <p class="muted">可注册本地账户并登录；登录后可在个人中心绑定 warfr 账号，一键导入已登记作品。</p>
      <div class="row">
        <UButton size="lg" @click="router.push('/login')">登录 / 注册</UButton>
      </div>
    </div>

    <template v-else>
      <div class="row-between me-head blur-in">
        <div class="row">
          <UAvatar v-if="auth.user.avatar" :src="auth.user.avatar" :alt="auth.user.display_name || auth.user.username" size="xl" class="me-avatar" />
          <div>
            <h2>{{ auth.user.display_name || auth.user.username }}</h2>
            <p class="muted">
              {{ { user: '参赛选手', reviewer: '审核员', admin: '管理员', superadmin: '超级管理员' }[auth.user.role] }}
              <template v-if="auth.user.is_newcomer"> · 新成员</template>
            </p>
          </div>
        </div>
        <UButton color="neutral" variant="soft" icon="i-lucide-import" :disabled="!canSubmit" @click="openWarfr">
          从 warfr 导入作品
        </UButton>
      </div>

      <div v-if="!canSubmit" class="notice glass blur-in">
        <UIcon name="i-lucide-triangle-alert" class="notice-icon" />
        当前不在作品提交阶段（{{ auth.meta?.stage_labels?.[stage] || stage }}），表单暂不可修改。
      </div>

      <!-- 账号信息 + 常用功能 -->
      <div v-show="tab === 'overview'" class="me-cols">
        <section class="card info-card blur-in">
          <h3>账号信息</h3>
          <div class="info-list">
            <div class="info-row"><span class="info-label">用户名</span><span class="info-value">@{{ auth.user.username }}</span></div>
            <div class="info-row"><span class="info-label">登录方式</span><span class="info-value">{{ auth.user.warfr_bound ? '本地账户（已绑定 warfr）' : '本地账户' }}</span></div>
            <div class="info-row"><span class="info-label">邮箱</span><span class="info-value">{{ auth.user.email || '未绑定' }}</span></div>
            <div class="info-row">
              <span class="info-label">角色</span>
              <span class="info-value">{{ auth.user.role_label }}<template v-if="auth.user.is_newcomer"> · 新成员</template></span>
            </div>
            <div class="info-row"><span class="info-label">注册时间</span><span class="info-value">{{ fmtDate(auth.user.created_at) }}</span></div>
          </div>
          <div class="qq-edit">
            <label>QQ（赛事联系用）</label>
            <div class="row qq-row">
              <UInput
                v-model="qqForm"
                class="qq-input"
                placeholder="填写 QQ 号"
                :maxlength="20"
                @keyup.enter="saveQq"
              />
              <UButton size="sm" :loading="qqSaving" @click="saveQq">
                {{ qqSaving ? '保存中…' : '保存' }}
              </UButton>
            </div>
          </div>
        </section>

        <section class="card quick-card blur-in">
          <h3>常用功能</h3>
          <div class="quick-grid">
            <RouterLink to="/works" class="quick-item">
              <UIcon name="i-lucide-layout-grid" class="q-icon" />
              <span>作品与投票</span>
              <em>浏览入围作品并投票</em>
            </RouterLink>
            <RouterLink to="/results" class="quick-item">
              <UIcon name="i-lucide-trophy" class="q-icon" />
              <span>结果公示</span>
              <em>查看获奖名单与评委意见</em>
            </RouterLink>
            <RouterLink to="/rules" class="quick-item">
              <UIcon name="i-lucide-book-open" class="q-icon" />
              <span>赛事规则</span>
              <em>赛程、评分与奖项说明</em>
            </RouterLink>
            <button class="quick-item" :disabled="!canSubmit" @click="openWarfr">
              <UIcon name="i-lucide-import" class="q-icon" />
              <span>从 warfr 导入作品</span>
              <em>一键导入已登记作品</em>
            </button>
            <RouterLink v-if="auth.user.can_review" to="/account/review" class="quick-item">
              <UIcon name="i-lucide-square-check-big" class="q-icon" />
              <span>审核中心</span>
              <em>初审 / 复审评分</em>
            </RouterLink>
            <RouterLink v-if="auth.user.can_manage" to="/account/admin" class="quick-item">
              <UIcon name="i-lucide-settings" class="q-icon" />
              <span>赛事管理</span>
              <em>阶段、奖项与用户</em>
            </RouterLink>
          </div>
        </section>
      </div>

      <!-- 我的提交状态 -->
      <section v-if="sub" v-show="tab === 'overview' || tab === 'submission'" class="card my-sub blur-in">
        <div class="row-between">
          <h3 class="ms-title">
            我的提交 · {{ sub.title }}
            <UBadge size="sm" variant="soft" :color="STATUS_MAP[sub.status]?.color">{{ STATUS_MAP[sub.status]?.text }}</UBadge>
            <UBadge v-if="sub.award" size="sm" variant="solid" color="warning">{{ sub.award }}</UBadge>
          </h3>
          <span class="muted ms-time">最后交稿：{{ sub.submitted_at || sub.updated_at }}</span>
        </div>
        <div v-if="tab === 'submission' && !formEditing" class="ms-collapsed-tip">
          <span class="muted">修改作品（截止前可反复修改，以最后一次为准）</span>
          <UButton size="sm" :disabled="!canSubmit" @click="formEditing = true">
            {{ canSubmit ? '修改作品' : '当前阶段不可修改' }}
          </UButton>
        </div>
        <div class="ms-scores">
          <div class="score-item">
            <span>AI 建议</span>
            <b>{{ sub.ai?.status === 'done' ? Number(sub.ai.score).toFixed(1) : '—' }}</b>
          </div>
          <div class="score-item">
            <span>初审均分</span>
            <b>{{ sub.prelim_total != null ? Number(sub.prelim_total).toFixed(1) : '—' }}</b>
          </div>
          <div class="score-item">
            <span>终审得分</span>
            <b>{{ sub.final_total != null ? Number(sub.final_total).toFixed(1) : '—' }}</b>
          </div>
          <div class="score-item">
            <span>VBA 附加</span>
            <b>{{ sub.vba_bonus || 0 }}</b>
          </div>
        </div>
        <AiBlock v-if="sub.ai" :ai="sub.ai" class="mt-4" />
      </section>

      <!-- 概览页加载骨架 -->
      <section v-if="loading" v-show="tab === 'overview'" class="card my-sub blur-in">
        <Skeleton variant="text" :rows="5" />
      </section>

      <!-- 概览页空状态：未提交 -->
      <section v-if="!sub && !loading" v-show="tab === 'overview'" class="card my-sub blur-in empty-sub">
        <UEmpty
          icon="i-lucide-inbox"
          title="还没有提交作品"
          description="在提交阶段上传你的 PowerPoint OS 作品，AI 将自动初评。"
        >
          <template #actions>
            <UButton :disabled="!canSubmit" @click="goTab('submission')">去提交作品</UButton>
          </template>
        </UEmpty>
      </section>

      <!-- 提交表单：已提交作品默认收起，点「修改作品」展开 -->
      <section v-show="tab === 'submission' && (!sub || formEditing)" class="card form-card blur-in">
        <h3>{{ sub ? '修改作品（截止前可反复修改，以最后一次为准）' : '提交参赛作品' }}</h3>
        <p class="muted form-hint">带 <span class="req">*</span> 为必填。提交后系统会将介绍与截图自动提交 DeepSeek 进行 AI 初评。</p>
        <div v-if="sub" class="form-collapse-row">
          <UButton color="neutral" variant="soft" size="sm" @click="formEditing = false">收起修改</UButton>
        </div>

        <div class="me-form">
          <div class="form-grid">
            <UFormField label="作品名" required>
              <UInput v-model="form.title" :disabled="!canSubmit" :maxlength="80" placeholder="如：Aurora OS 2.0" />
            </UFormField>
            <UFormField label="作品类型" required>
              <USelect v-model="form.work_type" :items="WORK_TYPE_OPTIONS" :disabled="!canSubmit" />
            </UFormField>
          </div>

          <UFormField
            v-if="form.work_type === 'adapt'"
            label="改编自（原型作品 / 系统）"
            required
          >
            <UInput v-model="form.adapt_from" :disabled="!canSubmit" placeholder="如：Windows 11" />
          </UFormField>

          <div class="form-grid">
            <UFormField label="作品版本">
              <UInput v-model="form.version" :disabled="!canSubmit" placeholder="v1.0" />
            </UFormField>
            <UFormField label="创作软件" required>
              <ToolSelect v-model="form.tool" :disabled="!canSubmit" />
            </UFormField>
            <UFormField label="完成日期">
              <UInput
                v-model="form.finish_date"
                type="date"
                :disabled="!canSubmit"
              />
            </UFormField>
            <UFormField label="是否含有 VBA 高级功能" class="vba-field">
              <URadioGroup
                v-model="form.has_vba"
                :items="vbaOptions"
                orientation="horizontal"
                variant="card"
                class="vba-seg"
                :disabled="!canSubmit"
              />
              <p class="muted vba-tip">宏 / 加载项 / 自动化交互等</p>
            </UFormField>
          </div>

          <UFormField>
            <template #label>下载链接 <span class="muted form-req-alt">（与上传文件二选一）</span></template>
            <UInput v-model="form.download_link" :disabled="!canSubmit" placeholder="https://…" />
          </UFormField>

          <UFormField>
            <template #label>或直接上传作品文件 <span class="muted form-req-alt">（.pptx / .pptm / .ppsm / .potx / .key / .zip / .7z，≤200MB）</span></template>
            <label class="file-drop" :class="{ disabled: !canSubmit }">
              <input type="file" accept=".pptx,.pptm,.ppsm,.potx,.key,.zip,.7z" :disabled="!canSubmit || submitting" @change="(e) => { workFile = e.target.files[0] || null; e.target.value = '' }" />
              <UIcon name="i-lucide-upload" class="fd-icon" />
              <span v-if="workFile">{{ workFile.name }}（{{ fmtSize(workFile.size) }}）</span>
              <span v-else-if="workFileName">已上传：{{ workFileName }}（重新选择将替换）</span>
              <span v-else class="muted">点击选择文件</span>
            </label>
          </UFormField>

          <UFormField required>
            <template #label>作品截图 <span class="muted form-req-alt">（至少 1 张，最多 9 张，将用于展示与 AI 评分）</span></template>
            <div class="shots">
              <div v-for="(s, i) in shots" :key="s" class="shot">
                <img :src="s" alt="" />
                <UButton
                  v-if="canSubmit"
                  class="shot-del rounded-full"
                  color="error"
                  size="xs"
                  icon="i-lucide-x"
                  @click="removeShot(i)"
                />
              </div>
              <label v-if="canSubmit && shots.length < 9" class="shot add" :class="{ busy: shotUploading }">
                <input type="file" accept="image/*" multiple :disabled="shotUploading" @change="onShotsPick" />
                <UIcon v-if="!shotUploading" name="i-lucide-plus" class="sa-icon" />
                <UIcon v-else name="i-lucide-loader-circle" class="sa-icon animate-spin" />
              </label>
            </div>
          </UFormField>

          <UFormField label="作品介绍" required>
            <UTextarea
              v-model="form.intro"
              autoresize
              :rows="5"
              :maxrows="14"
              :disabled="!canSubmit"
              placeholder="介绍设计理念、系统结构、亮点功能与动画交互……（AI 将依据介绍 + 截图进行初评）"
            />
          </UFormField>

          <UFormField class="narrow" label="联系 QQ 号" required>
            <UInput v-model="form.qq" :disabled="!canSubmit" placeholder="用于获奖联系" :maxlength="12" />
          </UFormField>

          <UCheckbox v-model="form.agree" :disabled="!canSubmit" class="agree-row">
            <template #label>
              我已阅读并同意 <RouterLink to="/rules" @click.stop>作品提交协议</RouterLink>，确认作品为本人独立完成。
            </template>
          </UCheckbox>

          <div v-if="submitting" class="progress">
            <UProgress v-model="progress" size="sm" class="progress-bar" />
            <span class="muted">{{ workUploading && progress < 100 ? `上传中 ${progress}%` : '服务器处理中…' }}</span>
          </div>

          <div class="submit-row">
            <UButton size="lg" :loading="submitting" :disabled="!canSubmit" @click="submitWork">
              {{ sub ? '更新作品' : '提交作品' }}
            </UButton>
            <UButton v-if="hasDraft && !sub" color="neutral" variant="soft" size="sm" :disabled="submitting" @click="clearDraft()">清空草稿</UButton>
            <span class="muted">每人限 1 件；重新提交后 AI 将重新评分。</span>
          </div>
        </div>
      </section>

      <!-- 基本信息编辑 -->
      <section v-show="tab === 'profile'" class="card form-card blur-in">
        <h3>基本信息</h3>
        <p class="muted form-hint">昵称、邮箱、QQ 用于赛事展示与联系，修改后立即生效。</p>
        <div class="me-form">
          <div class="form-grid">
            <UFormField label="昵称">
              <UInput v-model="profileForm.display_name" :maxlength="24" placeholder="展示名称（≤24 字符）" />
            </UFormField>
            <UFormField label="用户名">
              <UInput :model-value="'@' + auth.user.username" disabled />
            </UFormField>
          </div>
          <div class="form-grid">
            <UFormField label="邮箱">
              <UInput v-model="profileForm.email" placeholder="name@example.com（可留空）" />
            </UFormField>
            <UFormField label="QQ（赛事联系用）">
              <UInput v-model="profileForm.qq" :maxlength="12" placeholder="5-12 位数字（可留空）" />
            </UFormField>
          </div>
        </div>
        <div class="info-list profile-meta">
          <div class="info-row"><span class="info-label">登录方式</span><span class="info-value">{{ auth.user.warfr_bound ? '本地账户（已绑定 warfr）' : '本地账户' }}</span></div>
          <div class="info-row"><span class="info-label">注册时间</span><span class="info-value">{{ fmtDate(auth.user.created_at) }}</span></div>
        </div>
        <div class="submit-row">
          <UButton :loading="profileSaving" @click="saveProfile">
            {{ profileSaving ? '保存中…' : '保存基本信息' }}
          </UButton>
          <UButton color="neutral" variant="soft" :disabled="profileSaving" @click="resetProfileForm">还原</UButton>
        </div>
      </section>

      <!-- 第三方账号绑定 -->
      <section v-show="tab === 'profile'" class="card form-card blur-in">
        <h3>第三方账号</h3>
        <p class="muted form-hint">绑定 warfr 账号后，可从 warfr 一键导入已登记的作品。</p>
        <div class="bind-row">
          <div class="bind-status">
            <template v-if="auth.user.warfr_bound">
              <UBadge size="sm" color="success" variant="soft">
                <UIcon name="i-lucide-link" />
                已绑定
              </UBadge>
              <span class="bind-name">warfr 账号：{{ auth.user.display_name || auth.user.username }}（ID: {{ auth.user.warfr_uid }}）</span>
            </template>
            <template v-else>
              <UBadge size="sm" color="neutral" variant="soft">
                <UIcon name="i-lucide-unlink" />
                未绑定
              </UBadge>
              <span class="muted">绑定后可使用 warfr 作品导入等能力</span>
            </template>
          </div>
          <UButton v-if="!auth.user.warfr_bound" size="sm" icon="i-lucide-link" @click="goWarfrAuth">
            绑定 warfr 账号
          </UButton>
          <UButton v-else color="error" variant="soft" size="sm" icon="i-lucide-unlink" :loading="unbinding" @click="unbindWarfr">
            {{ unbinding ? '解绑中…' : '解绑' }}
          </UButton>
        </div>
      </section>

      <!-- 登录密码 -->
      <section v-show="tab === 'profile'" class="card form-card blur-in">
        <h3>登录密码</h3>
        <p class="muted form-hint">{{ auth.user.has_password ? '修改本地登录密码，需验证原密码。' : '设置本地登录密码后，可使用用户名 + 密码登录。' }}</p>
        <div class="me-form">
          <div class="form-grid">
            <UFormField v-if="auth.user.has_password" label="原密码" required>
              <UInput
                v-model="pwdForm.old_password"
                type="password"
                autocomplete="current-password"
                placeholder="当前使用的密码"
              />
            </UFormField>
            <UFormField :label="auth.user.has_password ? '新密码' : '密码'" required>
              <UInput
                v-model="pwdForm.password"
                type="password"
                autocomplete="new-password"
                placeholder="6-64 位"
              />
            </UFormField>
            <UFormField label="确认密码" required>
              <UInput
                v-model="pwdForm.confirm"
                type="password"
                autocomplete="new-password"
                placeholder="再次输入密码"
              />
            </UFormField>
          </div>
        </div>
        <div class="submit-row">
          <UButton :loading="pwdSaving" icon="i-lucide-lock" @click="savePassword">
            {{ pwdSaving ? '保存中…' : (auth.user.has_password ? '修改密码' : '设置密码') }}
          </UButton>
        </div>
      </section>
    </template>

    <!-- warfr 作品选择 -->
    <Modal :open="showWarfr" title="选择 warfr 中的作品" wide @close="showWarfr = false">
      <div v-if="loadingWarfr" class="warfr-loading muted">
        <UIcon name="i-lucide-loader-circle" class="animate-spin" />
        <span>正在获取你的 warfr 作品…</span>
      </div>
      <UEmpty
        v-else-if="!warfrWorks.length"
        icon="i-lucide-inbox"
        title="暂无已登记作品"
        description="你在 warfr 中还没有已登记的作品，可手动填写下方表单提交。"
      />
      <div v-else class="warfr-list">
        <div v-for="w in warfrWorks" :key="w.id" class="warfr-item" @click="pickWork(w)">
          <img v-if="w.cover_url || w.screenshots[0]" :src="w.cover_url || w.screenshots[0]" class="wi-cover" alt="" />
          <div v-else class="wi-cover empty"></div>
          <div class="wi-info">
            <b>{{ w.title }}</b>
            <span class="muted">{{ w.work_type === 'adapt' ? '改编' : '原创' }}<template v-if="w.version"> · {{ w.version }}</template> · {{ w.screenshots.length }} 张截图</span>
            <p class="muted">{{ w.description || '（无介绍）' }}</p>
          </div>
          <UButton size="sm">导入</UButton>
        </div>
      </div>
    </Modal>

    <!-- 解绑确认 -->
    <Modal :open="showUnbindConfirm" title="解绑 warfr 账号" @close="showUnbindConfirm = false">
      <p class="muted" style="margin-top:0">确定解绑 warfr 账号吗？解绑后将无法从 warfr 导入作品。</p>
      <div class="submit-row" style="justify-content:flex-end; margin-top:16px">
        <UButton color="neutral" variant="soft" @click="showUnbindConfirm = false">取消</UButton>
        <UButton color="error" :loading="unbinding" @click="doUnbindWarfr">确定解绑</UButton>
      </div>
    </Modal>
  </div>
</template>

<style scoped>
.me-page { width: 100%; }
.login-card { padding: 44px; text-align: center; display: flex; flex-direction: column; align-items: center; gap: 12px; }
.me-head { margin-bottom: 20px; }
.me-avatar { border: 1px solid var(--border-muted); overflow: hidden; flex: 0 0 auto; }
.me-head h2 { margin: 0; font-size: 19px; }
.me-head p { margin: 0; font-size: 13px; }
.notice { display: flex; align-items: center; gap: 8px; padding: 12px 18px; border-radius: var(--border-radius-large); color: var(--warn); font-size: 13.5px; margin-bottom: 18px; }
.notice-icon { font-size: 16px; flex: 0 0 auto; }

.my-sub, .form-card { padding: 22px 24px; margin-bottom: 20px; }

/* 账号信息 + 常用功能 */
.me-cols { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin-bottom: 20px; }
.info-card, .quick-card { padding: 22px 24px; margin-bottom: 0; }
.info-card h3, .quick-card h3 { margin: 0 0 14px; font-size: 15.5px; }
.info-list { display: flex; flex-direction: column; gap: 9px; }
.info-row { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; font-size: 13.5px; }
.info-label { width: 84px; flex: none; color: var(--fg-muted); font-size: 13px; }
.info-value { text-align: right; min-width: 0; }
.qq-edit { margin-top: 16px; padding-top: 14px; border-top: 1px dashed var(--border-muted); }
.qq-edit label { display: block; font-size: 12.5px; color: var(--fg-muted); margin-bottom: 6px; }
.qq-input { flex: 1; }
.quick-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; }
.quick-item {
  display: flex; flex-direction: column; align-items: flex-start; gap: 4px;
  padding: 12px 14px; border: 1px solid var(--border-muted); border-radius: var(--border-radius-large);
  background: var(--canvas-inset); color: var(--fg-default); cursor: pointer;
  text-decoration: none; font: inherit; text-align: left;
  transition: border-color 0.2s ease, box-shadow 0.2s ease, transform 0.2s ease;
}
.quick-item:hover { border-color: var(--accent); box-shadow: var(--shadow-sm); }
.quick-item:disabled { opacity: 0.5; cursor: not-allowed; }
.quick-item .q-icon { color: var(--accent); font-size: 18px; }
.quick-item span { font-size: 13.5px; font-weight: 600; }
.quick-item em { font-style: normal; font-size: 12px; color: var(--fg-muted); }
@media (max-width: 860px) {
  .me-cols { grid-template-columns: 1fr; }
  .quick-grid { grid-template-columns: 1fr; }
}
.ms-title { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin: 0; font-size: 16px; }
.ms-time { font-size: 12.5px; }
.ms-collapsed-tip {
  margin-top: 12px; padding: 12px 14px;
  border: 1px dashed var(--border-default); border-radius: var(--border-radius-large);
  display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap;
  font-size: 13px;
}
.ms-scores { display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); gap: 10px; margin-top: 16px; }
.score-item {
  border: 1px solid var(--border-muted); border-radius: var(--border-radius-large);
  padding: 10px 14px; display: flex; flex-direction: column; gap: 2px;
  background: var(--canvas-inset);
}
.score-item span { font-size: 12px; color: var(--fg-muted); }
.score-item b { font-size: 20px; font-variant-numeric: tabular-nums; }

.form-hint { font-size: 12.5px; margin-top: -6px; }
.req { color: var(--danger); }
.form-req-alt { font-weight: 400; font-size: 12px; }
.form-collapse-row { margin-bottom: 4px; }
.form-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 16px 14px; }
.me-form { display: flex; flex-direction: column; gap: 16px; }

/* VBA 高级功能选项卡 */
.vba-field { grid-column: 1 / -1; }
.vba-seg :deep(fieldset) { width: 100%; }
.vba-seg :deep(fieldset > div) { display: flex; width: 100%; gap: 8px; flex-wrap: nowrap; }
.vba-seg :deep(fieldset label) { flex: 1; justify-content: center; font-weight: 600; white-space: nowrap; }
.vba-tip { font-size: 11.5px; margin: 6px 0 0; }

.narrow { max-width: 280px; }

.empty-sub { text-align: center; padding: 40px 24px; }
.empty-title { margin: 0 0 4px; font-size: 18px; }
.profile-meta { margin-top: 6px; padding-top: 14px; border-top: 1px dashed var(--border-muted); }

.file-drop {
  display: flex; align-items: center; gap: 9px;
  border: 1.5px dashed var(--border-default); border-radius: var(--border-radius-large);
  padding: 13px 16px; cursor: pointer; font-size: 13.5px;
  transition: border-color 0.2s ease, background-color 0.2s ease;
}
.file-drop:hover { border-color: var(--accent); background: var(--accent-subtle); }
.file-drop.disabled { opacity: 0.55; cursor: not-allowed; }
.file-drop input { display: none; }
.fd-icon { color: var(--accent); font-size: 18px; flex: 0 0 auto; }

.shots { display: flex; flex-wrap: wrap; gap: 10px; }
.shot { position: relative; width: 108px; aspect-ratio: 16/10; border-radius: 8px; overflow: hidden; border: 1px solid var(--border-muted); }
.shot img { width: 100%; height: 100%; object-fit: cover; }
.shot-del {
  position: absolute; top: 4px; right: 4px;
  z-index: 1;
}
.shot.add {
  display: flex; align-items: center; justify-content: center;
  border: 1.5px dashed var(--border-default); color: var(--fg-muted);
  cursor: pointer; background: var(--canvas-inset);
  transition: border-color 0.2s ease, color 0.2s ease;
}
.shot.add:hover { border-color: var(--accent); color: var(--accent); }
.shot.add input { display: none; }
.sa-icon { font-size: 20px; }

.agree-row { display: flex; font-size: 13px; margin: 0; }

.progress { display: flex; align-items: center; gap: 12px; margin-bottom: 0; }
.progress-bar { flex: 1 1 auto; max-width: 60%; margin: 0; }
.submit-row { display: flex; align-items: center; gap: 14px; flex-wrap: wrap; }
.submit-row .muted { font-size: 12.5px; }
/* 卡片直属的提交按钮行与上方内容拉开距离（.me-form 内的由父级 gap 负责） */
.form-card > .submit-row { margin-top: 16px; }

/* 第三方账号绑定 */
.bind-row { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; margin-top: 10px; }
.bind-status { display: flex; align-items: center; gap: 10px; font-size: 13.5px; }
.bind-status .muted { font-size: 12.5px; }
.bind-name { font-weight: 500; }

.warfr-loading { display: flex; align-items: center; justify-content: center; gap: 8px; padding: 24px 0; }
.warfr-list { display: flex; flex-direction: column; gap: 10px; max-height: 56vh; overflow-y: auto; }
.warfr-item {
  display: flex; align-items: center; gap: 12px;
  border: 1px solid var(--border-default); border-radius: var(--border-radius-large);
  padding: 10px 12px; background: var(--canvas-overlay);
  cursor: pointer; text-align: left; color: inherit;
}
.wi-cover { width: 84px; aspect-ratio: 16/10; border-radius: 6px; object-fit: cover; flex: 0 0 auto; background: var(--canvas-inset); }
.wi-cover.empty::after { content: '无封面'; font-size: 11px; color: var(--fg-subtle); display: flex; align-items: center; justify-content: center; height: 100%; }
.wi-info { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.wi-info b { font-size: 14px; }
.wi-info span { font-size: 12px; }
.wi-info p { margin: 0; font-size: 12px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
</style>
