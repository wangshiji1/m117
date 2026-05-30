<template>
  <Layout @refresh="loadData">
    <div class="devices-page">
      <div class="card">
        <div class="card-header">
          <span class="card-title">设备分析</span>
          <div class="filter-bar">
            <el-date-picker
              v-model="dateRange"
              type="daterange"
              range-separator="至"
              start-placeholder="开始日期"
              end-placeholder="结束日期"
              value-format="YYYY-MM-DD"
              size="small"
              @change="loadData"
            />
          </div>
        </div>

        <el-row :gutter="20" class="mb-20">
          <el-col :span="8">
            <div class="stat-card">
              <div class="stat-value">{{ formatNumber(stats.mobilePv) }}</div>
              <div class="stat-label">移动端PV</div>
              <div class="stat-trend">
                <span>占比: {{ stats.mobilePercent }}%</span>
              </div>
            </div>
          </el-col>
          <el-col :span="8">
            <div class="stat-card blue">
              <div class="stat-value">{{ formatNumber(stats.desktopPv) }}</div>
              <div class="stat-label">桌面端PV</div>
              <div class="stat-trend">
                <span>占比: {{ stats.desktopPercent }}%</span>
              </div>
            </div>
          </el-col>
          <el-col :span="8">
            <div class="stat-card green">
              <div class="stat-value">{{ formatNumber(stats.tabletPv) }}</div>
              <div class="stat-label">平板端PV</div>
              <div class="stat-trend">
                <span>占比: {{ stats.tabletPercent }}%</span>
              </div>
            </div>
          </el-col>
        </el-row>

        <el-row :gutter="20">
          <el-col :span="8">
            <div class="card">
              <div class="card-header">
                <span class="card-title">设备PV分布</span>
              </div>
              <Chart :option="pvPieOption" height="350px" />
            </div>
          </el-col>
          <el-col :span="8">
            <div class="card">
              <div class="card-header">
                <span class="card-title">设备UV分布</span>
              </div>
              <Chart :option="uvPieOption" height="350px" />
            </div>
          </el-col>
          <el-col :span="8">
            <div class="card">
              <div class="card-header">
                <span class="card-title">设备占比趋势</span>
              </div>
              <Chart :option="trendPieOption" height="350px" />
            </div>
          </el-col>
        </el-row>

        <el-row :gutter="20" class="mt-20">
          <el-col :span="12">
            <div class="card">
              <div class="card-header">
                <span class="card-title">PV趋势对比</span>
              </div>
              <Chart :option="pvTrendOption" height="350px" />
            </div>
          </el-col>
          <el-col :span="12">
            <div class="card">
              <div class="card-header">
                <span class="card-title">UV趋势对比</span>
              </div>
              <Chart :option="uvTrendOption" height="350px" />
            </div>
          </el-col>
        </el-row>
      </div>
    </div>
  </Layout>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import Layout from '@/components/Layout.vue'
import Chart from '@/components/Chart.vue'
import { api } from '@/api'

const dateRange = ref([])
const deviceData = ref([])

const stats = reactive({
  mobilePv: 0,
  desktopPv: 0,
  tabletPv: 0,
  mobilePercent: 0,
  desktopPercent: 0,
  tabletPercent: 0
})

const deviceNameMap = {
  'mobile': '移动端',
  'desktop': '桌面端',
  'tablet': '平板'
}

const deviceColors = {
  'mobile': '#667eea',
  'desktop': '#4facfe',
  'tablet': '#43e97b'
}

const formatNumber = (num) => {
  if (!num) return '0'
  if (num >= 10000) {
    return (num / 10000).toFixed(1) + '万'
  }
  return num.toLocaleString()
}

const latestData = computed(() => {
  const data = deviceData.value || []
  const dates = [...new Set(data.map(d => d.stat_date))].sort()
  const latest = dates[dates.length - 1]
  return data.filter(d => d.stat_date === latest)
})

const pvPieOption = computed(() => {
  const data = latestData.value
  return {
    tooltip: {
      trigger: 'item',
      formatter: '{b}: {c} ({d}%)'
    },
    series: [{
      type: 'pie',
      radius: ['40%', '70%'],
      itemStyle: {
        borderRadius: 8,
        borderColor: '#fff',
        borderWidth: 2
      },
      data: data.map(d => ({
        value: d.pv,
        name: deviceNameMap[d.device_type] || d.device_type,
        itemStyle: { color: deviceColors[d.device_type] }
      }))
    }]
  }
})

const uvPieOption = computed(() => {
  const data = latestData.value
  return {
    tooltip: {
      trigger: 'item',
      formatter: '{b}: {c} ({d}%)'
    },
    series: [{
      type: 'pie',
      radius: ['40%', '70%'],
      itemStyle: {
        borderRadius: 8,
        borderColor: '#fff',
        borderWidth: 2
      },
      data: data.map(d => ({
        value: d.uv,
        name: deviceNameMap[d.device_type] || d.device_type,
        itemStyle: { color: deviceColors[d.device_type] }
      }))
    }]
  }
})

const trendPieOption = computed(() => {
  const data = latestData.value
  return {
    tooltip: {
      trigger: 'item',
      formatter: '{b}: {c}%'
    },
    series: [{
      type: 'pie',
      radius: ['40%', '70%'],
      itemStyle: {
        borderRadius: 8,
        borderColor: '#fff',
        borderWidth: 2
      },
      data: data.map(d => ({
        value: d.percentage,
        name: deviceNameMap[d.device_type] || d.device_type,
        itemStyle: { color: deviceColors[d.device_type] }
      }))
    }]
  }
})

const pvTrendOption = computed(() => {
  const data = deviceData.value || []
  const dates = [...new Set(data.map(d => d.stat_date))].sort()
  const devices = ['mobile', 'desktop', 'tablet']
  
  const series = devices.map(device => {
    const deviceDataPoints = dates.map(date => {
      const found = data.find(d => d.stat_date === date && d.device_type === device)
      return found ? found.pv : 0
    })
    
    return {
      name: deviceNameMap[device] || device,
      type: 'line',
      smooth: true,
      stack: 'total',
      areaStyle: { opacity: 0.6 },
      data: deviceDataPoints,
      lineStyle: { color: deviceColors[device] },
      itemStyle: { color: deviceColors[device] }
    }
  })

  return {
    tooltip: {
      trigger: 'axis'
    },
    legend: {
      data: devices.map(d => deviceNameMap[d] || d)
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '3%',
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: dates
    },
    yAxis: {
      type: 'value'
    },
    series
  }
})

const uvTrendOption = computed(() => {
  const data = deviceData.value || []
  const dates = [...new Set(data.map(d => d.stat_date))].sort()
  const devices = ['mobile', 'desktop', 'tablet']
  
  const series = devices.map(device => {
    const deviceDataPoints = dates.map(date => {
      const found = data.find(d => d.stat_date === date && d.device_type === device)
      return found ? d.uv : 0
    })
    
    return {
      name: deviceNameMap[device] || device,
      type: 'bar',
      stack: 'total',
      data: deviceDataPoints,
      itemStyle: { color: deviceColors[device] }
    }
  })

  return {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' }
    },
    legend: {
      data: devices.map(d => deviceNameMap[d] || d)
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '3%',
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: dates
    },
    yAxis: {
      type: 'value'
    },
    series
  }
})

const loadData = async () => {
  try {
    const params = {}
    if (dateRange.value && dateRange.value.length === 2) {
      params.start_date = dateRange.value[0]
      params.end_date = dateRange.value[1]
    }
    
    const data = await api.getDevices(params)
    deviceData.value = data || []
    
    const latest = latestData.value
    const totalPv = latest.reduce((sum, d) => sum + d.pv, 0)
    
    latest.forEach(d => {
      if (d.device_type === 'mobile') {
        stats.mobilePv = d.pv
        stats.mobilePercent = d.percentage
      } else if (d.device_type === 'desktop') {
        stats.desktopPv = d.pv
        stats.desktopPercent = d.percentage
      } else if (d.device_type === 'tablet') {
        stats.tabletPv = d.pv
        stats.tabletPercent = d.percentage
      }
    })
  } catch (error) {
    console.error('Load device data failed:', error)
    loadMockData()
  }
}

const loadMockData = () => {
  const today = new Date()
  const data = []
  const devices = ['mobile', 'desktop', 'tablet']
  
  for (let i = 29; i >= 0; i--) {
    const date = new Date(today)
    date.setDate(date.getDate() - i)
    const dateStr = date.toISOString().split('T')[0]
    
    const base = Math.floor(Math.random() * 10000) + 60000
    const mobilePv = Math.floor(base * 0.55)
    const desktopPv = Math.floor(base * 0.35)
    const tabletPv = Math.floor(base * 0.1)
    
    devices.forEach(device => {
      const pv = device === 'mobile' ? mobilePv : device === 'desktop' ? desktopPv : tabletPv
      data.push({
        stat_date: dateStr,
        device_type: device,
        pv,
        uv: Math.floor(pv * 0.4),
        percentage: ((pv / base) * 100).toFixed(2)
      })
    })
  }
  
  deviceData.value = data
  
  const latest = [...new Set(data.map(d => d.stat_date))].sort().pop()
  const latestDataItems = data.filter(d => d.stat_date === latest)
  const totalPv = latestDataItems.reduce((sum, d) => sum + d.pv, 0)
  
  latestDataItems.forEach(d => {
    if (d.device_type === 'mobile') {
      stats.mobilePv = d.pv
      stats.mobilePercent = ((d.pv / totalPv) * 100).toFixed(1)
    } else if (d.device_type === 'desktop') {
      stats.desktopPv = d.pv
      stats.desktopPercent = ((d.pv / totalPv) * 100).toFixed(1)
    } else if (d.device_type === 'tablet') {
      stats.tabletPv = d.pv
      stats.tabletPercent = ((d.pv / totalPv) * 100).toFixed(1)
    }
  })
}

onMounted(() => {
  loadData()
})
</script>
