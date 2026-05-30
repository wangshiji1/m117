<template>
  <Layout @refresh="loadData">
    <div class="funnel-page">
      <div class="card">
        <div class="card-header">
          <span class="card-title">转化漏斗分析</span>
          <div class="filter-bar">
            <el-select v-model="funnelName" size="small" style="width: 150px; margin-right: 10px">
              <el-option label="购买漏斗" value="purchase_funnel" />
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

        <el-row :gutter="20" class="mb-20">
          <el-col :span="6" v-for="step in funnelSteps" :key="step.step_name">
            <div :class="['stat-card', step.colorClass]">
              <div class="stat-value">{{ formatNumber(step.user_count) }}</div>
              <div class="stat-label">{{ step.step_name_cn }}</div>
              <div class="stat-trend">
                <span>转化率: {{ step.conversion_rate }}%</span>
              </div>
            </div>
          </el-col>
        </el-row>

        <el-row :gutter="20">
          <el-col :span="12">
            <div class="card">
              <div class="card-header">
                <span class="card-title">转化漏斗图</span>
              </div>
              <Chart :option="funnelChartOption" height="400px" />
            </div>
          </el-col>
          <el-col :span="12">
            <div class="card">
              <div class="card-header">
                <span class="card-title">流失率分析</span>
              </div>
              <Chart :option="dropOffChartOption" height="400px" />
            </div>
          </el-col>
        </el-row>

        <el-row :gutter="20" class="mt-20">
          <el-col :span="24">
            <div class="card">
              <div class="card-header">
                <span class="card-title">趋势对比</span>
              </div>
              <Chart :option="trendChartOption" height="350px" />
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
const funnelName = ref('purchase_funnel')
const funnelData = ref([])

const stepNameMap = {
  'page_view': '浏览页面',
  'click': '点击商品',
  'add_to_cart': '加入购物车',
  'checkout': '提交订单',
  'purchase': '完成支付'
}

const colorClasses = ['', 'blue', 'green', 'orange', 'purple']

const funnelSteps = computed(() => {
  const latestData = [...funnelData.value].sort((a, b) => new Date(b.stat_date) - new Date(a.stat_date))
  const latestDate = latestData[0]?.stat_date
  const steps = latestData.filter(d => d.stat_date === latestDate).sort((a, b) => a.step_order - b.step_order)
  
  return steps.map((step, index) => ({
    ...step,
    step_name_cn: stepNameMap[step.step_name] || step.step_name,
    colorClass: colorClasses[index] || ''
  }))
})

const formatNumber = (num) => {
  if (!num) return '0'
  if (num >= 10000) {
    return (num / 10000).toFixed(1) + '万'
  }
  return num.toLocaleString()
}

const funnelChartOption = computed(() => {
  const steps = funnelSteps.value
  
  return {
    tooltip: {
      trigger: 'item',
      formatter: function(params) {
        return `${params.name}<br/>用户数: ${params.value.toLocaleString()}<br/>转化率: ${params.data.conversion_rate}%`
      }
    },
    series: [{
      name: '转化漏斗',
      type: 'funnel',
      left: '10%',
      width: '80%',
      label: {
        show: true,
        position: 'inside',
        formatter: '{b}\n{c}',
        color: '#fff',
        fontSize: 13
      },
      itemStyle: {
        borderColor: '#fff',
        borderWidth: 2
      },
      emphasis: {
        label: {
          fontSize: 16
        }
      },
      data: steps.map((step, index) => ({
        value: step.user_count,
        name: step.step_name_cn,
        conversion_rate: step.conversion_rate,
        itemStyle: {
          color: ['#667eea', '#4facfe', '#43e97b', '#fa709a', '#a18cd1'][index]
        }
      }))
    }]
  }
})

const dropOffChartOption = computed(() => {
  const steps = funnelSteps.value.slice(1)
  
  return {
    tooltip: {
      trigger: 'axis',
      formatter: '{b}<br/>流失率: {c}%'
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '3%',
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: steps.map(s => s.step_name_cn),
      axisLine: { lineStyle: { color: '#e5e7eb' } }
    },
    yAxis: {
      type: 'value',
      name: '流失率(%)',
      splitLine: { lineStyle: { color: '#f0f0f0' } }
    },
    series: [{
      type: 'bar',
      data: steps.map((s, index) => ({
        value: s.drop_off_rate,
        itemStyle: {
          color: ['#fa709a', '#f56c6c', '#e6a23c', '#909399'][index],
          borderRadius: [4, 4, 0, 0]
        }
      })),
      label: {
        show: true,
        position: 'top',
        formatter: '{c}%'
      }
    }]
  }
})

const trendChartOption = computed(() => {
  const data = funnelData.value || []
  const dates = [...new Set(data.map(d => d.stat_date))].sort().slice(-14)
  const stepNames = ['page_view', 'click', 'add_to_cart', 'checkout', 'purchase']
  const stepColors = ['#667eea', '#4facfe', '#43e97b', '#fa709a', '#a18cd1']
  
  const series = stepNames.map((stepName, index) => {
    const stepData = dates.map(date => {
      const found = data.find(d => d.stat_date === date && d.step_name === stepName)
      return found ? found.user_count : 0
    })
    
    return {
      name: stepNameMap[stepName],
      type: 'line',
      smooth: true,
      data: stepData,
      lineStyle: { width: 2, color: stepColors[index] },
      itemStyle: { color: stepColors[index] }
    }
  })

  return {
    tooltip: {
      trigger: 'axis'
    },
    legend: {
      data: stepNames.map(s => stepNameMap[s])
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
    series
  }
})

const loadData = async () => {
  try {
    const params = { funnel_name: funnelName.value }
    if (dateRange.value && dateRange.value.length === 2) {
      params.start_date = dateRange.value[0]
      params.end_date = dateRange.value[1]
    }
    
    const data = await api.getFunnel(params)
    funnelData.value = data || []
  } catch (error) {
    console.error('Load funnel data failed:', error)
    loadMockData()
  }
}

const loadMockData = () => {
  const today = new Date()
  const data = []
  
  for (let i = 13; i >= 0; i--) {
    const date = new Date(today)
    date.setDate(date.getDate() - i)
    const dateStr = date.toISOString().split('T')[0]
    
    const base = Math.floor(Math.random() * 10000) + 45000
    const steps = [
      { step_name: 'page_view', step_order: 1, user_count: base },
      { step_name: 'click', step_order: 2, user_count: Math.floor(base * 0.5) },
      { step_name: 'add_to_cart', step_order: 3, user_count: Math.floor(base * 0.25) },
      { step_name: 'checkout', step_order: 4, user_count: Math.floor(base * 0.1) },
      { step_name: 'purchase', step_order: 5, user_count: Math.floor(base * 0.06) }
    ]
    
    steps.forEach((step, index) => {
      data.push({
        stat_date: dateStr,
        funnel_name: 'purchase_funnel',
        step_name: step.step_name,
        step_order: step.step_order,
        user_count: step.user_count,
        conversion_rate: ((step.user_count / base) * 100).toFixed(2),
        drop_off_rate: index === 0 ? 0 : (100 - (step.user_count / steps[index - 1].user_count) * 100).toFixed(2)
      })
    })
  }
  
  funnelData.value = data
}

onMounted(() => {
  loadData()
})
</script>
