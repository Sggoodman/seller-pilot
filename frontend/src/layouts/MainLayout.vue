<template>
  <el-container style="height: 100%">
    <el-aside width="220px" style="background: #1d2b36">
      <div class="logo">
        <span class="logo-mark">SP</span>
        <div>
          <div class="logo-name">SellerPilot</div>
          <div class="logo-sub">卖家领航 · 运营工作台</div>
        </div>
      </div>
      <el-menu
        :default-active="$route.path"
        router
        background-color="#1d2b36"
        text-color="#9db4c4"
        active-text-color="#409eff"
        style="border-right: none"
      >
        <el-menu-item index="/dashboard"><el-icon><Odometer /></el-icon>数据看板</el-menu-item>
        <el-menu-item index="/products"><el-icon><Goods /></el-icon>产品管理</el-menu-item>
        <el-menu-item index="/inventory"><el-icon><Box /></el-icon>库存管理</el-menu-item>
        <el-menu-item index="/orders"><el-icon><List /></el-icon>订单查询</el-menu-item>
        <el-menu-item index="/assistant"><el-icon><ChatDotRound /></el-icon>AI 运营助手</el-menu-item>
        <el-menu-item index="/kb"><el-icon><Collection /></el-icon>知识库</el-menu-item>
        <el-menu-item index="/alerts"><el-icon><Bell /></el-icon>预警中心</el-menu-item>
        <el-menu-item index="/reports"><el-icon><Document /></el-icon>AI 日报</el-menu-item>
        <el-menu-item v-if="auth.isAdmin" index="/admin/users">
          <el-icon><User /></el-icon>用户管理
        </el-menu-item>
      </el-menu>
    </el-aside>

    <el-container>
      <el-header class="topbar">
        <span class="page-title">{{ $route.meta.title }}</span>
        <el-dropdown @command="onCommand">
          <span class="user-chip">
            <el-avatar :size="28" style="background: #409eff">{{ auth.user?.username?.[0]?.toUpperCase() }}</el-avatar>
            {{ auth.user?.username }}
            <el-tag size="small" :type="auth.isAdmin ? 'danger' : 'info'">
              {{ auth.isAdmin ? '管理员' : '运营' }}
            </el-tag>
          </span>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="logout">退出登录</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </el-header>
      <el-main style="padding: 16px; overflow: auto">
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup>
import { useAuthStore } from '../stores/auth'
import http from '../api/http'
import { useRouter } from 'vue-router'

const auth = useAuthStore()
const router = useRouter()

async function onCommand(cmd) {
  if (cmd === 'logout') {
    try { await http.post('/auth/logout') } catch { /* token 已失效也直接退出 */ }
    auth.logout()
    router.push('/login')
  }
}
</script>

<style scoped>
.logo {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 18px 16px;
}
.logo-mark {
  width: 38px; height: 38px;
  display: grid; place-items: center;
  border-radius: 9px;
  background: linear-gradient(135deg, #409eff, #36cfc9);
  color: #fff; font-weight: 700; font-size: 15px;
}
.logo-name { color: #fff; font-weight: 600; }
.logo-sub { color: #7d95a6; font-size: 12px; }
.topbar {
  display: flex; align-items: center; justify-content: space-between;
  background: #fff; border-bottom: 1px solid #e4e7ed;
}
.page-title { font-size: 16px; font-weight: 600; }
.user-chip { display: flex; align-items: center; gap: 8px; cursor: pointer; }
</style>
