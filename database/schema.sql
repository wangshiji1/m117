CREATE DATABASE IF NOT EXISTS data_platform DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE data_platform;

DROP TABLE IF EXISTS user_behavior_log;
CREATE TABLE user_behavior_log (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id VARCHAR(64) NOT NULL,
    event_type VARCHAR(32) NOT NULL,
    page_url VARCHAR(255),
    referrer_url VARCHAR(255),
    device_type VARCHAR(32),
    os VARCHAR(32),
    browser VARCHAR(64),
    ip_address VARCHAR(45),
    country VARCHAR(64),
    province VARCHAR(64),
    city VARCHAR(64),
    session_id VARCHAR(64),
    duration INT,
    event_time DATETIME NOT NULL,
    create_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_user_id (user_id),
    INDEX idx_event_time (event_time),
    INDEX idx_event_type (event_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

DROP TABLE IF EXISTS daily_activity;
CREATE TABLE daily_activity (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    stat_date DATE NOT NULL,
    dau INT NOT NULL DEFAULT 0,
    wau INT NOT NULL DEFAULT 0,
    mau INT NOT NULL DEFAULT 0,
    pv INT NOT NULL DEFAULT 0,
    uv INT NOT NULL DEFAULT 0,
    new_users INT NOT NULL DEFAULT 0,
    avg_duration DECIMAL(10,2) NOT NULL DEFAULT 0,
    bounce_rate DECIMAL(5,2) NOT NULL DEFAULT 0,
    create_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    update_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_stat_date (stat_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

DROP TABLE IF EXISTS retention_rate;
CREATE TABLE retention_rate (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    stat_date DATE NOT NULL,
    cohort_date DATE NOT NULL,
    day_1_retention DECIMAL(5,2) NOT NULL DEFAULT 0,
    day_3_retention DECIMAL(5,2) NOT NULL DEFAULT 0,
    day_7_retention DECIMAL(5,2) NOT NULL DEFAULT 0,
    day_14_retention DECIMAL(5,2) NOT NULL DEFAULT 0,
    day_30_retention DECIMAL(5,2) NOT NULL DEFAULT 0,
    cohort_size INT NOT NULL DEFAULT 0,
    create_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uk_stat_cohort (stat_date, cohort_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

DROP TABLE IF EXISTS conversion_funnel;
CREATE TABLE conversion_funnel (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    stat_date DATE NOT NULL,
    funnel_name VARCHAR(64) NOT NULL,
    step_name VARCHAR(64) NOT NULL,
    step_order INT NOT NULL,
    user_count INT NOT NULL DEFAULT 0,
    conversion_rate DECIMAL(5,2) NOT NULL DEFAULT 0,
    drop_off_rate DECIMAL(5,2) NOT NULL DEFAULT 0,
    create_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uk_date_funnel_step (stat_date, funnel_name, step_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

DROP TABLE IF EXISTS event_stats;
CREATE TABLE event_stats (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    stat_date DATE NOT NULL,
    event_type VARCHAR(32) NOT NULL,
    pv INT NOT NULL DEFAULT 0,
    uv INT NOT NULL DEFAULT 0,
    avg_duration DECIMAL(10,2) NOT NULL DEFAULT 0,
    create_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uk_date_event (stat_date, event_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

DROP TABLE IF EXISTS device_stats;
CREATE TABLE device_stats (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    stat_date DATE NOT NULL,
    device_type VARCHAR(32) NOT NULL,
    pv INT NOT NULL DEFAULT 0,
    uv INT NOT NULL DEFAULT 0,
    percentage DECIMAL(5,2) NOT NULL DEFAULT 0,
    create_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uk_date_device (stat_date, device_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

DROP TABLE IF EXISTS region_stats;
CREATE TABLE region_stats (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    stat_date DATE NOT NULL,
    country VARCHAR(64) NOT NULL,
    province VARCHAR(64) NOT NULL,
    city VARCHAR(64) NOT NULL,
    pv INT NOT NULL DEFAULT 0,
    uv INT NOT NULL DEFAULT 0,
    create_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uk_date_region (stat_date, country, province, city)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

DROP TABLE IF EXISTS user_segment;
CREATE TABLE user_segment (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id VARCHAR(64) NOT NULL,
    segment_type VARCHAR(32) NOT NULL,
    segment_name VARCHAR(64) NOT NULL,
    recency_score INT NOT NULL DEFAULT 0,
    frequency_score INT NOT NULL DEFAULT 0,
    monetary_score INT NOT NULL DEFAULT 0,
    activity_level VARCHAR(16) NOT NULL DEFAULT 'low',
    total_events INT NOT NULL DEFAULT 0,
    total_duration INT NOT NULL DEFAULT 0,
    total_purchases INT NOT NULL DEFAULT 0,
    avg_daily_events DECIMAL(10,2) NOT NULL DEFAULT 0,
    active_days INT NOT NULL DEFAULT 0,
    last_active_date DATE,
    first_active_date DATE,
    preferred_device VARCHAR(32),
    preferred_event VARCHAR(32),
    stat_date DATE NOT NULL,
    create_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    update_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_user_segment_date (user_id, segment_type, stat_date),
    INDEX idx_segment_type (segment_type, segment_name),
    INDEX idx_stat_date (stat_date),
    INDEX idx_segment_name (segment_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

DROP TABLE IF EXISTS segment_summary;
CREATE TABLE segment_summary (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    segment_type VARCHAR(32) NOT NULL,
    segment_name VARCHAR(64) NOT NULL,
    user_count INT NOT NULL DEFAULT 0,
    avg_recency DECIMAL(10,2) NOT NULL DEFAULT 0,
    avg_frequency DECIMAL(10,2) NOT NULL DEFAULT 0,
    avg_monetary DECIMAL(10,2) NOT NULL DEFAULT 0,
    avg_events DECIMAL(10,2) NOT NULL DEFAULT 0,
    avg_duration DECIMAL(10,2) NOT NULL DEFAULT 0,
    avg_purchases DECIMAL(10,2) NOT NULL DEFAULT 0,
    purchase_rate DECIMAL(5,2) NOT NULL DEFAULT 0,
    retention_rate DECIMAL(5,2) NOT NULL DEFAULT 0,
    stat_date DATE NOT NULL,
    create_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    update_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_segment_date (segment_type, segment_name, stat_date),
    INDEX idx_stat_date (stat_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

DROP TABLE IF EXISTS realtime_metrics;
CREATE TABLE realtime_metrics (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    metric_key VARCHAR(64) NOT NULL,
    metric_value DECIMAL(16,2) NOT NULL DEFAULT 0,
    window_start DATETIME NOT NULL,
    window_end DATETIME NOT NULL,
    granularity VARCHAR(16) NOT NULL DEFAULT '1min',
    create_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uk_metric_window (metric_key, window_start, granularity),
    INDEX idx_window_end (window_end),
    INDEX idx_metric_key (metric_key)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

DROP TABLE IF EXISTS realtime_event_stream;
CREATE TABLE realtime_event_stream (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id VARCHAR(64) NOT NULL,
    event_type VARCHAR(32) NOT NULL,
    device_type VARCHAR(32),
    province VARCHAR(64),
    city VARCHAR(64),
    duration INT,
    event_time DATETIME NOT NULL,
    processed_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_event_time (event_time),
    INDEX idx_event_type (event_type),
    INDEX idx_processed_time (processed_time)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
