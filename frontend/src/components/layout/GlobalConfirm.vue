<script setup lang="ts">
import { confirmState, settleConfirm } from '@/composables/useDialog'
</script>

<template>
  <el-dialog
    v-model="confirmState.visible"
    :title="confirmState.title"
    width="460px"
    align-center
    :close-on-click-modal="false"
    @closed="settleConfirm(false)"
  >
    <p class="message">{{ confirmState.message }}</p>
    <ul v-if="confirmState.impact.length" class="impact">
      <li v-for="item in confirmState.impact" :key="item">{{ item }}</li>
    </ul>
    <div class="note danger">破坏性变更需审批流与影响面评估；确认后将记录审计日志。</div>
    <template #footer>
      <el-button @click="settleConfirm(false)">取消</el-button>
      <el-button type="danger" @click="settleConfirm(true)">{{ confirmState.confirmText }}</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.message {
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--color-text);
}
.impact {
  margin: 10px 0;
  padding-left: 18px;
  font-size: 11.5px;
  color: var(--color-danger);
  line-height: 1.8;
}
.note {
  margin-top: 12px;
}
</style>
