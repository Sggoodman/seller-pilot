<template>
  <el-card>
    <div class="toolbar">
      <el-button type="success" @click="dialog = true">新建用户</el-button>
    </div>
    <el-table :data="rows" stripe v-loading="loading">
      <el-table-column prop="id" label="ID" width="70" />
      <el-table-column prop="username" label="用户名" min-width="160" />
      <el-table-column label="角色" width="120">
        <template #default="{ row }">
          <el-tag :type="row.role === 'admin' ? 'danger' : 'info'" size="small">
            {{ row.role === 'admin' ? '管理员' : '运营' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="created_at" label="创建时间" width="180">
        <template #default="{ row }">{{ new Date(row.created_at).toLocaleString('zh-CN', { hour12: false }) }}</template>
      </el-table-column>
      <el-table-column label="操作" width="100">
        <template #default="{ row }">
          <el-popconfirm :title="`删除用户 ${row.username}？`" @confirm="del(row)">
            <template #reference>
              <el-button link type="danger" :disabled="row.id === auth.user?.id">删除</el-button>
            </template>
          </el-popconfirm>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="dialog" title="新建用户" width="420px">
      <el-form :model="form" label-width="80px">
        <el-form-item label="用户名"><el-input v-model="form.username" /></el-form-item>
        <el-form-item label="密码"><el-input v-model="form.password" type="password" show-password /></el-form-item>
        <el-form-item label="角色">
          <el-select v-model="form.role">
            <el-option label="运营" value="operator" />
            <el-option label="管理员" value="admin" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialog = false">取消</el-button>
        <el-button type="primary" @click="create">创建</el-button>
      </template>
    </el-dialog>
  </el-card>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import http from '../api/http'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const rows = ref([])
const loading = ref(false)
const dialog = ref(false)
const form = reactive({ username: '', password: '', role: 'operator' })

async function load() {
  loading.value = true
  try {
    const { data } = await http.get('/users')
    rows.value = data
  } finally { loading.value = false }
}

async function create() {
  await http.post('/users', form)
  ElMessage.success('用户已创建')
  dialog.value = false
  Object.assign(form, { username: '', password: '', role: 'operator' })
  await load()
}

async function del(row) {
  await http.delete(`/users/${row.id}`)
  await load()
}

onMounted(() => load())
</script>

<style scoped>
.toolbar { margin-bottom: 14px; }
</style>
