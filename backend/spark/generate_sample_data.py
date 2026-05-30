import random
import json
import uuid
from datetime import datetime, timedelta
import os

EVENT_TYPES = ['page_view', 'click', 'purchase', 'register', 'login', 'logout', 'search', 'add_to_cart', 'remove_from_cart', 'checkout']
DEVICES = ['mobile', 'desktop', 'tablet']
OS = ['iOS', 'Android', 'Windows', 'macOS', 'Linux']
BROWSERS = ['Chrome', 'Safari', 'Firefox', 'Edge', 'Opera']
COUNTRIES = ['中国', '美国', '日本', '韩国', '英国', '德国', '法国', '加拿大', '澳大利亚', '新加坡']
PROVINCES_CITIES = {
    '中国': [('北京', '北京'), ('上海', '上海'), ('广东', '广州'), ('广东', '深圳'), ('浙江', '杭州'), ('江苏', '南京'), ('四川', '成都'), ('湖北', '武汉'), ('山东', '青岛'), ('福建', '厦门')],
    '美国': [('California', 'Los Angeles'), ('California', 'San Francisco'), ('New York', 'New York'), ('Texas', 'Houston'), ('Illinois', 'Chicago')],
    '日本': [('东京都', '东京'), ('大阪府', '大阪'), ('京都府', '京都'), ('爱知县', '名古屋'), ('神奈川县', '横滨')],
    '韩国': [('首尔特别市', '首尔'), ('釜山广域市', '釜山'), ('仁川广域市', '仁川'), ('大邱广域市', '大邱'), ('光州广域市', '光州')]
}
PAGES = ['/home', '/products', '/products/detail', '/cart', '/checkout', '/user/profile', '/search', '/category/electronics', '/category/clothing', '/category/books']

def generate_user_id():
    return f'user_{random.randint(10000, 99999)}'

def generate_session_id():
    return str(uuid.uuid4()).replace('-', '')

def generate_ip():
    return f'{random.randint(1, 255)}.{random.randint(0, 255)}.{random.randint(0, 255)}.{random.randint(1, 255)}'

def generate_log_entry(base_time):
    user_id = generate_user_id()
    country = random.choice(COUNTRIES)
    if country in PROVINCES_CITIES:
        province, city = random.choice(PROVINCES_CITIES[country])
    else:
        province, city = country, country
    
    event_type = random.choices(
        EVENT_TYPES,
        weights=[40, 25, 3, 2, 10, 3, 8, 4, 2, 3],
        k=1
    )[0]
    
    return {
        'user_id': user_id,
        'event_type': event_type,
        'page_url': random.choice(PAGES),
        'referrer_url': random.choice(['https://www.google.com', 'https://www.baidu.com', 'https://www.bing.com', '']) if random.random() > 0.3 else '',
        'device_type': random.choices(DEVICES, weights=[55, 35, 10], k=1)[0],
        'os': random.choice(OS),
        'browser': random.choice(BROWSERS),
        'ip_address': generate_ip(),
        'country': country,
        'province': province,
        'city': city,
        'session_id': generate_session_id(),
        'duration': random.randint(5, 600),
        'event_time': base_time.strftime('%Y-%m-%d %H:%M:%S')
    }

def generate_logs(start_date, end_date, logs_per_day=10000):
    logs_dir = os.path.join(os.path.dirname(__file__), '..', 'data', 'raw_logs')
    os.makedirs(logs_dir, exist_ok=True)
    
    current_date = start_date
    while current_date <= end_date:
        filename = os.path.join(logs_dir, f'behavior_{current_date.strftime("%Y%m%d")}.json')
        logs = []
        for _ in range(logs_per_day):
            random_time = current_date + timedelta(
                hours=random.randint(0, 23),
                minutes=random.randint(0, 59),
                seconds=random.randint(0, 59)
            )
            logs.append(generate_log_entry(random_time))
        
        with open(filename, 'w', encoding='utf-8') as f:
            for log in logs:
                f.write(json.dumps(log, ensure_ascii=False) + '\n')
        
        print(f'Generated {logs_per_day} logs for {current_date.strftime("%Y-%m-%d")}')
        current_date += timedelta(days=1)

if __name__ == '__main__':
    end_date = datetime.now().date()
    start_date = end_date - timedelta(days=30)
    generate_logs(start_date, end_date, logs_per_day=5000)
    print('Sample log generation completed!')
