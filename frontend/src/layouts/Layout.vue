<template>
  <div class="app-shell">
    <el-container class="app-layout">
      <el-aside width="240px" class="app-aside">
        <div class="brand">
          <div class="brand-logo">
            <img src="@/assets/imgs/logo.png" alt="logo" />
          </div>
          <div class="brand-copy">
            <div class="brand-name">智能实验室</div>
            <div class="brand-sub">SMART LAB</div>
          </div>
        </div>

        <div class="nav-label">功能导航</div>

        <el-menu router :default-active="route.path" class="app-menu">
          <el-menu-item index="/manager/home">
            <el-icon><icon-menu /></el-icon>
            <span>系统首页</span>
          </el-menu-item>
          <el-menu-item index="/manager/ai-chat" v-if="userInfo?.role === 'student'">
            <el-icon><ChatDotRound /></el-icon>
            <span>AI智能助手</span>
          </el-menu-item>
          <el-menu-item index="/manager/lablist" v-if="userInfo?.role === 'student'">
            <el-icon><OfficeBuilding /></el-icon>
            <span>实验室列表</span>
          </el-menu-item>
          <el-menu-item index="/manager/lab" v-if="userInfo?.role === 'admin'">
            <el-icon><House /></el-icon>
            <span>实验室管理</span>
          </el-menu-item>
          <el-menu-item index="/manager/equipment" v-if="userInfo?.role === 'admin'">
            <el-icon><Setting /></el-icon>
            <span>设备列表管理</span>
          </el-menu-item>
          <el-menu-item index="/manager/my-reservation" v-if="userInfo?.role === 'student'">
            <el-icon><Tickets /></el-icon>
            <span>我的预约</span>
          </el-menu-item>
          <el-menu-item index="/manager/audit-reservation" v-if="userInfo?.role === 'admin'">
            <el-icon><DocumentChecked /></el-icon>
            <span>预约审核</span>
          </el-menu-item>
          <el-menu-item index="/manager/user" v-if="userInfo?.role === 'admin'">
            <el-icon><User /></el-icon>
            <span>用户管理</span>
          </el-menu-item>
        </el-menu>

        <div class="aside-foot">
          <span class="aside-foot-dot"></span>
          智能调度 · 高效预约
        </div>
      </el-aside>

      <el-container class="app-body">
        <el-header class="app-header">
          <div class="header-tagline">
            <span class="header-dot"></span>
            让实验资源触手可及
          </div>

          <el-dropdown trigger="click" @command="handleCommand">
            <div class="user-chip">
              <img v-if="userInfo?.avatar" :src="userInfo.avatar" alt="" class="user-avatar" />
              <div v-else class="user-avatar user-avatar-fallback">{{ avatarText }}</div>
              <div class="user-meta">
                <span class="user-name">{{ userInfo?.name || '未登录' }}</span>
                <span class="user-role">{{ roleLabel }}</span>
              </div>
              <el-icon class="user-caret"><ArrowDown /></el-icon>
            </div>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="profile">个人资料</el-dropdown-item>
                <el-dropdown-item command="password">修改密码</el-dropdown-item>
                <el-dropdown-item divided command="logout">退出登录</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </el-header>

        <el-main class="app-main">
          <router-view />
        </el-main>
      </el-container>
    </el-container>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import router from '@/router'
import { logout } from '@/utils/auth'
import { useUser } from '@/utils/user'
import {
  Menu as IconMenu,
  House,
  Setting,
  User,
  OfficeBuilding,
  Tickets,
  DocumentChecked,
  ChatDotRound,
  ArrowDown
} from '@element-plus/icons-vue'

const route = useRoute()
const { userInfo } = useUser()

const roleLabel = computed(() => (userInfo.value?.role === 'admin' ? '管理员' : '学生'))
const avatarText = computed(() => userInfo.value?.name?.slice(0, 1) || 'U')

const handleCommand = (command) => {
  if (command === 'profile') {
    router.push('/manager/profile')
  } else if (command === 'password') {
    router.push('/manager/password')
  } else if (command === 'logout') {
    logout()
    router.push('/login')
  }
}
</script>

<style scoped>
.app-shell {
  min-height: 100vh;
}

.app-layout {
  min-height: 100vh;
}

/* ------------------------------ 侧边栏 ------------------------------ */

.app-aside {
  position: sticky;
  top: 0;
  display: flex;
  flex-direction: column;
  height: 100vh;
  padding: 22px 14px 18px;
  overflow: hidden auto;
  color: #fff;
  background:
    radial-gradient(120% 80% at 100% 0%, rgba(88, 122, 255, 0.24) 0%, rgba(88, 122, 255, 0) 58%),
    radial-gradient(90% 60% at 0% 100%, rgba(246, 196, 83, 0.08) 0%, rgba(246, 196, 83, 0) 55%),
    linear-gradient(180deg, #101b33 0%, #0a1223 100%);
  box-shadow: 1px 0 0 rgba(255, 255, 255, 0.04) inset;
}

.app-aside::after {
  content: "";
  position: absolute;
  top: 34%;
  right: -80px;
  width: 200px;
  height: 200px;
  border-radius: 50%;
  background: rgba(246, 196, 83, 0.08);
  filter: blur(50px);
  pointer-events: none;
}

.brand {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 4px 8px 2px;
}

.brand-logo {
  display: grid;
  place-items: center;
  flex: none;
  width: 44px;
  height: 44px;
  border-radius: 13px;
  background: #fff;
  box-shadow: 0 14px 26px -16px rgba(0, 0, 0, 0.85);
}

.brand-logo img {
  width: 28px;
  height: 28px;
}

.brand-name {
  font-size: 17px;
  font-weight: 700;
  letter-spacing: 0.6px;
  color: #fff;
}

.brand-sub {
  margin-top: 3px;
  font-size: 9px;
  font-weight: 600;
  letter-spacing: 3px;
  color: rgba(214, 225, 255, 0.42);
}

.nav-label {
  position: relative;
  z-index: 1;
  margin: 30px 12px 8px;
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 2px;
  color: rgba(214, 225, 255, 0.34);
}

.app-menu {
  position: relative;
  z-index: 1;
  flex: 1;
  border-right: none;
  background: transparent;
  --el-menu-bg-color: transparent;
  --el-menu-text-color: rgba(226, 234, 255, 0.72);
  --el-menu-hover-bg-color: rgba(255, 255, 255, 0.06);
  --el-menu-active-color: #fff;
}

.app-menu :deep(.el-menu-item) {
  height: 46px;
  margin: 4px 0;
  border-radius: 12px;
  font-size: 13.5px;
  font-weight: 500;
  line-height: 46px;
  letter-spacing: 0.2px;
  transition:
    background-color 0.2s ease,
    color 0.2s ease,
    box-shadow 0.2s ease;
}

.app-menu :deep(.el-menu-item .el-icon) {
  margin-right: 10px;
  font-size: 17px;
  color: rgba(200, 214, 255, 0.6);
  transition: color 0.2s ease;
}

.app-menu :deep(.el-menu-item:hover) {
  color: #fff;
  background: rgba(255, 255, 255, 0.07);
}

.app-menu :deep(.el-menu-item:hover .el-icon) {
  color: #fff;
}

.app-menu :deep(.el-menu-item.is-active) {
  color: #fff;
  background: linear-gradient(135deg, #4d7bff 0%, #6a5cf5 100%);
  box-shadow: 0 12px 24px -14px rgba(77, 123, 255, 0.9);
}

.app-menu :deep(.el-menu-item.is-active .el-icon) {
  color: #fff;
}

.aside-foot {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: center;
  gap: 9px;
  margin: 18px 8px 0;
  padding: 12px 14px;
  border: 1px solid rgba(255, 255, 255, 0.06);
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.03);
  font-size: 11px;
  letter-spacing: 0.4px;
  color: rgba(214, 225, 255, 0.45);
}

.aside-foot-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--lab-accent);
  box-shadow: 0 0 0 3px rgba(246, 196, 83, 0.14);
}

/* ------------------------------ 主区域 ------------------------------ */

.app-body {
  min-width: 0;
  background: transparent;
}

.app-header {
  position: sticky;
  top: 0;
  z-index: 30;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  height: 70px;
  padding: 0 28px;
  border-bottom: 1px solid rgba(226, 232, 245, 0.9);
  background: rgba(250, 251, 255, 0.82);
  backdrop-filter: blur(16px) saturate(150%);
}

.header-tagline {
  display: flex;
  align-items: center;
  gap: 9px;
  overflow: hidden;
  font-size: 12.5px;
  letter-spacing: 0.3px;
  color: #8a96b3;
  white-space: nowrap;
  text-overflow: ellipsis;
}

.header-dot {
  flex: none;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: linear-gradient(135deg, #4d7bff, #6a5cf5);
  box-shadow: 0 0 0 4px rgba(63, 107, 255, 0.1);
}

.user-chip {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 5px 12px 5px 5px;
  border: 1px solid #e8edf7;
  border-radius: 999px;
  background: #fff;
  box-shadow: 0 8px 20px -16px rgba(20, 40, 80, 0.4);
  cursor: pointer;
  transition:
    transform 0.2s ease,
    box-shadow 0.2s ease,
    border-color 0.2s ease;
}

.user-chip:hover {
  border-color: #d3defa;
  box-shadow: 0 12px 26px -16px rgba(63, 107, 255, 0.5);
  transform: translateY(-1px);
}

.user-avatar {
  flex: none;
  width: 34px;
  height: 34px;
  border-radius: 50%;
  object-fit: cover;
  background: #eef2ff;
}

.user-avatar-fallback {
  display: grid;
  place-items: center;
  font-size: 13px;
  font-weight: 600;
  color: #fff;
  background: linear-gradient(135deg, #4d7bff, #6a5cf5);
}

.user-meta {
  display: flex;
  flex-direction: column;
  line-height: 1.2;
}

.user-name {
  max-width: 120px;
  overflow: hidden;
  font-size: 13px;
  font-weight: 600;
  color: #1d2942;
  white-space: nowrap;
  text-overflow: ellipsis;
}

.user-role {
  margin-top: 2px;
  font-size: 10.5px;
  color: #95a0ba;
}

.user-caret {
  margin-left: 2px;
  font-size: 12px;
  color: #a3aec6;
}

.app-main {
  padding: 26px 28px 40px;
  background: transparent;
}

</style>
