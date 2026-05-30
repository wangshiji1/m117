import { createRouter, createWebHistory } from 'vue-router'

const routes = [
  {
    path: '/',
    redirect: '/dashboard'
  },
  {
    path: '/dashboard',
    name: 'Dashboard',
    component: () => import('@/views/Dashboard.vue'),
    meta: { title: '数据仪表盘' }
  },
  {
    path: '/activity',
    name: 'Activity',
    component: () => import('@/views/Activity.vue'),
    meta: { title: '活跃度分析' }
  },
  {
    path: '/retention',
    name: 'Retention',
    component: () => import('@/views/Retention.vue'),
    meta: { title: '留存率分析' }
  },
  {
    path: '/funnel',
    name: 'Funnel',
    component: () => import('@/views/Funnel.vue'),
    meta: { title: '转化漏斗分析' }
  },
  {
    path: '/events',
    name: 'Events',
    component: () => import('@/views/Events.vue'),
    meta: { title: '事件统计' }
  },
  {
    path: '/devices',
    name: 'Devices',
    component: () => import('@/views/Devices.vue'),
    meta: { title: '设备分析' }
  },
  {
    path: '/regions',
    name: 'Regions',
    component: () => import('@/views/Regions.vue'),
    meta: { title: '地域分析' }
  },
  {
    path: '/segments',
    name: 'Segments',
    component: () => import('@/views/Segments.vue'),
    meta: { title: '用户分群' }
  },
  {
    path: '/realtime',
    name: 'Realtime',
    component: () => import('@/views/Realtime.vue'),
    meta: { title: '实时指标看板' }
  },
  {
    path: '/export',
    name: 'Export',
    component: () => import('@/views/Export.vue'),
    meta: { title: '报表导出' }
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

router.beforeEach((to, from, next) => {
  document.title = to.meta.title ? `${to.meta.title} - 数据分析平台` : '数据分析平台'
  next()
})

export default router
