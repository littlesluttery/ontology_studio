<script setup lang="ts">
import { ref } from 'vue'
import { ElMessage } from 'element-plus'

const props = withDefaults(
  defineProps<{
    code: string
    language?: string
    copyable?: boolean
    wrap?: boolean
  }>(),
  { language: 'text', copyable: true, wrap: true },
)

const copied = ref(false)

async function copy(): Promise<void> {
  try {
    await navigator.clipboard.writeText(props.code)
    copied.value = true
    ElMessage.success('已复制')
    setTimeout(() => {
      copied.value = false
    }, 1500)
  } catch {
    ElMessage.warning('浏览器未授权剪贴板访问')
  }
}
</script>

<template>
  <div class="ont-code">
    <div class="bar">
      <span class="lang">{{ language }}</span>
      <button v-if="copyable" type="button" class="copy" aria-label="复制代码" @click="copy">
        {{ copied ? '已复制' : '复制' }}
      </button>
    </div>
    <pre :class="{ wrap }"><code>{{ code }}</code></pre>
  </div>
</template>

<style scoped>
.ont-code {
  background: #0f172a;
  border-radius: 10px;
  overflow: hidden;
  color: #a5f3fc;
}
.bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 6px 12px;
  background: rgba(255, 255, 255, 0.04);
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
}
.lang {
  font-family: var(--font-mono);
  font-size: 10px;
  color: #64748b;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}
.copy {
  border: none;
  background: transparent;
  color: #7dd3fc;
  font-size: 10px;
  cursor: pointer;
}
pre {
  margin: 0;
  padding: 12px 14px;
  font-family: var(--font-mono);
  font-size: 10.5px;
  line-height: 1.7;
  overflow-x: auto;
}
pre.wrap {
  white-space: pre-wrap;
  word-break: break-word;
}
</style>
