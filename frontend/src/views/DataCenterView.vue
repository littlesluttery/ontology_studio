<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import OntButton from '@/components/base/OntButton.vue'
import OntTag from '@/components/base/OntTag.vue'
import OntStatCard from '@/components/base/OntStatCard.vue'
import OntEmpty from '@/components/base/OntEmpty.vue'
import LineageLink from '@/components/business/common/LineageLink.vue'
import InstanceBrowser from '@/components/business/data/InstanceBrowser.vue'
import { useDataSourceStore } from '@/stores/datasource'
import {
  automap as automapApi,
  createSource,
  deleteSource,
  updateSource,
  uploadSourceFile,
} from '@/api/datasource'
import type { DataSourceDTO, MappingRunResultDTO } from '@/types/data'

const data = useDataSourceStore()

const createDialog = ref(false)
const creating = ref(false)
const form = reactive({
  name: '',
  kind: 'database',
  dialect: 'postgres',
  note: '',
  host: '127.0.0.1',
  port: 5432,
  database: '',
  user: '',
  password: '',
  schema: '',
  path: '',
  url: '',
})
const createFile = ref<File | null>(null)
const editingId = ref('')
const lastRun = ref<MappingRunResultDTO | null>(null)

const fileInput = ref<HTMLInputElement | null>(null)
const uploadTargetId = ref('')
const uploading = ref(false)

const automapDialog = ref(false)
const automapSourceId = ref('')
const automapTypeId = ref('')
const automapLoading = ref(false)

const sourceTone = (status: DataSourceDTO['status']): 'g' | 't' | 'o' | 'r' => {
  if (status === 'connected' || status === 'parsed') return 'g'
  if (status === 'pending') return 'o'
  return 'r'
}

const sourceStatusLabel: Record<DataSourceDTO['status'], string> = {
  connected: '已连接',
  parsed: '已解析',
  pending: '待连接',
  failed: '失败',
}

const blockedIssues = computed(() => (data.validation?.issues ?? []).filter((issue) => issue.level === 'block'))
const warnIssues = computed(() => (data.validation?.issues ?? []).filter((issue) => issue.level === 'warn'))
const pkCount = computed(() => data.mappings.filter((mapping) => mapping.isPk).length)
const fkCount = computed(() => data.mappings.filter((mapping) => mapping.isFk).length)

function cell(value: unknown): string {
  if (value === null || value === undefined || value === '') {
    return '—'
  }
  if (typeof value === 'object') {
    return JSON.stringify(value)
  }
  return String(value)
}

onMounted(async () => {
  await data.loadObjectTypes()
  await data.loadSources()
  if (data.selectedSourceId) {
    await data.select(data.selectedSourceId)
  }
})

async function onTypeChange(objectTypeId: string): Promise<void> {
  data.setActiveObjectType(objectTypeId)
  if (data.selectedSourceId) {
    await data.loadDetail(objectTypeId)
  }
}

async function pickSource(sourceId: string): Promise<void> {
  if (sourceId === data.selectedSourceId) {
    return
  }
  await data.select(sourceId)
}

async function testConnect(sourceId: string): Promise<void> {
  await data.connect(sourceId)
  ElMessage.success('连接测试完成（只读元数据探查）')
}

async function validateMappings(): Promise<void> {
  const result = await data.validate()
  if (result.valid) {
    ElMessage.success(result.summary)
  } else {
    ElMessage.warning(`${result.summary}：阻断 ${result.issues.filter((i) => i.level === 'block').length} 项`)
  }
}

async function runMapping(): Promise<void> {
  const result = await data.runMapping()
  lastRun.value = result
  ElMessage.success(`映射构建完成：批次 ${result.batch}，新增 ${result.createdObjects}，更新 ${result.updatedObjects}`)
}

function openCreate(): void {
  Object.assign(form, {
    name: '',
    kind: 'database',
    dialect: 'postgres',
    note: '',
    host: '127.0.0.1',
    port: 5432,
    database: '',
    user: '',
    password: '',
    schema: '',
    path: '',
    url: '',
  })
  createFile.value = null
  editingId.value = ''
  if (fileInput.value) fileInput.value.value = ''
  createDialog.value = true
}

function openEdit(source: DataSourceDTO): void {
  const config = (source.config ?? {}) as Record<string, unknown>
  Object.assign(form, {
    name: source.name,
    kind: source.kind,
    dialect: source.dialect,
    note: source.note,
    host: String(config.host ?? '127.0.0.1'),
    port: Number(config.port ?? (source.dialect.startsWith('mysql') ? 3306 : 5432)),
    database: String(config.database ?? ''),
    user: String(config.user ?? ''),
    password: String(config.password ?? ''),
    schema: String(config.schema ?? ''),
    path: String(config.path ?? ''),
    url: String(config.url ?? ''),
  })
  editingId.value = source.id
  createFile.value = null
  createDialog.value = true
}

async function confirmDelete(source: DataSourceDTO): Promise<void> {
  try {
    await ElMessageBox.confirm(
      `删除「${source.name}」会同时移除该源的字段映射、由它构建的对象实例与已上传文件，操作不可恢复。`,
      '删除数据源',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  const result = await deleteSource(source.id)
  ElMessage.success(`已删除数据源，同时清理 ${result.removedInstances} 条实例、${result.removedFacts} 条事实`)
  await data.loadSources()
}

function onKindChange(kind: string): void {
  if (kind === 'database' && form.dialect === 'csv') {
    form.dialect = 'postgres'
  }
  if (kind === 'file' && form.dialect !== 'excel') {
    form.dialect = 'csv'
  }
}

function buildConfig(): Record<string, unknown> {
  if (form.kind === 'file') {
    return {}
  }
  if (form.kind === 'rest') {
    return { url: form.url }
  }
  if (form.dialect === 'sqlite') {
    return { path: form.path }
  }
  return {
    host: form.host,
    port: Number(form.port) || (form.dialect.startsWith('mysql') ? 3306 : 5432),
    database: form.database,
    user: form.user,
    password: form.password,
    schema: form.schema || undefined,
  }
}

function onPickFile(event: Event): void {
  const target = event.target as HTMLInputElement
  createFile.value = target.files?.[0] ?? null
}

async function submitCreate(): Promise<void> {
  if (!form.name.trim()) {
    ElMessage.warning('数据源名称必填')
    return
  }
  if (!editingId.value && form.kind === 'file' && !createFile.value) {
    ElMessage.warning('文件型数据源需选择 CSV / Excel 文件')
    return
  }
  if (form.kind === 'database') {
    if (form.dialect === 'sqlite') {
      if (!form.path.trim()) {
        ElMessage.warning('SQLite 数据源需填写数据库文件的绝对路径')
        return
      }
    } else if (!form.host.trim() || !form.database.trim() || !form.user.trim()) {
      ElMessage.warning('请填写主机、库名与用户名')
      return
    }
  }
  if (form.kind === 'rest' && !form.url.trim()) {
    ElMessage.warning('请填写 REST 接口地址')
    return
  }
  creating.value = true
  try {
    if (editingId.value) {
      const updated = await updateSource(editingId.value, {
        name: form.name,
        note: form.note,
        dialect: form.dialect,
        config: buildConfig(),
      })
      if (updated.status === 'failed') {
        ElMessage.warning('名称与配置已保存，但连接仍失败：请检查主机、端口、库名与账号')
      } else {
        ElMessage.success('数据源已更新')
      }
      createDialog.value = false
      await data.loadSources()
      await data.select(editingId.value)
      return
    }
    const source = await createSource({
      name: form.name,
      kind: form.kind,
      dialect: form.dialect,
      note: form.note,
      config: buildConfig(),
    })
    if (form.kind === 'file' && createFile.value) {
      await uploadSourceFile(source.id, createFile.value)
      ElMessage.success('数据源已登记，文件已解析（只读边界，不写生产库）')
    } else if (source.status === 'failed') {
      ElMessage.warning('数据源已保存，但连接失败：请检查主机、端口、库名与账号，或改选「文件」类型上传 CSV')
    } else {
      ElMessage.success('数据源已保存（只读边界，不写生产库）')
    }
    createDialog.value = false
    await data.loadSources()
    await data.select(source.id)
  } finally {
    creating.value = false
  }
}

function pickFile(sourceId: string): void {
  uploadTargetId.value = sourceId
  fileInput.value?.click()
}

async function onUploadFile(event: Event): Promise<void> {
  const target = event.target as HTMLInputElement
  const file = target.files?.[0]
  if (!file || !uploadTargetId.value) {
    return
  }
  uploading.value = true
  try {
    await uploadSourceFile(uploadTargetId.value, file)
    ElMessage.success(`已上传并解析：${file.name}`)
    await data.loadSources()
    await data.select(uploadTargetId.value)
  } finally {
    uploading.value = false
    target.value = ''
  }
}

function openAutomap(sourceId: string): void {
  automapSourceId.value = sourceId
  automapTypeId.value = data.activeObjectTypeId || data.objectTypes[0]?.id || ''
  automapDialog.value = true
}

async function submitAutomap(): Promise<void> {
  if (!automapTypeId.value) {
    ElMessage.warning('请选择要映射的对象类型')
    return
  }
  automapLoading.value = true
  try {
    const result = await automapApi(automapSourceId.value, automapTypeId.value)
    data.setActiveObjectType(automapTypeId.value)
    ElMessage.success(`已生成 ${result.count ?? 0} 条字段映射`)
    automapDialog.value = false
    await data.loadSources()
    await data.select(automapSourceId.value)
  } finally {
    automapLoading.value = false
  }
}
</script>

<template>
  <div class="fade-in">
    <div class="page-head">
      <div>
        <h1>数据接入与治理</h1>
        <p>数据库资源 → 数据本体 → 字段映射 → 指标分析 → 场景洞察，全程可追溯、只读边界</p>
      </div>
      <div class="actions">
        <OntButton icon="plus" @click="openCreate">登记数据源</OntButton>
        <el-select v-model="data.activeObjectTypeId" style="width: 180px" @change="onTypeChange">
          <el-option v-for="type in data.objectTypes" :key="type.id" :label="type.displayName" :value="type.id" />
        </el-select>
        <OntButton icon="validation" @click="validateMappings">一致性校验</OntButton>
        <OntButton type="primary" icon="play" :loading="data.running" @click="runMapping">运行映射构建</OntButton>
      </div>
    </div>

    <input ref="fileInput" type="file" accept=".csv,.tsv,.xlsx,.xlsm" hidden @change="onUploadFile" />

    <div class="stat-grid">
      <OntStatCard label="数据源" :value="data.sources.length" delta="数据库 / 文件 / REST" icon="data" tone="teal" />
      <OntStatCard label="字段映射" :value="data.mappings.length" delta="主键 / 外键闭环" icon="link" tone="primary" />
      <OntStatCard label="一致性" :value="data.mappingValid ? '通过' : '未通过'" :delta="data.validation?.summary || '尚未校验'" icon="validation" :tone="data.mappingValid ? 'success' : 'warn'" :warn="!data.mappingValid" />
      <OntStatCard label="血缘条目" :value="data.lineage.length" delta="字段 → 属性 / 外键 → 链接" icon="object" tone="info" />
    </div>

    <div class="note" style="margin-top: 14px">
      <b>只读边界</b>
      {{ data.notice || '仅探查表结构与元数据，不读业务数据、不写生产库。连接配置本地保存。' }}
    </div>

    <div class="data-grid">
      <aside class="panel source-panel">
        <div class="panel-head">
          <span>数据源</span>
          <span class="mono">{{ data.sources.length }}</span>
        </div>
        <div class="source-list">
          <button
            v-for="source in data.sources"
            :key="source.id"
            type="button"
            class="source"
            :class="{ sel: source.id === data.selectedSourceId }"
            @click="pickSource(source.id)"
          >
            <div class="s-head">
              <b>{{ source.name }}</b>
              <OntTag :tone="sourceTone(source.status)" size="small">{{ sourceStatusLabel[source.status] }}</OntTag>
            </div>
            <div class="s-meta mono">{{ source.id }} · {{ source.kind }} / {{ source.dialect }}</div>
            <div class="s-foot">
              <span>{{ source.tableCount }} 表 · {{ source.mappingCount }} 映射</span>
              <span class="ro">{{ source.readonly ? '只读' : '可写' }}</span>
            </div>
            <div class="s-actions">
              <span class="link" @click.stop="testConnect(source.id)">测试连接</span>
              <span v-if="source.kind === 'file'" class="link" @click.stop="pickFile(source.id)">
                {{ uploading && uploadTargetId === source.id ? '上传中…' : '上传文件' }}
              </span>
              <span class="link" @click.stop="openAutomap(source.id)">自动映射</span>
              <span class="link" @click.stop="openEdit(source)">编辑</span>
              <span class="link danger" @click.stop="confirmDelete(source)">删除</span>
            </div>
          </button>
          <OntEmpty v-if="!data.sources.length" compact description="尚未登记数据源" />
        </div>
      </aside>

      <section class="main-col">
        <div class="panel">
          <div class="panel-head">
            <span>表结构探查</span>
            <span class="mono">{{ data.selectedSource?.name }} · {{ data.tables.length }} 张表</span>
          </div>
          <div class="panel-body">
            <details v-for="table in data.tables" :key="table.name" class="table-card" open>
              <summary>
                <span class="mono tname">{{ table.name }}</span>
                <span class="tcount">{{ table.fields.length }} 字段</span>
              </summary>
              <div class="fields">
                <div v-for="field in table.fields" :key="field.name" class="field">
                  <span class="mono fname">{{ field.name }}</span>
                  <span class="ftype">{{ field.type }}</span>
                  <OntTag v-if="field.nullable === false" tone="gray" size="small">NOT NULL</OntTag>
                  <span v-if="field.fk" class="fk mono">FK → {{ field.fk }}</span>
                </div>
              </div>
            </details>
            <OntEmpty v-if="!data.tables.length" compact description="该数据源暂无可探查的表结构" />
          </div>
        </div>

        <div class="panel" style="margin-top: 14px">
          <div class="panel-head">
            <span>字段映射（目标属性必须在 Schema 内）</span>
            <span class="mono">PK {{ pkCount }} · FK {{ fkCount }}</span>
          </div>
          <div class="panel-body">
            <table class="mapping-table">
              <thead>
                <tr>
                  <th>源表.字段</th>
                  <th>类型</th>
                  <th>目标属性</th>
                  <th>类别</th>
                  <th>状态</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="mapping in data.mappings" :key="mapping.id">
                  <td class="mono">{{ mapping.sourceTable }}.{{ mapping.sourceField }}</td>
                  <td class="mono dim">{{ mapping.sourceType }}</td>
                  <td class="mono prop">{{ mapping.targetProp }}</td>
                  <td>
                    <OntTag v-if="mapping.isPk" tone="o" size="small">PK</OntTag>
                    <OntTag v-else-if="mapping.isFk" tone="t" size="small">FK</OntTag>
                    <OntTag v-else tone="gray" size="small">{{ mapping.mappingKind }}</OntTag>
                  </td>
                  <td>
                    <OntTag :tone="mapping.validated ? 'g' : 'r'" size="small">{{ mapping.validated ? '已校验' : '待修复' }}</OntTag>
                  </td>
                </tr>
              </tbody>
            </table>
            <OntEmpty v-if="!data.mappings.length" compact description="尚未配置字段映射" />
          </div>
        </div>
      </section>

      <aside class="right-col">
        <div class="panel">
          <div class="panel-head">
            <span>物化预览</span>
            <span class="mono">{{ data.sample?.objectType.apiName }}</span>
          </div>
          <div class="panel-body">
            <div v-if="data.sample" class="preview-wrap">
              <table class="preview-table">
                <thead>
                  <tr>
                    <th v-for="column in data.sample.columns" :key="column">{{ column }}</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="(row, index) in data.sample.rows" :key="index">
                    <td v-for="column in data.sample.columns" :key="column" class="mono">{{ cell(row[column]) }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
            <OntEmpty v-else compact description="尚无实例预览，先运行映射构建" />
            <div v-if="data.sample?.maskedProperties?.length" class="mask-hint">
              已按当前角色权限隐藏敏感字段：{{ data.sample?.maskedProperties?.join('、') }}（需 read:sensitive 权限）
            </div>
            <div v-if="lastRun" class="run-result">
              <div><b>批次</b> <span class="mono">{{ lastRun.batch }}</span></div>
              <div><b>映射</b> {{ lastRun.mappings }} 条 · 新增 {{ lastRun.createdObjects }} · 更新 {{ lastRun.updatedObjects }}</div>
              <div class="route mono">{{ lastRun.route }}</div>
              <p class="route-note">{{ lastRun.routeNote }}</p>
            </div>
          </div>
        </div>

        <div class="panel" style="margin-top: 14px">
          <div class="panel-head">
            <span>数据血缘</span>
            <span class="mono">{{ data.lineage.length }}</span>
          </div>
          <div class="panel-body">
            <div v-for="(item, index) in data.lineage" :key="index" class="lineage-item">
              <LineageLink :from="item.from" :to="item.to" :type="item.type" />
            </div>
            <OntEmpty v-if="!data.lineage.length" compact description="暂无血缘记录" />
          </div>
        </div>

        <div class="panel" style="margin-top: 14px">
          <div class="panel-head">
            <span>一致性校验</span>
            <OntTag :tone="data.mappingValid ? 'g' : 'r'" size="small">{{ data.mappingValid ? '通过' : '未通过' }}</OntTag>
          </div>
          <div class="panel-body">
            <p class="summary">{{ data.validation?.summary || '尚未执行一致性校验' }}</p>
            <div v-for="(issue, index) in blockedIssues" :key="'b' + index" class="issue block">
              <OntTag tone="r" size="small">阻断</OntTag>
              <div>
                <b>{{ issue.message }}</b>
                <span v-if="issue.target" class="mono target">{{ issue.target }}</span>
              </div>
            </div>
            <div v-for="(issue, index) in warnIssues" :key="'w' + index" class="issue warn">
              <OntTag tone="o" size="small">警告</OntTag>
              <div>
                <b>{{ issue.message }}</b>
                <span v-if="issue.target" class="mono target">{{ issue.target }}</span>
              </div>
            </div>
            <div v-if="!blockedIssues.length && !warnIssues.length && data.validation" class="ok-line">主键唯一、外键闭环、每条关系可追溯到真实字段</div>
          </div>
        </div>
      </aside>
    </div>

    <div style="margin-top: 14px">
      <InstanceBrowser />
    </div>

    <el-dialog v-model="createDialog" :title="editingId ? '编辑数据源（只读）' : '登记数据源（只读）'" width="520px">
      <el-form label-width="82px" label-position="left">
        <el-form-item label="名称" required>
          <el-input v-model="form.name" placeholder="如：公安案件库（只读账号）" />
        </el-form-item>
        <el-form-item label="类型">
          <el-select v-model="form.kind" style="width: 100%" :disabled="!!editingId" @change="onKindChange">
            <el-option label="数据库（PostgreSQL / MySQL / SQLite）" value="database" />
            <el-option label="文件（CSV / Excel）" value="file" />
            <el-option label="REST 接口" value="rest" />
          </el-select>
          <span class="form-hint">
            {{ editingId ? '类型创建后不可修改；如需换类型请删除后重新登记' : '只想上传 CSV / Excel 时请选「文件」；「数据库」用于直连只读库，需要真实的连接参数' }}
          </span>
        </el-form-item>

        <template v-if="form.kind === 'file'">
          <el-form-item v-if="!editingId" label="数据文件" required>
            <input type="file" accept=".csv,.tsv,.xlsx,.xlsm" @change="onPickFile" />
            <span class="form-hint">支持 CSV / TSV / Excel，首行为字段名，列名与属性 API 名一致可自动映射</span>
          </el-form-item>
          <el-form-item v-else label="数据文件">
            <span class="form-hint">如需替换文件，请关闭弹窗后在数据源卡片上点「上传文件」重新上传，已有映射会按列名重新匹配</span>
          </el-form-item>
        </template>

        <template v-if="form.kind === 'database'">
          <el-form-item label="方言">
            <el-select v-model="form.dialect" style="width: 100%">
              <el-option label="PostgreSQL" value="postgres" />
              <el-option label="MySQL / MariaDB" value="mysql" />
              <el-option label="SQLite 文件" value="sqlite" />
            </el-select>
          </el-form-item>
          <template v-if="form.dialect === 'sqlite'">
            <el-form-item label="文件路径" required>
              <el-input v-model="form.path" placeholder="如：C:\\data\\police.db（服务器本机绝对路径）" />
            </el-form-item>
          </template>
          <template v-else>
            <el-form-item label="主机" required>
              <div class="inline-row">
                <el-input v-model="form.host" placeholder="127.0.0.1" />
                <el-input-number v-model="form.port" :min="1" :max="65535" controls-position="right" style="width: 120px" />
              </div>
            </el-form-item>
            <el-form-item label="库名" required>
              <el-input v-model="form.database" placeholder="如：police" />
            </el-form-item>
            <el-form-item label="用户名" required>
              <el-input v-model="form.user" placeholder="只读账号" />
            </el-form-item>
            <el-form-item label="密码">
              <el-input v-model="form.password" type="password" show-password placeholder="只读账号密码" />
            </el-form-item>
            <el-form-item label="Schema">
              <el-input v-model="form.schema" placeholder="可选，如 public" />
            </el-form-item>
          </template>
        </template>

        <template v-if="form.kind === 'rest'">
          <el-form-item label="接口地址" required>
            <el-input v-model="form.url" placeholder="https://host/api/list" />
          </el-form-item>
        </template>

        <el-form-item label="说明">
          <el-input v-model="form.note" type="textarea" :rows="2" placeholder="只读账号与网络白名单在治理侧审批" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createDialog = false">取消</el-button>
        <el-button type="primary" :loading="creating" @click="submitCreate">{{ editingId ? '保存修改' : '保存' }}</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="automapDialog" title="自动映射到对象类型" width="440px">
      <el-form label-width="96px" label-position="left">
        <el-form-item label="对象类型">
          <el-select v-model="automapTypeId" style="width: 100%">
            <el-option v-for="type in data.objectTypes" :key="type.id" :label="type.displayName" :value="type.id" />
          </el-select>
        </el-form-item>
        <p class="form-hint" style="margin: 0 0 4px">
          按源字段名与属性 API 名匹配，自动生成字段映射；生成后可点「运行映射构建」写入对象实例。
        </p>
      </el-form>
      <template #footer>
        <el-button @click="automapDialog = false">取消</el-button>
        <el-button type="primary" :loading="automapLoading" @click="submitAutomap">生成映射</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.stat-grid {
  display: grid;
  gap: 14px;
  grid-template-columns: repeat(4, minmax(0, 1fr));
}
.data-grid {
  display: grid;
  gap: 14px;
  grid-template-columns: 240px minmax(0, 1fr) 360px;
  margin-top: 14px;
  align-items: start;
}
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
.source-list {
  padding: 7px;
  display: flex;
  flex-direction: column;
  gap: 5px;
}
.source {
  text-align: left;
  border: 1px solid var(--color-border-2);
  background: var(--color-surface-2);
  border-radius: 8px;
  padding: 9px 10px;
  cursor: pointer;
  font-family: inherit;
}
.source:hover {
  border-color: var(--color-primary);
}
.source.sel {
  background: var(--color-primary-bg);
  border-color: #c7d2fe;
}
.s-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  font-size: 11.5px;
}
.s-meta {
  font-size: 10px;
  color: var(--color-text-3);
  margin-top: 3px;
}
.s-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  font-size: 9.5px;
  color: var(--color-text-3);
  margin-top: 5px;
}
.ro {
  color: var(--color-teal);
}
.s-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 5px;
}
.form-hint {
  font-size: 10px;
  color: var(--color-text-3);
  line-height: 1.6;
  display: block;
  margin-top: 4px;
}
.inline-row {
  display: flex;
  gap: 8px;
  width: 100%;
}
.link {
  font-size: 9.5px;
  color: var(--color-primary);
  cursor: pointer;
}
.link.danger {
  color: var(--color-danger, #ef4444);
}
.table-card {
  border: 1px solid var(--color-border-2);
  border-radius: 8px;
  margin-bottom: 8px;
  overflow: hidden;
}
.table-card summary {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 10px;
  background: var(--color-surface-2);
  cursor: pointer;
  list-style: none;
  font-size: 11px;
}
.table-card summary::-webkit-details-marker {
  display: none;
}
.tname {
  font-weight: 700;
}
.tcount {
  margin-left: auto;
  font-size: 9.5px;
  color: var(--color-text-3);
}
.fields {
  padding: 4px 10px 8px;
}
.field {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 4px 0;
  border-bottom: 1px dashed var(--color-border-2);
  font-size: 10.5px;
}
.field:last-child {
  border: none;
}
.fname {
  flex: 0 0 auto;
}
.ftype {
  color: var(--color-text-3);
  font-size: 9.5px;
}
.fk {
  margin-left: auto;
  font-size: 9px;
  color: var(--color-teal);
}
.mapping-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 10.5px;
}
.mapping-table th {
  text-align: left;
  font-weight: 600;
  color: var(--color-text-3);
  font-size: 9.5px;
  padding: 5px 8px;
  border-bottom: 1px solid var(--color-border);
  white-space: nowrap;
}
.mapping-table td {
  padding: 6px 8px;
  border-bottom: 1px solid var(--color-border-2);
  vertical-align: middle;
}
.mapping-table tr:hover td {
  background: var(--color-surface-2);
}
.dim {
  color: var(--color-text-3);
  font-size: 9.5px;
}
.prop {
  color: var(--color-primary);
  font-weight: 600;
}
.preview-wrap {
  overflow-x: auto;
}
.preview-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 9.5px;
}
.preview-table th {
  text-align: left;
  padding: 5px 6px;
  color: var(--color-text-3);
  border-bottom: 1px solid var(--color-border);
  white-space: nowrap;
}
.preview-table td {
  padding: 5px 6px;
  border-bottom: 1px solid var(--color-border-2);
  max-width: 140px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.run-result {
  margin-top: 10px;
  background: var(--color-success-bg);
  border: 1px solid #bbf7d0;
  border-radius: 8px;
  padding: 9px 11px;
  font-size: 10px;
  color: #15803d;
  line-height: 1.7;
}
.route-note {
  margin-top: 4px;
  color: #166534;
  font-size: 9.5px;
}
.mask-hint {
  margin-top: 8px;
  padding: 6px 9px;
  border-radius: 6px;
  background: #fffbeb;
  border: 1px solid #fde68a;
  color: #92400e;
  font-size: 9.5px;
  line-height: 1.6;
}
.lineage-item {
  margin-bottom: 6px;
}
.summary {
  font-size: 10.5px;
  color: var(--color-text-2);
  line-height: 1.6;
  margin-bottom: 6px;
}
.issue {
  display: flex;
  gap: 7px;
  align-items: flex-start;
  padding: 6px 0;
  border-bottom: 1px solid var(--color-border-2);
}
.issue div {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}
.issue b {
  font-size: 10.5px;
  font-weight: 600;
}
.target {
  font-size: 9px;
  color: var(--color-text-3);
}
.ok-line {
  font-size: 10px;
  color: var(--color-success);
  padding-top: 4px;
}
@media (max-width: 1400px) {
  .data-grid {
    grid-template-columns: 220px minmax(0, 1fr);
  }
  .right-col {
    grid-column: 1 / -1;
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 14px;
    align-items: start;
  }
  .right-col .panel {
    margin-top: 0 !important;
  }
}
@media (max-width: 1000px) {
  .stat-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .data-grid {
    grid-template-columns: 1fr;
  }
  .right-col {
    grid-template-columns: 1fr;
  }
}
</style>
