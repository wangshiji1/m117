<template>
  <Layout @refresh="loadDashboard">
    <div class="realtime-page">
      <div class="page-header">
        <h2>实时指标看板</h2>
        <div class="live-indicator">
          <span class="pulse-dot"></span>
          <span>实时监控中</span>
          <el-switch v-model="autoRefresh" active-text="自动刷新" inactive-text="" style="margin-left: 12px" />
        </div>
      </div>

      <el-row :gutter="16" class="stat-cards">
        <el-col :span="6">
          <el-card class="stat-card online-card">
            <div class="stat-icon">
              <el-icon :size="28"><User /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-label">在线用户</div>
              <div class="stat-value">{{ dashboard.summary?.online_users || 0 }}</div>
              <div class="stat-sub">峰值: {{ dashboard.summary?.peak_online || 0 }}</div>
            </div>
          </el-card>
        </el-col>
        <el-col :span="6">
          <el-card class="stat-card event-card">
            <div class="stat-icon">
              <el-icon :size="28"><Timer /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-label">每分钟事件</div>
              <div class="stat-value">{{ dashboard.summary?.events_per_min || 0 }}</div>
              <div class="stat-sub">近1分钟</div>
            </div>
          </el-card>
        </el-col>
        <el-col :span="6">
          <el-card class="stat-card duration-card">
            <div class="stat-icon">
              <el-icon :size="28"><Clock /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-label">平均时长</div>
              <div class="stat-value">{{ dashboard.summary?.avg_duration || 0 }}<span class="unit">s</span></div>
              <div class="stat-sub">平均停留</div>
            </div>
          </el-card>
        </el-col>
        <el-col :span="6">
          <el-card class="stat-card total-card">
            <div class="stat-icon">
              <el-icon :size="28"><DataLine /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-label">事件类型</div>
              <div class="stat-value">{{ Object.keys(dashboard.event_breakdown || {}).length }}</div>
              <div class="stat-sub">近5分钟活跃</div>
            </div>
          </el-card>
        </el-col>
      </el-row>

      <el-row :gutter="16" style="margin-top: 16px">
        <el-col :span="16">
          <el-card>
            <template #header>
              <div class="chart-header">
                <span>在线用户趋势</span>
                <el-radio-group v-model="trendMinutes" size="small" @change="loadDashboard">
                  <el-radio-button :value="15">15分钟</el-radio-button>
                  <el-radio-button :value="30">30分钟</el-radio-button>
                  <el-radio-button :value="60">1小时</el-radio-button>
                </el-radio-group>
              </div>
            </template>
            <Chart :option="onlineTrendOption" height="300px" :loading="loading" />
          </el-card>
        </el-col>
        <el-col :span="8">
          <el-card>
            <template #header>
              <span>事件分布</span>
            </template>
            <Chart :option="eventPieOption" height="300px" :loading="loading" />
          </el-card>
        </el-col>
      </el-row>

      <el-row :gutter="16" style="margin-top: 16px">
        <el-col :span="12">
          <el-card>
            <template #header>
              <span>事件量趋势</span>
            </template>
            <Chart :option="eventTrendOption" height="280px" :loading="loading" />
          </el-card>
        </el-col>
        <el-col :span="12">
          <el-card>
            <template #header>
              <span>设备分布</span>
            </template>
            <Chart :option="deviceOption" height="280px" :loading="loading" />
          </el-card>
        </el-col>
      </el-row>

      <el-row :gutter="16" style="margin-top: 16px">
        <el-col :span="12">
          <el-card>
            <template #header>
              <span>实时事件流</span>
            </template>
            <div class="event-stream">
              <div 
                v-for="(event, index) in eventStream" 
                :key="index" 
                class="stream-item"
                :class="'event-' + event.event_type"
              >
                <span class="event-type-badge">{{ event.event_type }}</span>
                <span class="event-count">{{ event.event_count }} 次</span>
                <span class="event-users">{{ event.unique_users }} 人</span>
              </div>
              <el-empty v-if="eventStream.length === 0" description="暂无实时事件" />
            </div>
          </el-card>
        </el-col>
        <el-col :span="12">
          <el-card>
            <template #header>
              <span>活跃用户 TOP 10</span>
            </template>
            <el-table :data="dashboard.top_users || []" stripe size="small" style="width: 100%">
              <el-table-column type="index" label="#" width="50" />
              <el-table-column prop="user_id" label="用户ID" width="140" />
              <el-table-column prop="event_count" label="事件数" width="100">
                <template #default="{ row }">
                  <span class="num-highlight">{{ row.event_count }}</span>
                </template>
              </el-table-column>
              <el-table-column prop="total_duration" label="总时长" width="100">
                <template #default="{ row }">
                  {{ row.total_duration ? Math.round(row.total_duration / 60) + '分钟' : '-' }}
                </template>
              </el-table-column>
            </el-table>
          </el-card>
        </el-col>
      </el-row>
    </div>
  </Layout>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
import Layout from '@/components/Layout.vue'
import Chart from '@/components/Chart.vue'
import { api } from '@/api'
import { User, Timer, Clock, DataLine } from '@element-plus/icons-vue'

const loading = ref(false)
const autoRefresh = ref(true)
const trendMinutes = ref(30)
const refreshTimer = ref(null)
const eventStream = ref([])

const dashboard = ref({
  summary: { online_users: 0, events_per_min: 0, avg_duration: 0 },
  online_trend: [],
  event_trend: [],
  duration_trend: [],
  event_breakdown: {},
  device_breakdown: {},
  recent_events: [],
  top_users: []
})

const onlineTrendOption = computed(() => {
  const trend = dashboard.value.online_trend || []
  const xData = trend.map(item => {
    const d = item.window_end
    return d ? d.substring(11, 16) : ''
  }).reverse()
  const yData = trend.map(item => Number(item.metric_value) || 0).reverse()

  return {
    tooltip: { trigger: 'axis', formatter: '{b}<br/>在线用户: {c}' },
    grid: { left: 50, right: 20, top: 20, bottom: 30 },
    xAxis: { type: 'category', data: xData, axisLabel: { fontSize: 11 } },
    yAxis: { type: 'value', axisLabel: { fontSize: 11 }, splitLine: { lineStyle: { type: 'dashed' } } },
    series: [{
      type: 'line',
      data: yData,
      smooth: true,
      symbol: 'none',
      lineStyle: { width: 2, color: '#409eff' },
      areaStyle: {
        color: {
          type: 'linear', x: 0, y: 0, x2: 0, y2: 1,
          colorStops: [
            { offset: 0, color: 'rgba(64,158,255,0.3)' },
            { offset: 1, color: 'rgba(64,158,255,0.02)' }
          ]
        }
      }
    }]
  }
})

const eventPieOption = computed(() => {
  const breakdown = dashboard.value.event_breakdown || {}
  const data = Object.entries(breakdown).map(([name, value]) => ({ name, value }))
  const colors = ['#409eff', '#67c23a', '#e6a23c', '#f56c6c', '#909399', '#9b59b6', '#1abc9c', '#e74c3c', '#3498db']

  return {
    tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
    series: [{
      type: 'pie',
      radius: ['35%', '65%'],
      center: ['50%', '50%'],
      data,
      itemStyle: { borderRadius: 4, borderColor: '#fff', borderWidth: 2 },
      label: { show: true, fontSize: 11, formatter: '{b}\n{d}%' },
      color: colors
    }]
  }
})

const eventTrendOption = computed(() => {
  const trend = dashboard.value.event_trend || []
  const xData = trend.map(item => {
    const d = item.window_end
    return d ? d.substring(11, 16) : ''
  }).reverse()
  const yData = trend.map(item => Number(item.metric_value) || 0).reverse()

  return {
    tooltip: { trigger: 'axis' },
    grid: { left: 50, right: 20, top: 20, bottom: 30 },
    xAxis: { type: 'category', data: xData, axisLabel: { fontSize: 11 } },
    yAxis: { type: 'value', axisLabel: { fontSize: 11 }, splitLine: { lineStyle: { type: 'dashed' } } },
    series: [{
      type: 'bar',
      data: yData,
      itemStyle: {
        color: {
          type: 'linear', x: 0, y: 0, x2: 0, y2: 1,
          colorStops: [
            { offset: 0, color: '#67c23a' },
            { offset: 1, color: 'rgba(103,194,58,0.3)' }
          ]
        },
        borderRadius: [4, 4, 0, 0]
      }
    }]
  }
})

const deviceOption = computed(() => {
  const breakdown = dashboard.value.device_breakdown || {}
  const data = Object.entries(breakdown).map(([name, value]) => ({ name, value }))
  const deviceColors = { mobile: '#409eff', desktop: '#67c23a', tablet: '#e6a23c' }

  return {
    tooltip: { trigger: 'item', formatter: '{b}: {c} 人 ({d}%)' },
    series: [{
      type: 'pie',
      radius: '65%',
      center: ['50%', '50%'],
      data: data.map(d => ({ ...d, itemStyle: { color: deviceColors[d.name] || '#909399' } })),
      label: { show: true, formatter: '{b}: {c}' },
      emphasis: { itemStyle: { shadowBlur: 10, shadowOffsetX: 0, shadowColor: 'rgba(0,0,0,0.3)' } }
    }]
  }
})

const loadDashboard = async () => {
  loading.value = true
  try {
    const res = await api.getRealtimeDashboard({ minutes: trendMinutes.value })
    if (res) {
      dashboard.value = res
      eventStream.value = res.recent_events || []
    }
  } catch (e) {
    console.error('Failed to load realtime dashboard:', e)
  } finally {
    loading.value = false
  }
}

const startAutoRefresh = () => {
  stopAutoRefresh()
  if (autoRefresh.value) {
    refreshTimer.value = setInterval(() => {
      loadDashboard()
    }, 5000)
  }
}

const stopAutoRefresh = () => {
  if (refreshTimer.value) {
    clearInterval(refreshTimer.value)
    refreshTimer.value = null
  }
}

watch(autoRefresh, (val) => {
  if (val) {
    startAutoRefresh()
  } else {
    stopAutoRefresh()
  }
})

onMounted(() => {
  loadDashboard()
  startAutoRefresh()
})

onUnmounted(() => {
  stopAutoRefresh()
})
</script>

<style scoped lang="scss">
.realtime-page {
  min-height: 100%;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;

  h2 {
    margin: 0;
    font-size: 22px;
    color: #303133;
  }
}

.live-indicator {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  color: #67c23a;

  .pulse-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: #67c23a;
    animation: pulse 2s infinite;
  }
}

@keyframes pulse {
  0% { box-shadow: 0 0 0 0 rgba(103, 194, 58, 0.6); }
  70% { box-shadow: 0 0 0 8px rgba(103, 194, 58, 0); }
  100% { box-shadow: 0 0 0 0 rgba(103, 194, 58, 0); }
}

.stat-cards {
  .stat-card {
    display: flex;
    align-items: center;
    padding: 0;

    :deep(.el-card__body) {
      display: flex;
      align-items: center;
      gap: 16px;
      padding: 16px 20px;
      width: 100%;
    }

    .stat-icon {
      width: 52px;
      height: 52px;
      border-radius: 12px;
      display: flex;
      align-items: center;
      justify-content: center;
      flex-shrink: 0;
    }

    &.online-card .stat-icon { background: rgba(64,158,255,0.1); color: #409eff; }
    &.event-card .stat-icon { background: rgba(103,194,58,0.1); color: #67c23a; }
    &.duration-card .stat-icon { background: rgba(230,162,60,0.1); color: #e6a23c; }
    &.total-card .stat-icon { background: rgba(144,147,153,0.1); color: #909399; }

    .stat-info {
      flex: 1;
    }

    .stat-label {
      font-size: 13px;
      color: #909399;
      margin-bottom: 4px;
    }

    .stat-value {
      font-size: 28px;
      font-weight: 700;
      color: #303133;
      line-height: 1.2;

      .unit {
        font-size: 14px;
        font-weight: 400;
        color: #909399;
        margin-left: 2px;
      }
    }

    .stat-sub {
      font-size: 12px;
      color: #c0c4cc;
      margin-top: 2px;
    }
  }
}

.chart-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.event-stream {
  max-height: 300px;
  overflow-y: auto;

  .stream-item {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 8px 12px;
    border-bottom: 1px solid #f5f5f5;
    transition: background 0.2s;

    &:hover { background: #f9f9f9; }
    &:last-child { border-bottom: none; }

    .event-type-badge {
      display: inline-block;
      padding: 2px 8px;
      border-radius: 4px;
      font-size: 12px;
      font-weight: 500;
      min-width: 80px;
      text-align: center;
    }

    &.event-page_view .event-type-badge { background: #ecf5ff; color: #409eff; }
    &.event-click .event-type-badge { background: #f0f9eb; color: #67c23a; }
    &.event-add_to_cart .event-type-badge { background: #fdf6ec; color: #e6a23c; }
    &.event-checkout .event-type-badge { background: #fef0f0; color: #f56c6c; }
    &.event-purchase .event-type-badge { background: #fef0f0; color: #e6a23c; font-weight: 700; }
    &.event-search .event-type-badge { background: #f4f4f5; color: #909399; }
    &.event-share .event-type-badge { background: #f0f9eb; color: #1abc9c; }
    &.event-favorite .event-type-badge { background: #fdf6ec; color: #e6a23c; }
    &.event-comment .event-type-badge { background: #ecf5ff; color: #9b59b6; }
    &.event-login .event-type-badge { background: #f4f4f5; color: #606266; }

    .event-count {
      font-size: 14px;
      font-weight: 600;
      color: #303133;
    }

    .event-users {
      font-size: 12px;
      color: #909399;
    }
  }
}

.num-highlight {
  font-weight: 600;
  color: #409eff;
}
</style>
