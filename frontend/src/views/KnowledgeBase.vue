<template>
  <el-row :gutter="16">
    <el-col :span="14">
      <el-card>
        <template #header>
          <div class="card-head">
            <span>知识库文档</span>
            <el-upload :show-file-list="false" :http-request="upload" accept=".txt,.md,.pdf"
                       v-if="auth.isAdmin">
              <el-button type="primary" size="small" :loading="uploading">
                上传文档（txt / md / pdf）
              </el-button>
            </el-upload>
          </div>
        </template>
        <el-table :data="docs" stripe v-loading="loading">
          <el-table-column prop="title" label="标题" min-width="180" />
          <el-table-column prop="file_type" label="类型" width="70" />
          <el-table-column prop="chunk_count" label="分块数" width="90" />
          <el-table-column label="状态" width="100">
            <template #default="{ row }">
              <el-tag :type="row.status === 'indexed' ? 'success' : 'warning'" size="small">
                {{ { indexed: '已索引', pending: '待索引', failed: '失败', indexing: '索引中' }[row.status] || row.status }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column v-if="auth.isAdmin" label="操作" width="150">
            <template #default="{ row }">
              <el-button link type="primary" size="small"
                         :disabled="row.status === 'indexed'"
                         @click="rebuild(row)">重建索引</el-button>
              <el-popconfirm title="确认删除该文档及其向量索引？" @confirm="del(row)">
                <template #reference><el-button link type="danger" size="small">删除</el-button></template>
              </el-popconfirm>
            </template>
          </el-table-column>
        </el-table>
        <p class="tip">文档上传后自动分块（500 字 / 重叠 50）→ bge-small-zh 向量化 → pgvector 入库，供 AI 助手语义检索。</p>
      </el-card>
    </el-col>

    <el-col :span="10">
      <el-card>
        <template #header><span>检索测试（与 AI 助手同一检索链路）</span></template>
        <div class="search-bar">
          <el-input v-model="query" placeholder="如：超过 30 天的退货怎么处理" @keyup.enter="search" clearable />
          <el-button type="primary" :loading="searching" @click="search">检索</el-button>
        </div>
        <div v-for="(hit, i) in hits" :key="i" class="hit">
          <div class="hit-head">
            <el-tag size="small">{{ hit.title }}</el-tag>
            <span class="sim">相似度 {{ hit.similarity }}</span>
          </div>
          <div class="hit-content">{{ hit.content }}</div>
        </div>
        <el-empty v-if="searched && !hits.length" description="无命中，换个问法试试" />
      </el-card>
    </el-col>
  </el-row>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import http from '../api/http'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const docs = ref([])
const loading = ref(false)
const uploading = ref(false)
const query = ref('')
const hits = ref([])
const searched = ref(false)
const searching = ref(false)

async function load() {
  loading.value = true
  try {
    const { data } = await http.get('/kb/documents')
    docs.value = data
  } finally { loading.value = false }
}

async function upload({ file }) {
  uploading.value = true
  try {
    const fd = new FormData()
    fd.append('file', file)
    const { data } = await http.post('/kb/documents', fd)
    ElMessage.success(`已入库并索引 ${data.chunk_count} 个分块`)
    await load()
  } finally { uploading.value = false }
}

async function rebuild(row) {
  const { data } = await http.post(`/kb/documents/${row.id}/rebuild`)
  ElMessage.success(`重建完成：${data.chunk_count} 块`)
  await load()
}

async function del(row) {
  await http.delete(`/kb/documents/${row.id}`)
  await load()
}

async function search() {
  if (!query.value.trim()) return
  searching.value = true
  try {
    const { data } = await http.post('/kb/search', { query: query.value, top_k: 5 })
    hits.value = data
    searched.value = true
  } finally { searching.value = false }
}

onMounted(() => load())
</script>

<style scoped>
.card-head { display: flex; justify-content: space-between; align-items: center; }
.tip { color: #98a6b3; font-size: 12px; margin: 10px 0 0; }
.search-bar { display: flex; gap: 8px; margin-bottom: 12px; }
.hit { border: 1px solid #ebeef5; border-radius: 8px; padding: 10px 12px; margin-bottom: 10px; }
.hit-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px; }
.sim { color: #67c23a; font-size: 12px; font-weight: 600; }
.hit-content { font-size: 13px; color: #5a6b7d; line-height: 1.6; max-height: 140px; overflow: auto; }
</style>
