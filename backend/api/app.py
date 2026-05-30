#!/usr/bin/env python
# -*- coding: utf-8 -*-
import os
import sys
import json
import time
import hashlib
import threading
from datetime import datetime, timedelta
from functools import wraps
from collections import OrderedDict
from flask import Flask, request, jsonify, send_file, g
from flask_cors import CORS
import pymysql
from pymysql.cursors import DictCursor
from DBUtils.PooledDB import PooledDB
import pandas as pd
from io import BytesIO
import openpyxl
from openpyxl.styles import Font, Alignment, Border, Side, PatternFill
from openpyxl.utils import get_column_letter

try:
    import redis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False

app = Flask(__name__)
CORS(app, supports_credentials=True, resources={
    r"/api/*": {"origins": "*", "methods": ["GET", "POST", "OPTIONS"], "max_age": 3600}
})

app.config['JSON_AS_ASCII'] = False
app.config['JSON_SORT_KEYS'] = False

SLOW_QUERY_THRESHOLD = 1.0
CACHE_TTL = 300
QUERY_TIMEOUT = 30
MAX_PAGE_SIZE = 1000
DEFAULT_PAGE_SIZE = 100

DB_CONFIG = {
    'host': 'localhost',
    'port': 3306,
    'user': 'root',
    'password': '123456',
    'database': 'data_platform',
    'charset': 'utf8mb4',
    'cursorclass': DictCursor,
    'connect_timeout': 10,
    'read_timeout': 30,
    'write_timeout': 30,
    'autocommit': True
}

POOL_CONFIG = {
    'creator': pymysql,
    'maxconnections': 20,
    'mincached': 5,
    'maxcached': 10,
    'maxshared': 10,
    'blocking': True,
    'maxusage': None,
    'setsession': ['SET AUTOCOMMIT = 1', 'SET NAMES utf8mb4'],
    'ping': 1,
    **DB_CONFIG
}

REDIS_CONFIG = {
    'host': 'localhost',
    'port': 6379,
    'db': 0,
    'decode_responses': True,
    'socket_connect_timeout': 2,
    'socket_timeout': 2
}

try:
    db_pool = PooledDB(**POOL_CONFIG)
    print("[OK] Database connection pool initialized successfully")
except Exception as e:
    print(f"[WARN] Failed to initialize connection pool: {e}")
    db_pool = None

redis_client = None
if REDIS_AVAILABLE:
    try:
        redis_client = redis.Redis(**REDIS_CONFIG)
        redis_client.ping()
        print("[OK] Redis connection established")
    except Exception as e:
        print(f"[WARN] Redis not available: {e}")
        redis_client = None

class LRUCache:
    def __init__(self, capacity=1000):
        self.cache = OrderedDict()
        self.capacity = capacity
        self.lock = threading.RLock()
    
    def get(self, key):
        with self.lock:
            if key in self.cache:
                value, expire_at = self.cache[key]
                if expire_at > time.time():
                    self.cache.move_to_end(key)
                    return value
                else:
                    del self.cache[key]
            return None
    
    def set(self, key, value, ttl=CACHE_TTL):
        with self.lock:
            self.cache[key] = (value, time.time() + ttl)
            self.cache.move_to_end(key)
            if len(self.cache) > self.capacity:
                self.cache.popitem(last=False)
    
    def clear(self):
        with self.lock:
            self.cache.clear()

local_cache = LRUCache(capacity=2000)

def get_db_connection():
    if db_pool:
        return db_pool.connection()
    return pymysql.connect(**DB_CONFIG)

def get_cache_key(prefix, params):
    param_str = json.dumps(params, sort_keys=True, default=str)
    return f"{prefix}:{hashlib.md5(param_str.encode()).hexdigest()}"

def cache_result(ttl=CACHE_TTL, use_redis=True):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            cache_params = {
                'path': request.path,
                'args': dict(request.args),
                'args_pos': args,
                'kwargs': kwargs
            }
            cache_key = get_cache_key('api_cache', cache_params)
            
            result = local_cache.get(cache_key)
            if result is not None:
                return result
            
            if redis_client and use_redis:
                try:
                    cached = redis_client.get(cache_key)
                    if cached:
                        result = json.loads(cached)
                        local_cache.set(cache_key, result, ttl)
                        return result
                except Exception:
                    pass
            
            result = f(*args, **kwargs)
            
            try:
                response_data = result.get_json() if hasattr(result, 'get_json') else result
                local_cache.set(cache_key, response_data, ttl)
                if redis_client and use_redis:
                    try:
                        redis_client.setex(cache_key, ttl, json.dumps(response_data, default=str))
                    except Exception:
                        pass
            except Exception:
                pass
            
            return result
        return decorated_function
    return decorator

def monitor_performance(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        start_time = time.time()
        try:
            result = f(*args, **kwargs)
            duration = time.time() - start_time
            if duration > SLOW_QUERY_THRESHOLD:
                print(f"[SLOW] {request.path} took {duration:.2f}s, args: {dict(request.args)}")
            return result
        except Exception as e:
            duration = time.time() - start_time
            print(f"[ERROR] {request.path} failed after {duration:.2f}s: {str(e)}")
            raise
    return decorated_function

def execute_query(sql, params=None, fetch_all=True, timeout=QUERY_TIMEOUT):
    start_time = time.time()
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cursor:
            cursor.execute("SET SESSION max_execution_time = %s", (timeout * 1000,))
            cursor.execute(sql, params or ())
            
            if fetch_all:
                result = cursor.fetchall()
            else:
                result = cursor.fetchone()
            
            duration = time.time() - start_time
            if duration > SLOW_QUERY_THRESHOLD:
                preview_sql = sql[:200].replace('\n', ' ')
                print(f"[SLOW QUERY] {duration:.2f}s: {preview_sql}... | params: {params}")
            
            return result
    except pymysql.err.OperationalError as e:
        if 'timeout' in str(e).lower():
            print(f"[TIMEOUT] Query exceeded {timeout}s: {sql[:100]}...")
            raise Exception("Query timeout")
        raise
    finally:
        if conn:
            conn.close()

def execute_query_with_pagination(sql, params=None, page=1, page_size=DEFAULT_PAGE_SIZE):
    page = max(1, int(page))
    page_size = min(max(1, int(page_size)), MAX_PAGE_SIZE)
    offset = (page - 1) * page_size
    
    count_sql = f"SELECT COUNT(*) as total FROM ({sql}) as count_query"
    count_result = execute_query(count_sql, params, fetch_all=False)
    total = count_result['total'] if count_result else 0
    
    paginated_sql = f"{sql} LIMIT %s OFFSET %s"
    paginated_params = (params or []) + [page_size, offset]
    data = execute_query(paginated_sql, paginated_params)
    
    return {
        'data': data,
        'pagination': {
            'page': page,
            'page_size': page_size,
            'total': total,
            'total_pages': (total + page_size - 1) // page_size,
            'has_next': offset + page_size < total,
            'has_prev': page > 1
        }
    }

def success_response(data=None, message="success", code=200):
    response = jsonify({
        'code': code,
        'message': message,
        'data': data,
        'timestamp': datetime.now().isoformat()
    })
    return response

def error_response(message="error", code=500):
    return jsonify({
        'code': code,
        'message': message,
        'data': None,
        'timestamp': datetime.now().isoformat()
    }), code

def format_date_fields(data, date_fields=['stat_date', 'cohort_date']):
    if not data:
        return data
    if isinstance(data, list):
        return [format_date_fields(row, date_fields) for row in data]
    if isinstance(data, dict):
        result = {}
        for key, value in data.items():
            if key in date_fields and value:
                if hasattr(value, 'strftime'):
                    result[key] = value.strftime('%Y-%m-%d')
                else:
                    result[key] = str(value)
            else:
                result[key] = value
        return result
    return data

def build_where_clause(conditions, params):
    clauses = []
    for field, value in conditions.items():
        if value is not None:
            if isinstance(value, tuple) and len(value) == 2:
                op, val = value
                clauses.append(f"{field} {op} %s")
                params.append(val)
            else:
                clauses.append(f"{field} = %s")
                params.append(value)
    return " AND ".join(clauses) if clauses else "1=1"

@app.before_request
def start_timer():
    g.start_time = time.time()

@app.after_request
def add_performance_headers(response):
    if hasattr(g, 'start_time'):
        duration = (time.time() - g.start_time) * 1000
        response.headers['X-Response-Time'] = f"{duration:.0f}ms"
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'DENY'
    return response

@app.route('/api/health', methods=['GET'])
def health_check():
    db_status = 'unknown'
    redis_status = 'unknown'
    
    try:
        conn = get_db_connection()
        conn.ping()
        conn.close()
        db_status = 'ok'
    except Exception as e:
        db_status = f'error: {str(e)[:50]}'
    
    if redis_client:
        try:
            redis_client.ping()
            redis_status = 'ok'
        except Exception as e:
            redis_status = f'error: {str(e)[:50]}'
    else:
        redis_status = 'not_configured'
    
    return success_response({
        'status': 'ok',
        'database': db_status,
        'redis': redis_status,
        'pool_size': db_pool._connections.qsize() if db_pool else None,
        'timestamp': datetime.now().isoformat()
    })

@app.route('/api/cache/clear', methods=['POST'])
def clear_cache():
    local_cache.clear()
    if redis_client:
        try:
            redis_client.flushdb()
        except Exception:
            pass
    return success_response({'cleared': True}, 'Cache cleared successfully')

@app.route('/api/activity/daily', methods=['GET'])
@monitor_performance
@cache_result(ttl=300)
def get_daily_activity():
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    page = request.args.get('page', 1, type=int)
    page_size = request.args.get('page_size', DEFAULT_PAGE_SIZE, type=int)
    use_pagination = request.args.get('pagination', 'false').lower() == 'true'
    
    params = []
    conditions = {}
    
    if start_date:
        conditions['stat_date'] = ('>=', start_date)
    if end_date:
        conditions['stat_date'] = ('<=', end_date)
    
    where_clause = build_where_clause(conditions, params)
    
    sql = f"""
        SELECT stat_date, dau, wau, mau, pv, uv, new_users, avg_duration, bounce_rate
        FROM daily_activity FORCE INDEX (uk_stat_date)
        WHERE {where_clause}
        ORDER BY stat_date DESC
    """
    
    if use_pagination:
        result = execute_query_with_pagination(sql, params, page, page_size)
        result['data'] = format_date_fields(result['data'])
        return success_response(result)
    else:
        data = execute_query(sql, params)
        data = format_date_fields(data)
        return success_response(data)

@app.route('/api/activity/summary', methods=['GET'])
@monitor_performance
@cache_result(ttl=600)
def get_activity_summary():
    days = int(request.args.get('days', 30))
    end_date = datetime.now().date()
    start_date = end_date - timedelta(days=days)
    
    sql = """
        SELECT 
            SUM(pv) as total_pv,
            SUM(uv) as total_uv,
            SUM(new_users) as total_new_users,
            ROUND(AVG(dau), 2) as avg_dau,
            ROUND(AVG(wau), 2) as avg_wau,
            ROUND(AVG(mau), 2) as avg_mau,
            ROUND(AVG(avg_duration), 2) as avg_duration
        FROM daily_activity FORCE INDEX (uk_stat_date)
        WHERE stat_date BETWEEN %s AND %s
    """
    
    latest_sql = """
        SELECT stat_date, dau, wau, mau, pv, uv, new_users
        FROM daily_activity FORCE INDEX (uk_stat_date)
        ORDER BY stat_date DESC
        LIMIT 2
    """
    
    with threading.Thread(target=lambda: None) as _:
        pass
    
    summary_data = execute_query(sql, (start_date, end_date), fetch_all=False)
    latest_data = execute_query(latest_sql)
    
    result = {
        'summary': summary_data or {},
        'today': latest_data[0] if latest_data else {},
        'yesterday': latest_data[1] if len(latest_data) > 1 else {}
    }
    
    result = format_date_fields(result, ['stat_date'])
    
    return success_response(result)

@app.route('/api/retention', methods=['GET'])
@monitor_performance
@cache_result(ttl=600)
def get_retention_rate():
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    cohort_date = request.args.get('cohort_date')
    
    params = []
    conditions = {}
    
    if start_date:
        conditions['stat_date'] = ('>=', start_date)
    if end_date:
        conditions['stat_date'] = ('<=', end_date)
    if cohort_date:
        conditions['cohort_date'] = cohort_date
    
    where_clause = build_where_clause(conditions, params)
    
    sql = f"""
        SELECT stat_date, cohort_date, cohort_size, 
               day_1_retention, day_3_retention, day_7_retention, 
               day_14_retention, day_30_retention
        FROM retention_rate FORCE INDEX (uk_stat_cohort)
        WHERE {where_clause}
        ORDER BY stat_date DESC, cohort_date DESC
    """
    
    data = execute_query(sql, params)
    data = format_date_fields(data)
    return success_response(data)

@app.route('/api/funnel', methods=['GET'])
@monitor_performance
@cache_result(ttl=600)
def get_conversion_funnel():
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    funnel_name = request.args.get('funnel_name', 'purchase_funnel')
    
    params = [funnel_name]
    conditions = {'funnel_name': funnel_name}
    
    if start_date:
        conditions['stat_date'] = ('>=', start_date)
    if end_date:
        conditions['stat_date'] = ('<=', end_date)
    
    where_clause = build_where_clause(conditions, params)
    
    sql = f"""
        SELECT stat_date, funnel_name, step_name, step_order, 
               user_count, conversion_rate, drop_off_rate
        FROM conversion_funnel FORCE INDEX (uk_date_funnel_step)
        WHERE {where_clause}
        ORDER BY stat_date DESC, step_order ASC
    """
    
    data = execute_query(sql, params)
    data = format_date_fields(data)
    return success_response(data)

@app.route('/api/events', methods=['GET'])
@monitor_performance
@cache_result(ttl=300)
def get_event_stats():
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    event_type = request.args.get('event_type')
    
    params = []
    conditions = {}
    
    if start_date:
        conditions['stat_date'] = ('>=', start_date)
    if end_date:
        conditions['stat_date'] = ('<=', end_date)
    if event_type:
        conditions['event_type'] = event_type
    
    where_clause = build_where_clause(conditions, params)
    
    sql = f"""
        SELECT stat_date, event_type, pv, uv, avg_duration
        FROM event_stats FORCE INDEX (uk_date_event)
        WHERE {where_clause}
        ORDER BY stat_date DESC, pv DESC
    """
    
    data = execute_query(sql, params)
    data = format_date_fields(data)
    return success_response(data)

@app.route('/api/devices', methods=['GET'])
@monitor_performance
@cache_result(ttl=300)
def get_device_stats():
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    
    params = []
    conditions = {}
    
    if start_date:
        conditions['stat_date'] = ('>=', start_date)
    if end_date:
        conditions['stat_date'] = ('<=', end_date)
    
    where_clause = build_where_clause(conditions, params)
    
    sql = f"""
        SELECT stat_date, device_type, pv, uv, percentage
        FROM device_stats FORCE INDEX (uk_date_device)
        WHERE {where_clause}
        ORDER BY stat_date DESC, pv DESC
    """
    
    data = execute_query(sql, params)
    data = format_date_fields(data)
    return success_response(data)

@app.route('/api/regions', methods=['GET'])
@monitor_performance
@cache_result(ttl=300)
def get_region_stats():
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    country = request.args.get('country')
    top = int(request.args.get('top', 20))
    top = min(top, 100)
    
    params = []
    conditions = {}
    
    if start_date:
        conditions['stat_date'] = ('>=', start_date)
    if end_date:
        conditions['stat_date'] = ('<=', end_date)
    if country:
        conditions['country'] = country
    
    where_clause = build_where_clause(conditions, params)
    
    sql = f"""
        SELECT stat_date, country, province, city, pv, uv
        FROM region_stats FORCE INDEX (uk_date_region)
        WHERE {where_clause}
        ORDER BY stat_date DESC, pv DESC
        LIMIT %s
    """
    params.append(top)
    
    data = execute_query(sql, params)
    data = format_date_fields(data)
    return success_response(data)

@app.route('/api/dashboard', methods=['GET'])
@monitor_performance
@cache_result(ttl=300)
def get_dashboard_data():
    days = int(request.args.get('days', 30))
    end_date = datetime.now().date()
    start_date = end_date - timedelta(days=days)
    
    sql_template = """
        {select_clause}
        FROM {table} FORCE INDEX ({index_name})
        WHERE {where_clause}
        {order_clause}
    """
    
    activity_sql = sql_template.format(
        select_clause="SELECT stat_date, dau, wau, mau, pv, uv, new_users, avg_duration",
        table="daily_activity",
        index_name="uk_stat_date",
        where_clause="stat_date BETWEEN %s AND %s",
        order_clause="ORDER BY stat_date ASC"
    )
    
    latest_date_sql = "SELECT MAX(stat_date) as max_date FROM {table}"
    
    def get_latest_date(table):
        result = execute_query(latest_date_sql.format(table=table), fetch_all=False)
        return result['max_date'] if result else None
    
    latest_device_date = get_latest_date('device_stats')
    latest_funnel_date = get_latest_date('conversion_funnel')
    latest_retention_date = get_latest_date('retention_rate')
    
    device_sql = sql_template.format(
        select_clause="SELECT stat_date, device_type, pv, uv, percentage",
        table="device_stats",
        index_name="uk_date_device",
        where_clause="stat_date = %s",
        order_clause="ORDER BY pv DESC"
    )
    
    funnel_sql = """
        SELECT stat_date, step_name, step_order, user_count, conversion_rate
        FROM conversion_funnel FORCE INDEX (uk_date_funnel_step)
        WHERE stat_date = %s AND funnel_name = 'purchase_funnel'
        ORDER BY step_order ASC
    """
    
    retention_sql = """
        SELECT cohort_date, day_1_retention, day_3_retention, day_7_retention
        FROM retention_rate FORCE INDEX (uk_stat_cohort)
        WHERE stat_date = %s
        ORDER BY cohort_date DESC
        LIMIT 7
    """
    
    def query_with_timeout(sql, params):
        return execute_query(sql, params, timeout=10)
    
    results = {}
    
    def fetch_activity():
        results['activity'] = query_with_timeout(activity_sql, (start_date, end_date))
    
    def fetch_device():
        if latest_device_date:
            results['device'] = query_with_timeout(device_sql, (latest_device_date,))
        else:
            results['device'] = []
    
    def fetch_funnel():
        if latest_funnel_date:
            results['funnel'] = query_with_timeout(funnel_sql, (latest_funnel_date,))
        else:
            results['funnel'] = []
    
    def fetch_retention():
        if latest_retention_date:
            results['retention'] = query_with_timeout(retention_sql, (latest_retention_date,))
        else:
            results['retention'] = []
    
    threads = [
        threading.Thread(target=fetch_activity),
        threading.Thread(target=fetch_device),
        threading.Thread(target=fetch_funnel),
        threading.Thread(target=fetch_retention)
    ]
    
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=15)
    
    activity_data = results.get('activity', [])
    device_data = results.get('device', [])
    funnel_data = results.get('funnel', [])
    retention_data = results.get('retention', [])
    
    for data_list in [activity_data, device_data, funnel_data, retention_data]:
        format_date_fields(data_list)
    
    result = {
        'activity_trend': activity_data,
        'device_distribution': device_data,
        'conversion_funnel': funnel_data,
        'retention_trend': retention_data
    }
    
    return success_response(result)

@app.route('/api/export/csv', methods=['GET'])
@monitor_performance
def export_csv():
    data_type = request.args.get('type', 'activity')
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    
    sql_map = {
        'activity': "SELECT stat_date, dau, wau, mau, pv, uv, new_users, avg_duration, bounce_rate FROM daily_activity WHERE 1=1",
        'retention': "SELECT stat_date, cohort_date, cohort_size, day_1_retention, day_3_retention, day_7_retention, day_14_retention, day_30_retention FROM retention_rate WHERE 1=1",
        'funnel': "SELECT stat_date, funnel_name, step_name, step_order, user_count, conversion_rate, drop_off_rate FROM conversion_funnel WHERE 1=1",
        'events': "SELECT stat_date, event_type, pv, uv, avg_duration FROM event_stats WHERE 1=1",
        'devices': "SELECT stat_date, device_type, pv, uv, percentage FROM device_stats WHERE 1=1",
        'regions': "SELECT stat_date, country, province, city, pv, uv FROM region_stats WHERE 1=1"
    }
    
    if data_type not in sql_map:
        return error_response('Invalid data type', 400)
    
    sql = sql_map[data_type]
    params = []
    if start_date:
        sql += " AND stat_date >= %s"
        params.append(start_date)
    if end_date:
        sql += " AND stat_date <= %s"
        params.append(end_date)
    sql += " ORDER BY stat_date DESC"
    
    data = execute_query(sql, params)
    data = format_date_fields(data)
    
    df = pd.DataFrame(data)
    
    output = BytesIO()
    df.to_csv(output, index=False, encoding='utf-8-sig', chunksize=10000)
    output.seek(0)
    
    filename = f"{data_type}_{datetime.now().strftime('%Y%m%d%H%M%S')}.csv"
    
    return send_file(
        output,
        mimetype='text/csv',
        as_attachment=True,
        download_name=filename
    )

@app.route('/api/export/excel', methods=['GET'])
@monitor_performance
def export_excel():
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    
    queries = OrderedDict([
        ('日活数据', (
            "SELECT stat_date as '统计日期', dau as '日活用户', wau as '周活用户', mau as '月活用户', "
            "pv as '页面浏览量', uv as '独立访客', new_users as '新增用户', "
            "avg_duration as '平均停留时长(秒)', bounce_rate as '跳出率(%)' "
            "FROM daily_activity WHERE 1=1"
        )),
        ('留存分析', (
            "SELECT stat_date as '统计日期', cohort_date as 'Cohort日期', cohort_size as 'Cohort规模', "
            "day_1_retention as '次日留存(%)', day_3_retention as '3日留存(%)', "
            "day_7_retention as '7日留存(%)', day_14_retention as '14日留存(%)', "
            "day_30_retention as '30日留存(%)' FROM retention_rate WHERE 1=1"
        )),
        ('转化漏斗', (
            "SELECT stat_date as '统计日期', funnel_name as '漏斗名称', step_name as '步骤名称', "
            "step_order as '步骤顺序', user_count as '用户数', "
            "conversion_rate as '转化率(%)', drop_off_rate as '流失率(%)' "
            "FROM conversion_funnel WHERE 1=1"
        )),
        ('事件统计', (
            "SELECT stat_date as '统计日期', event_type as '事件类型', pv as '页面浏览量', "
            "uv as '独立访客', avg_duration as '平均时长(秒)' "
            "FROM event_stats WHERE 1=1"
        )),
        ('设备分布', (
            "SELECT stat_date as '统计日期', device_type as '设备类型', pv as '页面浏览量', "
            "uv as '独立访客', percentage as '占比(%)' "
            "FROM device_stats WHERE 1=1"
        )),
        ('地域分析', (
            "SELECT stat_date as '统计日期', country as '国家', province as '省份', "
            "city as '城市', pv as '页面浏览量', uv as '独立访客' "
            "FROM region_stats WHERE 1=1"
        ))
    ])
    
    output = BytesIO()
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    
    header_font = Font(bold=True, color="FFFFFF", size=12)
    header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    header_alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    cell_alignment = Alignment(horizontal="center", vertical="center")
    thin_border = Border(
        left=Side(style='thin'),
        right=Side(style='thin'),
        top=Side(style='thin'),
        bottom=Side(style='thin')
    )
    
    for sheet_name, base_sql in queries.items():
        sql = base_sql
        params = []
        if start_date:
            sql += " AND stat_date >= %s"
            params.append(start_date)
        if end_date:
            sql += " AND stat_date <= %s"
            params.append(end_date)
        sql += " ORDER BY `统计日期` DESC LIMIT 10000"
        
        try:
            data = execute_query(sql, params, timeout=30)
        except Exception as e:
            print(f"[WARN] Failed to fetch {sheet_name}: {e}")
            data = []
        
        if data:
            df = pd.DataFrame(data)
            for col in df.columns:
                if df[col].dtype == 'object':
                    df[col] = df[col].astype(str)
                elif hasattr(df[col], 'dt'):
                    df[col] = df[col].dt.strftime('%Y-%m-%d')
        else:
            df = pd.DataFrame()
        
        ws = wb.create_sheet(title=sheet_name)
        
        if not df.empty:
            for col_idx, col_name in enumerate(df.columns, 1):
                cell = ws.cell(row=1, column=col_idx, value=col_name)
                cell.font = header_font
                cell.fill = header_fill
                cell.alignment = header_alignment
                cell.border = thin_border
            
            for row_idx, row_data in enumerate(df.values, 2):
                for col_idx, value in enumerate(row_data, 1):
                    cell = ws.cell(row=row_idx, column=col_idx, value=value)
                    cell.alignment = cell_alignment
                    cell.border = thin_border
            
            for col_idx in range(1, len(df.columns) + 1):
                col_letter = get_column_letter(col_idx)
                ws.column_dimensions[col_letter].width = 18
            
            ws.freeze_panes = 'A2'
    
    wb.save(output)
    output.seek(0)
    
    filename = f"数据分析报表_{datetime.now().strftime('%Y%m%d%H%M%S')}.xlsx"
    
    return send_file(
        output,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        as_attachment=True,
        download_name=filename
    )

@app.route('/api/segments', methods=['GET'])
@monitor_performance
@cache_result(ttl=300)
def get_user_segments():
    segment_type = request.args.get('segment_type', 'rfm')
    stat_date = request.args.get('stat_date')
    page = request.args.get('page', 1, type=int)
    page_size = request.args.get('page_size', 20, type=int)
    page_size = min(page_size, 100)
    
    valid_types = ['rfm', 'activity', 'behavior']
    if segment_type not in valid_types:
        return error_response(f'Invalid segment_type. Valid: {valid_types}', 400)
    
    params = [segment_type]
    conditions = {'segment_type': segment_type}
    
    if stat_date:
        conditions['stat_date'] = stat_date
    else:
        sql = "SELECT MAX(stat_date) as max_date FROM segment_summary WHERE segment_type = %s"
        result = execute_query(sql, [segment_type], fetch_all=False)
        if result and result.get('max_date'):
            max_date = result['max_date']
            if hasattr(max_date, 'strftime'):
                max_date = max_date.strftime('%Y-%m-%d')
            conditions['stat_date'] = max_date
    
    where_clause = build_where_clause(conditions, params)
    
    summary_sql = f"""
        SELECT segment_type, segment_name, user_count, avg_recency, avg_frequency,
               avg_monetary, avg_events, avg_duration, avg_purchases, purchase_rate,
               retention_rate, stat_date
        FROM segment_summary FORCE INDEX (uk_segment_date)
        WHERE {where_clause}
        ORDER BY user_count DESC
    """
    
    summary_data = execute_query(summary_sql, params)
    summary_data = format_date_fields(summary_data)
    
    user_sql = f"""
        SELECT user_id, segment_type, segment_name, recency_score, frequency_score,
               monetary_score, activity_level, total_events, total_duration,
               total_purchases, avg_daily_events, active_days, last_active_date,
               first_active_date, preferred_device, preferred_event
        FROM user_segment FORCE INDEX (idx_segment_type)
        WHERE {where_clause}
        ORDER BY total_events DESC
        LIMIT %s OFFSET %s
    """
    
    offset = (page - 1) * page_size
    user_params = params + [page_size, offset]
    user_data = execute_query(user_sql, user_params)
    user_data = format_date_fields(user_data, ['last_active_date', 'first_active_date'])
    
    count_sql = f"SELECT COUNT(*) as total FROM user_segment WHERE {where_clause}"
    count_result = execute_query(count_sql, params, fetch_all=False)
    total = count_result['total'] if count_result else 0
    
    segment_label_map = {
        'rfm': {
            'champion': '重要价值用户', 'loyal': '重要保持用户',
            'potential': '重要发展用户', 'new_user': '新用户',
            'at_risk': '重要挽留用户', 'hibernating': '一般用户',
            'lost': '流失用户'
        },
        'activity': {
            'super_active': '超活跃', 'high_active': '高活跃',
            'medium_active': '中活跃', 'low_active': '低活跃',
            'inactive': '不活跃'
        },
        'behavior': {
            'browser': '浏览型', 'shopper': '购物型',
            'social': '社交型', 'mixed': '综合型'
        }
    }
    
    labels = segment_label_map.get(segment_type, {})
    
    for item in summary_data:
        item['label'] = labels.get(item.get('segment_name', ''), item.get('segment_name', ''))
    
    result = {
        'segment_type': segment_type,
        'summary': summary_data,
        'users': {
            'data': user_data,
            'pagination': {
                'page': page,
                'page_size': page_size,
                'total': total,
                'total_pages': (total + page_size - 1) // page_size
            }
        },
        'labels': labels
    }
    
    return success_response(result)

@app.route('/api/segments/overview', methods=['GET'])
@monitor_performance
@cache_result(ttl=300)
def get_segments_overview():
    sql = """
        SELECT segment_type, segment_name, user_count, avg_recency, avg_frequency,
               avg_monetary, avg_events, avg_duration, avg_purchases, purchase_rate,
               retention_rate, stat_date
        FROM segment_summary FORCE INDEX (uk_segment_date)
        WHERE stat_date = (SELECT MAX(stat_date) FROM segment_summary)
        ORDER BY segment_type, user_count DESC
    """
    
    data = execute_query(sql)
    data = format_date_fields(data)
    
    segment_label_map = {
        'rfm': {
            'champion': '重要价值用户', 'loyal': '重要保持用户',
            'potential': '重要发展用户', 'new_user': '新用户',
            'at_risk': '重要挽留用户', 'hibernating': '一般用户',
            'lost': '流失用户'
        },
        'activity': {
            'super_active': '超活跃', 'high_active': '高活跃',
            'medium_active': '中活跃', 'low_active': '低活跃',
            'inactive': '不活跃'
        },
        'behavior': {
            'browser': '浏览型', 'shopper': '购物型',
            'social': '社交型', 'mixed': '综合型'
        }
    }
    
    grouped = {}
    for item in data:
        st = item['segment_type']
        if st not in grouped:
            grouped[st] = []
        item['label'] = segment_label_map.get(st, {}).get(item.get('segment_name', ''), item.get('segment_name', ''))
        grouped[st].append(item)
    
    total_sql = "SELECT COUNT(DISTINCT user_id) as total_users FROM user_segment WHERE stat_date = (SELECT MAX(stat_date) FROM segment_summary)"
    total_result = execute_query(total_sql, fetch_all=False)
    
    result = {
        'segment_groups': grouped,
        'total_users': total_result['total_users'] if total_result else 0,
        'labels': segment_label_map
    }
    
    return success_response(result)

@app.route('/api/realtime/metrics', methods=['GET'])
@monitor_performance
@cache_result(ttl=10, use_redis=True)
def get_realtime_metrics():
    minutes = int(request.args.get('minutes', 30))
    minutes = min(minutes, 120)
    granularity = request.args.get('granularity', '1min')
    
    cutoff = datetime.now() - timedelta(minutes=minutes)
    
    sql = """
        SELECT metric_key, metric_value, window_start, window_end, granularity
        FROM realtime_metrics FORCE INDEX (idx_window_end)
        WHERE window_end >= %s AND granularity = %s
        ORDER BY window_end DESC
    """
    
    data = execute_query(sql, (cutoff, granularity))
    data = format_date_fields(data, ['window_start', 'window_end'])
    
    latest_sql = """
        SELECT metric_key, metric_value, window_end
        FROM realtime_metrics FORCE INDEX (idx_metric_key)
        WHERE window_end = (SELECT MAX(window_end) FROM realtime_metrics WHERE granularity = %s)
        AND granularity = %s
    """
    
    latest_data = execute_query(latest_sql, (granularity, granularity))
    latest_data = format_date_fields(latest_data, ['window_end'])
    
    latest_metrics = {}
    for item in latest_data:
        latest_metrics[item['metric_key']] = float(item['metric_value']) if item['metric_value'] else 0
    
    event_sql = """
        SELECT event_type, COUNT(*) as event_count,
               COUNT(DISTINCT user_id) as unique_users
        FROM realtime_event_stream FORCE INDEX (idx_processed_time)
        WHERE processed_time >= %s
        GROUP BY event_type
        ORDER BY event_count DESC
    """
    
    recent_cutoff = datetime.now() - timedelta(minutes=5)
    event_data = execute_query(event_sql, (recent_cutoff,))
    
    result = {
        'metrics': data,
        'latest': latest_metrics,
        'recent_events': event_data,
        'window_minutes': minutes
    }
    
    return success_response(result)

@app.route('/api/realtime/online', methods=['GET'])
@monitor_performance
@cache_result(ttl=5, use_redis=True)
def get_realtime_online():
    sql = """
        SELECT metric_value as online_users, window_start, window_end
        FROM realtime_metrics FORCE INDEX (idx_metric_key)
        WHERE metric_key = 'online_users' AND granularity = '1min'
        ORDER BY window_end DESC
        LIMIT 60
    """
    
    data = execute_query(sql)
    data = format_date_fields(data, ['window_start', 'window_end'])
    
    current_online = float(data[0]['online_users']) if data else 0
    
    peak_online = 0
    for item in data:
        val = float(item['online_users']) if item['online_users'] else 0
        if val > peak_online:
            peak_online = val
    
    result = {
        'current_online': int(current_online),
        'peak_online': int(peak_online),
        'trend': data
    }
    
    return success_response(result)

@app.route('/api/realtime/dashboard', methods=['GET'])
@monitor_performance
@cache_result(ttl=5, use_redis=True)
def get_realtime_dashboard():
    now = datetime.now()
    last_1min = now - timedelta(minutes=1)
    last_5min = now - timedelta(minutes=5)
    last_30min = now - timedelta(minutes=30)
    
    metrics_1min_sql = """
        SELECT metric_key, metric_value, window_end
        FROM realtime_metrics FORCE INDEX (idx_window_end)
        WHERE window_end >= %s AND granularity = '1min'
        ORDER BY window_end DESC
    """
    metrics_1min = execute_query(metrics_1min_sql, (last_30min,))
    metrics_1min = format_date_fields(metrics_1min, ['window_end'])
    
    online_trend = []
    event_trend = []
    duration_trend = []
    event_breakdown = {}
    device_breakdown = {}
    
    for item in metrics_1min:
        key = item['metric_key']
        if key == 'online_users':
            online_trend.append(item)
        elif key == 'events_per_min':
            event_trend.append(item)
        elif key == 'avg_duration':
            duration_trend.append(item)
        elif key.startswith('event_'):
            event_type = key.replace('event_', '')
            event_breakdown[event_type] = float(item['metric_value']) if item['metric_value'] else 0
        elif key.startswith('device_'):
            device_type = key.replace('device_', '')
            device_breakdown[device_type] = float(item['metric_value']) if item['metric_value'] else 0
    
    current_online = float(online_trend[0]['metric_value']) if online_trend else 0
    current_events = float(event_trend[0]['metric_value']) if event_trend else 0
    current_duration = float(duration_trend[0]['metric_value']) if duration_trend else 0
    
    recent_events_sql = """
        SELECT event_type, COUNT(*) as event_count,
               COUNT(DISTINCT user_id) as unique_users
        FROM realtime_event_stream FORCE INDEX (idx_processed_time)
        WHERE processed_time >= %s
        GROUP BY event_type
        ORDER BY event_count DESC
    """
    recent_events = execute_query(recent_events_sql, (last_5min,))
    
    top_users_sql = """
        SELECT user_id, COUNT(*) as event_count,
               SUM(duration) as total_duration
        FROM realtime_event_stream FORCE INDEX (idx_processed_time)
        WHERE processed_time >= %s
        GROUP BY user_id
        ORDER BY event_count DESC
        LIMIT 10
    """
    top_users = execute_query(top_users_sql, (last_5min,))
    
    result = {
        'summary': {
            'online_users': int(current_online),
            'events_per_min': int(current_events),
            'avg_duration': round(current_duration, 2),
            'timestamp': now.isoformat()
        },
        'online_trend': online_trend,
        'event_trend': event_trend,
        'duration_trend': duration_trend,
        'event_breakdown': event_breakdown,
        'device_breakdown': device_breakdown,
        'recent_events': recent_events,
        'top_users': top_users
    }
    
    return success_response(result)

@app.route('/api/realtime/events/stream', methods=['GET'])
def realtime_event_stream():
    from flask import Response
    
    def generate():
        import json as json_mod
        while True:
            try:
                recent_cutoff = datetime.now() - timedelta(seconds=3)
                
                sql = """
                    SELECT event_type, COUNT(*) as event_count,
                           COUNT(DISTINCT user_id) as unique_users,
                           AVG(duration) as avg_duration
                    FROM realtime_event_stream FORCE INDEX (idx_processed_time)
                    WHERE processed_time >= %s
                    GROUP BY event_type
                    ORDER BY event_count DESC
                """
                event_data = execute_query(sql, (recent_cutoff,))
                
                online_sql = """
                    SELECT COUNT(DISTINCT user_id) as online_users
                    FROM realtime_event_stream FORCE INDEX (idx_processed_time)
                    WHERE processed_time >= %s
                """
                online_data = execute_query(online_sql, (datetime.now() - timedelta(minutes=1),), fetch_all=False)
                
                payload = {
                    'timestamp': datetime.now().isoformat(),
                    'online_users': online_data['online_users'] if online_data else 0,
                    'events': event_data
                }
                
                yield f"data: {json_mod.dumps(payload, default=str)}\n\n"
                time.sleep(2)
            except GeneratorExit:
                break
            except Exception as e:
                yield f"data: {json_mod.dumps({'error': str(e)})}\n\n"
                time.sleep(5)
    
    return Response(
        generate(),
        mimetype='text/event-stream',
        headers={
            'Cache-Control': 'no-cache',
            'Connection': 'keep-alive',
            'X-Accel-Buffering': 'no'
        }
    )

@app.errorhandler(404)
def not_found(error):
    return error_response('Not Found', 404)

@app.errorhandler(429)
def too_many_requests(error):
    return error_response('Too Many Requests', 429)

@app.errorhandler(500)
def internal_error(error):
    app.logger.error(f"Internal server error: {str(error)}")
    return error_response(f'Internal Server Error: {str(error)}', 500)

@app.errorhandler(Exception)
def handle_exception(e):
    app.logger.error(f"Unhandled exception: {str(e)}", exc_info=True)
    return error_response(f'Server Error: {str(e)}', 500)

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    debug = os.environ.get('DEBUG', 'False').lower() == 'true'
    
    if debug:
        app.run(host='0.0.0.0', port=port, debug=True, threaded=True)
    else:
        try:
            from waitress import serve
            print(f"Starting production server on 0.0.0.0:{port}")
            serve(app, host='0.0.0.0', port=port, threads=32, connection_limit=1000)
        except ImportError:
            print("Waitress not available, falling back to Flask development server")
            app.run(host='0.0.0.0', port=port, debug=False, threaded=True)
