<template>
  <Layout @refresh="loadData">
    <div class="events-page">
      <div class="card">
        <div class="card-header">
          <span class="card-title">事件统计</span>
          <div class="filter-bar">
            <el-select v-model="selectedEvent" placeholder="选择事件" size="small" clearable style="width: 150px; margin-right: 10px">
              <el-option v-for="event in eventTypes" :key="event" :label="eventNameMap[event] || event" :value="event" />
            </el-select>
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

        <el-row :gutter="20">
          <el-col :span="16">
            <div class="card">
              <div class="card-header">
                <span class="card-title">事件PV趋势</span>
              </div>
              <Chart :option="pvChartOption" height="350px" />
            </div>
          </el-col>
          <el-col :span="8">
            <div class="card">
              <div class="card-header">
                <span class="card-title">事件分布</span>
              </div>
              <Chart :option="pieChartOption" height="350px" />
            </div>
          </el-col>
        </el-row>

        <el-row :gutter="20" class="mt-20">
          <el-col :span="12">
            <div class="card">
              <div class="card-header">
                <span class="card-title">UV趋势</span>
              </div>
              <Chart :option="uvChartOption" height="350px" />
            </div>
          </el-col>
          <el-col :span="12">
            <div class="card">
              <div class="card-header">
                <span class="card-title">平均停留时长</span>
              </div>
              <Chart :option="durationChartOption" height="350px" />
            </div>
          </el-col>
        </el-row>

        <el-row :gutter="20" class="mt-20">
          <el-col :span="24">
            <div class="card">
              <div class="card-header">
                <span class="card-title">事件明细</span>
              </div>
              <el-table :data="tableData" border stripe>
                <el-table-column prop="stat_date" label="日期" width="120" />
                <el-table-column prop="event_type" label="事件类型" width="150">
                  <template #default="{ row }">
                    <el-tag :type="getEventTypeTag(row.event_type)">
                      {{ eventNameMap[row.event_type] || row.event_type }}
                    </el-tag>
                  </template>
                </el-table-column>
                <el-table-column prop="pv" label="PV" sortable />
                <el-table-column prop="uv" label="UV" sortable />
                <el-table-column prop="avg_duration" label="平均时长(s)" sortable />
              </el-table>
            </div>
          </el-col>
        </el-row>
      </div>
    </div>
  </Layout>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import Layout from '@/components/Layout.vue'
import Chart from '@/components/Chart.vue'
import { api } from '@/api'

const dateRange = ref([])
const selectedEvent = ref('')
const eventData = ref([])

const eventNameMap = {
  'page_view': '页面浏览',
  'click': '点击',
  'purchase': '购买',
  'register': '注册',
  'login': '登录',
  'logout': '登出',
  'search': '搜索',
  'add_to_cart': '加入购物车',
  'remove_from_cart': '移出购物车',
  'checkout': '结算'
}

const eventTypes = Object.keys(eventNameMap)

const eventColors = {
  'page_view': '#667eea',
  'click': '#4facfe',
  'purchase': '#43e97b',
  'register': '#fa709a',
  'login': '#a18cd1',
  'logout': '#fec89a',
  'search': '#43cea2',
  'add_to_cart': '#f857a6',
  'remove_from_cart': '#ff5858',
  'checkout': '#4776e6'
}

const getEventTypeTag = (type) => {
  const tagMap = {
    'purchase': 'success',
    'register': 'success',
    'click': 'primary',
    'page_view': 'info',
    'add_to_cart': 'warning'
  }
  return tagMap[type] || 'info'
}

const tableData = computed(() => eventData.value)

const pvChartOption = computed(() => {
  let data = eventData.value || []
  
  if (selectedEvent.value) {
    data = data.filter(d => d.event_type === selectedEvent.value)
  }
  
  const dates = [...new Set(data.map(d => d.stat_date))].sort()
  const events = selectedEvent.value ? [selectedEvent.value] : eventTypes.slice(0, 5)
  
  const series = events.map(event => {
    const eventDataPoints = dates.map(date => {
      const found = data.find(d => d.stat_date === date && d.event_type === event)
      return found ? found.pv : 0
    })
    
    return {
      name: eventNameMap[event] || event,
      type: 'line',
      smooth: true,
      stack: selectedEvent.value ? null : 'total',
      areaStyle: selectedEvent.value ? {} : { opacity: 0.3 },
      data: eventDataPoints,
      lineStyle: { color: eventColors[event] },
      itemStyle: { color: eventColors[event] }
    }
  })

  return {
    tooltip: {
      trigger: 'axis'
    },
    legend: {
      data: events.map(e => eventNameMap[e] || e)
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

const pieChartOption = computed(() => {
  const data = eventData.value || []
  const latestDate = [...new Set(data.map(d => d.stat_date))].sort().pop()
  const latestData = data.filter(d => d.stat_date === latestDate)
  
  const eventSums = {}
  latestData.forEach(d => {
    if (!eventSums[d.event_type]) eventSums[d.event_type] = 0
    eventSums[d.event_type] += d.pv
  })
  
  const pieData = Object.entries(eventSums).map(([name, value]) => ({
    name: eventNameMap[name] || name,
    value,
    itemStyle: { color: eventColors[name] }
  }))

  return {
    tooltip: {
      trigger: 'item',
      formatter: '{b}: {c} ({d}%)'
    },
    series: [{
      type: 'pie',
      radius: ['40%', '70%'],
      avoidLabelOverlap: false,
      itemStyle: {
        borderRadius: 8,
        borderColor: '#fff',
        borderWidth: 2
      },
      label: {
        show: false
      },
      emphasis: {
        label: {
          show: true,
          fontSize: 14,
          fontWeight: 'bold'
        }
      },
      data: pieData
    }]
  }
})

const uvChartOption = computed(() => {
  let data = eventData.value || []
  if (selectedEvent.value) {
    data = data.filter(d => d.event_type === selectedEvent.value)
  }
  
  const dates = [...new Set(data.map(d => d.stat_date))].sort()
  const mainEvents = selectedEvent.value ? [selectedEvent.value] : ['page_view', 'click', 'purchase', 'login', 'search']
  
  const series = mainEvents.map(event => {
    const eventDataPoints = dates.map(date => {
      const found = data.find(d => d.stat_date === date && d.event_type === event)
      return found ? found.uv : 0
    })
    
    return {
      name: eventNameMap[event] || event,
      type: 'bar',
      data: eventDataPoints,
      itemStyle: {
        color: eventColors[event],
        borderRadius: [4, 4, 0, 0]
      }
    }
  })

  return {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' }
    },
    legend: {
      data: mainEvents.map(e => eventNameMap[e] || e)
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

const durationChartOption = computed(() => {
  let data = eventData.value || []
  if (selectedEvent.value) {
    data = data.filter(d => d.event_type === selectedEvent.value)
  }
  
  const dates = [...new Set(data.map(d => d.stat_date))].sort()
  const mainEvents = selectedEvent.value ? [selectedEvent.value] : ['page_view', 'purchase', 'checkout', 'search']
  
  const series = mainEvents.map(event => {
    const eventDataPoints = dates.map(date => {
      const found = data.find(d => d.stat_date === date && d.event_type === event)
      return found ? parseFloat(found.avg_duration) : 0
    })
    
    return {
      name: eventNameMap[event] || event,
      type: 'line',
      smooth: true,
      data: eventDataPoints,
      lineStyle: { width: 2, color: eventColors[event] },
      itemStyle: { color: eventColors[event] }
    }
  })

  return {
    tooltip: {
      trigger: 'axis',
      formatter: '{b}<br/>{a}: {c}s'
    },
    legend: {
      data: mainEvents.map(e => eventNameMap[e] || e)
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
      type: 'value',
      name: '秒'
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
    
    const data = await api.getEvents(params)
    eventData.value = data || []
  } catch (error) {
    console.error('Load event data failed:', error)
    loadMockData()
  }
}

const loadMockData = () => {
  const today = new Date()
  const data = []
  const events = ['page_view', 'click', 'purchase', 'register', 'login', 'search', 'add_to_cart', 'checkout']
  
  for (let i = 29; i >= 0; i--) {
    const date = new Date(today)
    date.setDate(date.getDate() - i)
    const dateStr = date.toISOString().split('T')[0]
    
    events.forEach(event => {
      const basePv = event === 'page_view' ? 30000 : event === 'click' ? 15000 : 5000
      data.push({
        stat_date: dateStr,
        event_type: event,
        pv: Math.floor(Math.random() * basePv * 0.4) + basePv,
        uv: Math.floor(Math.random() * basePv * 0.2) + basePv * 0.3,
        avg_duration: (Math.random() * 100 + 30).toFixed(2)
      })
    })
  }
  
  eventData.value = data
}

onMounted(() => {
  loadData()
})
</script>
