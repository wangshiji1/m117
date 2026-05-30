import { ref } from 'vue'

export function debounce(fn, delay = 300) {
  let timer = null
  return function (...args) {
    if (timer) clearTimeout(timer)
    timer = setTimeout(() => {
      fn.apply(this, args)
      timer = null
    }, delay)
  }
}

export function throttle(fn, delay = 300) {
  let last = 0
  let timer = null
  return function (...args) {
    const now = Date.now()
    if (now - last < delay) {
      if (timer) clearTimeout(timer)
      timer = setTimeout(() => {
        last = Date.now()
        fn.apply(this, args)
      }, delay - (now - last))
    } else {
      last = now
      fn.apply(this, args)
    }
  }
}

export function useDebounce(value, delay = 300) {
  const debouncedValue = ref(value.value)
  let timer = null
  
  const update = () => {
    if (timer) clearTimeout(timer)
    timer = setTimeout(() => {
      debouncedValue.value = value.value
    }, delay)
  }
  
  update()
  
  return debouncedValue
}

export function useThrottle(fn, delay = 300) {
  let last = 0
  let timer = null
  
  return function (...args) {
    const now = Date.now()
    const remaining = delay - (now - last)
    
    if (remaining <= 0) {
      if (timer) {
        clearTimeout(timer)
        timer = null
      }
      last = now
      fn.apply(this, args)
    } else if (!timer) {
      timer = setTimeout(() => {
        last = Date.now()
        timer = null
        fn.apply(this, args)
      }, remaining)
    }
  }
}
