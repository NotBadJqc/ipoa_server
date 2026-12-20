<script setup>
/**
 * 全局弹窗：Nuxt UI UModal 适配层。
 * 保持原有调用约定：<Modal :open :title :wide @close>…默认插槽…</Modal>
 * 内容区自带操作按钮，因此不使用默认 footer。
 */
import { computed } from 'vue'

const props = defineProps({
  open: Boolean,
  title: String,
  wide: Boolean,
})
const emit = defineEmits(['close'])

const proxy = computed({
  get: () => props.open,
  set: (v) => { if (!v) emit('close') },
})
</script>

<template>
  <UModal
    v-model:open="proxy"
    :title="title"
    :ui="{ content: wide ? 'sm:max-w-4xl' : 'sm:max-w-lg' }"
  >
    <template #body>
      <slot />
    </template>
  </UModal>
</template>
