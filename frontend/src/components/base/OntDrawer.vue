<script setup lang="ts">
withDefaults(
  defineProps<{
    modelValue: boolean
    title?: string
    width?: string | number
    direction?: 'ltr' | 'rtl' | 'btt' | 'ttb'
  }>(),
  { width: 420, direction: 'rtl' },
)

const emit = defineEmits<{
  'update:modelValue': [value: boolean]
}>()
</script>

<template>
  <el-drawer
    :model-value="modelValue"
    :title="title"
    :size="width"
    :direction="direction"
    destroy-on-close
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div class="drawer-body">
      <slot />
    </div>
    <template v-if="$slots.footer" #footer>
      <slot name="footer" />
    </template>
  </el-drawer>
</template>

<style scoped>
.drawer-body {
  padding: 18px 20px;
  overflow-y: auto;
}
</style>
