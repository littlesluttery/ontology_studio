<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import OntIcon from '@/components/base/OntIcon.vue'
import OntTag from '@/components/base/OntTag.vue'
import OntEmpty from '@/components/base/OntEmpty.vue'
import { useAppStore } from '@/stores/app'

const app = useAppStore()
const router = useRouter()

const unread = computed(() => app.unreadCount)

const kindTone: Record<string, 'o' | 'r' | 'b' | 't' | 'g'> = {
  approval: 'o',
  validation: 'r',
  drift: 'b',
  info: 't',
}

onMounted(() => {
  app.fetchNotifications().catch(() => undefined)
})

async function open(id: string, path: string): Promise<void> {
  await app.readNotification(id)
  if (path) {
    router.push(path)
  }
}
</script>

<template>
  <el-popover placement="bottom-end" :width="340" trigger="click" popper-class="notice-popover">
    <template #reference>
      <button class="top-ic" type="button" aria-label="通知中心">
        <OntIcon name="bell" :size="18" />
        <span v-if="unread > 0" class="rd" />
      </button>
    </template>
    <div class="notice">
      <div class="notice-head">
        <b>通知与待办</b>
        <span class="count">{{ unread }} 条未读</span>
      </div>
      <div v-if="app.notifications.length" class="notice-list">
        <button
          v-for="item in app.notifications"
          :key="item.id"
          type="button"
          class="notice-item"
          :class="{ read: item.read }"
          @click="open(item.id, item.path)"
        >
          <div class="line">
            <OntTag :tone="kindTone[item.kind] ?? 'gray'" size="small">{{ item.kind }}</OntTag>
            <b>{{ item.title }}</b>
          </div>
          <p>{{ item.body }}</p>
        </button>
      </div>
      <OntEmpty v-else compact description="暂无待办与告警" />
    </div>
  </el-popover>
</template>

<style scoped>
.top-ic {
  width: 34px;
  height: 34px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--color-text-2);
  cursor: pointer;
  position: relative;
  border: none;
  background: transparent;
}
.top-ic:hover {
  background: var(--color-bg);
}
.rd {
  position: absolute;
  top: 7px;
  right: 8px;
  width: 7px;
  height: 7px;
  background: var(--color-danger);
  border-radius: 50%;
  border: 2px solid #fff;
}
.notice-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 4px 4px 10px;
  border-bottom: 1px solid var(--color-border-2);
}
.notice-head b {
  font-size: 12px;
}
.count {
  font-size: 10px;
  color: var(--color-text-3);
}
.notice-list {
  max-height: 360px;
  overflow-y: auto;
}
.notice-item {
  display: block;
  width: 100%;
  text-align: left;
  border: none;
  background: transparent;
  border-bottom: 1px solid var(--color-border-2);
  padding: 10px 4px;
  cursor: pointer;
}
.notice-item:hover {
  background: var(--color-bg);
}
.notice-item.read {
  opacity: 0.62;
}
.line {
  display: flex;
  align-items: center;
  gap: 6px;
}
.line b {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--color-text);
}
.notice-item p {
  font-size: 10.5px;
  color: var(--color-text-2);
  margin-top: 4px;
  line-height: 1.6;
}
</style>
