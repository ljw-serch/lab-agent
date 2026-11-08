<template>
  <div class="auth-page">
    <div class="auth-orb auth-orb-1"></div>
    <div class="auth-orb auth-orb-2"></div>

    <div class="auth-card">
      <div class="auth-visual">
        <div class="auth-brand">
          <div class="auth-brand-logo">
            <img src="@/assets/imgs/logo.png" alt="" />
          </div>
          <div>
            <div class="auth-brand-name">智能实验室预约系统</div>
            <div class="auth-brand-sub">SMART LAB SYSTEM</div>
          </div>
        </div>

        <div class="auth-visual-main">
          <div class="auth-visual-eyebrow"><i></i>LABORATORY RESERVATION</div>
          <div class="auth-visual-title">让每一次实验预约<br /><span>更简单一点</span></div>
          <div class="auth-visual-desc">
            基于 Agent 的智能预约系统，让实验室、设备与时间安排一目了然。
          </div>
        </div>

        <div class="auth-features">
          <span class="auth-feature">
            <el-icon><OfficeBuilding /></el-icon>
            实验室预约
          </span>
          <span class="auth-feature">
            <el-icon><Setting /></el-icon>
            设备管理
          </span>
          <span class="auth-feature">
            <el-icon><MagicStick /></el-icon>
            AI 智能助手
          </span>
        </div>
      </div>

      <div class="auth-panel">
        <div class="auth-eyebrow">Welcome back</div>
        <h1 class="auth-heading">欢迎回来</h1>
        <p class="auth-subtext">登录你的实验室工作台，开始今天的实验安排</p>

        <el-form
          ref="formRef"
          class="auth-form"
          :model="form"
          :rules="rules"
          label-width="0px"
          @keyup.enter="login"
        >
          <el-form-item prop="username">
            <el-input
              size="large"
              v-model="form.username"
              placeholder="请输入账号"
              :prefix-icon="User"
            />
          </el-form-item>
          <el-form-item prop="password">
            <el-input
              type="password"
              size="large"
              v-model="form.password"
              placeholder="请输入密码"
              :prefix-icon="Lock"
              show-password
            />
          </el-form-item>
          <el-button
            class="auth-submit"
            size="large"
            type="primary"
            @click="login"
            :loading="loadingValue"
            >登 录</el-button
          >
          <div class="auth-foot">
            还没有账号？
            <router-link to="/register">立即注册</router-link>
          </div>
        </el-form>
      </div>
    </div>

    <div class="auth-note">SMART LABORATORY RESERVATION SYSTEM</div>
  </div>
</template>

<script setup>
import { reactive, ref } from 'vue'
import { User, Lock, OfficeBuilding, Setting, MagicStick } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import router from '@/router'
import { loginApi } from '@/api/auth'
import { useUser } from '@/utils/user'

const { saveLoginData } = useUser()

const form = reactive({
  username: '',
  password: ''
})

const formRef = ref()

const rules = {
  username: [{ required: true, message: '请输入账号', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }]
}

const loadingValue = ref(false)

const login = async () => {
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return
  loadingValue.value = true
  try {
    const res = await loginApi(form)
    if (res.code === 200) {
      saveLoginData(res.data)
      ElMessage.success('登录成功')
      await router.push('/manager/home')
    }
  } finally {
    loadingValue.value = false
  }
}
</script>
