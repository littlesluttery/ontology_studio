<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '@/stores/auth'
import type { RoleName } from '@/types/auth'

interface RoleOption {
  role: RoleName
  name: string
  desc: string
  mark: string
}

const options: RoleOption[] = [
  { role: 'ontology-owner', name: '本体 Owner', desc: '建模、发布与全局授权', mark: 'O' },
  { role: 'ontology-editor', name: '本体 Editor', desc: '对象建模与候选提交', mark: 'E' },
  { role: 'ontology-reviewer', name: '评审专家', desc: '三区签核与质量把关', mark: 'R' },
  { role: 'ontology-viewer', name: '本体 Viewer', desc: '全局模型只读浏览', mark: 'V' },
  { role: 'data-engineer', name: '数据工程师', desc: '数据源接入与实例构建', mark: 'D' },
  { role: 'knowledge-operator', name: '知识运营', desc: '文档入库与知识问答', mark: 'K' },
  { role: 'agent-engineer', name: 'Agent 工程师', desc: 'MCP 工具与行动编排', mark: 'A' },
  { role: 'discoverer', name: 'Discoverer', desc: '跨域发现与只读探索', mark: 'X' },
]

const router = useRouter()
const route = useRoute()
const auth = useAuthStore()
const selected = ref<RoleName>('ontology-owner')
const busy = ref(false)

onMounted(() => {
  const last = localStorage.getItem('os-last-role') as RoleName | null
  if (last && options.some((item) => item.role === last)) {
    selected.value = last
  }
})

async function submit(): Promise<void> {
  busy.value = true
  try {
    await auth.login(selected.value)
    localStorage.setItem('os-last-role', selected.value)
    ElMessage.success('登录成功，欢迎回来')
    const redirect = typeof route.query.redirect === 'string' ? route.query.redirect : '/'
    await router.replace(redirect)
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : '登录失败，请重试')
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="login-page">
    <div class="glow glow-a"></div>
    <div class="glow glow-b"></div>
    <div class="grid-bg"></div>

    <section class="brand">
      <div class="brand-top">
        <div class="logo"><span></span><span></span><span></span></div>
        <div>
          <div class="brand-name">Ontology Studio</div>
          <div class="brand-sub">端到端本体建模平台</div>
        </div>
      </div>

      <div class="brand-main">
        <p class="eyebrow">SEMANTIC OPERATING SYSTEM</p>
        <h1>让业务知识<br />成为可执行的<span>语义底座</span></h1>
        <p class="brand-desc">
          从能力问题到对象建模、校验签核、数据接入与知识问答，一条链路完成本体从设计到生产。
        </p>
        <ul class="brand-features">
          <li><i></i>三区隔离 · 候选 / 评审 / 生产</li>
          <li><i></i>三道校验闸 · 语法 / 结构 / 逻辑</li>
          <li><i></i>GraphRAG 问答 · 全部回答附来源</li>
          <li><i></i>模型网关 · 本地与现有 API 双通道</li>
        </ul>
      </div>

      <div class="brand-foot">
        <span class="pulse"></span>
        私有化内网部署 · 数据不出内网
      </div>
    </section>

    <section class="login-wrap">
      <div class="login-card">
        <div class="card-head">
          <p class="eyebrow dark">WELCOME BACK</p>
          <h2>选择身份进入工作台</h2>
          <p class="card-desc">演示环境以角色作为登录身份，登录后权限即时生效</p>
        </div>

        <div class="role-grid">
          <button
            v-for="item in options"
            :key="item.role"
            type="button"
            class="role-card"
            :class="{ active: selected === item.role }"
            @click="selected = item.role"
          >
            <span class="role-mark">{{ item.mark }}</span>
            <span class="role-text">
              <b>{{ item.name }}</b>
              <small>{{ item.desc }}</small>
            </span>
            <span class="tick"></span>
          </button>
        </div>

        <button type="button" class="submit" :disabled="busy" @click="submit">
          <span class="submit-glow"></span>
          {{ busy ? '正在进入…' : '进入平台' }}
          <span class="arrow">→</span>
        </button>

        <p class="card-note">进入即表示使用当前角色会话；退出登录会立即撤销本次令牌。</p>
      </div>
      <div class="login-foot">Ontology Studio · v1.0 · Semantic Operating System</div>
    </section>
  </div>
</template>

<style scoped>
.login-page {
  position: relative;
  min-height: 100vh;
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(460px, 540px);
  overflow: hidden;
  background: radial-gradient(circle at 18% 12%, #123a55 0%, #0b1b2d 38%, #060e1a 100%);
  color: #fff;
}
.grid-bg {
  position: absolute;
  inset: 0;
  pointer-events: none;
  opacity: 0.16;
  background-image: linear-gradient(rgba(148, 197, 255, 0.16) 1px, transparent 1px),
    linear-gradient(90deg, rgba(148, 197, 255, 0.16) 1px, transparent 1px);
  background-size: 56px 56px;
  mask-image: linear-gradient(90deg, #000, transparent 80%);
}
.glow {
  position: absolute;
  border-radius: 50%;
  filter: blur(90px);
  pointer-events: none;
  animation: float 14s ease-in-out infinite alternate;
}
.glow-a {
  width: 420px;
  height: 420px;
  left: 12%;
  top: -10%;
  background: rgba(14, 165, 233, 0.28);
}
.glow-b {
  width: 360px;
  height: 360px;
  left: 38%;
  bottom: -18%;
  background: rgba(99, 102, 241, 0.24);
  animation-delay: -5s;
}
@keyframes float {
  from { transform: translate3d(0, 0, 0) scale(1); }
  to { transform: translate3d(40px, 30px, 0) scale(1.12); }
}

.brand {
  position: relative;
  z-index: 1;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  padding: 42px clamp(36px, 6vw, 88px);
}
.brand-top {
  display: flex;
  align-items: center;
  gap: 14px;
}
.logo {
  position: relative;
  width: 42px;
  height: 42px;
  transform: rotate(45deg);
}
.logo span {
  position: absolute;
  border: 1.5px solid #38bdf8;
  border-radius: 4px;
}
.logo span:nth-child(1) { inset: 0; }
.logo span:nth-child(2) { inset: 9px; border-color: #818cf8; }
.logo span:nth-child(3) { inset: 18px; background: #38bdf8; border: none; box-shadow: 0 0 16px #38bdf8; }
.brand-name {
  font-size: 16px;
  font-weight: 700;
  letter-spacing: 0.04em;
}
.brand-sub {
  margin-top: 2px;
  font-size: 11px;
  color: #8ba6c4;
  letter-spacing: 0.16em;
}
.brand-main {
  max-width: 620px;
}
.eyebrow {
  margin: 0 0 14px;
  font-size: 10px;
  letter-spacing: 0.34em;
  color: #5eead4;
  font-weight: 700;
}
.brand-main h1 {
  margin: 0;
  font-size: clamp(34px, 4.4vw, 56px);
  line-height: 1.18;
  letter-spacing: -0.02em;
  font-weight: 700;
}
.brand-main h1 span {
  display: inline-block;
  margin-left: 6px;
  background: linear-gradient(100deg, #5eead4, #60a5fa 55%, #a5b4fc);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
}
.brand-desc {
  max-width: 500px;
  margin: 22px 0 26px;
  font-size: 13px;
  line-height: 1.9;
  color: #9bb4cd;
}
.brand-features {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px 22px;
}
.brand-features li {
  display: flex;
  align-items: center;
  gap: 9px;
  font-size: 11.5px;
  color: #c4d5e8;
}
.brand-features i {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #34d399;
  box-shadow: 0 0 0 4px rgba(52, 211, 153, 0.12);
}
.brand-foot {
  display: flex;
  align-items: center;
  gap: 9px;
  font-size: 10.5px;
  color: #6f8aa7;
  letter-spacing: 0.06em;
}
.pulse {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #34d399;
  box-shadow: 0 0 0 5px rgba(52, 211, 153, 0.1);
}

.login-wrap {
  position: relative;
  z-index: 2;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 40px 48px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.02), rgba(255, 255, 255, 0.05));
  border-left: 1px solid rgba(148, 197, 255, 0.12);
  backdrop-filter: blur(12px);
}
.login-card {
  width: 100%;
  max-width: 440px;
  padding: 34px 32px 28px;
  border-radius: 20px;
  border: 1px solid rgba(148, 197, 255, 0.18);
  background: rgba(9, 24, 42, 0.72);
  box-shadow: 0 28px 80px rgba(2, 8, 20, 0.55), inset 0 1px 0 rgba(255, 255, 255, 0.06);
}
.card-head {
  margin-bottom: 22px;
}
.eyebrow.dark {
  color: #5eead4;
  margin-bottom: 10px;
}
.card-head h2 {
  margin: 0;
  font-size: 23px;
  letter-spacing: -0.01em;
}
.card-desc {
  margin: 8px 0 0;
  font-size: 11.5px;
  line-height: 1.7;
  color: #89a3bf;
}
.role-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}
.role-card {
  position: relative;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px 11px;
  min-height: 66px;
  border: 1px solid rgba(148, 197, 255, 0.14);
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.03);
  color: #d6e4f2;
  text-align: left;
  cursor: pointer;
  transition: all 0.18s ease;
}
.role-card:hover {
  border-color: rgba(94, 234, 212, 0.45);
  background: rgba(94, 234, 212, 0.07);
  transform: translateY(-1px);
}
.role-card.active {
  border-color: #34d399;
  background: linear-gradient(135deg, rgba(52, 211, 153, 0.16), rgba(96, 165, 250, 0.1));
  box-shadow: 0 0 0 1px rgba(52, 211, 153, 0.28), 0 8px 22px rgba(16, 185, 129, 0.12);
}
.role-mark {
  flex: 0 0 32px;
  height: 32px;
  display: grid;
  place-items: center;
  border-radius: 9px;
  font-size: 12px;
  font-weight: 700;
  color: #8fd9ff;
  background: rgba(96, 165, 250, 0.12);
  border: 1px solid rgba(96, 165, 250, 0.2);
}
.role-card.active .role-mark {
  color: #06231c;
  background: #5eead4;
  border-color: #5eead4;
}
.role-text {
  display: flex;
  flex-direction: column;
  min-width: 0;
  gap: 3px;
}
.role-text b {
  font-size: 12px;
  font-weight: 650;
}
.role-text small {
  font-size: 9.5px;
  color: #819bb8;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.tick {
  position: absolute;
  right: 9px;
  top: 9px;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  border: 1px solid rgba(148, 197, 255, 0.35);
}
.role-card.active .tick {
  background: #34d399;
  border-color: #34d399;
  box-shadow: 0 0 8px rgba(52, 211, 153, 0.8);
}
.submit {
  position: relative;
  width: 100%;
  margin-top: 22px;
  padding: 13px 16px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  border: none;
  border-radius: 12px;
  background: linear-gradient(100deg, #0ea5e9, #4f46e5 62%, #7c3aed);
  color: #fff;
  font-size: 13px;
  font-weight: 650;
  letter-spacing: 0.08em;
  cursor: pointer;
  overflow: hidden;
  box-shadow: 0 12px 30px rgba(79, 70, 229, 0.28);
  transition: transform 0.18s ease, box-shadow 0.18s ease;
}
.submit:hover:not(:disabled) {
  transform: translateY(-1px);
  box-shadow: 0 16px 36px rgba(79, 70, 229, 0.38);
}
.submit:disabled {
  opacity: 0.65;
  cursor: wait;
}
.submit-glow {
  position: absolute;
  top: -80%;
  left: -30%;
  width: 40%;
  height: 260%;
  background: linear-gradient(90deg, transparent, rgba(255, 255, 255, 0.22), transparent);
  transform: rotate(22deg);
  animation: sweep 4s ease-in-out infinite;
}
@keyframes sweep {
  0%, 60% { left: -40%; }
  100% { left: 120%; }
}
.arrow {
  font-size: 17px;
  line-height: 1;
}
.card-note {
  margin: 16px 0 0;
  text-align: center;
  font-size: 10px;
  color: #6e88a5;
}
.login-foot {
  margin-top: 18px;
  font-size: 10px;
  color: #54708d;
  letter-spacing: 0.05em;
}

@media (max-width: 1080px) {
  .login-page {
    grid-template-columns: 1fr;
  }
  .brand {
    display: none;
  }
  .login-wrap {
    border-left: none;
    padding: 28px 20px;
  }
}
@media (max-width: 520px) {
  .login-card {
    padding: 26px 20px 22px;
  }
  .role-grid {
    grid-template-columns: 1fr;
  }
}
</style>
