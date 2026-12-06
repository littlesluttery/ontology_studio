<script setup lang="ts">
import { computed } from 'vue'
import PropertyRow from './PropertyRow.vue'
import OntButton from '@/components/base/OntButton.vue'
import OntTag from '@/components/base/OntTag.vue'
import OntEmpty from '@/components/base/OntEmpty.vue'
import { useOntologyStore } from '@/stores/ontology'
import type { ObjectTypeDTO, PropertyDTO } from '@/types/ontology'

const props = defineProps<{ objectType: ObjectTypeDTO | null }>()

const emit = defineEmits<{ 'edit-schema': [] }>()

const ontology = useOntologyStore()

const localProps = computed<PropertyDTO[]>(() => props.objectType?.properties.filter((p) => !p.isShared) ?? [])
const sharedProps = computed<PropertyDTO[]>(() => props.objectType?.properties.filter((p) => p.isShared) ?? [])
const links = computed(() => props.objectType?.links ?? [])
const constraints = computed(() => props.objectType?.constraints ?? [])

function typeName(typeId: string): string {
  return ontology.objectTypeById[typeId]?.label ?? typeId
}

const cardinalityLabel: Record<string, string> = {
  ONE_ONE: '1:1',
  ONE_MANY: '1:N',
  MANY_ONE: 'N:1',
  MANY_MANY: 'N:M',
}
</script>

<template>
  <div class="panel">
    <template v-if="objectType">
      <div class="head">
        <div class="title">{{ objectType.displayName }}</div>
        <div class="api mono">{{ objectType.apiName }} · {{ objectType.id }}</div>
        <div class="chips">
          <OntTag :tone="objectType.status === 'candidate' ? 'p' : objectType.status === 'review' ? 'o' : 'g'">
            {{ objectType.status === 'candidate' ? '候选' : objectType.status === 'review' ? '评审中' : '生产' }}
          </OntTag>
          <OntTag tone="gray">{{ objectType.propertyCount }} 属性</OntTag>
        </div>
      </div>

      <div class="sec-label">属性 (Properties)</div>
      <PropertyRow v-for="prop in localProps" :key="prop.id" :property="prop" />
      <div v-if="!localProps.length" class="muted">暂无本地属性</div>

      <div class="sec-label">共享属性 (Shared)</div>
      <PropertyRow v-for="prop in sharedProps" :key="prop.id" :property="prop" />
      <div v-if="!sharedProps.length" class="muted">暂无共享属性</div>

      <div class="sec-label">链接 (Links)</div>
      <div v-for="link in links" :key="link.id" class="link-row">
        <span class="lk">↔</span>
        <span class="name">
          {{ link.apiName }}
          <template v-if="link.sourceTypeId === objectType.id">→ {{ typeName(link.targetTypeId) }}</template>
          <template v-else>← {{ typeName(link.sourceTypeId) }}</template>
        </span>
        <span class="ty">{{ cardinalityLabel[link.cardinality] ?? link.cardinality }}</span>
      </div>
      <div v-if="!links.length" class="muted">暂无链接</div>

      <div class="sec-label">约束 (SHACL / OWL)</div>
      <div v-for="constraint in constraints" :key="constraint.id" class="constraint-row">
        <span class="ck" :class="constraint.severity">{{ constraint.kind === 'owl' ? '∅' : '▣' }}</span>
        <span class="name">{{ constraint.target }}</span>
        <span class="ty">{{ constraint.rule }}</span>
      </div>
      <div v-if="!constraints.length" class="muted">暂无约束</div>

      <OntButton size="small" block style="margin-top: 12px" @click="emit('edit-schema')">编辑 Schema</OntButton>
    </template>
    <OntEmpty v-else description="在画布或资源树中选择一个对象类型，查看属性、链接与约束" />
  </div>
</template>

<style scoped>
.panel {
  display: flex;
  flex-direction: column;
  min-height: 0;
}
.head {
  margin-bottom: 8px;
}
.title {
  font-size: 13px;
  font-weight: 700;
}
.api {
  font-size: 10px;
  color: var(--color-text-3);
  margin: 2px 0 8px;
}
.chips {
  display: flex;
  gap: 5px;
  flex-wrap: wrap;
}
.sec-label {
  font-size: 10px;
  color: var(--color-text-3);
  font-weight: 700;
  letter-spacing: 0.5px;
  margin: 12px 0 4px;
  text-transform: uppercase;
}
.link-row,
.constraint-row {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 6px 0;
  border-bottom: 1px solid var(--color-border-2);
  font-size: 11px;
}
.lk {
  color: var(--color-teal);
}
.ck {
  font-size: 10px;
}
.ck.error {
  color: var(--color-danger);
}
.ck.warning {
  color: var(--color-warn);
}
.name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.ty {
  color: var(--color-text-3);
  font-size: 10px;
  margin-left: auto;
  white-space: nowrap;
}
.muted {
  font-size: 10.5px;
  color: var(--color-text-3);
  padding: 4px 0;
}
</style>
