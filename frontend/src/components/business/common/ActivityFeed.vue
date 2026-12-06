<script setup lang="ts">
import OntEmpty from '@/components/base/OntEmpty.vue'
import type { ActivityDTO } from '@/types/dashboard'

defineProps<{ activities: ActivityDTO[] }>()

const COLORS: Record<ActivityDTO['kind'], string> = {
  success: 'var(--color-success)',
  warn: 'var(--color-warn)',
  info: 'var(--color-info)',
  teal: 'var(--color-teal)',
}

const ACTION_LABELS: Record<string, string> = {
  create_object_type: '新建对象类型',
  update_object_type: '更新对象类型',
  delete_object_type: '删除对象类型',
  add_property: '添加属性',
  update_property: '修改属性',
  delete_property: '删除属性',
  create_link: '新建链接类型',
  update_link: '更新链接类型',
  delete_link: '删除链接类型',
  create_cq: '新建 CQ',
  update_cq: '编辑 CQ',
  delete_cq: '删除 CQ',
  create_ontology_space: '新建本体空间',
  run_validation: '运行校验闸',
  publish_ontology: '发布版本',
  rollback_ontology: '回滚版本',
  promote_candidate: '提交评审',
  approve_zone_item: '评审签核',
  reject_candidate: '忽略候选',
  return_zone_item: '退回候选区',
  create_datasource: '登记数据源',
  delete_datasource: '删除数据源',
  run_mapping: '运行映射构建',
  create_grant: '新增资源授权',
  grant_resource: '新增资源授权',
  revoke_resource: '撤销资源授权',
  upsert_field_policy: '保存字段策略',
  delete_field_policy: '删除字段策略',
  create_backup: '创建备份',
  restore_backup: '恢复备份',
  request_confirmation: '请求二次确认',
  approve_execution: '审批行动',
  propose_action: '提议 Action',
  execute_action: '执行 Action',
  generate_candidates: 'AI 生成候选',
  adopt_suggestion: '采纳建模建议',
}

function labelOf(title: string): string {
  return ACTION_LABELS[title] ?? title
}

const CARDINALITY_LABELS: Record<string, string> = {
  ONE_ONE: '一对一',
  ONE_MANY: '一对多',
  MANY_ONE: '多对一',
  MANY_MANY: '多对多',
}

function pick(key: string, jsonText: string): string {
  const match = new RegExp(`"${key}":\\s*"([^"]*)"`).exec(jsonText)
  return match ? match[1] : ''
}

function summaryOf(raw: string): string {
  const text = (raw || '').trim()
  const braceIndex = text.indexOf('{')
  if (braceIndex < 0) {
    return text
  }
  const prefix = text.slice(0, braceIndex).replace(/[·:：\s]+$/, '').trim()
  const jsonText = text.slice(braceIndex)
  let parsed: Record<string, unknown> = {}
  try {
    parsed = JSON.parse(jsonText) as Record<string, unknown>
  } catch {
    parsed = {}
  }
  const apiName = String(parsed.apiName ?? pick('apiName', jsonText))
  const label = String(parsed.displayName ?? parsed.label ?? pick('displayName', jsonText))
  const owner = prefix.replace(/^(link-|cq-)/, '')
  const sameName = owner.toLowerCase() === apiName.toLowerCase()
  const head = owner && apiName ? (sameName ? apiName : `${owner}.${apiName}`) : apiName || owner
  const extras: string[] = []
  if (label && label !== head) extras.push(label)
  if (parsed.baseType) extras.push(String(parsed.baseType))
  if (parsed.sensitive) extras.push('敏感')
  if (parsed.required) extras.push('必填')
  const source = String(parsed.sourceTypeId ?? pick('sourceTypeId', jsonText))
  const target = String(parsed.targetTypeId ?? pick('targetTypeId', jsonText))
  if (source && target) extras.push(`${source} → ${target}`)
  const cardinality = String(parsed.cardinality ?? pick('cardinality', jsonText))
  if (cardinality) extras.push(CARDINALITY_LABELS[cardinality] ?? cardinality)
  if (parsed.resourceType) extras.push(`${parsed.resourceType}:${parsed.resourceId ?? ''}`)
  if (parsed.principalType) extras.push(`${parsed.principalType}=${parsed.principalId ?? ''}`)
  return [head, ...extras].filter(Boolean).join(' · ') || text
}
</script>

<template>
  <div class="feed">
    <div v-for="item in activities" :key="item.id" class="act-item">
      <span class="act-dot" :style="{ background: COLORS[item.kind] ?? 'var(--color-text-3)' }" />
      <div class="act-txt">
        <b>{{ labelOf(item.title) }}</b>
        <p>{{ summaryOf(item.description) }}</p>
      </div>
      <span class="act-time">{{ item.at }}</span>
    </div>
    <OntEmpty v-if="!activities.length" compact description="暂无活动记录" />
  </div>
</template>

<style scoped>
.feed {
  padding: 6px 18px;
}
.act-item {
  display: flex;
  gap: 11px;
  padding: 11px 0;
  border-bottom: 1px solid var(--color-border-2);
}
.act-item:last-child {
  border: none;
}
.act-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  margin-top: 5px;
  flex: 0 0 8px;
}
.act-txt {
  flex: 1;
  min-width: 0;
}
.act-txt b {
  font-size: 12px;
  font-weight: 600;
}
.act-txt p {
  font-size: 11px;
  color: var(--color-text-2);
  margin-top: 2px;
}
.act-time {
  font-size: 10px;
  color: var(--color-text-3);
  white-space: nowrap;
}
</style>
