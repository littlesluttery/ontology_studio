<script setup lang="ts">
import OntGauge from '@/components/base/OntGauge.vue'
import OntTag from '@/components/base/OntTag.vue'
import type { HealthDTO } from '@/types/dashboard'

defineProps<{ health: HealthDTO }>()
</script>

<template>
  <div>
    <div class="gauge-wrap">
      <OntGauge :value="health.coverage" label="CQ 覆盖" color="#4F46E5" :size="100" />
      <div class="metrics">
        <div>
          一致性校验
          <OntTag :tone="health.consistency === 'pass' ? 'g' : 'r'" size="small">
            {{ health.consistency === 'pass' ? '通过' : '阻断' }}
          </OntTag>
        </div>
        <div>反模式 <b class="warn">{{ health.antiPatterns }}</b> 项</div>
        <div>
          语义漂移
          <OntTag :tone="health.drift === 'normal' ? 'g' : 'o'" size="small">
            {{ health.drift === 'normal' ? '正常' : '告警' }}
          </OntTag>
        </div>
        <div>溯源率 <b class="teal">{{ health.traceRate }}%</b></div>
      </div>
    </div>
    <div class="note">
      <b>治理提示</b>{{ health.hint }}
    </div>
  </div>
</template>

<style scoped>
.gauge-wrap {
  display: flex;
  align-items: center;
  gap: 18px;
}
.metrics {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 4px 28px;
  font-size: 11px;
  line-height: 1.9;
  color: var(--color-text-2);
  flex: 1;
  min-width: 0;
}
.metrics > div {
  display: flex;
  align-items: center;
  gap: 6px;
}
.warn {
  color: var(--color-warn);
}
.teal {
  color: var(--color-teal);
}
.note {
  margin-top: 14px;
}
</style>
