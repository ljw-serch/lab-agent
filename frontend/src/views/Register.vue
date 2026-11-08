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
          <div class="auth-visual-title">开启你的<br /><span>智能实验之旅</span></div>
          <div class="auth-visual-desc">
            注册账号，即可浏览开放实验室、预约设备，并随时查看预约进度。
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
        <div class="auth-eyebrow">Create account</div>
        <h1 class="auth-heading">创建账号</h1>
        <p class="auth-subtext">填写账号与密码，加入智能实验室预约系统</p>

        <el-form ref="formRef" class="auth-form" :rules="rules" :model="form" label-width="0px">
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
          <el-form-item prop="confirmPassword">
            <el-input
              type="password"
              size="large"
              v-model="form.confirmPassword"
              placeholder="请确认密码"
              :prefix-icon="Lock"
              show-password
            />
          </el-form-item>
          <el-button
            class="auth-submit"
            size="large"
            type="primary"
            :loading="loadingValue"
            @click="register"
            >注 册</el-button
          >
          <div class="auth-foot">
            已有账号？
            <router-link to="/login">立即登录</router-link>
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
import { registerApi } from '@/api/auth'
import router from '@/router'

const form = reactive({
  username: '',
  password: '',
  confirmPassword: ''
})

const loadingValue = ref(false)

const formRef = ref()

const validatePass = (rule, value, callback) => {
  if (value === '') {
    callback(new Error('请确认密码'))
  } else {
    if (value !== form.password) {
      callback(new Error('两次密码输入不一致'))
    } else {
      callback()
    }
  }
}
const rules = {
  username: [{ required: true, message: '请输入账号', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }],
  confirmPassword: [{ validator: validatePass, trigger: 'blur' }]
}

const register = async () => {
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return
  loadingValue.value = true
  try {
    const res = await registerApi(form)
    if (res.code === 200) {
      ElMessage.success('注册成功')
      await router.push('/login')
    }
  } finally {
    loadingValue.value = false
  }
}
</script>
