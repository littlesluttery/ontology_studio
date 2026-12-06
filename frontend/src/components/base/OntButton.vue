<script setup lang="ts">
import OntIcon from './OntIcon.vue'

withDefaults(
  defineProps<{
    type?: 'primary' | 'success' | 'warning' | 'danger' | 'info' | 'default' | 'text'
    size?: 'large' | 'default' | 'small'
    loading?: boolean
    disabled?: boolean
    danger?: boolean
    icon?: string
    plain?: boolean
    block?: boolean
  }>(),
  { type: 'default', size: 'default', loading: false, disabled: false, danger: false, plain: false, block: false },
)
</script>

<template>
  <el-button
    class="ont-button"
    :class="{ block }"
    :type="type"
    :size="size"
    :loading="loading"
    :disabled="disabled"
    :plain="plain"
  >
    <OntIcon v-if="icon" :name="icon" :size="13" />
    <span v-if="$slots.default" class="label"><slot /></span>
  </el-button>
</template>

<style scoped>
.ont-button {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}
.ont-button.block {
  width: 100%;
  justify-content: center;
}
.label {
  display: inline-block;
}
:deep(.el-button + .el-button) {
  margin-left: 0;
}
</style>
