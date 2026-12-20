<script setup>
/** 审核中心：按评委的阶段标记展示「初审 / 复审 / 终审」三个标签。
 * 仅显示系统分配给当前评委的作品，区分已评 / 未评；
 * 「开始 / 继续审核」进入无侧边栏的全屏审核页 ReviewRoom。 */
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import http from '../api/http'
import { useAuth } from '../stores/auth'
import { useToast } from '../stores/toast'
import Skeleton from '../components/Skeleton.vue'

const route = useRoute()
const router = useRouter()
const auth = useAuth()
const toast = useToast()

const STAGE_DEFS = [
  { key: 'prelim', name: '作品初审', desc: '通用基础评分，满分 50 分' },
  { key: 'review', name: '作品复审', desc: '分类特色评分，满分 50 分' },
  { key: 'final', name: '作品终审', desc: 'VBA 附加分与最终总分核定' },
]
const myTags = computed(() => auth.user?.review_stages || [])
const stages = computed(() => STAGE_DEFS.filter((s) => myTags.value.includes(s.key)))
const stage = ref(normalizeTab(route.query.tab))
// 无 tab 参数时把默认选项卡写回 URL，保证侧边栏选中态可匹配
if (route.query.tab !== stage.value) router.replace({ query: { ...route.query, tab: stage.value } })

function normalizeTab(t) {
  const allow = stages.value.length ? stages.value.map((s) => s.key) : ['prelim']
  return typeof t === 'string' && allow.includes(t) ? t : allow[0]
}
watch(() => route.query.tab, (t) => {
  const n = normalizeTab(t)
  if (n !== stage.value) { stage.value = n; load() }
})
watch(stages, () => { if (!stages.value.find((s) => s.key === stage.value)) { stage.value = stages.value[0]?.key || 'prelim'; load() } })

const items = ref([])
const loading = ref(false)
const filter = ref('pending') // pending | done | all
const currentStageDef = computed(() => STAGE_DEFS.find((s) => s.key === stage.value))

const tabItems = computed(() => stages.value.map((s) => ({ label: s.name, value: s.key, slot: 'stage' })))
const filterItems = computed(() => [
  { label: `未评 (${pending.value.length})`, value: 'pending' },
  { label: `已评 (${scored.value.length})`, value: 'done' },
  { label: `全部 (${items.value.length})`, value: 'all' },
])

const scored = computed(() => items.value.filter((i) => i.my_scored))
const pending = computed(() => items.value.filter((i) => !i.my_scored))
const shown = computed(() => {
  if (filter.value === 'pending') return pending.value
  if (filter.value === 'done') return scored.value
  return items.value
})
const pct = computed(() => items.value.length ? Math.round((scored.value.length / items.value.length) * 100) : 0)
const startLabel = computed(() => (scored.value.length === 0 ? '开始审核' : pending.value.length ? '继续审核' : '查看 / 修改已评'))

async function load() {
  loading.value = true
  try {
    items.value = await http.get(`/api/review/queue?stage=${stage.value}`)
  } catch (e) { toast.error(e.message) } finally { loading.value = false }
}

function onStageChange(key) {
  router.replace({ query: { tab: key } })
  stage.value = key
  load()
}

function enterRoom(item) {
  const q = { stage: stage.value }
  if (item) q.sid = String(item.id)
  router.push({ name: 'review-room', query: q })
}
function startReview() {
  // 未评完从未评第一件开始；全部评完则从第一件开始（可改分）
  enterRoom(pending.value[0] || items.value[0])
}

load()
</script>

<template>
  <div class="review-page">
    <div class="page-head blur-in">
      <h2>审核中心</h2>
      <p class="muted">仅显示分配给你的作品；同一作品的初审、复审、终审由不同评委完成</p>
    </div>

    <!-- 阶段切换 -->
    <UTabs
      v-if="stages.length"
      class="stage-tabs blur-in"
      variant="pill"
      :items="tabItems"
      :model-value="stage"
      :ui="{ content: 'hidden' }"
      @update:model-value="onStageChange"
    >
      <template #stage="{ item }">
        <span class="st-title">
          <i class="st-dot" :class="'dot-' + item.value" aria-hidden="true"></i>{{ item.label }}
        </span>
      </template>
    </UTabs>
    <div v-if="!stages.length" class="card empty-card">
      <UEmpty icon="i-lucide-inbox" title="暂无审核阶段标记" description="你当前还没有任何审核阶段标记，请联系管理员在「用户管理」中为你勾选 初审 / 复审 / 终审审核员。" />
    </div>

    <template v-else>
      <!-- 进度 + 开始审核 -->
      <div class="card hero-card blur-in">
        <div class="hc-info">
          <div class="hc-title">{{ currentStageDef?.name }}</div>
          <div class="muted">{{ currentStageDef?.desc }}</div>
          <div class="hc-progress">
            <UProgress v-model="pct" size="sm" class="hc-bar" />
            <span class="hc-count"><b>{{ scored.length }}</b> / {{ items.length }} 已评</span>
          </div>
        </div>
        <UButton size="lg" icon="i-lucide-play" class="hc-btn" :disabled="!items.length" @click="startReview">
          {{ startLabel }}
        </UButton>
      </div>

      <!-- 过滤 -->
      <URadioGroup v-model="filter" :items="filterItems" orientation="horizontal" class="filter-row" />

      <!-- 作品队列 -->
      <div v-if="loading" class="skel-area">
        <Skeleton variant="list" :rows="4" />
      </div>
      <div v-else-if="!items.length" class="card empty-card">
        <UEmpty
          icon="i-lucide-inbox"
          :title="`暂无分配给你的${currentStageDef?.name || ''}作品`"
          description="管理员完成随机分配后将出现在这里。"
        />
      </div>
      <div v-else-if="!shown.length" class="card empty-card">
        <UEmpty icon="i-lucide-inbox" title="该筛选下暂无作品" />
      </div>
      <div v-else class="queue">
        <div
          v-for="it in shown"
          :key="it.id"
          class="card queue-item"
          :class="{ done: it.my_scored }"
          role="button"
          tabindex="0"
          @click="enterRoom(it)"
          @keyup.enter="enterRoom(it)"
        >
          <div class="qi-cover">
            <img v-if="it.screenshots && it.screenshots[0]" :src="it.screenshots[0]" alt="" />
            <span v-else class="qi-noimg">PPT</span>
          </div>
          <div class="qi-main">
            <div class="qi-title">
              {{ it.title }}
              <UBadge size="sm" variant="soft" :color="it.work_type === 'adapt' ? 'warning' : 'success'">{{ it.work_type === 'adapt' ? '改编' : '原创' }}</UBadge>
              <UBadge v-if="it.has_vba" size="sm" variant="soft" color="info">VBA</UBadge>
            </div>
            <div class="muted qi-sub">{{ it.author }} · {{ it.tool }} · {{ it.version }}</div>
          </div>
          <div class="qi-side">
            <span v-if="it.my_scored" class="qi-state scored">
              <UIcon name="i-lucide-circle-check-big" class="qis-icon" />
              已评 {{ it.my_total }} 分
            </span>
            <span v-else class="qi-state pending">
              <UIcon name="i-lucide-clock" class="qis-icon" />
              待评审
            </span>
            <span class="qi-go">
              {{ it.my_scored ? '修改' : '去评分' }}
              <UIcon name="i-lucide-chevron-right" class="qig-icon" />
            </span>
          </div>
        </div>
      </div>
    </template>
  </div>
</template>

<style scoped>
.page-head { margin-bottom: 16px; }
.page-head h2 { margin: 0 0 4px; }

/* 阶段页签 */
.stage-tabs { margin-bottom: 6px; }
.st-title { display: inline-flex; align-items: center; gap: 8px; }
.st-dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; background: currentColor; }
.dot-prelim { color: var(--accent); }
.dot-review { color: #8250df; }
.dot-final { color: #bf8700; }

.hero-card {
  display: flex; align-items: center; justify-content: space-between; gap: 20px;
  padding: 20px 22px; margin-bottom: 14px; flex-wrap: wrap;
}
.hc-title { font-size: 17px; font-weight: 700; margin-bottom: 3px; }
.hc-progress { display: flex; align-items: center; gap: 12px; margin-top: 12px; max-width: 420px; }
.hc-bar { flex: 1; margin: 0; }
.hc-count { font-size: 13px; color: var(--fg-muted); white-space: nowrap; }
.hc-btn { display: inline-flex; align-items: center; gap: 8px; }

.filter-row { margin-bottom: 12px; }

.queue { display: flex; flex-direction: column; gap: 10px; }
.queue-item {
  display: flex; align-items: center; gap: 14px;
  padding: 12px 16px; text-align: left; width: 100%;
  cursor: pointer; transition: transform 0.15s ease, box-shadow 0.15s ease, border-color 0.15s ease;
}
.queue-item:hover { transform: translateY(-1px); box-shadow: var(--shadow-md); border-color: var(--border-muted); }
.queue-item:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.qi-cover {
  flex: 0 0 64px; width: 64px; height: 48px; border-radius: 8px; overflow: hidden;
  background: var(--canvas-inset); display: flex; align-items: center; justify-content: center;
}
.qi-cover img { width: 100%; height: 100%; object-fit: cover; }
.qi-noimg { font-size: 11px; color: var(--fg-subtle); font-weight: 700; letter-spacing: 1px; }
.qi-main { flex: 1 1 auto; min-width: 0; }
.qi-title { font-weight: 700; font-size: 14.5px; display: flex; gap: 6px; align-items: center; flex-wrap: wrap; }
.qi-sub { font-size: 12.5px; margin-top: 3px; }
.qi-side { flex: none; display: flex; flex-direction: column; align-items: flex-end; gap: 5px; }
.qi-state { display: inline-flex; align-items: center; gap: 5px; font-size: 13px; font-weight: 600; }
.qi-state .qis-icon { font-size: 15px; }
.qi-state.scored { color: var(--success); }
.qi-state.pending { color: var(--warn); }
.qi-go { display: inline-flex; align-items: center; gap: 3px; font-size: 12.5px; color: var(--accent); }
.qi-go .qig-icon { font-size: 14px; }
.queue-item.done .qi-go { color: var(--fg-muted); }

.empty-card { padding: 28px; text-align: center; font-size: 14px; }
.empty-sub-text { margin: 6px 0 0; }
.skel-area { display: flex; flex-direction: column; gap: 10px; }
</style>
