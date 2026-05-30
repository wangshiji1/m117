<template>
  <Layout @refresh="loadData">
    <div class="activity-page">
      <div class="card">
        <div class="card-header">
          <span class="card-title">活跃度分析</span>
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
          <el-col :span="6">
            <div class="stat-card">
              <div class="stat-value">{{ formatNumber(stats.totalPv) }}</div>
              <div class="stat-label">总浏览量 (PV)</div>
            </div>
          </el-col>
          <el-col :span="6">
            <div class="stat-card blue">
              <div class="stat-value">{{ formatNumber(stats.totalUv) }}</div>
              <div class="stat-label">总访客数 (UV)</div>
            </div>
          </el-col>
          <el-col :span="6">
            <div class="stat-card green">
              <div class="stat-value">{{ formatNumber(stats.totalNewUsers) }}</div>
              <div class="stat-label">新增用户数</div>
            </div>
          </el-col>
          <el-col :span="6">
            <div class="stat-card orange">
              <div class="stat-value">{{ stats.avgDuration }}s</div>
              <div class="stat-label">平均停留时长</div>
            </div>
          </el-col>
        </el-row>

        <el-row :gutter="20">
          <el-col :span="12">
            <div class="card">
              <div class="card-header">
                <span class="card-title">DAU/WAU/MAU 趋势</span>
              </div>
              <Chart :option="activityChartOption" height="350px" />
            </div>
          </el-col>
          <el-col :span="12">
            <div class="card">
              <div class="card-header">
                <span class="card-title">PV/UV 趋势</span>
              </div>
              <Chart :option="pvUvChartOption" height="350px" />
            </div>
          </el-col>
        </el-row>

        <el-row :gutter="20" class="mt-20">
          <el-col :span="24">
            <div class="card">
              <div class="card-header">
                <span class="card-title">详细数据</span>
                <el-button type="primary" size="small" @click="exportData">
                  <el-icon><Download /></el-icon>
                  导出数据
                </el-button>
              </div>
              <el-table :data="tableData" border stripe>
                <el-table-column prop="stat_date" label="日期" width="120" />
                <el-table-column prop="dau" label="DAU" sortable />
                <el-table-column prop="wau" label="WAU" sortable />
                <el-table-column prop="mau" label="MAU" sortable />
                <el-table-column prop="pv" label="PV" sortable />
                <el-table-column prop="uv" label="UV" sortable />
                <el-table-column prop="new_users" label="新增用户" sortable />
                <el-table-column prop="avg_duration" label="平均时长(s)" sortable />
                <el-table-column prop="bounce_rate" label="跳出率(%)" sortable />
              </el-table>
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
import { Download } from '@element-plus/icons-vue'

const dateRange = ref([])
const activityData = ref([])
const loading = ref(false)

const stats = reactive({
  totalPv: 0,
  totalUv: 0,
  totalNewUsers: 0,
  avgDuration: 0
})

const tableData = computed(() => activityData.value)

const formatNumber = (num) => {
  if (!num) return '0'
  if (num >= 10000) {
    return (num / 10000).toFixed(1) + '万'
  }
  return num.toLocaleString()
}

const activityChartOption = computed(() => {
  const data = activityData.value || []
  const dates = data.map(d => d.stat_date)
  
  return {
    tooltip: {
      trigger: 'axis'
    },
    legend: {
      data: ['DAU', 'WAU', 'MAU']
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '3%',
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: dates,
      axisLine: { lineStyle: { color: '#e5e7eb' } }
    },
    yAxis: {
      type: 'value',
      splitLine: { lineStyle: { color: '#f0f0f0' } }
    },
    series: [
      {
        name: 'DAU',
        type: 'line',
        smooth: true,
        data: data.map(d => d.dau),
        lineStyle: { width: 3 },
        itemStyle: { color: '#667eea' },
        areaStyle: {
          color: {
            type: 'linear',
            x: 0, y: 0, x2: 0, y2: 1,
            colorStops: [
              { offset: 0, color: '#667eea40' },
              { offset: 1, color: '#667eea05' }
            ]
          }
        }
      },
      {
        name: 'WAU',
        type: 'line',
        smooth: true,
        data: data.map(d => d.wau),
        lineStyle: { width: 2 },
        itemStyle: { color: '#4facfe' }
      },
      {
        name: 'MAU',
        type: 'line',
        smooth: true,
        data: data.map(d => d.mau),
        lineStyle: { width: 2 },
        itemStyle: { color: '#43e97b' }
      }
    ]
  }
})

const pvUvChartOption = computed(() => {
  const data = activityData.value || []
  const dates = data.map(d => d.stat_date)
  
  return {
    tooltip: {
      trigger: 'axis',
      axisPointer: {
        type: 'cross'
      }
    },
    legend: {
      data: ['PV', 'UV']
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '3%',
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: dates,
      axisLine: { lineStyle: { color: '#e5e7eb' } }
    },
    yAxis: [
      {
        type: 'value',
        name: 'PV',
        splitLine: { lineStyle: { color: '#f0f0f0' } }
      },
      {
        type: 'value',
        name: 'UV',
        splitLine: { show: false }
      }
    ],
    series: [
      {
        name: 'PV',
        type: 'bar',
        data: data.map(d => d.pv),
        itemStyle: {
          color: {
            type: 'linear',
            x: 0, y: 0, x2: 0, y2: 1,
            colorStops: [
              { offset: 0, color: '#fa709a' },
              { offset: 1, color: '#fee140' }
            ]
          },
          borderRadius: [4, 4, 0, 0]
        }
      },
      {
        name: 'UV',
        type: 'line',
        yAxisIndex: 1,
        smooth: true,
        data: data.map(d => d.uv),
        lineStyle: { width: 2 },
        itemStyle: { color: '#764ba2' }
      }
    ]
  }
})

const loadData = async () => {
  loading.value = true
  try {
    const params = {}
    if (dateRange.value && dateRange.value.length === 2) {
      params.start_date = dateRange.value[0]
      params.end_date = dateRange.value[1]
    }
    
    const data = await api.getDailyActivity(params)
    activityData.value = data || []
    
    stats.totalPv = data.reduce((sum, d) => sum + (d.pv || 0), 0)
    stats.totalUv = data.reduce((sum, d) => sum + (d.uv || 0), 0)
    stats.totalNewUsers = data.reduce((sum, d) => sum + (d.new_users || 0), 0)
    const avgSum = data.reduce((sum, d) => sum + parseFloat(d.avg_duration || 0), 0)
    stats.avgDuration = data.length ? (avgSum / data.length).toFixed(1) : 0
    
  } catch (error) {
    console.error('Load activity data failed:', error)
    loadMockData()
  } finally {
    loading.value = false
  }
}

const loadMockData = () => {
  const today = new Date()
  const data = []
  for (let i = 29; i >= 0; i--) {
    const d = new Date(today)
    d.setDate(d.getDate() - i)
    data.push({
      stat_date: d.toISOString().split('T')[0],
      dau: Math.floor(Math.random() * 5000) + 8000,
      wau: Math.floor(Math.random() * 10000) + 35000,
      mau: Math.floor(Math.random() * 20000) + 120000,
      pv: Math.floor(Math.random() * 20000) + 30000,
      uv: Math.floor(Math.random() * 8000) + 12000,
      new_users: Math.floor(Math.random() * 500) + 200,
      avg_duration: (Math.random() * 200 + 100).toFixed(2),
      bounce_rate: (Math.random() * 20 + 30).toFixed(2)
    })
  }
  activityData.value = data
  
  stats.totalPv = data.reduce((sum, d) => sum + d.pv, 0)
  stats.totalUv = data.reduce((sum, d) => sum + d.uv, 0)
  stats.totalNewUsers = data.reduce((sum, d) => sum + d.new_users, 0)
  stats.avgDuration = (data.reduce((sum, d) => sum + parseFloat(d.avg_duration), 0) / data.length).toFixed(1)
}

const exportData = async () => {
  try {
    const params = { type: 'activity' }
    if (dateRange.value && dateRange.value.length === 2) {
      params.start_date = dateRange.value[0]
      params.end_date = dateRange.value[1]
    }
    
    const response = await api.exportCSV(params)
    const blob = new Blob([response.data], { type: 'text/csv;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `活跃度数据_${Date.now()}.csv`
    link.click()
    URL.revokeObjectURL(url)
  } catch (error) {
    console.error('Export failed:', error)
  }
}

onMounted(() => {
  loadData()
})
</script>
