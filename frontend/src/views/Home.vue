<template>
  <div class="page home-page">
    <section class="hero">
      <div class="hero-copy">
        <div class="hero-eyebrow">
          <span class="hero-eyebrow-dot"></span>
          欢迎回来
        </div>
        <h1 class="hero-title">你好，{{ userInfo?.name || '同学' }}</h1>
        <p class="hero-desc">
          欢迎使用智能实验室预约系统 · 当前身份：{{ roleLabel }}
        </p>
      </div>
    </section>

    <div v-if="statCards.length" class="stat-grid">
      <div
        v-for="(item, index) in statCards"
        :key="item.label"
        class="stat-card"
        :class="`tone-${index}`"
      >
        <div class="stat-icon">
          <el-icon><component :is="statIcons[index]" /></el-icon>
        </div>
        <div class="stat-body">
          <div class="stat-label">{{ item.label }}</div>
          <div class="stat-value">{{ item.value }}</div>
        </div>
      </div>
    </div>

    <section class="section-card">
      <div class="section-head">
        <h3 class="section-title">系统能做什么</h3>
      </div>
      <div class="feature-grid">
        <div v-for="(item, index) in features" :key="item.title" class="feature-item">
          <div class="feature-icon">
            <el-icon><component :is="featureIcons[index]" /></el-icon>
          </div>
          <div class="feature-title">{{ item.title }}</div>
          <div class="feature-desc">{{ item.desc }}</div>
        </div>
      </div>
    </section>

    <section class="section-card">
      <div class="section-head">
        <h3 class="section-title">快捷入口</h3>
      </div>
      <div class="shortcut-grid">
        <button
          v-for="item in shortcuts"
          :key="item.path"
          type="button"
          class="shortcut"
          @click="$router.push(item.path)"
        >
          <span class="shortcut-icon">
            <el-icon><component :is="shortcutIcon(item.path)" /></el-icon>
          </span>
          <span class="shortcut-label">{{ item.label }}</span>
          <el-icon class="shortcut-arrow"><ArrowRight /></el-icon>
        </button>
      </div>
    </section>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useUser } from '@/utils/user'
import { getLabPageList } from '@/api/lab'
import { getReservationPageList } from '@/api/reservation'
import {
  OfficeBuilding,
  Tickets,
  ChatDotRound,
  Calendar,
  Reading,
  Cpu,
  ArrowRight,
  DocumentChecked,
  House,
  Setting,
  User
} from '@element-plus/icons-vue'

const { userInfo } = useUser()

const labTotal = ref('-')
const reservationTotal = ref('-')

const roleLabel = computed(() => (userInfo.value?.role === 'admin' ? '管理员' : '学生'))

const statIcons = [OfficeBuilding, Tickets, ChatDotRound]
const featureIcons = [Calendar, Reading, Cpu]

const statCards = computed(() => {
  if (userInfo.value?.role === 'student') {
    return [
      { label: '开放实验室（约）', value: labTotal.value },
      { label: '与我相关的预约', value: reservationTotal.value },
      { label: 'AI 助手', value: '已接入' }
    ]
  } else {
    return []
  }
})

const features = [
  {
    title: '业务预约',
    desc: '实验室 / 设备浏览、提交预约、我的预约与管理员审核。'
  },
  {
    title: '知识库问答',
    desc: 'RAG 检索规则与开放时间等文档，回答有据可依。'
  },
  {
    title: '智能 Agent',
    desc: 'Tool Calling + LangGraph：查库、流式过程可见，对话确认后提交预约。'
  }
]

const shortcutIconMap = {
  '/manager/audit-reservation': DocumentChecked,
  '/manager/lab': House,
  '/manager/equipment': Setting,
  '/manager/user': User,
  '/manager/ai-chat': ChatDotRound,
  '/manager/lablist': OfficeBuilding,
  '/manager/my-reservation': Tickets
}

const shortcutIcon = (path) => shortcutIconMap[path] || ArrowRight

const shortcuts = computed(() => {
  const list = []
  if (userInfo.value?.role === 'admin') {
    list.push(
      { label: '预约审核', path: '/manager/audit-reservation' },
      { label: '实验室管理', path: '/manager/lab' },
      { label: '设备管理', path: '/manager/equipment' },
      { label: '用户管理', path: '/manager/user' }
    )
  } else {
    list.push(
      { label: 'AI 智能助手', path: '/manager/ai-chat' },
      { label: '实验室列表', path: '/manager/lablist' },
      { label: '我的预约', path: '/manager/my-reservation' }
    )
  }
  return list
})

onMounted(async () => {
  try {
    const labRes = await getLabPageList({ page: 1, page_size: 1, status: 1 })
    if (labRes.code === 200) labTotal.value = labRes.data?.total ?? 0
  } catch {
    labTotal.value = '-'
  }
  try {
    const resRes = await getReservationPageList({ page: 1, page_size: 1 })
    if (resRes.code === 200) reservationTotal.value = resRes.data?.total ?? 0
  } catch {
    reservationTotal.value = '-'
  }
})
</script>

<style scoped>
.home-page {
  gap: 20px;
}

/* ------------------------------ Hero ------------------------------ */

.hero {
  position: relative;
  overflow: hidden;
  padding: 36px 40px;
  border-radius: 24px;
  color: #fff;
  background:
    radial-gradient(120% 160% at 88% 18%, rgba(246, 196, 83, 0.2) 0%, rgba(246, 196, 83, 0) 45%),
    radial-gradient(100% 140% at 72% 0%, rgba(99, 125, 255, 0.45) 0%, rgba(99, 125, 255, 0) 60%),
    linear-gradient(120deg, #101c38 0%, #15264c 55%, #1b2f63 100%);
  box-shadow: 0 32px 64px -44px rgba(16, 28, 56, 0.85);
}

.hero::before {
  content: "";
  position: absolute;
  right: -110px;
  bottom: -190px;
  width: 460px;
  height: 460px;
  border: 1px solid rgba(255, 255, 255, 0.07);
  border-radius: 50%;
  box-shadow:
    0 0 0 60px rgba(255, 255, 255, 0.025),
    0 0 0 120px rgba(255, 255, 255, 0.015);
  pointer-events: none;
}

.hero-copy {
  position: relative;
  z-index: 1;
  max-width: 640px;
}

.hero-eyebrow {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 6px 13px;
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.08);
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 1.6px;
  color: rgba(226, 234, 255, 0.82);
  backdrop-filter: blur(4px);
}

.hero-eyebrow-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--lab-accent);
  box-shadow: 0 0 0 3px rgba(246, 196, 83, 0.16);
}

.hero-title {
  margin-top: 18px;
  font-size: 32px;
  font-weight: 700;
  letter-spacing: 0.5px;
  line-height: 1.3;
  background: linear-gradient(100deg, #ffffff 20%, #cad8ff 100%);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
}

.hero-desc {
  margin-top: 12px;
  font-size: 13.5px;
  line-height: 1.7;
  color: rgba(214, 225, 255, 0.7);
}

/* ------------------------------ 数据卡片 ------------------------------ */

.stat-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
}

.stat-card {
  position: relative;
  display: flex;
  align-items: center;
  gap: 16px;
  overflow: hidden;
  padding: 22px 24px;
  border: 1px solid #e9eef7;
  border-radius: 18px;
  background: #fff;
  box-shadow: 0 18px 40px -34px rgba(18, 34, 72, 0.4);
  transition:
    transform 0.25s ease,
    box-shadow 0.25s ease,
    border-color 0.25s ease;
}

.stat-card::after {
  content: "";
  position: absolute;
  top: -40px;
  right: -30px;
  width: 110px;
  height: 110px;
  border-radius: 50%;
  background: currentColor;
  opacity: 0.05;
}

.stat-card:hover {
  transform: translateY(-3px);
  border-color: #dde5f8;
  box-shadow: 0 26px 48px -34px rgba(18, 34, 72, 0.48);
}

.stat-icon {
  display: grid;
  place-items: center;
  flex: none;
  width: 48px;
  height: 48px;
  border-radius: 14px;
  font-size: 21px;
}

.stat-body {
  position: relative;
  z-index: 1;
  min-width: 0;
}

.stat-label {
  font-size: 12.5px;
  color: var(--lab-muted);
}

.stat-value {
  margin-top: 6px;
  font-size: 29px;
  font-weight: 700;
  letter-spacing: -0.5px;
  line-height: 1.1;
  color: #1a2540;
}

.stat-card.tone-0 {
  color: #3f6bff;
}

.stat-card.tone-0 .stat-icon {
  color: #3f6bff;
  background: linear-gradient(135deg, #eef3ff 0%, #e2eaff 100%);
}

.stat-card.tone-1 {
  color: #7a5cf0;
}

.stat-card.tone-1 .stat-icon {
  color: #7a5cf0;
  background: linear-gradient(135deg, #f3efff 0%, #e9e2ff 100%);
}

.stat-card.tone-2 {
  color: #d68f18;
}

.stat-card.tone-2 .stat-icon {
  color: #d68f18;
  background: linear-gradient(135deg, #fff7e8 0%, #ffefcf 100%);
}

/* ------------------------------ 内容区块 ------------------------------ */

.section-card {
  padding: 24px 26px 26px;
  border: 1px solid #e9eef7;
  border-radius: 20px;
  background: #fff;
  box-shadow: 0 18px 40px -34px rgba(18, 34, 72, 0.4);
}

.section-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 22px;
}

.section-title {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 16px;
  font-weight: 700;
  letter-spacing: 0.2px;
  color: #1c2740;
}

.section-title::before {
  content: "";
  width: 4px;
  height: 17px;
  border-radius: 99px;
  background: linear-gradient(180deg, #4d7bff 0%, #7c5cff 100%);
}

.feature-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
}

.feature-item {
  padding: 20px;
  border: 1px solid #eef2fa;
  border-radius: 16px;
  background: linear-gradient(180deg, #fafcff 0%, #ffffff 100%);
  transition:
    transform 0.25s ease,
    border-color 0.25s ease,
    box-shadow 0.25s ease;
}

.feature-item:hover {
  transform: translateY(-3px);
  border-color: #dce5fa;
  box-shadow: 0 24px 40px -32px rgba(30, 55, 110, 0.45);
}

.feature-icon {
  display: grid;
  place-items: center;
  width: 42px;
  height: 42px;
  border-radius: 12px;
  font-size: 19px;
  color: var(--lab-primary);
  background: #eef3ff;
}

.feature-title {
  margin-top: 15px;
  font-size: 15px;
  font-weight: 600;
  color: #1f2b45;
}

.feature-desc {
  margin-top: 8px;
  font-size: 12.5px;
  line-height: 1.75;
  color: var(--lab-muted);
}

/* ------------------------------ 快捷入口 ------------------------------ */

.shortcut-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(210px, 1fr));
  gap: 12px;
}

.shortcut {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
  padding: 13px 15px;
  border: 1px solid #e9eef8;
  border-radius: 14px;
  background: #fff;
  font-family: inherit;
  font-size: 13.5px;
  font-weight: 500;
  color: #34405c;
  text-align: left;
  cursor: pointer;
  transition:
    transform 0.2s ease,
    border-color 0.2s ease,
    background-color 0.2s ease,
    box-shadow 0.2s ease;
}

.shortcut:hover {
  transform: translateY(-2px);
  border-color: #cdd9ff;
  background: #f8faff;
  box-shadow: 0 18px 30px -26px rgba(30, 55, 110, 0.5);
}

.shortcut-icon {
  display: grid;
  place-items: center;
  flex: none;
  width: 34px;
  height: 34px;
  border-radius: 10px;
  font-size: 16px;
  color: var(--lab-primary);
  background: #f1f5ff;
}

.shortcut-arrow {
  margin-left: auto;
  font-size: 13px;
  color: #b3bdd2;
  transition:
    transform 0.2s ease,
    color 0.2s ease;
}

.shortcut:hover .shortcut-arrow {
  color: var(--lab-primary);
  transform: translateX(3px);
}

</style>
