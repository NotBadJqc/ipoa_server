<script setup>
import { computed, onMounted, ref } from 'vue'
import http from '../api/http'
import { useAuth, fetchMeta } from '../stores/auth'
import { useToast } from '../stores/toast'
import Skeleton from '../components/Skeleton.vue'

const auth = useAuth()
const toast = useToast()
const list = ref([])
const loading = ref(true)

onMounted(async () => {
  fetchMeta()
  try {
    list.value = await http.get('/api/public/results')
  } catch (e) {
    toast.error(e.message)
  } finally {
    loading.value = false
  }
})

const ORDER = ['一等奖', '二等奖', '三等奖', '优秀奖']
const stage = computed(() => auth.meta?.stage || 'submission')
const showNote = computed(() => !['publicize', 'ended'].includes(stage.value))

/** 按综合奖项分组（叠加特别奖项的作品保留展示标签） */
const groups = computed(() => {
  const g = []
  for (const name of ORDER) {
    const items = list.value.filter((w) => (w.award || '').includes(name))
    if (items.length) g.push({ name, items })
  }
  const rest = list.value.filter((w) => !ORDER.some((n) => (w.award || '').includes(n)))
  if (rest.length) g.push({ name: '入围作品', items: rest })
  return g
})

function medal(i) {
  return ['🥇', '🥈', '🥉'][i] || null
}
</script>

<template>
  <div class="container results-page">
    <div class="page-head blur-in">
      <h2>结果公示</h2>
      <p class="muted">按终审得分排序（初审均分 + 分类特色 + VBA 附加，满分 100）</p>
    </div>

    <div v-if="showNote" class="notice glass blur-in">
      <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 8v.01M12 12v4"/></svg>
      赛事尚未进入公示阶段，以下内容仅为通过初审的作品展示。
    </div>

    <div v-if="loading" class="award-skel">
      <Skeleton v-for="i in 3" :key="i" variant="card" />
    </div>
    <div v-else-if="!list.length" class="empty blur-in">
      <UEmpty title="暂无公示结果" icon="i-lucide-inbox" />
    </div>

    <section v-for="g in groups" :key="g.name" class="award-group">
      <h3 class="group-title blur-in">
        <UBadge color="warning" variant="soft" size="lg">{{ g.name }}</UBadge>
        <span class="muted">{{ g.items.length }} 件</span>
      </h3>
      <div class="result-grid">
        <div
          v-for="(w, i) in g.items"
          :key="w.id"
          class="card result-card blur-in"
          :style="{ animationDelay: `${Math.min(i, 8) * 50}ms` }"
        >
          <div class="rank" :class="`rank-${i < 3 ? i + 1 : 'n'}`">{{ i < 3 ? medal(i) : i + 1 }}</div>
          <div class="rc-cover">
            <img v-if="w.screenshots?.[0]" :src="w.screenshots[0]" :alt="w.title" loading="lazy" />
          </div>
          <div class="rc-body">
            <div class="row-between">
              <b class="rc-title">{{ w.title }}</b>
              <span class="rc-score">{{ w.final_total != null ? Number(w.final_total).toFixed(1) : '—' }}<i>分</i></span>
            </div>
            <p class="muted rc-meta">
              {{ w.author }} · {{ w.work_type === 'adapt' ? '改编' : '原创' }}
              <template v-if="w.votes"> · {{ w.votes }} 票</template>
            </p>
            <div v-if="w.award" class="rc-awards">
              <UBadge
                v-for="a in w.award.split('、')"
                :key="a"
                size="sm"
                color="warning"
                :variant="a.includes('人气') || a.includes('黑马') ? 'soft' : 'solid'"
              >{{ a }}</UBadge>
            </div>
            <div v-if="w.judge_comment" class="rc-judge">
              <span class="rc-judge-label">评委意见</span>
              <p>{{ w.judge_comment }}</p>
            </div>
          </div>
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped>
.results-page { padding-top: 36px; }
.page-head h2 { margin: 0 0 4px; }
.page-head p { margin: 0 0 18px; font-size: 13.5px; }
.notice {
  display: flex; align-items: center; gap: 8px;
  padding: 12px 18px; border-radius: var(--border-radius-large);
  color: var(--warn); font-size: 13.5px; margin-bottom: 24px;
}
.empty { display: flex; flex-direction: column; align-items: center; gap: 10px; padding: 70px 0; color: var(--fg-subtle); }
.award-group { margin-top: 34px; }
.group-title { display: flex; align-items: center; gap: 10px; font-size: 16px; margin-bottom: 14px; }
.result-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 14px; }
.result-card { transition: transform 0.25s cubic-bezier(0.16, 1, 0.3, 1), box-shadow 0.25s ease; position: relative; padding: 14px; display: flex; gap: 12px; align-items: flex-start; }
.result-card:hover { transform: translateY(-3px); box-shadow: var(--shadow-md); }
.rank {
  width: 30px; height: 30px; flex: 0 0 auto;
  border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  font-weight: 700; font-size: 14px;
  background: var(--canvas-inset); color: var(--fg-muted);
  border: 1px solid var(--border-muted);
}
.rank-1 { background: linear-gradient(135deg, #fdf6dd, #f7e7a9); border-color: #e6cf7a; }
.rank-2 { background: linear-gradient(135deg, #f1f3f5, #dde1e6); border-color: #c3cad2; }
.rank-3 { background: linear-gradient(135deg, #fbeade, #f0cdb4); border-color: #ddb28f; }
.rc-cover { width: 108px; aspect-ratio: 16/10; border-radius: 8px; overflow: hidden; background: var(--canvas-inset); flex: 0 0 auto; }
.rc-cover img { width: 100%; height: 100%; object-fit: cover; }
.rc-body { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 5px; }
.rc-title { font-size: 14.5px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.rc-score { font-size: 18px; font-weight: 700; color: var(--accent); font-variant-numeric: tabular-nums; }
.rc-score i { font-style: normal; font-size: 11px; color: var(--fg-muted); margin-left: 2px; }
.rc-meta { margin: 0; font-size: 12.5px; }
.rc-awards { display: flex; gap: 5px; flex-wrap: wrap; }
.rc-judge { margin-top: 8px; padding-top: 8px; border-top: 1px dashed var(--border-muted); }
.rc-judge-label { font-size: 11px; font-weight: 600; color: var(--accent); letter-spacing: 0.5px; }
.rc-judge p { margin: 4px 0 0; font-size: 12.5px; line-height: 1.7; color: var(--fg-muted); }
.award-skel { display: flex; flex-direction: column; gap: 14px; }
</style>
