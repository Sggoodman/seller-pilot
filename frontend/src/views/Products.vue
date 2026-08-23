<template>
  <el-card>
    <div class="toolbar">
      <el-input v-model="keyword" placeholder="搜索 SKU / 名称 / ASIN" clearable style="width: 240px" @keyup.enter="load(1)" />
      <el-select v-model="category" placeholder="品类" clearable style="width: 120px" @change="load(1)">
        <el-option v-for="c in ['家居', '宠物', '户外']" :key="c" :label="c" :value="c" />
      </el-select>
      <el-select v-model="site" placeholder="站点" clearable style="width: 110px" @change="load(1)">
        <el-option v-for="s in ['US', 'UK', 'DE', 'JP']" :key="s" :label="s" :value="s" />
      </el-select>
      <el-button type="primary" @click="load(1)">查询</el-button>
      <el-button v-if="auth.isAdmin" type="success" @click="openDialog()">新增产品</el-button>
    </div>

    <el-table :data="rows" stripe v-loading="loading">
      <el-table-column prop="sku" label="SKU" width="130" />
      <el-table-column prop="asin" label="ASIN" width="120" />
      <el-table-column prop="name" label="产品名称" min-width="200" />
      <el-table-column prop="category" label="品类" width="90" />
      <el-table-column prop="site" label="站点" width="80" />
      <el-table-column prop="price" label="单价" width="100">
        <template #default="{ row }">${{ row.price }}</template>
      </el-table-column>
      <el-table-column prop="on_hand" label="在库" width="90" />
      <el-table-column prop="safety_stock" label="安全库存" width="100" />
      <el-table-column v-if="auth.isAdmin" label="操作" width="150">
        <template #default="{ row }">
          <el-button link type="primary" @click="openDialog(row)">编辑</el-button>
          <el-popconfirm title="删除产品会级联删除其订单与库存，确认？" @confirm="del(row.id)">
            <template #reference><el-button link type="danger">删除</el-button></template>
          </el-popconfirm>
        </template>
      </el-table-column>
    </el-table>

    <el-pagination
      v-model:current-page="page" :page-size="pageSize" :total="total"
      layout="total, prev, pager, next" style="margin-top: 14px; justify-content: flex-end"
      @current-change="load()" />

    <el-dialog v-model="dialog" :title="editing ? '编辑产品' : '新增产品'" width="480px">
      <el-form :model="form" label-width="80px">
        <el-form-item label="SKU"><el-input v-model="form.sku" :disabled="!!editing" /></el-form-item>
        <el-form-item label="ASIN"><el-input v-model="form.asin" /></el-form-item>
        <el-form-item label="名称"><el-input v-model="form.name" /></el-form-item>
        <el-form-item label="品类">
          <el-select v-model="form.category">
            <el-option v-for="c in ['家居', '宠物', '户外']" :key="c" :label="c" :value="c" />
          </el-select>
        </el-form-item>
        <el-form-item label="站点">
          <el-select v-model="form.site">
            <el-option v-for="s in ['US', 'UK', 'DE', 'JP']" :key="s" :label="s" :value="s" />
          </el-select>
        </el-form-item>
        <el-form-item label="单价($"><el-input-number v-model="form.price" :min="0.01" :precision="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialog = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="save">保存</el-button>
      </template>
    </el-dialog>
  </el-card>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import http from '../api/http'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const rows = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = 20
const keyword = ref('')
const category = ref('')
const site = ref('')
const loading = ref(false)
const dialog = ref(false)
const saving = ref(false)
const editing = ref(null)
const empty = { sku: '', asin: '', name: '', category: '家居', site: 'US', price: 19.99 }
const form = reactive({ ...empty })

async function load(p) {
  if (p) page.value = p
  loading.value = true
  try {
    const { data } = await http.get('/products', {
      params: { keyword: keyword.value, category: category.value, site: site.value,
                page: page.value, page_size: pageSize },
    })
    rows.value = data.items
    total.value = data.total
  } finally { loading.value = false }
}

function openDialog(row) {
  editing.value = row || null
  Object.assign(form, row || empty)
  dialog.value = true
}

async function save() {
  saving.value = true
  try {
    if (editing.value) await http.put(`/products/${editing.value.id}`, form)
    else await http.post('/products', form)
    dialog.value = false
    await load()
  } finally { saving.value = false }
}

async function del(id) {
  await http.delete(`/products/${id}`)
  await load()
}

onMounted(() => load())
</script>

<style scoped>
.toolbar { display: flex; gap: 10px; margin-bottom: 14px; }
</style>
