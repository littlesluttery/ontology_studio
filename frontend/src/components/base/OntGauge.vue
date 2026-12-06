<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts/core'
import { PieChart } from 'echarts/charts'
import { TooltipComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'

echarts.use([PieChart, TooltipComponent, CanvasRenderer])

const props = withDefaults(
  defineProps<{
    value: number
    label?: string
    color?: string
    size?: number
  }>(),
  { label: '覆盖率', size: 96, color: '#4F46E5' },
)

const el = ref<HTMLDivElement | null>(null)
let chart: echarts.ECharts | null = null

function render(): void {
  if (!chart) {
    return
  }
  chart.setOption({
    series: [
      {
        type: 'pie',
        radius: ['78%', '100%'],
        avoidLabelOverlap: false,
        silent: true,
        label: { show: false },
        labelLine: { show: false },
        data: [
          { value: props.value, itemStyle: { color: props.color } },
          { value: 100 - props.value, itemStyle: { color: '#E3E8F0' } },
        ],
      },
    ],
  })
}

onMounted(() => {
  if (el.value) {
    chart = echarts.init(el.value)
    render()
  }
})

watch(() => [props.value, props.color], render)

onBeforeUnmount(() => {
  chart?.dispose()
  chart = null
})
</script>

<template>
  <div class="gauge" :style="{ width: `${size}px`, height: `${size}px` }">
    <div ref="el" class="chart" />
    <div class="gv">
      <b :style="{ color }">{{ Math.round(value) }}%</b>
      <small>{{ label }}</small>
    </div>
  </div>
</template>

<style scoped>
.gauge {
  position: relative;
  flex: 0 0 auto;
}
.chart {
  width: 100%;
  height: 100%;
}
.gv {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  pointer-events: none;
}
.gv b {
  font-size: 21px;
  line-height: 1.1;
}
.gv small {
  font-size: 9px;
  color: var(--color-text-3);
}
</style>
