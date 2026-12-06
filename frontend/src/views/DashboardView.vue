<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import OntStatCard from '@/components/base/OntStatCard.vue'
import OntCard from '@/components/base/OntCard.vue'
import OntButton from '@/components/base/OntButton.vue'
import OntTag from '@/components/base/OntTag.vue'
import CenterCard from '@/components/business/common/CenterCard.vue'
import ActivityFeed from '@/components/business/common/ActivityFeed.vue'
import HealthGauge from '@/components/business/common/HealthGauge.vue'
import { getActivities, getSummary } from '@/api/dashboard'
import { createOntology } from '@/api/ontology'
import { getCqs } from '@/api/cq'
import { getAntiPatterns, getZones } from '@/api/validation'
import type { ActivityDTO, DashboardSummaryDTO } from '@/types/dashboard'
import type { CqDTO } from '@/types/cq'
import type { AntiPatternDTO, ZoneBoardDTO } from '@/types/validation'

const router = useRouter()
const summary = ref<DashboardSummaryDTO | null>(null)
const activities = ref<ActivityDTO[]>([])
const lowCqs = ref<CqDTO[]>([])
const antiPatterns = ref<AntiPatternDTO[]>([])
const zones = ref<ZoneBoardDTO | null>(null)
const loading = ref(true)
const dialogVisible = ref(false)
const form = ref({ name: '', description: '', visibility: 'private' })
const creating = ref(false)

const centers = [
  {
    icon: 'model',
    tone: 'primary' as const,
    title: '业务建模与应用中心',
    description: '需求探索 → 业务本体 → 四层装配 → 对话开发 → 导出交付。本体直接驱动应用生成。',
    flow: ['建模蓝图', '对象模型', 'UI 模型', '开发包导出'],
    path: '/modeling/supply-chain',
  },
  {
    icon: 'data',
    tone: 'teal' as const,
    title: '数据接入与治理',
    description: '数据库资源 → 数据本体 → 数据映射 → 指标分析 → 场景洞察，全程可追溯、只读边界。',
    flow: ['数据源', '字段映射', '指标模型', '血缘'],
    path: '/data',
  },
  {
    icon: 'knowledge',
    tone: 'warn' as const,
    title: '知识中心',
    description: '文档萃取 → 知识本体 → RAG 知识库 → 知识问答，回答附来源、可核验、可追溯。',
    flow: ['文档库', '知识图谱', 'GraphRAG', '问答'],
    path: '/knowledge',
  },
  {
    icon: 'agent',
    tone: 'danger' as const,
    title: 'Agent 与行动中心',
    description: '本体作为世界模型，双 MCP 工具契约，Action 执行中心 + 幂等 + 审计对账。',
    flow: ['世界模型', '建模 MCP', '业务 MCP', '执行中心'],
    path: '/agent',
  },
]

const reviewPending = computed(() => zones.value?.zones.review.filter((item) => !item.approvedBy).length ?? 0)

async function load(): Promise<void> {
  loading.value = true
  try {
    const [summaryResult, activityResult, cqResult, patternResult, zoneResult] = await Promise.all([
      getSummary(),
      getActivities(),
      getCqs(),
      getAntiPatterns(),
      getZones('supply-chain'),
    ])
    summary.value = summaryResult
    activities.value = activityResult
    lowCqs.value = cqResult.items
      .filter((item) => item.coverage < cqResult.threshold)
      .sort((first, second) => first.coverage - second.coverage)
      .slice(0, 3)
    antiPatterns.value = patternResult.items
    zones.value = zoneResult
  } finally {
    loading.value = false
  }
}

async function submit(): Promise<void> {
  if (!form.value.name.trim()) {
    ElMessage.warning('请填写本体名称')
    return
  }
  creating.value = true
  try {
    const space = await createOntology(form.value)
    ElMessage.success(`已创建本体空间：${space.name}`)
    dialogVisible.value = false
    await load()
  } finally {
    creating.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="fade-in">
    <div class="page-head">
      <div>
        <h1>工作台首页</h1>
        <p>
          {{ summary?.space.name ?? '供应链协同' }} · 本体资产总览与快捷入口
          <span class="mono version">{{ summary?.space.workingVersion ? '工作版本 ' + summary.space.workingVersion : '' }}</span>
        </p>
      </div>
      <div class="actions">
        <OntButton icon="plus" @click="dialogVisible = true">新建本体</OntButton>
        <OntButton type="primary" @click="router.push('/modeling/supply-chain')">进入建模工作台</OntButton>
      </div>
    </div>

    <div class="stat-grid">
      <OntStatCard label="本体空间" :value="summary?.stats.spaces.value ?? '—'" :delta="summary?.stats.spaces.note" icon="model" tone="primary" />
      <OntStatCard label="对象类型" :value="summary?.stats.objectTypes.value ?? '—'" :delta="summary?.stats.objectTypes.note" icon="object" tone="teal" />
      <OntStatCard label="实例数" :value="summary?.stats.instances.value ?? '—'" :delta="summary?.stats.instances.note" icon="data" tone="info" />
      <OntStatCard label="CQ 覆盖度" :value="(summary?.stats.cqCoverage.value ?? '—') + '%'" :delta="summary?.stats.cqCoverage.note" icon="cq" tone="primary" />
      <OntStatCard label="待办审批" :value="summary?.stats.pendingApprovals.value ?? '—'" :delta="summary?.stats.pendingApprovals.note" icon="validation" tone="warn" warn />
    </div>

    <div class="sec-title" style="margin-top: 24px">四大中心 · 快捷入口</div>
    <div class="center-grid">
      <CenterCard v-for="center in centers" :key="center.title" v-bind="center" />
    </div>

    <div class="two-col">
      <OntCard title="最近活动">
        <template #actions><span class="sub-link" @click="load">刷新</span></template>
        <ActivityFeed :activities="activities" />
      </OntCard>
      <OntCard title="语义健康度" sub="实时">
        <HealthGauge v-if="summary" :health="summary.health" />
        <div v-else class="skeleton">正在加载健康度…</div>
      </OntCard>
    </div>

    <div class="drift-wrap">
      <OntCard title="语义漂移与覆盖缺口" sub="Phase 4 · 治理可视化">
        <template #actions>
          <span class="sub-link" @click="router.push('/modeling/supply-chain/validation')">去治理 →</span>
        </template>
        <div class="drift-grid">
          <div class="drift-col">
            <div class="drift-head">低覆盖 CQ <b>{{ lowCqs.length }}</b></div>
            <div
              v-for="item in lowCqs"
              :key="item.id"
              class="drift-row clickable"
              @click="router.push('/modeling/supply-chain/cq')"
            >
              <span class="drift-q">{{ item.question }}</span>
              <b class="low">{{ item.coverage }}%</b>
            </div>
            <div v-if="!lowCqs.length" class="muted">全部 CQ 高于验收阈值</div>
          </div>

          <div class="drift-col">
            <div class="drift-head">语义反模式 <b>{{ antiPatterns.length }}</b></div>
            <div v-for="pattern in antiPatterns.slice(0, 3)" :key="pattern.type + pattern.target" class="drift-row">
              <OntTag tone="o" size="small">{{ pattern.label }}</OntTag>
              <span class="drift-target mono">{{ pattern.target }}</span>
            </div>
            <div v-if="!antiPatterns.length" class="muted">未发现语义反模式</div>
          </div>

          <div class="drift-col">
            <div class="drift-head">三区漂移信号</div>
            <div class="drift-stat">
              <span>评审区待签核</span>
              <b :class="{ low: reviewPending > 0 }">{{ reviewPending }}</b>
            </div>
            <div class="drift-stat">
              <span>候选对象（未确认）</span>
              <b :class="{ low: (summary?.live.candidateTypes ?? 0) > 0 }">{{ summary?.live.candidateTypes ?? '—' }}</b>
            </div>
            <div class="drift-stat">
              <span>生产对象类型</span>
              <b class="ok">{{ summary?.live.objectTypes ?? '—' }}</b>
            </div>
            <div class="drift-note">候选与反模式持续存在即语义漂移信号；先补 CQ，再签核发布。</div>
          </div>
        </div>
      </OntCard>
    </div>

    <div class="live-strip" v-if="summary">
      <span>实时资产：对象类型 <b>{{ summary.live.objectTypes }}</b> · 链接 <b>{{ summary.live.links }}</b> · CQ <b>{{ summary.live.cqs }}</b> · 候选 <b>{{ summary.live.candidateTypes }}</b> · 知识文档 <b>{{ summary.live.knowledgeDocs }}</b></span>
      <span class="mono">私有化内网 · 数据不出内网</span>
    </div>

    <el-dialog v-model="dialogVisible" title="新建本体空间" width="480px">
      <el-form label-width="88px" label-position="left">
        <el-form-item label="名称" required>
          <el-input v-model="form.name" placeholder="如：设备运维本体" />
        </el-form-item>
        <el-form-item label="可见性">
          <el-select v-model="form.visibility" style="width: 100%">
            <el-option label="私有（仅空间成员）" value="private" />
            <el-option label="共享（显式授权）" value="shared" />
          </el-select>
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="form.description" type="textarea" :rows="3" placeholder="先写清这个本体要回答的问题（CQ），再倒推类、关系与公理" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="creating" @click="submit">创建</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.version {
  margin-left: 8px;
  color: var(--color-text-3);
  font-size: 10px;
}
.stat-grid {
  display: grid;
  gap: 16px;
  grid-template-columns: repeat(5, minmax(0, 1fr));
}
.center-grid {
  display: grid;
  gap: 16px;
  grid-template-columns: repeat(2, minmax(0, 1fr));
}
.two-col {
  display: grid;
  gap: 16px;
  grid-template-columns: 1.5fr 1fr;
  margin-top: 20px;
}
.sub-link {
  font-size: 11px;
  color: var(--color-text-3);
  cursor: pointer;
}
.sub-link:hover {
  color: var(--color-primary);
}
.skeleton {
  padding: 24px;
  font-size: 11px;
  color: var(--color-text-3);
  text-align: center;
}
.drift-wrap {
  margin-top: 16px;
}
.drift-grid {
  display: grid;
  grid-template-columns: 1.2fr 1fr 0.85fr;
  gap: 14px;
}
.drift-col {
  background: var(--color-surface-2);
  border: 1px solid var(--color-border-2);
  border-radius: 8px;
  padding: 10px 12px;
  min-width: 0;
}
.drift-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 10.5px;
  font-weight: 700;
  color: var(--color-text-2);
  margin-bottom: 6px;
}
.drift-head b {
  color: var(--color-warn);
  font-size: 12px;
}
.drift-row {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 5px 0;
  border-bottom: 1px dashed var(--color-border-2);
  font-size: 10px;
  min-width: 0;
}
.drift-row:last-child {
  border: none;
}
.drift-row.clickable {
  cursor: pointer;
}
.drift-row.clickable:hover .drift-q {
  color: var(--color-primary);
}
.drift-q {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--color-text);
}
.drift-target {
  margin-left: auto;
  font-size: 9px;
  color: var(--color-text-3);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.drift-row b.low,
.drift-stat b.low {
  color: var(--color-warn);
}
.drift-stat {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 5px 0;
  font-size: 10px;
  border-bottom: 1px dashed var(--color-border-2);
}
.drift-stat b {
  font-size: 13px;
}
.drift-stat b.ok {
  color: var(--color-success);
}
.drift-note {
  margin-top: 7px;
  font-size: 9px;
  line-height: 1.6;
  color: var(--color-text-3);
}
.muted {
  font-size: 10px;
  color: var(--color-text-3);
  padding: 4px 0;
}
.low {
  color: var(--color-warn);
}
@media (max-width: 1000px) {
  .drift-grid {
    grid-template-columns: 1fr;
  }
}
.live-strip {
  margin-top: 16px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius);
  padding: 12px 18px;
  font-size: 11px;
  color: var(--color-text-2);
}
.live-strip b {
  color: var(--color-text);
}
@media (max-width: 1280px) {
  .stat-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}
@media (max-width: 1000px) {
  .two-col,
  .center-grid {
    grid-template-columns: 1fr;
  }
  .stat-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
