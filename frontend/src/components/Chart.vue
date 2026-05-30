<template>
  <div class="chart-wrapper" :style="{ height: height }">
    <div v-if="loading" class="chart-skeleton">
      <div class="skeleton-header"></div>
      <div class="skeleton-body">
        <div class="skeleton-bar" v-for="i in 5" :key="i"></div>
      </div>
    </div>
    <div 
      ref="chartRef" 
      class="chart-container" 
      :class="{ 'chart-hidden': loading }"
      :style="{ height: height }"
    ></div>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, watch, nextTick, computed } from 'vue'
import * as echarts from 'echarts'
import { useThrottle } from '@/utils/debounce'

const props = defineProps({
  option: {
    type: Object,
    required: true
  },
  height: {
    type: String,
    default: '400px'
  },
  loading: {
    type: Boolean,
    default: false
  },
  lazy: {
    type: Boolean,
    default: true
  },
  notMerge: {
    type: Boolean,
    default: false
  },
  theme: {
    type: String,
    default: null
  }
})

const emit = defineEmits(['ready', 'click', 'finished'])

const chartRef = ref(null)
let chartInstance = null
let isInView = false
let observer = null

const hasData = computed(() => {
  if (!props.option) return false
  const series = props.option.series
  if (!series) return false
  return Array.isArray(series) && series.length > 0
})

const initChart = () => {
  if (!chartRef.value) return
  
  if (chartInstance) {
    chartInstance.dispose()
    chartInstance = null
  }
  
  chartInstance = echarts.init(chartRef.value, props.theme)
  
  chartInstance.on('click', (params) => {
    emit('click', params)
  })
  
  chartInstance.on('finished', () => {
    emit('finished')
  })
  
  if (props.option) {
    chartInstance.setOption(props.option, props.notMerge)
  }
  
  emit('ready', chartInstance)
}

const updateChart = useThrottle((newOption) => {
  if (chartInstance && newOption) {
    chartInstance.setOption(newOption, props.notMerge)
  }
}, 100)

const handleResize = useThrottle(() => {
  if (chartInstance) {
    chartInstance.resize()
  }
}, 200)

const setupIntersectionObserver = () => {
  if (!props.lazy || !('IntersectionObserver' in window)) {
    isInView = true
    checkInit()
    return
  }
  
  observer = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        isInView = true
        checkInit()
        observer?.disconnect()
      }
    })
  }, {
    rootMargin: '100px',
    threshold: 0.1
  })
  
  if (chartRef.value) {
    observer.observe(chartRef.value)
  }
}

const checkInit = () => {
  if (isInView && !props.loading && hasData.value) {
    nextTick(() => {
      initChart()
    })
  }
}

watch(() => props.loading, (newVal) => {
  if (!newVal && isInView && !chartInstance) {
    nextTick(() => {
      initChart()
    })
  }
})

watch(() => props.option, (newOption) => {
  if (newOption && chartInstance) {
    updateChart(newOption)
  } else if (newOption && isInView && !props.loading) {
    nextTick(() => {
      initChart()
    })
  }
}, { deep: true })

onMounted(() => {
  nextTick(() => {
    if (props.lazy) {
      setupIntersectionObserver()
    } else {
      isInView = true
      if (!props.loading) {
        initChart()
      }
    }
    window.addEventListener('resize', handleResize)
  })
})

onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  observer?.disconnect()
  if (chartInstance) {
    chartInstance.dispose()
    chartInstance = null
  }
})

defineExpose({
  resize: handleResize,
  getInstance: () => chartInstance,
  refresh: initChart,
  clear: () => chartInstance?.clear()
})
</script>

<style scoped lang="scss">
.chart-wrapper {
  position: relative;
  width: 100%;
  min-height: 300px;
}

.chart-container {
  width: 100%;
  transition: opacity 0.3s ease;
  
  &.chart-hidden {
    opacity: 0;
  }
}

.chart-skeleton {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  padding: 20px;
  background: #fff;
  border-radius: 8px;
}

.skeleton-header {
  height: 24px;
  width: 40%;
  margin-bottom: 20px;
  background: linear-gradient(90deg, #f0f0f0 25%, #e0e0e0 50%, #f0f0f0 75%);
  background-size: 200% 100%;
  animation: loading 1.5s infinite;
  border-radius: 4px;
}

.skeleton-body {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding-top: 20px;
}

.skeleton-bar {
  height: 32px;
  background: linear-gradient(90deg, #f0f0f0 25%, #e0e0e0 50%, #f0f0f0 75%);
  background-size: 200% 100%;
  animation: loading 1.5s infinite;
  border-radius: 4px;
  
  &:nth-child(1) { width: 85%; animation-delay: 0s; }
  &:nth-child(2) { width: 70%; animation-delay: 0.1s; }
  &:nth-child(3) { width: 55%; animation-delay: 0.2s; }
  &:nth-child(4) { width: 40%; animation-delay: 0.3s; }
  &:nth-child(5) { width: 25%; animation-delay: 0.4s; }
}

@keyframes loading {
  0% {
    background-position: 200% 0;
  }
  100% {
    background-position: -200% 0;
  }
}
</style>
