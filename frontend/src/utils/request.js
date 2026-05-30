import axios from 'axios'

class RequestCache {
  constructor(maxSize = 100, ttl = 5 * 60 * 1000) {
    this.cache = new Map()
    this.maxSize = maxSize
    this.ttl = ttl
  }

  _generateKey(config) {
    const { url, method, params, data } = config
    return `${method}:${url}:${JSON.stringify(params)}:${JSON.stringify(data)}`
  }

  get(config) {
    const key = this._generateKey(config)
    const cached = this.cache.get(key)
    
    if (cached) {
      if (Date.now() - cached.timestamp < this.ttl) {
        return Promise.resolve({ ...cached.response, fromCache: true })
      } else {
        this.cache.delete(key)
      }
    }
    return null
  }

  set(config, response) {
    if (config.method?.toLowerCase() !== 'get') return
    
    const key = this._generateKey(config)
    
    if (this.cache.size >= this.maxSize) {
      const firstKey = this.cache.keys().next().value
      this.cache.delete(firstKey)
    }
    
    this.cache.set(key, {
      response,
      timestamp: Date.now()
    })
  }

  clear() {
    this.cache.clear()
  }

  deletePattern(pattern) {
    const regex = new RegExp(pattern)
    for (const key of this.cache.keys()) {
      if (regex.test(key)) {
        this.cache.delete(key)
      }
    }
  }
}

export const requestCache = new RequestCache(200, 5 * 60 * 1000)

class PendingRequestManager {
  constructor() {
    this.pending = new Map()
  }

  _generateKey(config) {
    const { url, method, params } = config
    return `${method}:${url}:${JSON.stringify(params)}`
  }

  has(config) {
    const key = this._generateKey(config)
    return this.pending.has(key)
  }

  get(config) {
    const key = this._generateKey(config)
    return this.pending.get(key)
  }

  add(config, promise) {
    const key = this._generateKey(config)
    this.pending.set(key, promise)
    
    promise.finally(() => {
      this.pending.delete(key)
    })
    
    return promise
  }

  cancel(config) {
    const key = this._generateKey(config)
    if (this.pending.has(key)) {
      const controller = this.pending.get(key)
      if (controller?.abort) {
        controller.abort()
      }
      this.pending.delete(key)
    }
  }

  cancelAll() {
    for (const promise of this.pending.values()) {
      if (promise?.abort) {
        promise.abort()
      }
    }
    this.pending.clear()
  }
}

export const pendingRequests = new PendingRequestManager()

export function withRetry(fn, retries = 3, delay = 1000) {
  return async function (...args) {
    let lastError
    
    for (let i = 0; i < retries; i++) {
      try {
        return await fn.apply(this, args)
      } catch (error) {
        lastError = error
        
        if (error.response?.status < 500) {
          throw error
        }
        
        if (i < retries - 1) {
          await new Promise(resolve => setTimeout(resolve, delay * (i + 1)))
        }
      }
    }
    
    throw lastError
  }
}

export function batchRequests(requests, batchSize = 5, delay = 100) {
  const results = []
  
  async function processBatch(batch) {
    return Promise.all(batch.map(req => req()))
  }
  
  return new Promise(async (resolve, reject) => {
    try {
      for (let i = 0; i < requests.length; i += batchSize) {
        const batch = requests.slice(i, i + batchSize)
        const batchResults = await processBatch(batch)
        results.push(...batchResults)
        
        if (i + batchSize < requests.length) {
          await new Promise(resolve => setTimeout(resolve, delay))
        }
      }
      resolve(results)
    } catch (error) {
      reject(error)
    }
  })
}
