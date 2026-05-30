import axios from 'axios'
import { ElMessage } from 'element-plus'
import { requestCache, pendingRequests, withRetry } from '@/utils/request'

const request = axios.create({
  baseURL: '/api',
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json;charset=utf-8'
  }
})

request.interceptors.request.use(
  config => {
    if (config.method?.toLowerCase() === 'get') {
      const cached = requestCache.get(config)
      if (cached) {
        return Promise.resolve({
          ...config,
          data: cached,
          fromCache: true
        })
      }
      
      if (pendingRequests.has(config)) {
        return pendingRequests.get(config)
      }
    }
    
    return config
  },
  error => {
    console.error('Request error:', error)
    return Promise.reject(error)
  }
)

request.interceptors.response.use(
  response => {
    if (response.fromCache) {
      return response.data
    }
    
    const res = response.data
    if (res.code !== 200) {
      ElMessage.error(res.message || '请求失败')
      return Promise.reject(new Error(res.message || 'Error'))
    }
    
    if (response.config.method?.toLowerCase() === 'get') {
      requestCache.set(response.config, res.data)
    }
    
    return res.data
  },
  error => {
    console.error('Response error:', error)
    
    if (error.code === 'ECONNABORTED' || error.message?.includes('timeout')) {
      ElMessage.error('请求超时，请稍后重试')
    } else if (error.response?.status === 429) {
      ElMessage.warning('请求过于频繁，请稍后再试')
    } else if (error.response?.status >= 500) {
      ElMessage.error('服务器错误，请稍后重试')
    } else {
      ElMessage.error(error.message || '网络错误')
    }
    
    return Promise.reject(error)
  }
)

const createApiMethod = (url, method = 'get', options = {}) => {
  const { 
    useCache = true, 
    retryCount = 2, 
    retryDelay = 500,
    mergeRequests = true 
  } = options
  
  return withRetry(async (params) => {
    const config = method === 'get' 
      ? { url, params }
      : { url, data: params }
    
    if (method === 'get' && mergeRequests && pendingRequests.has(config)) {
      return pendingRequests.get(config)
    }
    
    const requestPromise = request[method](url, method === 'get' ? { params } : params)
    
    if (mergeRequests) {
      pendingRequests.add(config, requestPromise)
    }
    
    return requestPromise
  }, retryCount, retryDelay)
}

export const api = {
  health: createApiMethod('/health', 'get', { useCache: false, retryCount: 0 }),
  
  getDailyActivity: createApiMethod('/activity/daily', 'get', { retryCount: 2 }),
  getActivitySummary: createApiMethod('/activity/summary', 'get', { retryCount: 2 }),
  
  getRetention: createApiMethod('/retention', 'get', { retryCount: 2 }),
  
  getFunnel: createApiMethod('/funnel', 'get', { retryCount: 2 }),
  
  getEvents: createApiMethod('/events', 'get', { retryCount: 2 }),
  
  getDevices: createApiMethod('/devices', 'get', { retryCount: 2 }),
  
  getRegions: createApiMethod('/regions', 'get', { retryCount: 2 }),
  
  getDashboard: createApiMethod('/dashboard', 'get', { retryCount: 2 }),
  
  getSegments: createApiMethod('/segments', 'get', { retryCount: 2 }),
  getSegmentsOverview: createApiMethod('/segments/overview', 'get', { retryCount: 2 }),
  
  getRealtimeMetrics: createApiMethod('/realtime/metrics', 'get', { useCache: false, retryCount: 1 }),
  getRealtimeOnline: createApiMethod('/realtime/online', 'get', { useCache: false, retryCount: 1 }),
  getRealtimeDashboard: createApiMethod('/realtime/dashboard', 'get', { useCache: false, retryCount: 1 }),
  
  exportCSV: (params) => {
    return axios.get('/api/export/csv', {
      params,
      responseType: 'blob',
      timeout: 120000
    })
  },
  
  exportExcel: (params) => {
    return axios.get('/api/export/excel', {
      params,
      responseType: 'blob',
      timeout: 120000
    })
  },
  
  clearCache: () => {
    requestCache.clear()
    pendingRequests.cancelAll()
  }
}

export default request
