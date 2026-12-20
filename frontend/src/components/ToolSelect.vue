<script setup>
/**
 * 创作工具选择器：Nuxt UI USelect 实现。
 * 对外 API 保持不变：props modelValue/disabled，emits update:modelValue/change。
 */
import { computed } from 'vue'

const props = defineProps({
  modelValue: { type: String, default: 'PowerPoint' },
  disabled: { type: Boolean, default: false },
})
const emit = defineEmits(['update:modelValue', 'change'])

const OPTIONS = [
  { value: 'PowerPoint', label: 'PowerPoint', sub: 'Microsoft 演示文稿', color: '#D24726', letter: 'P' },
  { value: 'Keynote', label: 'Keynote', sub: 'Apple 演示文稿', color: '#1C87F0', letter: 'K' },
  { value: 'WPS', label: 'WPS', sub: '金山 WPS 演示', color: '#2E6BE6', letter: 'W' },
]

const current = computed(() => OPTIONS.find((o) => o.value === props.modelValue) || OPTIONS[0])

function onChange(value) {
  if (value !== props.modelValue) {
    emit('update:modelValue', value)
    emit('change', value)
  }
}
</script>

<template>
  <USelect
    class="ts w-full"
    :model-value="modelValue"
    :items="OPTIONS"
    :disabled="disabled"
    @update:model-value="onChange"
  >
    <template #leading>
      <span class="ts-chip" :style="{ background: current.color }">{{ current.letter }}</span>
    </template>
    <template #item="{ item }">
      <span class="ts-option">
        <span class="ts-chip" :style="{ background: item.color }">{{ item.letter }}</span>
        <span class="ts-option-text">
          <span class="ts-option-label">{{ item.label }}</span>
          <span class="ts-option-sub">{{ item.sub }}</span>
        </span>
        <UIcon v-if="item.value === modelValue" name="i-lucide-check" class="ts-check" />
      </span>
    </template>
  </USelect>
</template>

<style scoped>
.ts-chip {
  flex: none;
  width: 22px;
  height: 22px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 6px;
  color: #fff;
  font-size: 12.5px;
  font-weight: 700;
  line-height: 1;
  letter-spacing: 0.2px;
}
.ts-option {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
}
.ts-option-text {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 1px;
  min-width: 0;
  text-align: left;
}
.ts-option-label {
  font-weight: 600;
  line-height: 1.3;
}
.ts-option-sub {
  font-size: 11.5px;
  color: var(--fg-subtle, #57606a);
  line-height: 1.3;
}
.ts-check {
  flex: none;
  font-size: 15px;
  color: var(--accent, #076b5b);
}
</style>
