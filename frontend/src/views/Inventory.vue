<template>
  <el-card>
    <div class="toolbar">
      <el-input v-model="keyword" placeholder="搜索 SKU / 名称" clearable style="width: 220px" @keyup.enter="load" />
      <el-select v-model="site" placeholder="站点" clearable style="width: 110px" @change="load">
        <el-option v-for="s in ['US', 'UK', 'DE', 'JP']" :key="s" :label="s" :value="s" />
      </el-select>
      <el-button type="primary" @click="load">查询</el-button>
      <el-checkbox v-model="onlyLow" label="只看低库存" @change="load" />
    </div>

    <el-table :data="filtered" stripe v-loading="loading" :row-class-name="rowClass">
      <el-table-column prop="sku" label="SKU" width="130" />
      <el-table-column prop="name" label="产品" min-width="180" />
      <el-table-column prop="site" label="站点" width="80" />
      <el-table-column prop="on_hand" label="在库" width="90" />
      <el-table-column prop="in_transit" label="在途" width="90" />
      <el-table-column prop="safety_stock" label="安全库存" width="100" />
      <el-table-column label="缺口" width="90">
        <template #default="{ row }">
          <span :style="{ color: row.gap > 0 ? '#f56c6c' : '' }">
            {{ row.gap > 0 ? `-${row.gap}` : '0' }}
          </span>
        </template>
      </el-table-column>
      <el-table-column label="状态" width="110">
        <template #default="{ row }">
          <el-tag v-if="row.is_low" type="danger" effect="dark">断货风险</el-tag>
          <el-tag v-else type="success">正常</el-tag>
        </template>
      </el-table-column>
      <el-table-column v-if="auth.isAdmin" label="操作" width="100">
        <template #default="{ row }">
          <el-button link type="primary" @click="openEdit(row)">调整库存</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="dialog" :title="`调整库存：${editing?.sku || ''}`" width="420px">
      <el-form :model="form" label-width="90px">
        <el-form-item label="在库"><el-input-number v-model="form.on_hand" :min="0" /></el-form-item>
        <el-form-item label="在途"><el-input-number v-model="form.in_transit" :min="0" /></el-form-item>
        <el-form-item label="安全库存"><el-input-number v-model="form.safety_stock" :min="0" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialog = false">取消</el-button>
        <el-button type="primary" @click="save">保存</el-button>
      </template>
    </el-dialog>
  </el-card>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import http from '../api/http'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const rows = ref([])
const keyword = ref('')
const site = ref('')
const onlyLow = ref(false)
const loading = ref(false)
const dialog = ref(false)
const editing = ref(null)
const form = reactive({ on_hand: 0, in_transit: 0, safety_stock: 0 })

const filtered = computed(() => (onlyLow.value ? rows.value.filter((r) => r.is_low) : rows.value))

function rowClass({ row }) {
  return row.is_low ? 'low-row' : ''
}

async function load() {
  loading.value = true
  try {
    const { data } = await http.get('/inventory', {
      params: { keyword: keyword.value, site: site.value },
    })
    rows.value = data
  } finally { loading.value = false }
}

function openEdit(row) {
  editing.value = row
  Object.assign(form, { on_hand: row.on_hand, in_transit: row.in_transit, safety_stock: row.safety_stock })
  dialog.value = true
}

async function save() {
  await http.put(`/inventory/${editing.value.product_id}`, form)
  ElMessage.success('库存已更新')
  dialog.value = false
  await load()
}

onMounted(() => load())
</script>

<style>
.low-row { background: #fef0f0 !important; }
</style>
