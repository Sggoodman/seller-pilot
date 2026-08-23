import axios from 'axios'
import { ElMessage } from 'element-plus'
import router from '../router'
import { useAuthStore } from '../stores/auth'

const http = axios.create({ baseURL: '/api', timeout: 60000 })

http.interceptors.request.use((config) => {
  const auth = useAuthStore()
  if (auth.token) config.headers.Authorization = `Bearer ${auth.token}`
  return config
})

http.interceptors.response.use(
  (resp) => resp,
  (err) => {
    const status = err.response?.status
    const detail = err.response?.data?.detail
    if (status === 401) {
      useAuthStore().logout()
      router.push('/login')
      ElMessage.error(detail || '登录已失效，请重新登录')
    } else {
      ElMessage.error(typeof detail === 'string' ? detail : `请求失败（${status ?? '网络错误'}）`)
    }
    return Promise.reject(err)
  },
)

export default http
