<template>
  <Layout @refresh="loadData">
    <div class="retention-page">
      <div class="card">
        <div class="card-header">
          <span class="card-title">留存率分析</span>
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
              <div class="stat-value">{{ avgRetention.day1 }}%</div>
              <div class="stat-label">平均次日留存</div>
            </div>
          </el-col>
          <el-col :span="8">
            <div class="stat-card blue">
              <div class="stat-value">{{ avgRetention.day7 }}%</div>
              <div class="stat-label">平均7日留存</div>
            </div>
          </el-col>
          <el-col :span="8">
            <div class="stat-card green">
              <div class="stat-value">{{ avgRetention.day30 }}%</div>
              <div class="stat-label">平均30日留存</div>
            </div>
          </el-col>
        </el-row>

        <el-row :gutter="20">
          <el-col :span="16">
            <div class="card">
              <div class="card-header">
                <span class="card-title">留存率趋势</span>
              </div>
              <Chart :option="retentionChartOption" height="400px" />
            </div>
          </el-col>
          <el-col :span="8">
            <div class="card">
              <div class="card-header">
                <span class="card-title">留存分布</span>
              </div>
              <Chart :option="retentionPieOption" height="400px" />
            </div>
          </el-col>
        </el-row>

        <el-row :gutter="20" class="mt-20">
          <el-col :span="24">
            <div class="card">
              <div class="card-header">
                <span class="card-title">留存率明细</span>
              </div>
              <el-table :data="tableData" border stripe>
                <el-table-column prop="cohort_date" label="Cohort日期" width="120" />
                <el-table-column prop="stat_date" label="统计日期" width="120" />
                <el-table-column prop="cohort_size" label="Cohort规模" sortable />
                <el-table-column prop="day_1_retention" label="次日留存(%)" sortable />
                <el-table-column prop="day_3_retention" label="3日留存(%)" sortable />
                <el-table-column prop="day_7_retention" label="7日留存(%)" sortable />
                <el-table-column prop="day_14_retention" label="14日留存(%)" sortable />
                <el-table-column prop="day_30_retention" label="30日留存(%)" sortable />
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

const dateRange = ref([])
const retentionData = ref([])

const avgRetention = reactive({
  day1: 0,
  day7: 0,
  day30: 0
})

const tableData = computed(() => retentionData.value)

const retentionChartOption = computed(() => {
  const data = retentionData.value || []
  const uniqueCohorts = [...new Set(data.map(d => d.cohort_date))].sort().slice(-10)
  const filteredData = data.filter(d => uniqueCohorts.includes(d.cohort_date))
  
  const days = [1, 3, 7, 14, 30]
  const series = uniqueCohorts.map((cohort, index) => {
    const cohortData = filteredData.filter(d => d.cohort_date === cohort)
    return {
      name: cohort,
      type: 'line',
      smooth: true,
      data: days.map(day => {
        const found = cohortData.find(d => d[`day_${day}_retention`] !== undefined)
        return found ? found[`day_${day}_retention`] : null
      })
    }
  })

  return {
    tooltip: {
      trigger: 'axis'
    },
    legend: {
      data: uniqueCohorts,
      type: 'scroll'
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '3%',
      containLabel: true
    },
    xAxis: {
      type: 'category',
      name: '天数',
      data: ['第1天', '第3天', '第7天', '第14天', '第30天']
    },
    yAxis: {
      type: 'value',
      name: '留存率(%)'
    },
    series
  }
})

const retentionPieOption = computed(() => {
  const data = retentionData.value || []
  const latestData = data.sort((a, b) => new Date(b.stat_date) - new Date(a.stat_date))[0]
  
  if (!latestData) return {}
  
  return {
    tooltip: {
      trigger: 'item',
      formatter: '{b}: {c}%'
    },
    legend: {
      orient: 'vertical',
      right: '5%',
      top: 'center'
    },
    series: [{
      type: 'pie',
      radius: ['40%', '70%'],
      center: ['35%', '50%'],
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
      data: [
        { value: parseFloat(latestData.day_1_retention), name: '次日留存' },
        { value: parseFloat(latestData.day_3_retention), name: '3日留存' },
        { value: parseFloat(latestData.day_7_retention), name: '7日留存' },
        { value: parseFloat(latestData.day_14_retention), name: '14日留存' },
        { value: parseFloat(latestData.day_30_retention), name: '30日留存' }
      ],
      color: ['#667eea', '#4facfe', '#43e97b', '#fa709a', '#fec89a']
    }]
  }
})

const loadData = async () => {
  try {
    const params = {}
    if (dateRange.value && dateRange.value.length === 2) {
      params.start_date = dateRange.value[0]
      params.end_date = dateRange.value[1]
    }
    
    const data = await api.getRetention(params)
    retentionData.value = data || []
    
    if (data.length > 0) {
      avgRetention.day1 = (data.reduce((sum, d) => sum + parseFloat(d.day_1_retention || 0), 0) / data.length).toFixed(1)
      avgRetention.day7 = (data.reduce((sum, d) => sum + parseFloat(d.day_7_retention || 0), 0) / data.length).toFixed(1)
      avgRetention.day30 = (data.reduce((sum, d) => sum + parseFloat(d.day_30_retention || 0), 0) / data.length).toFixed(1)
    }
  } catch (error) {
    console.error('Load retention data failed:', error)
    loadMockData()
  }
}

const loadMockData = () => {
  const today = new Date()
  const data = []
  
  for (let i = 29; i >= 0; i--) {
    const cohortDate = new Date(today)
    cohortDate.setDate(cohortDate.getDate() - i)
    
    for (let j = i; j >= 0; j--) {
      const statDate = new Date(cohortDate)
      statDate.setDate(statDate.getDate() + j)
      
      const day1Retention = Math.random() * 20 + 30
      const day3Retention = day1Retention * 0.6
      const day7Retention = day1Retention * 0.35
      const day14Retention = day1Retention * 0.2
      const day30Retention = day1Retention * 0.1
      
      data.push({
        cohort_date: cohortDate.toISOString().split('T')[0],
        stat_date: statDate.toISOString().split('T')[0],
        cohort_size: Math.floor(Math.random() * 500) + 200,
        day_1_retention: day1Retention.toFixed(2),
        day_3_retention: day3Retention.toFixed(2),
        day_7_retention: day7Retention.toFixed(2),
        day_14_retention: day14Retention.toFixed(2),
        day_30_retention: day30Retention.toFixed(2)
      })
    }
  }
  
  retentionData.value = data
  
  avgRetention.day1 = (data.reduce((sum, d) => sum + parseFloat(d.day_1_retention), 0) / data.length).toFixed(1)
  avgRetention.day7 = (data.reduce((sum, d) => sum + parseFloat(d.day_7_retention), 0) / data.length).toFixed(1)
  avgRetention.day30 = (data.reduce((sum, d) => sum + parseFloat(d.day_30_retention), 0) / data.length).toFixed(1)
}

onMounted(() => {
  loadData()
})
</script>
