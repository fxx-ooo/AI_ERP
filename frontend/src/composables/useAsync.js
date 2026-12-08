import { ref } from 'vue'
import { ApiError } from '@/api/http.js'

/** 统一异步状态：页面只处理 data / loading / error，不重复写 try-catch 样板 */
export function useAsync(loader, initial = null) {
  const data = ref(initial)
  const loading = ref(false)
  const error = ref(null)

  async function run(...args) {
    loading.value = true
    error.value = null
    try {
      data.value = await loader(...args)
    } catch (e) {
      error.value = e instanceof ApiError ? e : new ApiError({ code: 7001, message: e?.message || '加载失败' })
    } finally {
      loading.value = false
    }
    return data.value
  }

  return { data, loading, error, run }
}
