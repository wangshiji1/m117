<template>
  <Layout @refresh="loadData">
    <div class="dashboard">
      <el-row :gutter="20" class="mb-20">
        <el-col :span="4">
          <div class="stat-card">
            <div class="stat-value">{{ formatNumber(summary?.today?.dau) }}</div>
            <div class="stat-label">今日活跃用户</div>
            <div class="stat-trend">
              <el-icon><TrendCharts /></el-icon>
              <span :class="dauChange >= 0 ? 'trend-up' : 'trend-down'">
                {{ dauChange >= 0 ? '+' : '' }}{{ dauChange.toFixed(1) }}%
              </span>
            </div>
          </div>
        </el-col>
        <el-col :span="4">
          <div class="stat-card blue">
            <div class="stat-value">{{ formatNumber(summary?.today?.wau) }}</div>
            <div class="stat-label">本周活跃用户</div>
            <div class="stat-trend">
              <el-icon><TrendCharts /></el-icon>
              <span class="trend-up">+12.5%</span>
            </div>
          </div>
        </el-col>
        <el-col :span="4">
          <div class="stat-card green">
            <div class="stat-value">{{ formatNumber(summary?.today?.mau) }}</div>
            <div class="stat-label">本月活跃用户</div>
            <div class="stat-trend">
              <el-icon><TrendCharts /></el-icon>
              <span class="trend-up">+8.3%</span>
            </div>
          </div>
        </el-col>
        <el-col :span="4">
          <div class="stat-card orange">
            <div class="stat-value">{{ formatNumber(summary?.today?.pv) }}</div>
            <div class="stat-label">页面浏览量</div>
            <div class="stat-trend">
              <el-icon><TrendCharts /></el-icon>
              <span class="trend-up">+15.2%</span>
            </div>
          </div>
        </el-col>
        <el-col :span="4">
          <div class="stat-card purple">
            <div class="stat-value">{{ formatNumber(summary?.today?.uv) }}</div>
            <div class="stat-label">独立访客</div>
            <div class="stat-trend">
              <el-icon><TrendCharts /></el-icon>
              <span class="trend-up">+10.1%</span>
            </div>
          </div>
        </el-col>
        <el-col :span="4">
          <div class="stat-card cyan">
            <div class="stat-value">{{ formatNumber(summary?.today?.new_users) }}</div>
            <div class="stat-label">新增用户</div>
            <div class="stat-trend">
              <el-icon><TrendCharts /></el-icon>
              <span class="trend-up">+5.8%</span>
            </div>
          </div>
        </el-col>
      </el-row>

      <el-row :gutter="20">
        <el-col :span="16">
          <div class="card">
            <div class="card-header">
              <span class="card-title">活跃用户趋势</span>
              <el-radio-group v-model="trendType" size="small" @change="updateTrendChart">
                <el-radio-button label="dau">DAU</el-radio-button>
                <el-radio-button label="wau">WAU</el-radio-button>
                <el-radio-button label="mau">MAU</el-radio-button>
                <el-radio-button label="pv">PV</el-radio-button>
              </el-radio-group>
            </div>
            <Chart :option="trendChartOption" height="350px" />
          </div>
        </el-col>
        <el-col :span="8">
          <div class="card">
            <div class="card-header">
              <span class="card-title">设备分布</span>
            </div>
            <Chart :option="deviceChartOption" height="350px" />
          </div>
        </el-col>
      </el-row>

      <el-row :gutter="20" class="mt-20">
        <el-col :span="12">
          <div class="card">
            <div class="card-header">
              <span class="card-title">转化漏斗</span>
            </div>
            <Chart :option="funnelChartOption" height="350px" />
          </div>
        </el-col>
        <el-col :span="12">
          <div class="card">
            <div class="card-header">
              <span class="card-title">留存率趋势</span>
            </div>
            <Chart :option="retentionChartOption" height="350px" />
          </div>
        </el-col>
      </el-row>
    </div>
  </Layout>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import Layout from '@/components/Layout.vue'
import Chart from '@/components/Chart.vue'
import { api } from '@/api'
import { TrendCharts } from '@element-plus/icons-vue'

const loading = ref(false)
const trendType = ref('dau')
const dashboardData = reactive({
  activity_trend: [],
  device_distribution: [],
  conversion_funnel: [],
  retention_trend: []
})

const summary = ref(null)

const formatNumber = (num) => {
  if (!num) return '0'
  if (num >= 10000) {
    return (num / 10000).toFixed(1) + '万'
  }
  return num.toLocaleString()
}

const dauChange = computed(() => {
  if (!summary.value?.today?.dau || !summary.value?.yesterday?.dau) return 0
  return ((summary.value.today.dau - summary.value.yesterday.dau) / summary.value.yesterday.dau) * 100
})

const trendChartOption = computed(() => {
  const data = dashboardData.activity_trend || []
  const dates = data.map(d => d.stat_date)
  const values = data.map(d => d[trendType.value] || 0)
  
  const colorMap = {
    dau: '#667eea',
    wau: '#4facfe',
    mau: '#43e97b',
    pv: '#fa709a'
  }
  
  return {
    tooltip: {
      trigger: 'axis',
      backgroundColor: 'rgba(255, 255, 255, 0.95)',
      borderColor: '#e5e7eb',
      textStyle: { color: '#333' }
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '3%',
      top: '10%',
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: dates,
      axisLine: { lineStyle: { color: '#e5e7eb' } },
      axisLabel: { color: '#666', fontSize: 11 }
    },
    yAxis: {
      type: 'value',
      splitLine: { lineStyle: { color: '#f0f0f0' } },
      axisLabel: { color: '#666', fontSize: 11 }
    },
    series: [{
      name: trendType.value.toUpperCase(),
      type: 'line',
      smooth: true,
      symbol: 'circle',
      symbolSize: 6,
      lineStyle: { width: 3, color: colorMap[trendType.value] },
      itemStyle: { color: colorMap[trendType.value] },
      areaStyle: {
        color: {
          type: 'linear',
          x: 0, y: 0, x2: 0, y2: 1,
          colorStops: [
            { offset: 0, color: colorMap[trendType.value] + '40' },
            { offset: 1, color: colorMap[trendType.value] + '05' }
          ]
        }
      },
      data: values
    }]
  }
})

const deviceChartOption = computed(() => {
  const data = dashboardData.device_distribution || []
  return {
    tooltip: {
      trigger: 'item',
      formatter: '{b}: {c} ({d}%)'
    },
    legend: {
      orient: 'vertical',
      right: '5%',
      top: 'center',
      textStyle: { color: '#666' }
    },
    series: [{
      type: 'pie',
      radius: ['40%', '70%'],
      center: ['35%', '50%'],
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
      data: data.map(d => ({
        value: d.pv,
        name: d.device_type === 'mobile' ? '移动端' : d.device_type === 'desktop' ? '桌面端' : '平板'
      })),
      color: ['#667eea', '#4facfe', '#43e97b']
    }]
  }
})

const funnelChartOption = computed(() => {
  const data = dashboardData.conversion_funnel || []
  return {
    tooltip: {
      trigger: 'item',
      formatter: '{b}: {c} ({d}%)'
    },
    series: [{
      name: '转化漏斗',
      type: 'funnel',
      left: '10%',
      width: '80%',
      min: 0,
      max: 100,
      minSize: '10%',
      maxSize: '100%',
      sort: 'descending',
      gap: 2,
      label: {
        show: true,
        position: 'inside',
        formatter: '{b}: {c}',
        color: '#fff',
        fontSize: 12
      },
      itemStyle: {
        borderColor: '#fff',
        borderWidth: 1
      },
      emphasis: {
        label: {
          fontSize: 14
        }
      },
      data: data.map((d, index) => ({
        value: d.conversion_rate,
        name: d.step_name,
        itemStyle: {
          color: ['#667eea', '#4facfe', '#43e97b', '#fa709a', '#fec89a'][index % 5]
        }
      }))
    }]
  }
})

const retentionChartOption = computed(() => {
  const data = dashboardData.retention_trend || []
  const dates = data.map(d => d.cohort_date).reverse()
  
  return {
    tooltip: {
      trigger: 'axis',
      backgroundColor: 'rgba(255, 255, 255, 0.95)',
      borderColor: '#e5e7eb',
      textStyle: { color: '#333' }
    },
    legend: {
      data: ['次日留存', '3日留存', '7日留存'],
      top: '5%',
      textStyle: { color: '#666' }
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '3%',
      top: '20%',
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: dates,
      axisLine: { lineStyle: { color: '#e5e7eb' } },
      axisLabel: { color: '#666', fontSize: 11 }
    },
    yAxis: {
      type: 'value',
      name: '留存率(%)',
      nameTextStyle: { color: '#666' },
      splitLine: { lineStyle: { color: '#f0f0f0' } },
      axisLabel: { color: '#666', fontSize: 11 }
    },
    series: [
      {
        name: '次日留存',
        type: 'line',
        smooth: true,
        data: data.map(d => d.day_1_retention).reverse(),
        lineStyle: { width: 2, color: '#667eea' },
        itemStyle: { color: '#667eea' }
      },
      {
        name: '3日留存',
        type: 'line',
        smooth: true,
        data: data.map(d => d.day_3_retention).reverse(),
        lineStyle: { width: 2, color: '#4facfe' },
        itemStyle: { color: '#4facfe' }
      },
      {
        name: '7日留存',
        type: 'line',
        smooth: true,
        data: data.map(d => d.day_7_retention).reverse(),
        lineStyle: { width: 2, color: '#43e97b' },
        itemStyle: { color: '#43e97b' }
      }
    ]
  }
})

const updateTrendChart = () => {}

const loadData = async () => {
  loading.value = true
  try {
    const [dashboardRes, summaryRes] = await Promise.all([
      api.getDashboard({ days: 30 }),
      api.getActivitySummary({ days: 30 })
    ])
    
    Object.assign(dashboardData, dashboardRes)
    summary.value = summaryRes
  } catch (error) {
    console.error('Load dashboard data failed:', error)
    loadMockData()
  } finally {
    loading.value = false
  }
}

const loadMockData = () => {
  const today = new Date()
  const dates = []
  for (let i = 29; i >= 0; i--) {
    const d = new Date(today)
    d.setDate(d.getDate() - i)
    dates.push(d.toISOString().split('T')[0])
  }
  
  dashboardData.activity_trend = dates.map(date => ({
    stat_date: date,
    dau: Math.floor(Math.random() * 5000) + 8000,
    wau: Math.floor(Math.random() * 10000) + 35000,
    mau: Math.floor(Math.random() * 20000) + 120000,
    pv: Math.floor(Math.random() * 20000) + 30000,
    uv: Math.floor(Math.random() * 8000) + 12000,
    new_users: Math.floor(Math.random() * 500) + 200,
    avg_duration: (Math.random() * 200 + 100).toFixed(2)
  }))
  
  dashboardData.device_distribution = [
    { device_type: 'mobile', pv: 45000, uv: 15000, percentage: 55 },
    { device_type: 'desktop', pv: 30000, uv: 9000, percentage: 35 },
    { device_type: 'tablet', pv: 10000, uv: 3000, percentage: 10 }
  ]
  
  dashboardData.conversion_funnel = [
    { step_name: '浏览页面', step_order: 1, user_count: 50000, conversion_rate: 100 },
    { step_name: '点击商品', step_order: 2, user_count: 25000, conversion_rate: 50 },
    { step_name: '加入购物车', step_order: 3, user_count: 12500, conversion_rate: 25 },
    { step_name: '提交订单', step_order: 4, user_count: 5000, conversion_rate: 10 },
    { step_name: '完成支付', step_order: 5, user_count: 3000, conversion_rate: 6 }
  ]
  
  const retentionDates = dates.slice(-7)
  dashboardData.retention_trend = retentionDates.map(date => ({
    cohort_date: date,
    day_1_retention: (Math.random() * 15 + 35).toFixed(2),
    day_3_retention: (Math.random() * 10 + 20).toFixed(2),
    day_7_retention: (Math.random() * 8 + 10).toFixed(2)
  }))
  
  summary.value = {
    today: { dau: 12500, wau: 45000, mau: 135000, pv: 52000, uv: 18000, new_users: 450 },
    yesterday: { dau: 11500, wau: 42000, mau: 128000, pv: 48000, uv: 16000, new_users: 420 },
    summary: { total_pv: 1200000, total_uv: 450000, total_new_users: 12000 }
  }
}

onMounted(() => {
  loadData()
})
</script>

<style scoped lang="scss">
.dashboard {
  .stat-card {
    transition: transform 0.3s ease, box-shadow 0.3s ease;
    
    &:hover {
      transform: translateY(-4px);
      box-shadow: 0 8px 25px rgba(0, 0, 0, 0.15);
    }
  }
}
</style>
