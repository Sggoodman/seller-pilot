<template>
  <el-row :gutter="16">
    <el-col :span="8">
      <el-card>
        <template #header>
          <div class="card-head">
            <span>日报存档</span>
            <el-button v-if="auth.isAdmin" type="primary" size="small" :loading="generating"
                       @click="generate">
          生成今日日报
            </el-button>
          </div>
        </template>
        <div v-for="r in list" :key="r.id"
             class="report-item" :class="{ active: r.id === selected?.id }" @click="open(r)">
          <div class="report-date">{{ r.report_date }}</div>
          <div class="report-preview">{{ r.preview }}…</div>
        </div>
        <el-empty v-if="!list.length" description="还没有日报，点击右上角生成" />
        <p class="tip">日报由 AI 基于当日真实业务数据（销售/库存/预警）自动撰写，数据取数与 AI 助手工具同源。</p>
      </el-card>
    </el-col>
    <el-col :span="16">
      <el-card v-loading="loadingDetail">
        <template #header>
          <span>{{ selected ? `${selected.report_date} 运营日报（${selected.model}）` : '日报详情' }}</span>
        </template>
        <div v-if="selected" class="md" v-html="rendered" />
        <el-empty v-else description="左侧选择一份日报" />
      </el-card>
    </el-col>
  </el-row>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import MarkdownIt from 'markdown-it'
import http from '../api/http'
import { useAuthStore } from '../stores/auth'

const md = new MarkdownIt({ breaks: true })
const auth = useAuthStore()
const list = ref([])
const selected = ref(null)
const rendered = ref('')
const loadingDetail = ref(false)
const generating = ref(false)

async function load() {
  const { data } = await http.get('/reports')
  list.value = data
  if (data.length && !selected.value) await open(data[0])
}

async function open(preview) {
  loadingDetail.value = true
  selected.value = preview
  try {
    const { data } = await http.get(`/reports/${preview.id}`)
    selected.value = data
    rendered.value = md.render(data.content)
  } finally { loadingDetail.value = false }
}

async function generate() {
  generating.value = true
  try {
    await http.post('/reports/generate')
    ElMessage.success('日报已生成')
    selected.value = null
    await load()
  } finally { generating.value = false }
}

onMounted(() => load())
</script>

<style scoped>
.card-head { display: flex; justify-content: space-between; align-items: center; }
.report-item { padding: 10px 12px; border-radius: 8px; cursor: pointer; margin-bottom: 6px; }
.report-item:hover { background: #f0f4f8; }
.report-item.active { background: #e6f0ff; }
.report-date { font-weight: 600; }
.report-preview { color: #8a97a5; font-size: 12px; margin-top: 3px;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.tip { color: #98a6b3; font-size: 12px; margin: 10px 0 0; }
.md :deep(h2) { font-size: 17px; border-bottom: 1px solid #ebeef5; padding-bottom: 6px; }
.md :deep(h3) { font-size: 15px; }
.md :deep(table) { border-collapse: collapse; margin: 8px 0; font-size: 13px; }
.md :deep(th), .md :deep(td) { border: 1px solid #dcdfe6; padding: 5px 10px; }
</style>
