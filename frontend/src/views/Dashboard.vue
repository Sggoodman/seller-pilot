<template>
  <div v-loading="loading">
    <el-row :gutter="16">
      <el-col :span="6" v-for="card in kpis" :key="card.label">
        <el-card class="kpi">
          <div class="kpi-label">{{ card.label }}</div>
          <div class="kpi-value" :style="{ color: card.color }">{{ card.value }}</div>
          <div class="kpi-sub">{{ card.sub }}</div>
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="16" style="margin-top: 16px">
      <el-col :span="16">
        <el-card>
          <template #header>
            <div class="card-head">
              <span>销售趋势</span>
              <el-radio-group v-model="trendDays" size="small" @change="loadTrend">
                <el-radio-button :value="7">近 7 天</el-radio-button>
                <el-radio-button :value="30">近 30 天</el-radio-button>
                <el-radio-button :value="90">近 90 天</el-radio-button>
              </el-radio-group>
            </div>
          </template>
          <div ref="trendEl" style="height: 320px" />
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card>
          <template #header><span>品类销售占比（近 30 天）</span></template>
          <div ref="pieEl" style="height: 320px" />
        </el-card>
      </el-col>
    </el-row>

    <el-card style="margin-top: 16px">
      <template #header><span>热销产品 Top 10（近 30 天）</span></template>
      <el-table :data="top" stripe size="default">
        <el-table-column type="index" label="#" width="50" />
        <el-table-column prop="sku" label="SKU" width="130" />
        <el-table-column prop="name" label="产品" min-width="200" />
        <el-table-column prop="category" label="品类" width="90" />
        <el-table-column prop="site" label="站点" width="80" />
        <el-table-column prop="quantity" label="销量" width="90" sortable />
        <el-table-column prop="sales" label="销售额" width="120" sortable>
          <template #default="{ row }">${{ row.sales.toLocaleString() }}</template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>

<script setup>
import { onMounted, onUnmounted, reactive, ref } from 'vue'
import * as echarts from 'echarts'
import http from '../api/http'

const loading = ref(true)
const trendDays = ref(30)
const top = ref([])
const kpis = reactive([
  { label: '今日销售额', value: '-', sub: '', color: '#409eff' },
  { label: '今日订单', value: '-', sub: '', color: '#67c23a' },
  { label: '本月销售', value: '-', sub: '', color: '#e6a23c' },
  { label: '低库存 SKU', value: '-', sub: '', color: '#f56c6c' },
])

const trendEl = ref()
const pieEl = ref()
let trendChart, pieChart

async function loadSummary() {
  const { data } = await http.get('/dashboard/summary')
  kpis[0].value = `$${data.today_sales.toLocaleString()}`
  kpis[1].value = `${data.today_orders} 单`
  kpis[2].value = `$${data.month_sales.toLocaleString()}`
  kpis[3].value = `${data.low_stock_count} 个`
  kpis[0].sub = `今日退款 $${data.today_refund.toLocaleString()}`
  kpis[1].sub = `在售 SKU ${data.sku_count} 个`
  kpis[2].sub = '自然月累计'
  kpis[3].sub = '低于安全库存线'
}

async function loadTrend() {
  const { data } = await http.get('/dashboard/trend', { params: { days: trendDays.value } })
  trendChart.setOption({
    tooltip: { trigger: 'axis' },
    legend: { data: ['销售额', '订单量'] },
    grid: { left: 50, right: 50, top: 40, bottom: 30 },
    xAxis: { type: 'category', data: data.map((d) => d.date) },
    yAxis: [
      { type: 'value', name: '销售额($)' },
      { type: 'value', name: '订单量' },
    ],
    series: [
      { name: '销售额', type: 'line', smooth: true, data: data.map((d) => d.sales),
        areaStyle: { opacity: 0.15 } },
      { name: '订单量', type: 'line', smooth: true, yAxisIndex: 1, data: data.map((d) => d.orders) },
    ],
  })
}

async function loadPie() {
  const { data } = await http.get('/dashboard/category', { params: { days: 30 } })
  pieChart.setOption({
    tooltip: { trigger: 'item', formatter: '{b}: ${c} ({d}%)' },
    legend: { bottom: 0 },
    series: [{
      type: 'pie', radius: ['42%', '68%'],
      data: data.map((d) => ({ name: d.category, value: d.sales })),
    }],
  })
}

function resize() {
  trendChart?.resize()
  pieChart?.resize()
}

onMounted(async () => {
  trendChart = echarts.init(trendEl.value)
  pieChart = echarts.init(pieEl.value)
  window.addEventListener('resize', resize)
  await Promise.all([loadSummary(), loadTrend(), loadPie(),
    http.get('/dashboard/top-products').then(({ data }) => (top.value = data))])
  loading.value = false
})
onUnmounted(() => {
  window.removeEventListener('resize', resize)
  trendChart?.dispose()
  pieChart?.dispose()
})
</script>

<style scoped>
.kpi-label { color: #8a97a5; font-size: 13px; }
.kpi-value { font-size: 26px; font-weight: 700; margin: 6px 0 2px; }
.kpi-sub { color: #b0bcc8; font-size: 12px; }
.card-head { display: flex; justify-content: space-between; align-items: center; }
</style>
