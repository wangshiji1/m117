<template>
  <el-container class="layout-container">
    <el-aside width="240px" class="sidebar">
      <div class="logo">
        <el-icon><DataAnalysis /></el-icon>
        <span>数据分析平台</span>
      </div>
      <el-menu
        :default-active="activeMenu"
        router
        background-color="transparent"
        text-color="#333"
        active-text-color="#409eff"
      >
        <el-menu-item index="/dashboard">
          <el-icon><Odometer /></el-icon>
          <span>数据仪表盘</span>
        </el-menu-item>
        <el-menu-item index="/activity">
          <el-icon><TrendCharts /></el-icon>
          <span>活跃度分析</span>
        </el-menu-item>
        <el-menu-item index="/retention">
          <el-icon><Histogram /></el-icon>
          <span>留存率分析</span>
        </el-menu-item>
        <el-menu-item index="/funnel">
          <el-icon><Sort /></el-icon>
          <span>转化漏斗分析</span>
        </el-menu-item>
        <el-menu-item index="/events">
          <el-icon><Calendar /></el-icon>
          <span>事件统计</span>
        </el-menu-item>
        <el-menu-item index="/devices">
          <el-icon><Monitor /></el-icon>
          <span>设备分析</span>
        </el-menu-item>
        <el-menu-item index="/regions">
          <el-icon><Location /></el-icon>
          <span>地域分析</span>
        </el-menu-item>
        <el-menu-item index="/segments">
          <el-icon><UserFilled /></el-icon>
          <span>用户分群</span>
        </el-menu-item>
        <el-menu-item index="/realtime">
          <el-icon><AlarmClock /></el-icon>
          <span>实时看板</span>
        </el-menu-item>
        <el-menu-item index="/export">
          <el-icon><Download /></el-icon>
          <span>报表导出</span>
        </el-menu-item>
      </el-menu>
    </el-aside>
    <el-container>
      <el-header class="header">
        <div class="header-left">
          <el-breadcrumb separator="/">
            <el-breadcrumb-item :to="{ path: '/' }">首页</el-breadcrumb-item>
            <el-breadcrumb-item>{{ currentPageTitle }}</el-breadcrumb-item>
          </el-breadcrumb>
        </div>
        <div class="header-right">
          <el-tooltip content="刷新数据" placement="bottom">
            <el-button type="primary" :icon="Refresh" @click="handleRefresh" :loading="loading" circle />
          </el-tooltip>
          <div class="user-info">
            <el-avatar :size="32" icon="UserFilled" />
            <span>管理员</span>
          </div>
        </div>
      </el-header>
      <el-main class="main-content">
        <slot></slot>
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup>
import { ref, computed } from 'vue'
import { useRoute } from 'vue-router'
import { DataAnalysis, Odometer, TrendCharts, Histogram, Sort, Calendar, Monitor, Location, UserFilled, AlarmClock, Download, Refresh } from '@element-plus/icons-vue'

const route = useRoute()
const loading = ref(false)

const activeMenu = computed(() => route.path)
const currentPageTitle = computed(() => route.meta.title || '首页')

const emit = defineEmits(['refresh'])

const handleRefresh = () => {
  loading.value = true
  emit('refresh')
  setTimeout(() => {
    loading.value = false
  }, 1000)
}
</script>

<style scoped lang="scss">
.layout-container {
  height: 100%;
}

.sidebar {
  background: #fff;
  border-right: 1px solid #e5e7eb;
  display: flex;
  flex-direction: column;
}

.logo {
  height: 60px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  font-size: 18px;
  font-weight: 600;
  color: #409eff;
  border-bottom: 1px solid #f0f0f0;

  .el-icon {
    font-size: 24px;
  }
}

:deep(.el-menu) {
  border-right: none;
  flex: 1;
}

:deep(.el-menu-item) {
  height: 50px;
  line-height: 50px;
  margin: 4px 8px;
  border-radius: 6px;
}

:deep(.el-menu-item:hover) {
  background-color: #f0f7ff;
}

:deep(.el-menu-item.is-active) {
  background-color: #ecf5ff;
}

.header {
  background: #fff;
  border-bottom: 1px solid #e5e7eb;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 20px;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 16px;
}

.user-info {
  display: flex;
  align-items: center;
  gap: 8px;
  color: #666;
}

.main-content {
  background: #f0f2f5;
  padding: 20px;
  overflow-y: auto;
}
</style>
