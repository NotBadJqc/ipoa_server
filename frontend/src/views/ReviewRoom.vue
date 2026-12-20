<script setup>
/** 全屏审核页（独立路由，无侧边栏）：
 * 顶部返回栏 + 作品信息 / 评分操作上下排布，支持上一件/下一件连续评审。
 * 已评作品回填分数与评语，可直接修改更新。
 * 当前阶段全部评完后自动进入下一阶段队列。 */
import { computed, onMounted, ref, toRaw } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import http from '../api/http'
import { useAuth } from '../stores/auth'
import { useToast } from '../stores/toast'
import AiBlock from '../components/AiBlock.vue'
import Skeleton from '../components/Skeleton.vue'

const route = useRoute()
const router = useRouter()
const auth = useAuth()
const toast = useToast()

const STAGE_INFO = {
  prelim: { name: '作品初审', color: '#076b5b' },
  review: { name: '作品复审', color: '#8250df' },
  final: { name: '作品终审', color: '#bf8700' },
}
const stage = ref(['prelim', 'review', 'final'].includes(route.query.stage) ? route.query.stage : 'prelim')
const queue = ref([])
const idx = ref(0)
const detail = ref(null)
const standard = ref(null)
const dimsForm = ref({})
const comment = ref('')
const submitting = ref(false)
const detailLoading = ref(false)
const busyStatus = ref(false)

const cur = computed(() => queue.value[idx.value] || null)
const stageInfo = computed(() => STAGE_INFO[stage.value])
const isManager = computed(() => ['admin', 'superadmin'].includes(auth.user?.role))

const activeDims = computed(() => {
  if (!standard.value) return []
  if (stage.value === 'prelim') return standard.value.prelim_dims
  if (stage.value === 'review') {
    return detail.value?.work_type === 'adapt' ? standard.value.adapt_dims : standard.value.original_dims
  }
  return []
})
const dimsTotal = computed(() => {
  let t = 0
  for (const d of activeDims.value) t += Number(dimsForm.value[d.key] || 0)
  return Math.round(t * 10) / 10
})
const vbaVal = computed(() => Number(dimsForm.value.vba || 0))
const finalPreview = computed(() => {
  if (!detail.value) return 0
  return Math.round(Math.min(100, (detail.value.prelim_avg || 0) + (detail.value.review_avg || 0) + vbaVal.value) * 10) / 10
})
const myScore = computed(() => detail.value?.my_scores?.[stage.value] || null)
const alreadyScored = computed(() => !!myScore.value?.dims)
const passLine = computed(() => standard.value?.prelim_pass_line ?? 20)
const canPass = computed(() => dimsTotal.value > passLine.value)
const remaining = computed(() => queue.value.filter((i) => !i.my_scored).length)

async function loadQueue() {
  try {
    queue.value = await http.get(`/api/review/queue?stage=${stage.value}`)
    const sid = Number(route.query.sid)
    let at = queue.value.findIndex((i) => i.id === sid)
    if (at < 0) at = queue.value.findIndex((i) => !i.my_scored)
    if (at < 0) at = 0
    idx.value = at
    if (cur.value) await loadDetail(cur.value.id)
  } catch (e) { toast.error(e.message) }
}

async function loadDetail(id) {
  detailLoading.value = true
  try {
    detail.value = await http.get(`/api/review/submissions/${id}`)
    const mine = detail.value.my_scores?.[stage.value]
    dimsForm.value = mine?.dims ? { ...mine.dims } : {}
    comment.value = mine?.comment || ''
    if (stage.value === 'final' && dimsForm.value.vba == null) dimsForm.value.vba = 0
  } catch (e) { toast.error(e.message) } finally { detailLoading.value = false }
}

async function goto(i) {
  if (i < 0 || i >= queue.value.length) return
  idx.value = i
  await loadDetail(queue.value[i].id)
}
async function prev() { await goto(idx.value - 1) }
async function next() { await goto(idx.value + 1) }

const NEXT_STAGE = { prelim: 'review', review: 'final', final: null }

/** 把响应式 dimsForm 转为纯数据对象，避免序列化循环引用 */
function cleanDims() {
  const out = {}
  const raw = toRaw(dimsForm.value)
  for (const k of Object.keys(raw)) {
    const v = raw[k]
    out[k] = v === '' || v == null ? 0 : Number(v)
  }
  return out
}

async function submit() {
  if (!detail.value) return
  if (stage.value === 'prelim' || stage.value === 'review') {
    for (const d of activeDims.value) {
      if (dimsForm.value[d.key] == null || dimsForm.value[d.key] === '') {
        toast.error(`请为「${d.name}」打分`); return
      }
    }
  }
  submitting.value = true
  try {
    const dims = cleanDims()
    const payload = { stage: stage.value, dims, comment: comment.value }
    const r = await http.post(`/api/review/submissions/${detail.value.id}/score`, payload)
    // 更新本地队列已评状态
    const it = queue.value.find((q) => q.id === detail.value.id)
    if (it) {
      it.my_scored = true
      it.my_total = stage.value === 'final' ? r.final_total : r.total
    }
    detail.value.my_scores[stage.value] = {
      dims,
      total: stage.value === 'final' ? vbaVal.value : dimsTotal.value,
      comment: comment.value,
    }
    if (stage.value === 'final') {
      detail.value.final_total = r.final_total
      detail.value.final_avg = r.vba
      detail.value.prelim_avg = r.prelim_avg
      detail.value.review_avg = r.review_avg
    }
    if (stage.value === 'review') detail.value.review_avg = r.avg
    toast.success(alreadyScored.value ? '评分与评语已更新' : '提交成功')
    // 同阶段还有未评 → 跳下一件；本阶段全部评完 → 自动进入下一阶段队列
    const nextUnscored = queue.value.findIndex((q, i) => i > idx.value && !q.my_scored)
    if (nextUnscored >= 0) {
      await goto(nextUnscored)
    } else {
      const ns = NEXT_STAGE[stage.value]
      if (ns) {
        toast.success(`本阶段已全部评审完成，进入${STAGE_INFO[ns].name}队列`)
        stage.value = ns
        await loadQueue()
      } else {
        toast.success('所有阶段评审已全部完成 🎉')
      }
    }
  } catch (e) { toast.error(e.message) } finally { submitting.value = false }
}

async function markStatus(status) {
  busyStatus.value = true
  try {
    await http.post(`/api/review/submissions/${detail.value.id}/status`, { status, stage: stage.value })
    detail.value.status = status
    const it = queue.value.find((q) => q.id === detail.value.id)
    if (it) it.status = status
    toast.success('状态已更新')
    // 初审通过：系统自动完成复审分配，直接进入复审队列继续评审
    if (status === 'prelim_passed' && stage.value === 'prelim') {
      toast.success('已通过初审，作品已自动进入复审队列')
      stage.value = 'review'
      await loadQueue()
    }
  } catch (e) { toast.error(e.message) } finally { busyStatus.value = false }
}

function back() {
  router.push({ path: '/account/review', query: { tab: stage.value } })
}

function openLink(url) {
  if (url) window.open(url, '_blank', 'noopener')
}

function fmtSize(n) {
  if (!n) return ''
  if (n > 1024 * 1024) return (n / 1024 / 1024).toFixed(1) + ' MB'
  return Math.round(n / 1024) + ' KB'
}

onMounted(async () => {
  try {
    standard.value = await http.get('/api/public/scoring-standard')
  } catch (e) { /* 忽略，使用兜底 */ }
  await loadQueue()
})
</script>

<template>
  <div class="room" v-if="cur">
    <!-- 顶部栏 -->
    <header class="room-top">
      <UButton color="neutral" variant="soft" icon="i-lucide-arrow-left" @click="back">
        返回审核中心
      </UButton>
      <div class="rt-center">
        <span class="rt-stage" :style="{ '--sc': stageInfo.color }">{{ stageInfo.name }}</span>
        <span class="rt-count">{{ idx + 1 }} / {{ queue.length }}</span>
        <div class="rt-mini-bar"><i :style="{ width: (Math.round(((idx + 1) / queue.length) * 100)) + '%' }"></i></div>
        <span class="rt-remain muted">剩余未评 {{ remaining }}</span>
      </div>
      <div class="rt-nav">
        <UButton color="neutral" variant="soft" icon="i-lucide-arrow-left" :disabled="idx === 0" @click="prev">
          上一件
        </UButton>
        <UButton color="neutral" variant="soft" trailing-icon="i-lucide-arrow-right" :disabled="idx >= queue.length - 1" @click="next">
          下一件
        </UButton>
      </div>
    </header>

    <!-- 主体 -->
    <main class="room-body" v-if="detail && !detailLoading">
      <!-- 上：作品信息 -->
      <section class="rb-left">
        <div class="info-card">
          <div class="work-head">
            <h2>{{ detail.title }}</h2>
            <div class="badge-row">
              <UBadge size="sm" variant="soft" :color="detail.work_type === 'adapt' ? 'warning' : 'success'">{{ detail.work_type === 'adapt' ? '改编作品' : '原创作品' }}</UBadge>
              <UBadge v-if="detail.has_vba" size="sm" variant="soft" color="info">含 VBA 高级功能</UBadge>
              <UBadge
                size="sm"
                variant="soft"
                :color="detail.status === 'prelim_passed' ? 'success' : detail.status === 'submitted' ? 'warning' : 'error'"
              >
                {{ { submitted: '待初审', prelim_passed: '已过初审', prelim_failed: '未过初审', disqualified: '取消资格' }[detail.status] }}
              </UBadge>
            </div>
          </div>

          <div class="meta-grid">
            <div class="meta-item"><span class="meta-label">作者</span><span class="meta-value">{{ detail.author }}</span></div>
            <div class="meta-item"><span class="meta-label">创作软件</span><span class="meta-value">{{ detail.tool }}</span></div>
            <div class="meta-item"><span class="meta-label">版本</span><span class="meta-value">{{ detail.version }}</span></div>
            <div class="meta-item"><span class="meta-label">完成日期</span><span class="meta-value">{{ detail.finish_date || '—' }}</span></div>
            <div v-if="detail.work_type === 'adapt'" class="meta-item"><span class="meta-label">原作</span><span class="meta-value">{{ detail.adapt_from || '—' }}</span></div>
            <div class="meta-item"><span class="meta-label">QQ</span><span class="meta-value">{{ detail.qq || '—' }}</span></div>
          </div>

          <div v-if="detail.intro" class="intro-block">
            <div class="block-label">作品介绍</div>
            <p>{{ detail.intro }}</p>
          </div>

          <div class="file-row">
            <UButton v-if="detail.file_path" color="neutral" variant="soft" size="sm" icon="i-lucide-download" @click="openLink(detail.file_path)">
              源文件（{{ fmtSize(detail.file_size) }}）
            </UButton>
            <UButton v-if="detail.download_link" color="neutral" variant="soft" size="sm" icon="i-lucide-link" @click="openLink(detail.download_link)">
              外链下载
            </UButton>
          </div>

          <div v-if="detail.screenshots && detail.screenshots.length" class="shots">
            <div class="block-label">作品截图（{{ detail.screenshots.length }}）</div>
            <div class="shot-grid">
              <a v-for="(src, i) in detail.screenshots" :key="i" :href="src" target="_blank" rel="noopener">
                <img :src="src" :alt="'截图' + (i + 1)" loading="lazy" />
              </a>
            </div>
          </div>

          <AiBlock :ai="detail.ai" />
        </div>
      </section>

      <!-- 下：评分操作 -->
      <section class="rb-right">
        <div class="score-card">
          <div class="score-head">
            <span class="sh-title">{{ stageInfo.name }}评分</span>
            <UBadge v-if="alreadyScored" size="sm" color="success" variant="soft">
              <UIcon name="i-lucide-circle-check-big" />
              已评 · 可修改
            </UBadge>
            <UBadge v-else size="sm" color="warning" variant="soft">
              <UIcon name="i-lucide-clock" />
              待评
            </UBadge>
          </div>

          <!-- 初审 / 复审：维度滑块 -->
          <div v-if="stage !== 'final'" class="dims">
            <div v-for="d in activeDims" :key="d.key" class="dim">
              <div class="dim-head">
                <b>{{ d.name }}</b>
                <span class="dim-max">/ {{ d.max }} 分</span>
              </div>
              <p class="dim-hint muted">{{ d.hint }}</p>
              <div class="dim-input">
                <USlider
                  class="dim-slider"
                  :min="0"
                  :max="d.max"
                  :step="1"
                  v-model="dimsForm[d.key]"
                />
                <UInputNumber
                  class="dim-num"
                  :min="0"
                  :max="d.max"
                  :step="1"
                  v-model="dimsForm[d.key]"
                />
              </div>
            </div>
            <div class="dim-total">
              <span>本阶段合计</span><b>{{ dimsTotal }} 分</b>
              <span v-if="stage === 'prelim'" class="muted dim-line">（不超过 {{ passLine }} 分不予通过）</span>
            </div>
          </div>

          <!-- 终审：VBA + 总分核定 -->
          <div v-else class="dims">
            <div class="meta-grid total-readonly">
              <div class="meta-item"><span class="meta-label">初审均分</span><span class="meta-value">{{ Math.round((detail.prelim_avg || 0) * 10) / 10 }}</span></div>
              <div class="meta-item"><span class="meta-label">复审均分</span><span class="meta-value">{{ Math.round((detail.review_avg || 0) * 10) / 10 }}</span></div>
            </div>
            <UAlert v-if="!detail.review_n" color="warning" variant="soft" icon="i-lucide-triangle-alert" title="该作品尚未完成复审评分，暂不能终审。" class="final-warn" />
            <div class="dim">
              <div class="dim-head"><b>VBA 高级功能附加分</b><span class="dim-max">/ {{ standard?.vba_max || 10 }} 分</span></div>
              <p class="dim-hint muted">VBA 功能与 PPT 模拟的系统界面高度适配：无法运行或与主题无关 0 分；功能完整且含 2 项及以上实用功能、交互流畅 8-10 分。不含 VBA 请保持 0 分。</p>
              <div class="dim-input">
                <USlider
                  class="dim-slider"
                  :min="0"
                  :max="standard?.vba_max || 10"
                  :step="1"
                  v-model="dimsForm.vba"
                />
                <UInputNumber
                  class="dim-num"
                  :min="0"
                  :max="standard?.vba_max || 10"
                  :step="1"
                  v-model="dimsForm.vba"
                />
              </div>
            </div>
            <div class="final-total-box">
              <span>核定最终总分</span>
              <b>{{ finalPreview }} <i>/ 100</i></b>
            </div>
          </div>

          <!-- 评语 -->
          <div class="comment-block">
            <div class="block-label">评审评语</div>
            <UTextarea
              v-model="comment"
              autoresize
              :rows="4"
              :maxrows="12"
              placeholder="请填写评审意见（获奖作品公示时可能展示）"
            />
          </div>

          <!-- 提交 -->
          <UButton block size="lg" class="submit-btn" :loading="submitting" @click="submit">
            {{ submitting ? '提交中…' : (alreadyScored ? '更新评分与评语' : '提交评分') }}
          </UButton>

          <!-- 初审状态操作：须先提交本阶段评分 -->
          <div v-if="stage === 'prelim'" class="status-ops">
            <div class="block-label">初审结论 / 资格管理</div>
            <div class="status-btns">
              <UTooltip :text="alreadyScored ? '' : '提交评分后才能标记结果'">
                <span class="tip-wrap">
                  <UButton
                    color="success"
                    size="sm"
                    icon="i-lucide-circle-check"
                    :disabled="busyStatus || !alreadyScored || !canPass"
                    @click="markStatus('prelim_passed')"
                  >
                    标记通过初审
                  </UButton>
                </span>
              </UTooltip>
              <UTooltip :text="alreadyScored ? '' : '提交评分后才能标记结果'">
                <span class="tip-wrap">
                  <UButton
                    color="error"
                    size="sm"
                    icon="i-lucide-circle-x"
                    :disabled="busyStatus || !alreadyScored"
                    @click="markStatus('prelim_failed')"
                  >
                    标记未过初审
                  </UButton>
                </span>
              </UTooltip>
              <UButton color="error" variant="soft" size="sm" icon="i-lucide-ban" :disabled="busyStatus" @click="markStatus('disqualified')">
                取消资格
              </UButton>
            </div>
            <p v-if="!alreadyScored" class="muted status-tip">提交评分后才能标记结果。</p>
            <p v-else-if="!canPass" class="muted status-tip">当前合计未超过 {{ passLine }} 分，不能标记通过。</p>
          </div>
        </div>
      </section>
    </main>
    <main v-else class="room-body">
      <div class="skel-area"><Skeleton variant="card" /><Skeleton variant="text" :rows="6" /></div>
    </main>

    <!-- 底部导航 -->
    <footer class="room-foot">
      <UButton color="neutral" variant="soft" icon="i-lucide-arrow-left" :disabled="idx === 0" @click="prev">
        上一件
      </UButton>
      <span class="foot-title">{{ cur.title }}</span>
      <UButton color="neutral" variant="soft" trailing-icon="i-lucide-arrow-right" :disabled="idx >= queue.length - 1" @click="next">
        下一件
      </UButton>
    </footer>
  </div>

  <!-- 队列空 -->
  <div v-else class="room-empty">
    <div class="card empty-box">
      <UEmpty icon="i-lucide-inbox" title="本阶段暂无分配给你的作品" description="管理员完成分配后即可开始审核。">
        <template #actions>
          <UButton @click="back">返回审核中心</UButton>
        </template>
      </UEmpty>
    </div>
  </div>
</template>

<style scoped>
.room { height: 100vh; display: flex; flex-direction: column; background: var(--canvas-inset); }

/* 顶部栏 */
.room-top {
  flex: none; height: 58px;
  display: flex; align-items: center; justify-content: space-between;
  gap: 16px; padding: 0 20px;
  background: var(--canvas-overlay);
  border-bottom: 1px solid var(--border-default);
  position: sticky; top: 0; z-index: 20;
}
.rt-center { display: flex; align-items: center; gap: 12px; min-width: 0; }
.rt-stage {
  font-size: 13px; font-weight: 700; color: var(--sc);
  background: color-mix(in srgb, var(--sc) 10%, transparent);
  border-radius: 999px; padding: 4px 12px; white-space: nowrap;
}
.rt-count { font-size: 13px; font-weight: 600; white-space: nowrap; }
.rt-mini-bar { width: 120px; height: 6px; border-radius: 999px; background: var(--canvas-inset); overflow: hidden; }
.rt-mini-bar i { display: block; height: 100%; background: var(--accent); border-radius: 999px; transition: width 0.3s; }
.rt-remain { font-size: 12px; white-space: nowrap; }
.rt-nav { display: flex; gap: 8px; }

/* 主体上下排布：作品信息在上，评分操作在下 */
.room-body {
  flex: 1 1 auto; min-height: 0; overflow-y: auto;
  display: flex; flex-direction: column;
  gap: 16px; padding: 18px 22px 84px;
  max-width: 1100px; width: 100%; margin: 0 auto;
}
.rb-left, .rb-right { min-width: 0; width: 100%; }

.info-card, .score-card {
  background: var(--canvas-overlay);
  border: 1px solid var(--border-default);
  border-radius: var(--border-radius-large);
  padding: 20px;
}
.work-head h2 { margin: 0 0 8px; font-size: 20px; }
.badge-row { display: flex; gap: 6px; flex-wrap: wrap; }
.meta-grid {
  margin-top: 16px;
  display: grid; grid-template-columns: repeat(3, 1fr); gap: 1px;
  background: var(--border-muted);
  border: 1px solid var(--border-muted); border-radius: var(--border-radius-large);
  overflow: hidden;
}
.meta-item { background: var(--canvas-inset); padding: 9px 12px; display: flex; flex-direction: column; gap: 2px; font-size: 13px; min-width: 0; }
.meta-label { font-size: 11.5px; color: var(--fg-muted); }
.meta-value { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
@media (max-width: 720px) { .meta-grid { grid-template-columns: repeat(2, 1fr); } }
@media (max-width: 480px) { .meta-grid { grid-template-columns: 1fr; } }
.block-label { font-size: 13px; font-weight: 700; margin: 18px 0 8px; }
.intro-block p { margin: 0; font-size: 14px; line-height: 1.9; color: var(--fg-default); white-space: pre-wrap; }
.file-row { display: flex; gap: 10px; margin-top: 14px; flex-wrap: wrap; }
.shot-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(180px, 1fr)); gap: 10px; }
.shot-grid a { display: block; border-radius: var(--border-radius-large); overflow: hidden; border: 1px solid var(--border-muted); aspect-ratio: 16/10; }
.shot-grid img { width: 100%; height: 100%; object-fit: cover; transition: transform 0.25s; }
.shot-grid a:hover img { transform: scale(1.04); }

/* 评分 */
.score-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 4px; gap: 8px; }
.sh-title { font-size: 16px; font-weight: 700; }
.dims { display: flex; flex-direction: column; }
.dim { padding: 14px 0; border-bottom: 1px solid var(--border-muted); }
.dim-head { display: flex; align-items: baseline; justify-content: space-between; font-size: 14px; gap: 8px; }
.dim-max { font-size: 12px; color: var(--fg-muted); flex: 0 0 auto; }
.dim-hint { font-size: 12px; line-height: 1.7; margin: 5px 0 9px; }
.dim-input { display: flex; align-items: center; gap: 12px; }
.dim-slider { flex: 1 1 auto; margin: 4px 0; }
.dim-num { width: 96px; flex: 0 0 auto; }
.dim-total {
  display: flex; align-items: baseline; gap: 8px; flex-wrap: wrap;
  padding: 14px 0 4px; font-size: 14px;
}
.dim-total b { font-size: 20px; color: var(--accent); }
.dim-line { font-size: 11.5px; }

.total-readonly { margin: 10px 0 4px; grid-template-columns: repeat(2, 1fr); }
.final-warn { margin: 10px 0; }
.final-total-box {
  display: flex; align-items: center; justify-content: space-between;
  margin-top: 14px; padding: 14px 16px;
  background: linear-gradient(135deg, var(--accent-subtle), color-mix(in srgb, var(--accent) 6%, transparent));
  border: 1px solid color-mix(in srgb, var(--accent) 30%, transparent);
  border-radius: var(--border-radius-large); font-size: 14px; font-weight: 600;
}
.final-total-box b { font-size: 26px; color: var(--accent); }
.final-total-box i { font-size: 13px; color: var(--fg-muted); font-style: normal; }

.comment-block { margin-top: 4px; }
.submit-btn { margin-top: 12px; }

.status-ops { margin-top: 18px; padding-top: 14px; border-top: 1px solid var(--border-muted); }
.status-btns { display: flex; gap: 8px; flex-wrap: wrap; }
.status-btns .tip-wrap { display: inline-flex; }
.status-tip { font-size: 12px; margin: 8px 0 0; }

/* 底部栏 */
.room-foot {
  flex: none; height: 56px;
  display: flex; align-items: center; justify-content: space-between; gap: 14px;
  padding: 0 20px;
  background: var(--canvas-overlay); border-top: 1px solid var(--border-default);
  position: sticky; bottom: 0; z-index: 20;
}
.foot-title { font-size: 13px; font-weight: 600; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

.skel-area { display: flex; flex-direction: column; gap: 14px; width: 100%; max-width: 1100px; margin: 0 auto; }

.room-empty { height: 100vh; display: flex; align-items: center; justify-content: center; background: var(--canvas-inset); padding: 20px; }
.empty-box { max-width: 380px; text-align: center; padding: 36px; display: flex; flex-direction: column; gap: 10px; align-items: center; }
.empty-sub-text { margin: 6px 0 0; }

@media (max-width: 980px) {
  .rt-remain, .rt-mini-bar { display: none; }
}
</style>
