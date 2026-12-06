<script setup lang="ts">
withDefaults(
  defineProps<{
    content: string
    placement?: 'top' | 'bottom' | 'left' | 'right'
    maxWidth?: string
  }>(),
  { placement: 'top', maxWidth: '320px' },
)
</script>

<template>
  <el-tooltip :content="content" :placement="placement" effect="dark" popper-class="ont-tooltip" :show-after="150">
    <span class="trigger" :aria-label="content">
      <slot>{{ content }}</slot>
    </span>
  </el-tooltip>
</template>

<style scoped>
.trigger {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}
</style>

<style>
.ont-tooltip {
  max-width: 320px;
  font-size: 11px;
  line-height: 1.6;
}
</style>
