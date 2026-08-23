<template>
  <el-card>
    <template #header>
      <div class="card-head">
        <el-tabs v-model="status" style="flex: 1" @tab-change="load">
          <el-tab-pane label="未处理" name="open" />
          <el-tab-pane label="已处理" name="resolved" />
          <el-tab-pane label="全部" name="" />
        </el-tabs>
        <el-button type="primary" :loading="scanning" @click="scan">
          立即扫描库存
        </el-button>
      </div>
    </template>

    <el-table :data="rows" stripe v-loading="loading">
      <el-table-column prop="id" label="#" width="60" />
      <el-table-column prop="sku" label="SKU" width="130" />
      <el-table-column prop="product_name" label="产品" min-width="170" />
      <el-table-column prop="site" label="站点" width="80" />
      <el-table-column prop="message" label="预警内容" min-width="320" />
      <el-table-column label="状态" width="90">
        <template #default="{ row }">
          <el-tag :type="row.status === 'open' ? 'danger' : 'info'" size="small">
            {{ row.status === 'open' ? '未处理' : '已处理' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="created_at" label="产生时间" width="170">
        <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
      </el-table-column>
      <el-table-column v-if="auth.isAdmin" label="操作" width="100">
        <template #default="{ row }">
          <el-button v-if="row.status === 'open'" link type="success" @click="resolve(row)">
            标记已处理
          </el-button>
        </template>
      </el-table-column>
    </el-table>
  </el-card>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import http from '../api/http'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const rows = ref([])
const status = ref('open')
const loading = ref(false)
const scanning = ref(false)

const formatTime = (t) => new Date(t).toLocaleString('zh-CN', { hour12: false })

async function load() {
  loading.value = true
  try {
    const { data } = await http.get('/alerts', { params: { status: status.value } })
    rows.value = data
  } finally { loading.value = false }
}

async function scan() {
  scanning.value = true
  try {
    const { data } = await http.post('/alerts/scan')
    data.created
      ? ElMessage.success(`扫描完成：新增 ${data.created} 条预警`)
      : ElMessage.info('扫描完成：库存均高于安全线，无新增预警')
    await load()
  } finally { scanning.value = false }
}

async function resolve(row) {
  await http.put(`/alerts/${row.id}/resolve`)
  ElMessage.success('已标记处理')
  await load()
}

onMounted(() => load())
</script>

<style scoped>
.card-head { display: flex; align-items: center; }
</style>
