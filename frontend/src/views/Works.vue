<script setup>
import { computed, onMounted, ref } from 'vue'
import http from '../api/http'
import { useAuth, fetchMeta } from '../stores/auth'
import { useToast } from '../stores/toast'
import Skeleton from '../components/Skeleton.vue'

const auth = useAuth()
const toast = useToast()
const works = ref([])
const loading = ref(true)
const votesLeft = ref(null)
const q = ref('')
const typeFilter = ref('all')
const typeOptions = [
  { label: '全部类型', value: 'all' },
  { label: '原创作品', value: 'original' },
  { label: '改编作品', value: 'adapt' },
]

async function load() {
  loading.value = true
  try {
    works.value = await http.get('/api/public/works')
  } catch (e) {
    toast.error(e.message)
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  load()
  fetchMeta()
})

const stage = computed(() => auth.meta?.stage || 'submission')
const isVoteStage = computed(() => stage.value === 'vote')
const stageText = computed(() => {
  if (!auth.meta) return ''
  return auth.meta.stage_labels?.[stage.value] || ''
})

const filtered = computed(() => {
  let list = works.value
  if (typeFilter.value !== 'all') list = list.filter((w) => w.work_type === typeFilter.value)
  const kw = q.value.trim().toLowerCase()
  if (kw) list = list.filter((w) => (w.title || '').toLowerCase().includes(kw) || (w.author || '').toLowerCase().includes(kw))
  return list
})

async function vote(w) {
  if (!auth.user) {
    toast.info('请先登录后投票')
    return
  }
  try {
    const d = await http.post(`/api/public/works/${w.id}/vote`)
    w.votes = d.votes
    w.voted = true
    votesLeft.value = d.left
    toast.success('投票成功！')
  } catch (e) {
    toast.error(e.message)
  }
}

function cover(w) {
  return (w.screenshots && w.screenshots[0]) || null
}
</script>

<template>
  <div class="container works-page">
    <div class="row-between page-head blur-in">
      <div>
        <h2>作品与投票</h2>
        <p class="muted">
          展示通过初审的参赛作品
          <template v-if="isVoteStage">—— 投票进行中，每位用户每日 1 票、全程共 3 票</template>
          <template v-else>（当前阶段：{{ stageText || '未开始' }}）</template>
        </p>
      </div>
      <div class="row">
        <UBadge v-if="isVoteStage && votesLeft !== null" color="success" variant="soft" size="sm" icon="i-lucide-flame" class="votes-left">
          剩余 {{ votesLeft }} 票
        </UBadge>
        <UInput
          v-model="q"
          class="search"
          placeholder="搜索作品 / 作者…"
          icon="i-lucide-search"
        />
        <USelect v-model="typeFilter" :items="typeOptions" class="type-select" />
      </div>
    </div>

    <div v-if="loading" class="work-grid">
      <Skeleton v-for="i in 6" :key="i" variant="card" />
    </div>
    <div v-else-if="!filtered.length" class="empty blur-in">
      <UEmpty title="暂无作品" icon="i-lucide-inbox" />
    </div>

    <div v-else class="work-grid">
      <div
        v-for="(w, i) in filtered"
        :key="w.id"
        class="card work-card blur-in"
        :style="{ animationDelay: `${Math.min(i, 8) * 50}ms` }"
      >
        <div class="work-cover">
          <img v-if="cover(w)" :src="cover(w)" :alt="w.title" loading="lazy" />
          <div v-else class="cover-empty">
            <svg viewBox="0 0 24 24" width="34" height="34" fill="none" stroke="currentColor" stroke-width="1.4"><rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 15l4-4 5 5 4-4 5 5"/></svg>
          </div>
          <UBadge class="type-badge" size="sm" variant="soft" :color="w.work_type === 'adapt' ? 'warning' : 'success'">
            {{ w.work_type === 'adapt' ? '改编' : '原创' }}
          </UBadge>
          <UBadge v-if="w.award" color="warning" variant="solid" size="sm" class="award-float">{{ w.award }}</UBadge>
        </div>
        <div class="work-body">
          <h3 class="work-title">{{ w.title }}</h3>
          <p class="muted work-intro">{{ w.intro }}</p>
          <div class="row-between work-foot">
            <span class="muted author">
              <img v-if="w.author_avatar" :src="w.author_avatar" class="mini-avatar" alt="" />
              {{ w.author }}
            </span>
            <span class="muted" v-if="w.version">{{ w.version }}</span>
          </div>
          <div class="row-between vote-row">
            <span class="votes">
              <UIcon name="i-lucide-thumbs-up" class="vote-icon" />
              {{ w.votes }} 票
            </span>
            <UButton
              size="sm"
              :variant="w.voted ? 'outline' : 'solid'"
              :disabled="w.voted || !isVoteStage"
              icon="i-lucide-thumbs-up"
              @click="vote(w)"
            >
              {{ w.voted ? '已投票' : isVoteStage ? '投一票' : '未开放投票' }}
            </UButton>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.works-page { padding-top: 36px; }
.page-head { margin-bottom: 22px; flex-wrap: wrap; }
.page-head h2 { margin: 0 0 4px; }
.page-head p { margin: 0; font-size: 13.5px; }
.search { width: 200px; }
.type-select { width: 130px; }
.empty {
  display: flex; flex-direction: column; align-items: center; gap: 10px;
  padding: 70px 0; color: var(--fg-subtle);
}
.work-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(290px, 1fr)); gap: 16px; }
.work-card { display: flex; flex-direction: column; overflow: hidden; transition: transform 0.25s cubic-bezier(0.16, 1, 0.3, 1), box-shadow 0.25s ease; }
.work-card:hover { transform: translateY(-4px); box-shadow: var(--shadow-md); }
.work-cover { position: relative; aspect-ratio: 16/9; background: var(--canvas-inset); overflow: hidden; }
.work-cover img { width: 100%; height: 100%; object-fit: cover; display: block; transition: transform 0.4s cubic-bezier(0.16, 1, 0.3, 1); }
.work-card:hover .work-cover img { transform: scale(1.04); }
.cover-empty { display: flex; align-items: center; justify-content: center; height: 100%; color: var(--border-default); }
.type-badge { position: absolute; top: 10px; left: 10px; }
.award-float { position: absolute; top: 10px; right: 10px; }
.work-body { padding: 14px 16px 16px; display: flex; flex-direction: column; gap: 8px; flex: 1; }
.work-title { margin: 0; font-size: 15.5px; }
.work-intro { margin: 0; font-size: 12.5px; line-height: 1.6; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; flex: 1; }
.work-foot { font-size: 12.5px; }
.author { display: inline-flex; align-items: center; gap: 6px; }
.mini-avatar { width: 18px; height: 18px; border-radius: 50%; object-fit: cover; }
.vote-row { border-top: 1px solid var(--border-muted); padding-top: 10px; }
.votes { display: inline-flex; align-items: center; gap: 5px; font-size: 13.5px; font-weight: 600; font-variant-numeric: tabular-nums; }
.vote-icon { width: 15px; height: 15px; }
</style>
