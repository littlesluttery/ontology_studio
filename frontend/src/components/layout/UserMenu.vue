<script setup lang="ts">
import { computed } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useRouter } from 'vue-router'
import { ROLE_LABELS, useAuthStore } from '@/stores/auth'
import { usePermission } from '@/composables/usePermission'
import type { RoleName } from '@/types/auth'

const auth = useAuthStore()
const permission = usePermission()
const router = useRouter()

const user = computed(() => auth.user)
const initials = computed(() => user.value?.avatar ?? '本')
const activeRole = computed(() => user.value?.activeRole ?? user.value?.roles[0])
const canWrite = computed(() => permission.canEditModel.value)

async function switchTo(role: RoleName): Promise<void> {
  await auth.changeRole(role)
  ElMessage.success(`已切换角色：${ROLE_LABELS[role] ?? role}`)
}

async function doLogout(): Promise<void> {
  try {
    await ElMessageBox.confirm('退出后需重新选择身份登录，确定继续？', '退出登录',
      { type: 'warning', confirmButtonText: '退出', cancelButtonText: '取消' })
  } catch {
    return
  }
  await auth.logout()
  await router.replace('/login')
}
</script>

<template>
  <el-dropdown trigger="click" placement="bottom-end">
    <button class="avatar" type="button" aria-label="用户菜单">{{ initials }}</button>
    <template #dropdown>
      <el-dropdown-menu>
        <div class="user-head">
          <div class="avatar big">{{ initials }}</div>
          <div>
            <b>{{ user?.name ?? '未登录' }}</b>
            <p>{{ user?.title ?? '' }}</p>
            <p class="env">私有化环境 · 数据不出内网</p>
          </div>
        </div>
        <el-dropdown-item disabled>
          <span class="meta">当前角色：{{ activeRole ? ROLE_LABELS[activeRole] : '未知' }} · 写权限 {{ canWrite ? '可用' : '只读' }}</span>
        </el-dropdown-item>
        <el-dropdown-item v-for="role in auth.rolePresets" :key="role" @click="switchTo(role)">
          切换为 {{ ROLE_LABELS[role] ?? role }}
        </el-dropdown-item>
        <el-dropdown-item divided @click="doLogout">退出登录</el-dropdown-item>
      </el-dropdown-menu>
    </template>
  </el-dropdown>
</template>

<style scoped>
.avatar {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: linear-gradient(135deg, #0ea5e9, #4f46e5);
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
  font-size: 12px;
  border: none;
  cursor: pointer;
}
.avatar.big {
  width: 36px;
  height: 36px;
  font-size: 13px;
}
.user-head {
  display: flex;
  gap: 10px;
  padding: 8px 14px 10px;
  align-items: center;
  min-width: 240px;
}
.user-head b {
  font-size: 12px;
}
.user-head p {
  font-size: 10px;
  color: var(--color-text-3);
  margin-top: 2px;
}
.user-head .env {
  color: var(--color-success);
}
.meta {
  font-size: 10px;
  color: var(--color-text-3);
}
</style>
