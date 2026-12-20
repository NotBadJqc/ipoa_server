<script setup>
/** AI 建议方块：AI 建议 xxx分 评语：xxxxxxxx（数据来自后端 _ai_block / serialize ai） */
import { computed } from 'vue'

const props = defineProps({ ai: { type: Object, default: null } })

const status = computed(() => props.ai?.status || 'pending')
const done = computed(() => status.value === 'done')
const dims = computed(() => (done.value && Array.isArray(props.ai?.detail?.dims) ? props.ai.detail.dims : []))
</script>

<template>
  <UAlert
    class="ai-block"
    :class="{ done, spin: status === 'running' }"
    color="info"
    variant="soft"
    icon="i-lucide-sparkles"
    :ui="{ root: 'items-start', icon: 'ai-icon' }"
  >
    <template #title>
      <div class="ai-head">
        <strong>AI 建议</strong>
        <template v-if="done">
          <span class="ai-score">{{ Math.round(ai.score * 10) / 10 }} 分</span>
          <UBadge size="sm" variant="soft" :color="ai.detail?.prelim_pass === false ? 'error' : 'success'">
            {{ ai.detail?.prelim_pass === false ? '初评不予通过' : '初评通过' }}
          </UBadge>
        </template>
        <UBadge v-else-if="status === 'running'" size="sm" variant="soft" color="info">
          <UIcon name="i-lucide-loader-circle" class="ai-mini-spin animate-spin" />
          评分中…
        </UBadge>
        <UBadge v-else-if="status === 'failed'" size="sm" variant="soft" color="error">AI 评分失败</UBadge>
        <UBadge v-else size="sm" variant="soft" color="neutral">排队中</UBadge>
      </div>
    </template>
    <template #description>
      <div class="ai-body">
        <p v-if="done" class="ai-comment"><b>评语：</b>{{ ai.comment }}</p>
        <p v-else-if="status === 'failed'" class="ai-comment text-danger"><b>原因：</b>{{ ai.error || '未知错误' }}</p>
        <div v-if="dims.length" class="ai-dims">
          <div v-for="(d, i) in dims" :key="i" class="ai-dim" :title="d.comment">
            <span class="ai-dim-name">{{ d.name }}</span>
            <span class="ai-dim-score">{{ d.score }}/{{ d.max }}</span>
          </div>
        </div>
        <p v-if="done && ai.detail" class="ai-sum muted">
          基础 {{ ai.detail.prelim_total }} + 分类 {{ ai.detail.category_total }} + VBA {{ ai.detail.vba_bonus }} = {{ ai.detail.score }} 分（满分 100）
        </p>
      </div>
    </template>
  </UAlert>
</template>

<style scoped>
.ai-block {
  border: 1px solid var(--border-muted);
  border-radius: var(--border-radius-large);
  background:
    radial-gradient(1200px 200px at 0% 0%, color-mix(in srgb, var(--accent) 6%, transparent), transparent),
    var(--canvas-subtle);
  animation: blurIn 0.5s ease both;
}
.ai-icon { font-size: 15px; margin-top: 2px; color: var(--accent); }
.ai-mini-spin { display: inline-flex; margin-right: 5px; font-size: 12px; }
.ai-body { min-width: 0; }
.ai-head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.ai-score {
  font-size: 20px;
  font-weight: 700;
  color: var(--accent);
  font-variant-numeric: tabular-nums;
}
.ai-comment { margin: 8px 0 0; font-size: 13.5px; color: var(--fg-default); line-height: 1.7; }
.ai-comment b { color: var(--fg-subtle); font-weight: 600; }
.ai-dims { display: grid; grid-template-columns: repeat(auto-fill, minmax(180px, 1fr)); gap: 6px; margin-top: 10px; }
.ai-dim {
  display: flex;
  justify-content: space-between;
  gap: 8px;
  font-size: 12.5px;
  padding: 5px 10px;
  background: var(--canvas-overlay);
  border: 1px solid var(--border-muted);
  border-radius: 8px;
}
.ai-dim-name { color: var(--fg-subtle); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ai-dim-score { font-weight: 600; font-variant-numeric: tabular-nums; }
.ai-sum { margin: 10px 0 0; font-size: 12.5px; }
</style>
