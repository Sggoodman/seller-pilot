import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import MainLayout from '../layouts/MainLayout.vue'

const routes = [
  { path: '/login', component: () => import('../views/Login.vue') },
  {
    path: '/',
    component: MainLayout,
    redirect: '/dashboard',
    children: [
      { path: 'dashboard', component: () => import('../views/Dashboard.vue'), meta: { title: '数据看板' } },
      { path: 'products', component: () => import('../views/Products.vue'), meta: { title: '产品管理' } },
      { path: 'inventory', component: () => import('../views/Inventory.vue'), meta: { title: '库存管理' } },
      { path: 'orders', component: () => import('../views/Orders.vue'), meta: { title: '订单查询' } },
      { path: 'assistant', component: () => import('../views/Assistant.vue'), meta: { title: 'AI 运营助手' } },
      { path: 'kb', component: () => import('../views/KnowledgeBase.vue'), meta: { title: '知识库' } },
      { path: 'alerts', component: () => import('../views/Alerts.vue'), meta: { title: '预警中心' } },
      { path: 'reports', component: () => import('../views/Reports.vue'), meta: { title: 'AI 日报' } },
      { path: 'admin/users', component: () => import('../views/UserAdmin.vue'), meta: { title: '用户管理', admin: true } },
    ],
  },
]

const router = createRouter({ history: createWebHistory(), routes })

router.beforeEach((to) => {
  const auth = useAuthStore()
  if (to.path !== '/login' && !auth.token) return '/login'
  if (to.path === '/login' && auth.token) return '/'
  if (to.meta.admin && auth.user?.role !== 'admin') return '/dashboard'
})

export default router
