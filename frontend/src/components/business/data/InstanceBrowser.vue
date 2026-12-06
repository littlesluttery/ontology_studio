<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import OntButton from '@/components/base/OntButton.vue'
import OntTag from '@/components/base/OntTag.vue'
import OntEmpty from '@/components/base/OntEmpty.vue'
import OntDrawer from '@/components/base/OntDrawer.vue'
import ConfidenceTag from '@/components/business/common/ConfidenceTag.vue'
import MiniGraph from '@/components/business/common/MiniGraph.vue'
import { getObjectTypes } from '@/api/ontology'
import {
  getObject,
  queryObjects,
  traverseLinks,
  type ObjectDetailDTO,
  type ObjectInstanceDTO,
} from '@/api/object'
import type { ObjectTypeDTO } from '@/types/ontology'
import type { MiniGraphNode } from '@/types/knowledge'

interface TraverseDTO {
  root: { id: string; type: string; label: string }
  nodes: { id: string; type: string; label: string; depth: number }[]
  edges: { source: string; target: string; label: string }[]
  hopLimit: number
  note: string
}

const types = ref<ObjectTypeDTO[]>([])
const typeId = ref('')
const instances = ref<ObjectInstanceDTO[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = 10
const keyword = ref('')
const loading = ref(false)
const selected = ref<ObjectDetailDTO | null>(null)
const traverse = ref<TraverseDTO | null>(null)
const drawer = ref(false)
const depth = ref(1)

const filtered = computed(() => {
  const value = keyword.value.trim().toLowerCase()
  if (!value) {
    return instances.value
  }
  return instances.value.filter((item) =>
    Object.values(item.properties).some((cell) => String(cell ?? '').toLowerCase().includes(value)),
  )
})
const pages = computed(() => Math.max(Math.ceil(total.value / pageSize), 1))
const graphNodes = computed<MiniGraphNode[]>(() =>
  (traverse.value?.nodes ?? []).map((node) => ({
    id: node.id,
    label: node.label,
    tone: node.depth === 0 ? 'primary' : 'teal',
    focus: node.depth === 0,
  })),
)

function cell(value: unknown): string {
  if (value === null || value === undefined || value === '') {
    return '—'
  }
  if (typeof value === 'object') {
    return JSON.stringify(value)
  }
  return String(value)
}

async function loadTypes(): Promise<void> {
  const result = await getObjectTypes()
  types.value = result.items
  const preferred =
    types.value.find((item) => item.id === 'case') ??
    types.value.find((item) => item.status === 'production') ??
    types.value[0]
  typeId.value = preferred?.id ?? ''
}

async function loadInstances(): Promise<void> {
  if (!typeId.value) {
    return
  }
  loading.value = true
  try {
    const result = await queryObjects({
      objectTypeId: typeId.value,
      limit: pageSize,
      offset: (page.value - 1) * pageSize,
    })
    instances.value = result.items
    total.value = result.total
  } finally {
    loading.value = false
  }
}

async function openInstance(item: ObjectInstanceDTO): Promise<void> {
  selected.value = null
  traverse.value = null
  drawer.value = true
  try {
    const [detail, relations] = await Promise.all([
      getObject(typeId.value, item.primaryKey),
      traverseLinks(typeId.value, item.primaryKey, undefined, depth.value),
    ])
    selected.value = detail
    traverse.value = relations
  } catch (err) {
    console.error('instance load failed', err)
    drawer.value = false
  }
}

async function reloadRelations(): Promise<void> {
  if (!selected.value) {
    return
  }
  traverse.value = await traverseLinks(typeId.value, selected.value.primaryKey, undefined, depth.value)
  ElMessage.success(`已按 ${depth.value} 跳重新拉取邻域`)
}

function changePage(delta: number): void {
  const next = page.value + delta
  if (next < 1 || next > pages.value) {
    return
  }
  page.value = next
  void loadInstances()
}

watch(typeId, () => {
  page.value = 1
  keyword.value = ''
  void loadInstances()
})

onMounted(async () => {
  await loadTypes()
  await loadInstances()
})
</script>

<template>
  <section class="panel instance-panel">
    <div class="panel-head">
      <span>实例浏览与关系遍历</span>
      <span class="mono">{{ total }} 个实例 · 只读</span>
    </div>
    <div class="panel-body">
      <div class="browser-bar">
        <el-select v-model="typeId" size="small" style="width: 220px" placeholder="选择对象类型">
          <el-option
            v-for="type in types"
            :key="type.id"
            :label="`${type.displayName ?? type.label}（${type.status}）`"
            :value="type.id"
          />
        </el-select>
        <input v-model="keyword" type="search" class="search" placeholder="当前页属性筛选…" aria-label="实例属性筛选" />
        <OntTag tone="gray" size="small">批次/来源随实例保留</OntTag>
        <OntButton size="small" icon="refresh" :loading="loading" @click="loadInstances">刷新</OntButton>
      </div>

      <div v-if="filtered.length" class="instance-table-wrap">
        <table class="instance-table">
          <thead>
            <tr>
              <th>主键</th>
              <th>标题 / 名称</th>
              <th>关键属性</th>
              <th>来源</th>
              <th>置信度</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="item in filtered" :key="item.primaryKey" @click="openInstance(item)">
              <td class="mono pk">{{ item.primaryKey }}</td>
              <td>{{ cell(item.properties.title ?? item.properties.name ?? item.properties.caseNo ?? item.properties.caseName) }}</td>
              <td class="mono dim">
                {{ Object.entries(item.properties).slice(0, 3).map(([key, value]) => `${key}=${cell(value)}`).join(' · ') }}
              </td>
              <td class="mono dim">{{ item.source }}</td>
              <td><ConfidenceTag :value="item.confidence" :decimals="2" label="" /></td>
            </tr>
          </tbody>
        </table>
      </div>
      <OntEmpty
        v-else
        compact
        :description="loading ? '正在查询实例…' : '当前对象类型暂无实例；可切换其他对象类型，或先在映射区运行构建'"
      />

      <div class="pager">
        <span class="mono">第 {{ page }} / {{ pages }} 页 · 每页 {{ pageSize }}</span>
        <div class="pager-btns">
          <OntButton size="small" :disabled="page <= 1" @click="changePage(-1)">上一页</OntButton>
          <OntButton size="small" :disabled="page >= pages" @click="changePage(1)">下一页</OntButton>
        </div>
      </div>
    </div>

    <OntDrawer v-model="drawer" :title="selected ? `实例详情 · ${selected.primaryKey}` : '实例详情'" :width="580">
      <template v-if="selected">
        <div class="detail-head">
          <div>
            <b>{{ selected.objectType.displayName }}</b>
            <span class="mono api">{{ selected.objectType.apiName }} / {{ selected.primaryKey }}</span>
          </div>
          <ConfidenceTag :value="selected.provenance.confidence" :decimals="2" label="实例置信度" />
        </div>

        <div class="sub-label">属性（来自真实业务对象）</div>
        <div class="prop-grid">
          <div v-for="(value, key) in selected.properties" :key="key" class="prop-row">
            <span class="mono pkey">{{ key }}</span>
            <span class="pval">{{ cell(value) }}</span>
          </div>
        </div>
        <div v-if="selected.maskedProperties?.length" class="mask-note">
          已按当前角色权限隐藏敏感字段：{{ selected?.maskedProperties?.join('、') }}（需 read:sensitive 权限）
        </div>

        <div class="sub-label">来源与构建批次</div>
        <div class="prov">
          <span class="mono">{{ selected.provenance.sourceId }}</span>
          <span class="mono">{{ selected.provenance.buildBatch }}</span>
          <span class="mono">{{ selected.provenance.builtAt }}</span>
        </div>

        <div class="sub-label">事实级溯源（Facts）</div>
        <div v-if="selected.facts.length" class="facts">
          <div v-for="(fact, index) in selected.facts" :key="index" class="fact">
            <span class="mono pred">{{ fact.predicate }}</span>
            <span class="fobj">{{ cell(fact.object) }}</span>
            <span class="mono fsrc">{{ fact.sourceId }}{{ fact.chunkId ? ' / ' + fact.chunkId : '' }}</span>
            <ConfidenceTag :value="fact.confidence" :decimals="2" label="" />
          </div>
        </div>
        <div v-else class="muted">该实例暂无事实级记录（实例由映射构建产生）</div>

        <div class="sub-label">关系类型（模型声明）</div>
        <div v-if="selected.links.length" class="link-list">
          <div v-for="(link, index) in selected.links" :key="index" class="link-row">
            <OntTag :tone="link.direction === 'outgoing' ? 't' : 'p'" size="small">
              {{ link.direction === 'outgoing' ? '出边' : '入边' }}
            </OntTag>
            <span class="mono">{{ link.linkApiName }}</span>
            <span class="link-target">{{ link.direction === 'outgoing' ? link.targetLabel : link.sourceLabel }}</span>
          </div>
        </div>
        <div v-else class="muted">该对象类型未声明关系</div>

        <div class="sub-label">关系邻域（受控跳数）</div>
        <div class="traverse-head">
          <span class="mono">depth {{ depth }} · {{ traverse?.note ?? '' }}</span>
          <div class="depth-btns">
            <button v-for="value in [1, 2, 3]" :key="value" type="button" class="depth" :class="{ on: depth === value }" @click="depth = value">
              {{ value }} 跳
            </button>
            <OntButton size="small" @click="reloadRelations">拉取邻域</OntButton>
          </div>
        </div>
        <MiniGraph
          v-if="traverse && traverse.nodes.length > 1"
          :nodes="graphNodes"
          :edges="traverse.edges"
          :focus-id="traverse.root.id"
          :width="340"
          :height="190"
          @node-click="(node) => ElMessage.info(`${node.label}（${node.id}）`)"
        />
        <div v-else class="muted">邻域为空：该实例尚无可用关联（POC 仅返回受控样例）</div>
      </template>
      <OntEmpty v-else description="正在加载实例详情…" />
    </OntDrawer>
  </section>
</template>

<style scoped>
.panel {
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius);
  box-shadow: var(--shadow);
  min-width: 0;
  overflow: hidden;
}
.panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 12px 15px;
  border-bottom: 1px solid var(--color-border-2);
  font-size: 11.5px;
  font-weight: 700;
}
.panel-head .mono {
  font-size: 9.5px;
  color: var(--color-text-3);
  font-weight: 400;
}
.panel-body {
  padding: 12px 14px;
}
.browser-bar {
  display: flex;
  align-items: center;
  gap: 9px;
  flex-wrap: wrap;
  margin-bottom: 10px;
}
.search {
  flex: 1;
  min-width: 150px;
  border: 1px solid var(--color-border);
  background: var(--color-bg);
  border-radius: 7px;
  padding: 5px 9px;
  font-size: 10.5px;
  outline: none;
  font-family: inherit;
}
.search:focus {
  border-color: var(--color-primary);
}
.instance-table-wrap {
  overflow-x: auto;
  border: 1px solid var(--color-border-2);
  border-radius: 8px;
}
.instance-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 10.5px;
}
.instance-table th {
  text-align: left;
  padding: 6px 9px;
  background: var(--color-surface-2);
  color: var(--color-text-3);
  font-size: 9.5px;
  font-weight: 600;
  white-space: nowrap;
}
.instance-table td {
  padding: 7px 9px;
  border-top: 1px solid var(--color-border-2);
  vertical-align: middle;
}
.instance-table tbody tr {
  cursor: pointer;
}
.instance-table tbody tr:hover td {
  background: var(--color-primary-bg);
}
.pk {
  color: var(--color-primary);
  font-weight: 600;
  white-space: nowrap;
}
.dim {
  color: var(--color-text-3);
  font-size: 9.5px;
  max-width: 260px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.pager {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-top: 9px;
  font-size: 9.5px;
  color: var(--color-text-3);
}
.pager-btns {
  display: flex;
  gap: 6px;
}
.detail-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}
.detail-head b {
  font-size: 14px;
  display: block;
}
.detail-head .api {
  font-size: 9.5px;
  color: var(--color-text-3);
}
.mask-note {
  margin-top: 8px;
  padding: 6px 9px;
  border-radius: 6px;
  background: #fffbeb;
  border: 1px solid #fde68a;
  color: #92400e;
  font-size: 9.5px;
  line-height: 1.6;
}
.sub-label {
  font-size: 9.5px;
  letter-spacing: 0.7px;
  color: var(--color-text-3);
  font-weight: 700;
  text-transform: uppercase;
  margin: 16px 0 7px;
}
.prop-grid {
  border: 1px solid var(--color-border-2);
  border-radius: 8px;
  overflow: hidden;
}
.prop-row {
  display: flex;
  align-items: baseline;
  gap: 10px;
  padding: 6px 10px;
  border-bottom: 1px solid var(--color-border-2);
  font-size: 10.5px;
}
.prop-row:last-child {
  border: none;
}
.pkey {
  flex: 0 0 150px;
  color: var(--color-text-3);
  font-size: 9.5px;
}
.pval {
  flex: 1;
  min-width: 0;
  word-break: break-all;
}
.prov {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  font-size: 9.5px;
  color: var(--color-text-3);
  background: var(--color-surface-2);
  border: 1px solid var(--color-border-2);
  border-radius: 7px;
  padding: 7px 10px;
}
.facts {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.fact {
  display: flex;
  align-items: center;
  gap: 8px;
  border: 1px solid var(--color-border-2);
  border-radius: 6px;
  padding: 5px 8px;
  font-size: 9.5px;
}
.pred {
  color: var(--color-teal);
}
.fobj {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.fsrc {
  color: var(--color-text-3);
  font-size: 8.5px;
}
.link-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.link-row {
  display: flex;
  align-items: center;
  gap: 7px;
  font-size: 10px;
  padding: 5px 8px;
  background: var(--color-surface-2);
  border: 1px solid var(--color-border-2);
  border-radius: 6px;
}
.link-target {
  margin-left: auto;
  color: var(--color-text-2);
  font-size: 9.5px;
}
.traverse-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 8px;
}
.traverse-head .mono {
  font-size: 8.5px;
  color: var(--color-text-3);
  max-width: 260px;
}
.depth-btns {
  display: flex;
  align-items: center;
  gap: 4px;
}
.depth {
  border: 1px solid var(--color-border);
  background: var(--color-surface);
  color: var(--color-text-2);
  border-radius: 5px;
  font-size: 9px;
  padding: 2px 7px;
  cursor: pointer;
  font-family: inherit;
}
.depth.on {
  border-color: var(--color-primary);
  color: var(--color-primary);
  background: var(--color-primary-bg);
}
.muted {
  font-size: 10px;
  color: var(--color-text-3);
}
@media (max-width: 900px) {
  .pkey {
    flex-basis: 96px;
  }
}
</style>
