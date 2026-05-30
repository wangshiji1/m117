# Spark+MySQL+Vue+ECharts 数据分析平台

## 项目概述

本项目是一个完整的用户行为数据分析平台，采用 Spark 进行海量日志离线处理，结合 Vue+ECharts 实现可视化展示。平台支持活跃度、留存率、转化率等核心指标的计算与可视化展示，并提供报表导出功能。

## 技术架构

```
┌─────────────────────────────────────────────────────────────┐
│                     前端 (Vue3 + ECharts)                     │
│  ┌─────────┬──────────┬──────────┬──────────┬─────────────┐  │
│  │ 仪表盘  │ 活跃度   │  留存率  │ 转化漏斗 │ 报表导出    │  │
│  └─────────┴──────────┴──────────┴──────────┴─────────────┘  │
└────────────────────────────┬────────────────────────────────┘
                             │ HTTP API
┌────────────────────────────▼────────────────────────────────┐
│                 后端 API (Flask + Python)                    │
│  ┌────────────┬────────────┬────────────┬────────────────┐  │
│  │ 指标查询   │  报表导出  │  跨域支持  │  统一响应格式  │  │
│  └────────────┴────────────┴────────────┴────────────────┘  │
└────────────────────────────┬────────────────────────────────┘
                             │ JDBC
┌────────────────────────────▼────────────────────────────────┐
│                     数据存储 (MySQL)                         │
│  ┌────────────┬────────────┬────────────┬────────────────┐  │
│  │ 行为日志表 │ 日活表     │ 留存率表   │ 转化漏斗表     │  │
│  │ 事件统计表 │ 设备统计表 │ 地域统计表 │                │  │
│  └────────────┴────────────┴────────────┴────────────────┘  │
└────────────────────────────┬────────────────────────────────┘
                             │
┌────────────────────────────▼────────────────────────────────┐
│             数据处理 (Spark + PySpark)                       │
│  ┌────────────┬────────────┬────────────┬────────────────┐  │
│  │ 日志解析   │ 指标计算   │ 数据清洗   │ MySQL入库      │  │
│  └────────────┴────────────┴────────────┴────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

## 项目目录结构

```
m117/
├── backend/
│   ├── spark/                          # Spark 离线处理模块
│   │   ├── user_behavior_analyzer.py   # 核心分析类
│   │   ├── generate_sample_data.py     # 样本数据生成脚本
│   │   └── requirements.txt            # Python 依赖
│   └── api/                            # Flask REST API 服务
│       ├── app.py                      # API 主程序
│       └── requirements.txt            # Python 依赖
├── frontend/                           # Vue3 前端项目
│   ├── src/
│   │   ├── views/                      # 页面视图
│   │   │   ├── Dashboard.vue           # 数据仪表盘
│   │   │   ├── Activity.vue            # 活跃度分析
│   │   │   ├── Retention.vue           # 留存率分析
│   │   │   ├── Funnel.vue              # 转化漏斗分析
│   │   │   ├── Events.vue              # 事件统计
│   │   │   ├── Devices.vue             # 设备分析
│   │   │   ├── Regions.vue             # 地域分析
│   │   │   └── Export.vue              # 报表导出
│   │   ├── components/                 # 公共组件
│   │   │   ├── Layout.vue              # 布局组件
│   │   │   └── Chart.vue               # ECharts 封装
│   │   ├── api/                        # API 封装
│   │   │   └── index.js
│   │   ├── router/                     # 路由配置
│   │   │   └── index.js
│   │   └── styles/                     # 全局样式
│   ├── package.json
│   ├── vite.config.js
│   └── index.html
├── database/                           # 数据库脚本
│   └── schema.sql                      # 表结构定义
├── data/
│   └── raw_logs/                       # 原始日志数据目录
├── package.json                        # 根项目配置
└── README.md                           # 项目说明
```

## 核心功能

### 1. Spark 离线数据处理

- **日志解析**: 支持 JSON 格式用户行为日志的批量加载与解析
- **数据清洗**: 去重、空值处理、格式转换
- **指标计算**:
  - **活跃度指标**: DAU(日活)、WAU(周活)、MAU(月活)、PV、UV、新增用户
  - **留存率分析**: 次日留存、3日留存、7日留存、14日留存、30日留存
  - **转化漏斗**: 浏览→点击→加购→下单→支付 的转化分析
  - **事件统计**: 各事件类型的 PV、UV、平均时长
  - **设备统计**: 移动端、桌面端、平板的访问分布
  - **地域统计**: 国家、省份、城市的访问分布

### 2. Flask REST API

- **数据查询接口**: 支持多维度、多时间范围的数据查询
- **报表导出接口**: 支持 CSV 和 Excel 格式导出
  - 单表 CSV 导出
  - 多 Sheet Excel 完整报表导出
- **统一响应格式**: 标准化的 JSON 响应结构
- **跨域支持**: 支持前端跨域访问

### 3. 前端可视化

- **数据仪表盘**:
  - 核心指标卡片（DAU、WAU、MAU、PV、UV、新增用户）
  - 活跃用户趋势图（支持 DAU/WAU/MAU/PV 切换）
  - 设备分布饼图
  - 转化漏斗图
  - 留存率趋势图

- **活跃度分析**:
  - DAU/WAU/MAU 趋势对比
  - PV/UV 双轴图表
  - 详细数据表格
  - 支持日期范围筛选

- **留存率分析**:
  - Cohort 留存曲线
  - 留存分布饼图
  - 留存率明细表格

- **转化漏斗分析**:
  - 漏斗图可视化
  - 流失率柱状图
  - 各步骤趋势对比

- **事件统计**:
  - 事件 PV/UV/时长趋势
  - 事件类型分布
  - 支持事件类型筛选

- **设备分析**:
  - 设备类型分布
  - PV/UV 趋势对比

- **地域分析**:
  - TOP 城市排行
  - 国家/省份分布
  - 支持国家筛选

- **报表导出**:
  - 支持 CSV/Excel 格式
  - 支持按数据类型、时间范围筛选
  - 支持一键导出全部数据

## 快速开始

### 环境要求

- Python >= 3.8
- Node.js >= 16
- MySQL >= 8.0
- Spark >= 3.5.0
- JDK >= 8

### 1. 数据库初始化

```bash
# 创建数据库和表
mysql -u root -p < database/schema.sql
```

修改数据库连接配置：
- Spark: `backend/spark/user_behavior_analyzer.py` 中的 `_load_mysql_config` 方法
- API: `backend/api/app.py` 中的 `DB_CONFIG` 变量

### 2. 生成样本数据

```bash
cd backend/spark
pip install -r requirements.txt
python generate_sample_data.py
```

### 3. 运行 Spark 离线分析

```bash
# 配置环境变量
export SPARK_HOME=/path/to/spark
export PYSPARK_PYTHON=python3

# 运行分析任务
python user_behavior_analyzer.py
```

### 4. 启动 API 服务

```bash
cd backend/api
pip install -r requirements.txt
python app.py
```

API 服务将在 `http://localhost:5000` 启动

### 5. 启动前端服务

```bash
cd frontend
npm install
npm run dev
```

前端服务将在 `http://localhost:8080` 启动

### 一键安装（可选）

```bash
# 安装所有依赖
npm run install:all

# 生成样本数据
npm run generate:data

# 运行 Spark 分析
npm run dev:spark

# 启动 API 服务 (新终端)
npm run dev:api

# 启动前端服务 (新终端)
npm run dev:frontend
```

## API 接口文档

### 健康检查
- `GET /api/health` - 健康检查

### 活跃度相关
- `GET /api/activity/daily` - 获取日活数据
  - 参数: `start_date`, `end_date`
- `GET /api/activity/summary` - 获取活跃度汇总

### 留存率相关
- `GET /api/retention` - 获取留存率数据
  - 参数: `start_date`, `end_date`, `cohort_date`

### 转化漏斗相关
- `GET /api/funnel` - 获取转化漏斗数据
  - 参数: `start_date`, `end_date`, `funnel_name`

### 事件统计相关
- `GET /api/events` - 获取事件统计数据
  - 参数: `start_date`, `end_date`, `event_type`

### 设备分析相关
- `GET /api/devices` - 获取设备统计数据
  - 参数: `start_date`, `end_date`

### 地域分析相关
- `GET /api/regions` - 获取地域统计数据
  - 参数: `start_date`, `end_date`, `country`, `top`

### 仪表盘数据
- `GET /api/dashboard` - 获取仪表盘综合数据
  - 参数: `days`

### 报表导出
- `GET /api/export/csv` - 导出 CSV 格式
  - 参数: `type`, `start_date`, `end_date`
- `GET /api/export/excel` - 导出 Excel 格式
  - 参数: `start_date`, `end_date`

## 数据库表结构

### user_behavior_log - 用户行为日志表
存储原始用户行为日志数据

### daily_activity - 日活数据表
| 字段 | 类型 | 说明 |
|------|------|------|
| stat_date | DATE | 统计日期 |
| dau | INT | 日活跃用户数 |
| wau | INT | 周活跃用户数 |
| mau | INT | 月活跃用户数 |
| pv | INT | 页面浏览量 |
| uv | INT | 独立访客数 |
| new_users | INT | 新增用户数 |
| avg_duration | DECIMAL | 平均停留时长(秒) |
| bounce_rate | DECIMAL | 跳出率(%) |

### retention_rate - 留存率表
| 字段 | 类型 | 说明 |
|------|------|------|
| stat_date | DATE | 统计日期 |
| cohort_date | DATE | 分组日期 |
| cohort_size | INT | 分组规模 |
| day_1_retention | DECIMAL | 次日留存率 |
| day_3_retention | DECIMAL | 3日留存率 |
| day_7_retention | DECIMAL | 7日留存率 |
| day_14_retention | DECIMAL | 14日留存率 |
| day_30_retention | DECIMAL | 30日留存率 |

### conversion_funnel - 转化漏斗表
| 字段 | 类型 | 说明 |
|------|------|------|
| stat_date | DATE | 统计日期 |
| funnel_name | VARCHAR | 漏斗名称 |
| step_name | VARCHAR | 步骤名称 |
| step_order | INT | 步骤顺序 |
| user_count | INT | 用户数 |
| conversion_rate | DECIMAL | 转化率(%) |
| drop_off_rate | DECIMAL | 流失率(%) |

## 日志格式

用户行为日志采用 JSON 格式，每行一条记录：

```json
{
  "user_id": "user_12345",
  "event_type": "page_view",
  "page_url": "/products",
  "referrer_url": "https://www.google.com",
  "device_type": "mobile",
  "os": "iOS",
  "browser": "Safari",
  "ip_address": "192.168.1.1",
  "country": "中国",
  "province": "北京",
  "city": "北京",
  "session_id": "abc123def456",
  "duration": 120,
  "event_time": "2024-01-15 14:30:00"
}
```

## 注意事项

1. **MySQL JDBC 驱动**: Spark 连接 MySQL 需要下载 `mysql-connector-java.jar` 并放置在 Spark 的 jars 目录中
2. **Spark 配置**: 根据数据量调整 executor 内存和分区数
3. **定时任务**: 生产环境建议使用 Airflow 或 crontab 定时执行 Spark 分析任务
4. **数据备份**: 定期备份 MySQL 数据库，防止数据丢失

## License

MIT License
