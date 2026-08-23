<template>
  <div class="login-bg">
    <el-card class="login-card">
      <div class="brand">
        <span class="mark">SP</span>
        <div>
          <h2>SellerPilot 卖家领航</h2>
          <p>Amazon 运营工作台 · 数据与 AI 助手</p>
        </div>
      </div>
      <el-tabs v-model="tab">
        <el-tab-pane label="登录" name="login">
          <el-form @submit.prevent="submit">
            <el-form-item><el-input v-model="form.username" placeholder="用户名" size="large" /></el-form-item>
            <el-form-item><el-input v-model="form.password" type="password" placeholder="密码" size="large" show-password /></el-form-item>
            <el-button type="primary" size="large" style="width: 100%" :loading="loading" native-type="submit">
              登 录
            </el-button>
            <p class="hint">演示账号：admin / admin123（管理员）、operator / op123456（运营）</p>
          </el-form>
        </el-tab-pane>
        <el-tab-pane label="注册" name="register">
          <el-form @submit.prevent="submit">
            <el-form-item><el-input v-model="form.username" placeholder="用户名（2-50 字符）" size="large" /></el-form-item>
            <el-form-item><el-input v-model="form.password" type="password" placeholder="密码（至少 6 位）" size="large" show-password /></el-form-item>
            <el-button type="primary" size="large" style="width: 100%" :loading="loading" native-type="submit">
              注册并登录
            </el-button>
          </el-form>
        </el-tab-pane>
      </el-tabs>
    </el-card>
  </div>
</template>

<script setup>
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import http from '../api/http'
import { useAuthStore } from '../stores/auth'

const tab = ref('login')
const form = reactive({ username: '', password: '' })
const loading = ref(false)
const router = useRouter()
const auth = useAuthStore()

async function submit() {
  if (!form.username || !form.password) return ElMessage.warning('请输入用户名和密码')
  loading.value = true
  try {
    const { data } = await http.post(`/auth/${tab.value}`, form)
    auth.setAuth(data.token, data.user)
    ElMessage.success(`欢迎，${data.user.username}`)
    router.push('/')
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-bg {
  height: 100%;
  display: grid;
  place-items: center;
  background: linear-gradient(135deg, #1d2b36 0%, #2b4a5e 55%, #1f6feb88 100%);
}
.login-card { width: 400px; border-radius: 12px; }
.brand { display: flex; gap: 12px; align-items: center; margin-bottom: 8px; }
.mark {
  width: 48px; height: 48px; display: grid; place-items: center;
  border-radius: 11px; background: linear-gradient(135deg, #409eff, #36cfc9);
  color: #fff; font-weight: 700; font-size: 18px;
}
.brand h2 { margin: 0; font-size: 18px; }
.brand p { margin: 2px 0 0; color: #8a97a5; font-size: 12px; }
.hint { color: #98a6b3; font-size: 12px; margin: 10px 0 0; text-align: center; }
</style>
