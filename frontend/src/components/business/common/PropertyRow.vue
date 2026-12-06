<script setup lang="ts">
import { computed } from 'vue'
import type { PropertyDTO } from '@/types/ontology'

const props = defineProps<{ property: PropertyDTO }>()

const typeLabel = computed(() => {
  if (props.property.baseType === 'enum' || props.property.dataType === 'enum') {
    return `enum(${props.property.enumValues?.length ?? 0})`
  }
  return props.property.baseType || props.property.dataType
})
</script>

<template>
  <div class="prop-row">
    <span v-if="property.isPrimaryKey" class="pk">◆ PK</span>
    <span v-else-if="property.isShared" class="shared" title="共享属性">↗</span>
    <span class="name" :class="{ shared: property.isShared }">{{ property.apiName }}</span>
    <span class="badges">
      <span v-if="property.required" class="req" title="必填">*</span>
      <span v-if="property.isShared" class="tag">共享</span>
    </span>
    <span class="ty">{{ typeLabel }}</span>
  </div>
</template>

<style scoped>
.prop-row {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 6px 0;
  border-bottom: 1px solid var(--color-border-2);
  font-size: 11px;
}
.prop-row:last-child {
  border: none;
}
.pk {
  color: var(--color-warn);
  font-size: 10px;
  font-weight: 700;
}
.shared {
  color: var(--color-teal);
}
.name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.name.shared {
  color: var(--color-teal);
}
.badges {
  display: inline-flex;
  gap: 4px;
  align-items: center;
}
.req {
  color: var(--color-danger);
}
.tag {
  font-size: 9px;
  color: var(--color-teal);
  background: var(--color-teal-bg);
  border-radius: 4px;
  padding: 0 4px;
}
.ty {
  color: var(--color-text-3);
  font-size: 10px;
  margin-left: auto;
  white-space: nowrap;
}
</style>
