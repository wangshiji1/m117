<template>
  <Layout @refresh="loadData">
    <div class="segment-page">
      <div class="page-header">
        <h2>用户分群</h2>
        <p class="subtitle">基于 RFM 模型、活跃度和行为偏好自动划分用户群体</p>
      </div>

      <div class="control-bar">
        <el-radio-group v-model="segmentType" @change="handleTypeChange">
          <el-radio-button value="rfm">RFM 分群</el-radio-button>
          <el-radio-button value="activity">活跃度分群</el-radio-button>
          <el-radio-button value="behavior">行为偏好分群</el-radio-button>
        </el-radio-group>
      </div>

      <el-row :gutter="16" class="summary-cards">
        <el-col :span="6" v-for="item in summaryData" :key="item.segment_name">
          <el-card 
            class="segment-card" 
            :class="{ active: selectedSegment === item.segment_name }"
            @click="selectSegment(item.segment_name)"
            shadow="hover"
          >
            <div class="card-label">{{ item.label || item.segment_name }}</div>
            <div class="card-value">{{ formatNumber(item.user_count) }}</div>
            <div class="card-meta">
              <span v-if="segmentType === 'rfm'">
                R:{{ item.avg_recency }} F:{{ item.avg_frequency }} M:{{ item.avg_monetary }}
              </span>
              <span v-else-if="segmentType === 'activity'">
                活跃率: {{ item.retention_rate }}%
              </span>
              <span v-else>
                购买率: {{ item.purchase_rate }}%
              </span>
            </div>
            <div class="card-bar">
              <div class="bar-fill" :style="{ width: getBarWidth(item.user_count) + '%', background: getSegmentColor(item.segment_name) }"></div>
            </div>
          </el-card>
        </el-col>
      </el-row>

      <el-row :gutter="16" style="margin-top: 16px">
        <el-col :span="12">
          <el-card>
            <template #header>
              <span>分群分布</span>
            </template>
            <Chart :option="pieChartOption" height="350px" :loading="loading" />
          </el-card>
        </el-col>
        <el-col :span="12">
          <el-card>
            <template #header>
              <span>分群指标对比</span>
            </template>
            <Chart :option="radarChartOption" height="350px" :loading="loading" />
          </el-card>
        </el-col>
      </el-row>

      <el-card style="margin-top: 16px">
        <template #header>
          <div class="table-header">
            <span>用户明细 ({{ selectedSegment ? labels[selectedSegment] || selectedSegment : '全部分群' }})</span>
            <el-input
              v-model="searchUserId"
              placeholder="搜索用户ID"
              style="width: 200px"
              clearable
              @clear="loadUsers"
              @keyup.enter="loadUsers"
            >
              <template #prefix>
                <el-icon><Search /></el-icon>
              </template>
            </el-input>
          </div>
        </template>
        <el-table :data="userData" stripe v-loading="loading" style="width: 100%">
          <el-table-column prop="user_id" label="用户ID" width="140" />
          <el-table-column prop="segment_name" label="分群" width="140">
            <template #default="{ row }">
              <el-tag :color="getSegmentColor(row.segment_name)" effect="dark" size="small">
                {{ labels[row.segment_name] || row.segment_name }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="activity_level" label="活跃等级" width="100">
            <template #default="{ row }">
              <el-tag 
                :type="row.activity_level === 'high' ? 'danger' : row.activity_level === 'medium' ? 'warning' : 'info'"
                size="small"
              >
                {{ row.activity_level === 'high' ? '高' : row.activity_level === 'medium' ? '中' : '低' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="recency_score" label="R评分" width="80" v-if="segmentType === 'rfm'" />
          <el-table-column prop="frequency_score" label="F评分" width="80" v-if="segmentType === 'rfm'" />
          <el-table-column prop="monetary_score" label="M评分" width="80" v-if="segmentType === 'rfm'" />
          <el-table-column prop="total_events" label="总事件数" width="100" />
          <el-table-column prop="total_duration" label="总时长" width="100">
            <template #default="{ row }">
              {{ formatDuration(row.total_duration) }}
            </template>
          </el-table-column>
          <el-table-column prop="total_purchases" label="购买次数" width="100" />
          <el-table-column prop="active_days" label="活跃天数" width="100" />
          <el-table-column prop="last_active_date" label="最后活跃" width="120" />
        </el-table>
        <div class="pagination-wrapper">
          <el-pagination
            v-model:current-page="currentPage"
            v-model:page-size="pageSize"
            :total="totalUsers"
            :page-sizes="[20, 50, 100]"
            layout="total, sizes, prev, pager, next"
            @size-change="loadUsers"
            @current-change="loadUsers"
          />
        </div>
      </el-card>
    </div>
  </Layout>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import Layout from '@/components/Layout.vue'
import Chart from '@/components/Chart.vue'
import { api } from '@/api'
import { Search } from '@element-plus/icons-vue'

const segmentType = ref('rfm')
const loading = ref(false)
const summaryData = ref([])
const userData = ref([])
const labels = ref({})
const selectedSegment = ref('')
const searchUserId = ref('')
const currentPage = ref(1)
const pageSize = ref(20)
const totalUsers = ref(0)

const segmentColors = {
  champion: '#e6a23c',
  loyal: '#f56c6c',
  potential: '#409eff',
  new_user: '#67c23a',
  at_risk: '#e6a23c',
  hibernating: '#909399',
  lost: '#c0c4cc',
  super_active: '#e6a23c',
  high_active: '#f56c6c',
  medium_active: '#409eff',
  low_active: '#909399',
  inactive: '#c0c4cc',
  browser: '#409eff',
  shopper: '#f56c6c',
  social: '#e6a23c',
  mixed: '#909399'
}

const getSegmentColor = (name) => segmentColors[name] || '#409eff'

const formatNumber = (num) => {
  if (!num) return '0'
  return Number(num).toLocaleString()
}

const formatDuration = (seconds) => {
  if (!seconds) return '0分钟'
  const hours = Math.floor(seconds / 3600)
  const mins = Math.floor((seconds % 3600) / 60)
  if (hours > 0) return `${hours}小时${mins}分钟`
  return `${mins}分钟`
}

const getBarWidth = (count) => {
  const maxCount = Math.max(...summaryData.value.map(s => s.user_count || 0), 1)
  return ((count || 0) / maxCount) * 100
}

const selectSegment = (name) => {
  selectedSegment.value = selectedSegment.value === name ? '' : name
  currentPage.value = 1
  loadUsers()
}

const pieChartOption = computed(() => {
  const data = summaryData.value.map(item => ({
    name: item.label || item.segment_name,
    value: item.user_count || 0,
    itemStyle: { color: getSegmentColor(item.segment_name) }
  }))

  return {
    tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
    legend: { orient: 'vertical', right: 10, top: 'center' },
    series: [{
      type: 'pie',
      radius: ['40%', '70%'],
      center: ['40%', '50%'],
      avoidLabelOverlap: true,
      itemStyle: { borderRadius: 6, borderColor: '#fff', borderWidth: 2 },
      label: { show: true, formatter: '{b}\n{d}%' },
      data
    }]
  }
})

const radarChartOption = computed(() => {
  const indicator = [
    { name: '用户量', max: 100 },
    { name: '平均活跃', max: 100 },
    { name: '购买率', max: 100 },
    { name: '留存率', max: 100 },
    { name: '平均事件', max: 100 }
  ]

  const maxValues = {
    user_count: Math.max(...summaryData.value.map(s => s.user_count || 0), 1),
    avg_events: Math.max(...summaryData.value.map(s => s.avg_events || 0), 1),
    purchase_rate: 100,
    retention_rate: 100,
    avg_duration: Math.max(...summaryData.value.map(s => s.avg_duration || 0), 1)
  }

  const seriesData = summaryData.value.map(item => ({
    value: [
      ((item.user_count || 0) / maxValues.user_count * 100).toFixed(1),
      ((item.avg_events || 0) / maxValues.avg_events * 100).toFixed(1),
      (item.purchase_rate || 0).toFixed(1),
      (item.retention_rate || 0).toFixed(1),
      ((item.avg_duration || 0) / maxValues.avg_duration * 100).toFixed(1)
    ],
    name: item.label || item.segment_name,
    lineStyle: { color: getSegmentColor(item.segment_name) },
    areaStyle: { color: getSegmentColor(item.segment_name), opacity: 0.15 },
    itemStyle: { color: getSegmentColor(item.segment_name) }
  }))

  return {
    tooltip: {},
    legend: { data: summaryData.value.map(s => s.label || s.segment_name), bottom: 0 },
    radar: {
      indicator,
      shape: 'circle',
      splitNumber: 4,
      axisName: { color: '#666', fontSize: 12 }
    },
    series: [{ type: 'radar', data: seriesData }]
  }
})

const loadData = async () => {
  loading.value = true
  try {
    const res = await api.getSegments({ segment_type: segmentType.value })
    if (res) {
      summaryData.value = res.summary || []
      labels.value = res.labels || {}
      selectedSegment.value = ''
      currentPage.value = 1
      loadUsers()
    }
  } catch (e) {
    console.error('Failed to load segments:', e)
  } finally {
    loading.value = false
  }
}

const loadUsers = async () => {
  try {
    const params = {
      segment_type: segmentType.value,
      page: currentPage.value,
      page_size: pageSize.value
    }
    if (selectedSegment.value) {
      params.segment_name = selectedSegment.value
    }
    const res = await api.getSegments(params)
    if (res) {
      userData.value = res.users?.data || []
      totalUsers.value = res.users?.pagination?.total || 0
    }
  } catch (e) {
    console.error('Failed to load users:', e)
  }
}

const handleTypeChange = () => {
  loadData()
}

onMounted(() => {
  loadData()
})
</script>

<style scoped lang="scss">
.segment-page {
  min-height: 100%;
}

.page-header {
  margin-bottom: 20px;

  h2 {
    margin: 0 0 4px 0;
    font-size: 22px;
    color: #303133;
  }

  .subtitle {
    margin: 0;
    color: #909399;
    font-size: 14px;
  }
}

.control-bar {
  margin-bottom: 16px;
}

.summary-cards {
  .segment-card {
    cursor: pointer;
    transition: all 0.3s ease;
    border: 2px solid transparent;

    &:hover {
      transform: translateY(-2px);
    }

    &.active {
      border-color: #409eff;
      box-shadow: 0 4px 12px rgba(64, 158, 255, 0.2);
    }

    .card-label {
      font-size: 14px;
      color: #606266;
      margin-bottom: 8px;
    }

    .card-value {
      font-size: 28px;
      font-weight: 700;
      color: #303133;
      margin-bottom: 6px;
    }

    .card-meta {
      font-size: 12px;
      color: #909399;
      margin-bottom: 10px;
    }

    .card-bar {
      height: 4px;
      background: #f0f0f0;
      border-radius: 2px;
      overflow: hidden;

      .bar-fill {
        height: 100%;
        border-radius: 2px;
        transition: width 0.5s ease;
      }
    }
  }
}

.table-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.pagination-wrapper {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}
</style>
