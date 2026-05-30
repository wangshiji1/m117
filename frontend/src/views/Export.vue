<template>
  <Layout @refresh="loadData">
    <div class="export-page">
      <div class="card">
        <div class="card-header">
          <span class="card-title">报表导出</span>
        </div>

        <el-form :model="form" label-width="100px" class="mb-20">
          <el-row :gutter="20">
            <el-col :span="12">
              <el-form-item label="数据类型">
                <el-select v-model="form.dataType" placeholder="请选择数据类型" style="width: 100%">
                  <el-option label="活跃度数据" value="activity" />
                  <el-option label="留存率数据" value="retention" />
                  <el-option label="转化漏斗数据" value="funnel" />
                  <el-option label="事件统计数据" value="events" />
                  <el-option label="设备分析数据" value="devices" />
                  <el-option label="地域分析数据" value="regions" />
                </el-select>
              </el-form-item>
            </el-col>
            <el-col :span="12">
              <el-form-item label="时间范围">
                <el-date-picker
                  v-model="form.dateRange"
                  type="daterange"
                  range-separator="至"
                  start-placeholder="开始日期"
                  end-placeholder="结束日期"
                  value-format="YYYY-MM-DD"
                  style="width: 100%"
                />
              </el-form-item>
            </el-col>
          </el-row>

          <el-row :gutter="20">
            <el-col :span="12">
              <el-form-item label="导出格式">
                <el-radio-group v-model="form.format">
                  <el-radio-button value="csv">CSV</el-radio-button>
                  <el-radio-button value="excel">Excel</el-radio-button>
                </el-radio-group>
              </el-form-item>
            </el-col>
            <el-col :span="12">
              <el-form-item>
                <el-button type="primary" :icon="Download" @click="handleExport" :loading="exporting">
                  导出数据
                </el-button>
                <el-button type="success" :icon="Download" @click="handleExportAll" :loading="exportingAll">
                  导出全部(Excel)
                </el-button>
              </el-form-item>
            </el-col>
          </el-row>
        </el-form>

        <el-alert
          title="导出说明"
          type="info"
          :closable="false"
          class="mb-20"
        >
          <p>1. 选择需要导出的数据类型和时间范围</p>
          <p>2. CSV格式适合单表数据导出，Excel格式包含所有分析维度的完整报表</p>
          <p>3. "导出全部"功能会生成包含所有分析数据的多Sheet Excel文件</p>
        </el-alert>

        <div class="card">
          <div class="card-header">
            <span class="card-title">最近导出记录</span>
          </div>
          <el-table :data="exportHistory" border stripe>
            <el-table-column prop="filename" label="文件名" />
            <el-table-column prop="dataType" label="数据类型" width="120">
              <template #default="{ row }">
                <el-tag size="small">{{ dataTypeMap[row.dataType] || row.dataType }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="format" label="格式" width="80">
              <template #default="{ row }">
                <el-tag :type="row.format === 'excel' ? 'success' : 'primary'" size="small">
                  {{ row.format.toUpperCase() }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="dateRange" label="时间范围" width="240" />
            <el-table-column prop="exportTime" label="导出时间" width="180" />
            <el-table-column label="操作" width="100">
              <template #default="{ row }">
                <el-button type="primary" link size="small" @click="downloadFile(row)">
                  下载
                </el-button>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </div>
    </div>
  </Layout>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import Layout from '@/components/Layout.vue'
import { api } from '@/api'
import { Download } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'

const exporting = ref(false)
const exportingAll = ref(false)

const form = reactive({
  dataType: 'activity',
  dateRange: [],
  format: 'csv'
})

const dataTypeMap = {
  'activity': '活跃度',
  'retention': '留存率',
  'funnel': '转化漏斗',
  'events': '事件统计',
  'devices': '设备分析',
  'regions': '地域分析'
}

const exportHistory = ref([])

const loadData = () => {
  const mockHistory = [
    {
      id: 1,
      filename: '活跃度数据_20240115120000.csv',
      dataType: 'activity',
      format: 'csv',
      dateRange: '2024-01-01 至 2024-01-15',
      exportTime: '2024-01-15 12:00:00'
    },
    {
      id: 2,
      filename: '数据分析报表_20240114153000.xlsx',
      dataType: 'all',
      format: 'excel',
      dateRange: '2024-01-01 至 2024-01-14',
      exportTime: '2024-01-14 15:30:00'
    },
    {
      id: 3,
      filename: '留存率数据_20240113100000.csv',
      dataType: 'retention',
      format: 'csv',
      dateRange: '2024-01-01 至 2024-01-13',
      exportTime: '2024-01-13 10:00:00'
    }
  ]
  exportHistory.value = mockHistory
}

const handleExport = async () => {
  if (!form.dataType) {
    ElMessage.warning('请选择数据类型')
    return
  }

  exporting.value = true
  try {
    const params = { type: form.dataType }
    if (form.dateRange && form.dateRange.length === 2) {
      params.start_date = form.dateRange[0]
      params.end_date = form.dateRange[1]
    }

    let response
    let filename
    let mimeType

    if (form.format === 'csv') {
      response = await api.exportCSV(params)
      filename = `${dataTypeMap[form.dataType]}数据_${Date.now()}.csv`
      mimeType = 'text/csv;charset=utf-8'
    } else {
      response = await api.exportExcel(params)
      filename = `数据分析报表_${Date.now()}.xlsx`
      mimeType = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    }

    const blob = new Blob([response.data], { type: mimeType })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = filename
    link.click()
    URL.revokeObjectURL(url)

    addToHistory(filename, form.dataType, form.format, form.dateRange)
    ElMessage.success('导出成功')
  } catch (error) {
    console.error('Export failed:', error)
    ElMessage.error('导出失败，请重试')
  } finally {
    exporting.value = false
  }
}

const handleExportAll = async () => {
  exportingAll.value = true
  try {
    const params = {}
    if (form.dateRange && form.dateRange.length === 2) {
      params.start_date = form.dateRange[0]
      params.end_date = form.dateRange[1]
    }

    const response = await api.exportExcel(params)
    const filename = `数据分析报表_${Date.now()}.xlsx`
    const blob = new Blob([response.data], { 
      type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' 
    })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = filename
    link.click()
    URL.revokeObjectURL(url)

    addToHistory(filename, 'all', 'excel', form.dateRange)
    ElMessage.success('导出成功')
  } catch (error) {
    console.error('Export all failed:', error)
    ElMessage.error('导出失败，请重试')
  } finally {
    exportingAll.value = false
  }
}

const addToHistory = (filename, dataType, format, dateRange) => {
  const newRecord = {
    id: Date.now(),
    filename,
    dataType,
    format,
    dateRange: dateRange && dateRange.length === 2 
      ? `${dateRange[0]} 至 ${dateRange[1]}` 
      : '全部时间',
    exportTime: new Date().toLocaleString('zh-CN')
  }
  exportHistory.value.unshift(newRecord)
}

const downloadFile = (row) => {
  ElMessage.info(`正在下载: ${row.filename}`)
}

onMounted(() => {
  loadData()
})
</script>
