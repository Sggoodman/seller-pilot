<template>
  <el-card>
    <div class="toolbar">
      <el-input v-model="keyword" placeholder="订单号 / SKU / 产品名" clearable style="width: 220px" @keyup.enter="load(1)" />
      <el-select v-model="site" placeholder="站点" clearable style="width: 100px" @change="load(1)">
        <el-option v-for="s in ['US', 'UK', 'DE', 'JP']" :key="s" :label="s" :value="s" />
      </el-select>
      <el-select v-model="status" placeholder="状态" clearable style="width: 110px" @change="load(1)">
        <el-option label="已发货" value="shipped" />
        <el-option label="已退款" value="refunded" />
        <el-option label="已取消" value="cancelled" />
      </el-select>
      <el-date-picker v-model="range" type="daterange" value-format="YYYY-MM-DD"
                      start-placeholder="开始日期" end-placeholder="结束日期" @change="load(1)" />
      <el-button type="primary" @click="load(1)">查询</el-button>
    </div>

    <el-table :data="rows" stripe v-loading="loading">
      <el-table-column prop="order_no" label="订单号" width="160" />
      <el-table-column prop="sku" label="SKU" width="130" />
      <el-table-column prop="product_name" label="产品" min-width="180" />
      <el-table-column prop="site" label="站点" width="80" />
      <el-table-column prop="quantity" label="数量" width="80" />
      <el-table-column prop="amount" label="金额" width="110">
        <template #default="{ row }">${{ row.amount }}</template>
      </el-table-column>
      <el-table-column prop="status" label="状态" width="100">
        <template #default="{ row }">
          <el-tag :type="statusType(row.status)" size="small">{{ statusText(row.status) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="order_date" label="订单日期" width="120" />
    </el-table>

    <el-pagination
      v-model:current-page="page" :page-size="pageSize" :total="total"
      layout="total, prev, pager, next" style="margin-top: 14px; justify-content: flex-end"
      @current-change="load()" />
  </el-card>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import http from '../api/http'

const rows = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = 20
const keyword = ref('')
const site = ref('')
const status = ref('')
const range = ref(null)
const loading = ref(false)

const statusText = (s) => ({ shipped: '已发货', refunded: '已退款', cancelled: '已取消' }[s] || s)
const statusType = (s) => ({ shipped: 'success', refunded: 'warning', cancelled: 'info' }[s] || 'info')

async function load(p) {
  if (p) page.value = p
  loading.value = true
  try {
    const { data } = await http.get('/orders', {
      params: {
        keyword: keyword.value, site: site.value, status: status.value,
        start_date: range.value?.[0] || undefined,
        end_date: range.value?.[1] || undefined,
        page: page.value, page_size: pageSize,
      },
    })
    rows.value = data.items
    total.value = data.total
  } finally { loading.value = false }
}

onMounted(() => load())
</script>

<style scoped>
.toolbar { display: flex; gap: 10px; margin-bottom: 14px; flex-wrap: wrap; }
</style>
