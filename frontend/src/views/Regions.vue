<template>
  <Layout @refresh="loadData">
    <div class="regions-page">
      <div class="card">
        <div class="card-header">
          <span class="card-title">地域分析</span>
          <div class="filter-bar">
            <el-select v-model="selectedCountry" placeholder="选择国家" size="small" clearable style="width: 150px; margin-right: 10px">
              <el-option v-for="country in countries" :key="country" :label="country" :value="country" />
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
          <el-col :span="12">
            <div class="card">
              <div class="card-header">
                <span class="card-title">TOP 10 城市 - PV</span>
              </div>
              <Chart :option="topCitiesPvOption" height="400px" />
            </div>
          </el-col>
          <el-col :span="12">
            <div class="card">
              <div class="card-header">
                <span class="card-title">TOP 10 城市 - UV</span>
              </div>
              <Chart :option="topCitiesUvOption" height="400px" />
            </div>
          </el-col>
        </el-row>

        <el-row :gutter="20" class="mt-20">
          <el-col :span="12">
            <div class="card">
              <div class="card-header">
                <span class="card-title">国家分布</span>
              </div>
              <Chart :option="countryPieOption" height="350px" />
            </div>
          </el-col>
          <el-col :span="12">
            <div class="card">
              <div class="card-header">
                <span class="card-title">省份分布</span>
              </div>
              <Chart :option="provinceBarOption" height="350px" />
            </div>
          </el-col>
        </el-row>

        <el-row :gutter="20" class="mt-20">
          <el-col :span="24">
            <div class="card">
              <div class="card-header">
                <span class="card-title">地域明细</span>
              </div>
              <el-table :data="tableData" border stripe>
                <el-table-column prop="stat_date" label="日期" width="120" />
                <el-table-column prop="country" label="国家" width="100" />
                <el-table-column prop="province" label="省份" width="120" />
                <el-table-column prop="city" label="城市" width="120" />
                <el-table-column prop="pv" label="PV" sortable />
                <el-table-column prop="uv" label="UV" sortable />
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
const selectedCountry = ref('')
const regionData = ref([])

const countries = computed(() => {
  return [...new Set(regionData.value.map(d => d.country))]
})

const tableData = computed(() => regionData.value)

const latestData = computed(() => {
  let data = regionData.value || []
  if (selectedCountry.value) {
    data = data.filter(d => d.country === selectedCountry.value)
  }
  const dates = [...new Set(data.map(d => d.stat_date))].sort()
  const latest = dates[dates.length - 1]
  return data.filter(d => d.stat_date === latest)
})

const topCitiesPvOption = computed(() => {
  const data = [...latestData.value].sort((a, b) => b.pv - a.pv).slice(0, 10)
  
  return {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' }
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '3%',
      containLabel: true
    },
    xAxis: {
      type: 'value'
    },
    yAxis: {
      type: 'category',
      data: data.map(d => d.city).reverse()
    },
    series: [{
      type: 'bar',
      data: data.map(d => d.pv).reverse(),
      itemStyle: {
        color: {
          type: 'linear',
          x: 0, y: 0, x2: 1, y2: 0,
          colorStops: [
            { offset: 0, color: '#667eea' },
            { offset: 1, color: '#764ba2' }
          ]
        },
        borderRadius: [0, 4, 4, 0]
      },
      label: {
        show: true,
        position: 'right'
      }
    }]
  }
})

const topCitiesUvOption = computed(() => {
  const data = [...latestData.value].sort((a, b) => b.uv - a.uv).slice(0, 10)
  
  return {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' }
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '3%',
      containLabel: true
    },
    xAxis: {
      type: 'value'
    },
    yAxis: {
      type: 'category',
      data: data.map(d => d.city).reverse()
    },
    series: [{
      type: 'bar',
      data: data.map(d => d.uv).reverse(),
      itemStyle: {
        color: {
          type: 'linear',
          x: 0, y: 0, x2: 1, y2: 0,
          colorStops: [
            { offset: 0, color: '#4facfe' },
            { offset: 1, color: '#00f2fe' }
          ]
        },
        borderRadius: [0, 4, 4, 0]
      },
      label: {
        show: true,
        position: 'right'
      }
    }]
  }
})

const countryPieOption = computed(() => {
  const data = latestData.value
  const countrySums = {}
  data.forEach(d => {
    if (!countrySums[d.country]) countrySums[d.country] = 0
    countrySums[d.country] += d.pv
  })
  
  const pieData = Object.entries(countrySums).map(([name, value]) => ({
    name,
    value
  }))

  return {
    tooltip: {
      trigger: 'item',
      formatter: '{b}: {c} ({d}%)'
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
      itemStyle: {
        borderRadius: 8,
        borderColor: '#fff',
        borderWidth: 2
      },
      data: pieData
    }]
  }
})

const provinceBarOption = computed(() => {
  const data = latestData.value
  const provinceSums = {}
  data.forEach(d => {
    if (!provinceSums[d.province]) provinceSums[d.province] = { pv: 0, uv: 0 }
    provinceSums[d.province].pv += d.pv
    provinceSums[d.province].uv += d.uv
  })
  
  const sorted = Object.entries(provinceSums)
    .sort((a, b) => b[1].pv - a[1].pv)
    .slice(0, 10)

  return {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' }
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
      data: sorted.map(d => d[0]),
      axisLabel: { rotate: 45 }
    },
    yAxis: {
      type: 'value'
    },
    series: [
      {
        name: 'PV',
        type: 'bar',
        data: sorted.map(d => d[1].pv),
        itemStyle: {
          color: '#667eea',
          borderRadius: [4, 4, 0, 0]
        }
      },
      {
        name: 'UV',
        type: 'bar',
        data: sorted.map(d => d[1].uv),
        itemStyle: {
          color: '#43e97b',
          borderRadius: [4, 4, 0, 0]
        }
      }
    ]
  }
})

const loadData = async () => {
  try {
    const params = { top: 50 }
    if (dateRange.value && dateRange.value.length === 2) {
      params.start_date = dateRange.value[0]
      params.end_date = dateRange.value[1]
    }
    if (selectedCountry.value) {
      params.country = selectedCountry.value
    }
    
    const data = await api.getRegions(params)
    regionData.value = data || []
  } catch (error) {
    console.error('Load region data failed:', error)
    loadMockData()
  }
}

const loadMockData = () => {
  const today = new Date()
  const data = []
  
  const regions = [
    { country: '中国', province: '北京', city: '北京' },
    { country: '中国', province: '上海', city: '上海' },
    { country: '中国', province: '广东', city: '广州' },
    { country: '中国', province: '广东', city: '深圳' },
    { country: '中国', province: '浙江', city: '杭州' },
    { country: '中国', province: '江苏', city: '南京' },
    { country: '中国', province: '四川', city: '成都' },
    { country: '中国', province: '湖北', city: '武汉' },
    { country: '美国', province: 'California', city: 'Los Angeles' },
    { country: '美国', province: 'California', city: 'San Francisco' },
    { country: '美国', province: 'New York', city: 'New York' },
    { country: '日本', province: '东京都', city: '东京' },
    { country: '日本', province: '大阪府', city: '大阪' },
    { country: '韩国', province: '首尔特别市', city: '首尔' }
  ]
  
  for (let i = 29; i >= 0; i--) {
    const date = new Date(today)
    date.setDate(date.getDate() - i)
    const dateStr = date.toISOString().split('T')[0]
    
    regions.forEach(region => {
      const basePv = region.country === '中国' ? 8000 : 2000
      data.push({
        stat_date: dateStr,
        country: region.country,
        province: region.province,
        city: region.city,
        pv: Math.floor(Math.random() * basePv * 0.5) + basePv,
        uv: Math.floor(Math.random() * basePv * 0.3) + basePv * 0.4
      })
    })
  }
  
  regionData.value = data
}

onMounted(() => {
  loadData()
})
</script>
