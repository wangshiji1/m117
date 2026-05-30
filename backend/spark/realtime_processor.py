#!/usr/bin/env python
# -*- coding: utf-8 -*-
import os
import sys
import json
import time
import signal
import threading
from datetime import datetime, timedelta
from pyspark.sql import SparkSession
from pyspark.sql.functions import (
    col, count, sum, avg, max as spark_max, min as spark_min,
    lit, when, window, to_timestamp, from_json, expr,
    approx_count_distinct, current_timestamp, struct, to_json
)
from pyspark.sql.types import (
    StructType, StructField, StringType, IntegerType,
    DoubleType, TimestampType, DateType
)
from pyspark import StorageLevel

class RealtimeMetricsProcessor:
    def __init__(self, spark_config=None):
        self.spark = self._create_spark_session(spark_config)
        self.mysql_config = self._load_mysql_config()
        self.running = True
        self.metrics_buffer = []
        self.buffer_lock = threading.Lock()
        self.last_flush_time = time.time()
        self.flush_interval = 5
        
    def _create_spark_session(self, config):
        builder = SparkSession.builder \
            .appName("RealtimeMetricsProcessor") \
            .config("spark.driver.memory", "4g") \
            .config("spark.executor.memory", "8g") \
            .config("spark.executor.cores", "2") \
            .config("spark.sql.shuffle.partitions", "50") \
            .config("spark.sql.adaptive.enabled", "true") \
            .config("spark.sql.adaptive.skewJoin.enabled", "true") \
            .config("spark.sql.adaptive.coalescePartitions.enabled", "true") \
            .config("spark.serializer", "org.apache.spark.serializer.KryoSerializer") \
            .config("spark.sql.parquet.compression.codec", "snappy") \
            .config("spark.io.compression.codec", "snappy") \
            .config("spark.network.timeout", "300s") \
            .config("spark.speculation", "true") \
            .config("spark.streaming.backpressure.enabled", "true") \
            .config("spark.streaming.backpressure.initialRate", "1000") \
            .config("spark.streaming.kafka.maxRatePerPartition", "2000")
        
        if config:
            for k, v in config.items():
                builder.config(k, v)
        
        spark = builder.getOrCreate()
        spark.sparkContext.setLogLevel("WARN")
        return spark
    
    def _load_mysql_config(self):
        return {
            'url': 'jdbc:mysql://localhost:3306/data_platform?useSSL=false&characterEncoding=utf8&serverTimezone=Asia/Shanghai&rewriteBatchedStatements=true&useServerPrepStmts=true&cachePrepStmts=true&prepStmtCacheSize=500&prepStmtCacheSqlLimit=2048&connectTimeout=30000&socketTimeout=30000',
            'user': 'root',
            'password': '123456',
            'driver': 'com.mysql.cj.jdbc.Driver',
            'batchsize': '2000',
            'numPartitions': '5',
            'fetchsize': '2000'
        }
    
    def _get_log_schema(self):
        return StructType([
            StructField("user_id", StringType(), False),
            StructField("event_type", StringType(), False),
            StructField("page_url", StringType(), True),
            StructField("referrer_url", StringType(), True),
            StructField("device_type", StringType(), True),
            StructField("os", StringType(), True),
            StructField("browser", StringType(), True),
            StructField("ip_address", StringType(), True),
            StructField("country", StringType(), True),
            StructField("province", StringType(), True),
            StructField("city", StringType(), True),
            StructField("session_id", StringType(), True),
            StructField("duration", IntegerType(), True),
            StructField("event_time", StringType(), False)
        ])
    
    def _insert_into_mysql(self, df, table_name, mode="append"):
        try:
            row_count = df.count()
            if row_count == 0:
                return
            
            target_partitions = max(2, min(10, row_count // 5000))
            df = df.repartition(target_partitions)
            
            df.write \
                .format("jdbc") \
                .option("url", self.mysql_config['url']) \
                .option("dbtable", table_name) \
                .option("user", self.mysql_config['user']) \
                .option("password", self.mysql_config['password']) \
                .option("driver", self.mysql_config['driver']) \
                .option("batchsize", self.mysql_config['batchsize']) \
                .option("numPartitions", self.mysql_config['numPartitions']) \
                .option("fetchsize", self.mysql_config['fetchsize']) \
                .mode(mode) \
                .save()
            
            print(f"[OK] Inserted {row_count} rows into {table_name}")
        except Exception as e:
            print(f"[ERROR] Failed to insert into {table_name}: {str(e)[:200]}")
    
    def process_kafka_stream(self, kafka_brokers="localhost:9092", topic="user_behavior",
                             checkpoint_location="/tmp/spark_realtime_checkpoint"):
        print("=" * 60)
        print("REALTIME METRICS PROCESSOR - KAFKA STREAM")
        print(f"Kafka brokers: {kafka_brokers}")
        print(f"Topic: {topic}")
        print("=" * 60)
        
        schema = self._get_log_schema()
        
        kafka_df = self.spark \
            .readStream \
            .format("kafka") \
            .option("kafka.bootstrap.servers", kafka_brokers) \
            .option("subscribe", topic) \
            .option("startingOffsets", "latest") \
            .option("maxOffsetsPerTrigger", 10000) \
            .option("kafka.fetch.max.bytes", "5242880") \
            .option("kafka.max.partition.fetch.bytes", "1048576") \
            .option("failOnDataLoss", "false") \
            .load()
        
        parsed_df = kafka_df \
            .select(
                from_json(
                    col("value").cast("string"),
                    schema
                ).alias("data")
            ) \
            .select("data.*") \
            .filter(col("user_id").isNotNull() & col("event_type").isNotNull()) \
            .withColumn("event_time", to_timestamp(col("event_time"))) \
            .withColumn("processed_time", current_timestamp()) \
            .filter(col("event_time").isNotNull())
        
        raw_stream_query = parsed_df \
            .select(
                "user_id", "event_type", "device_type",
                "province", "city", "duration", "event_time", "processed_time"
            ) \
            .writeStream \
            .format("foreachBatch") \
            .foreachBatch(self._process_raw_batch) \
            .option("checkpointLocation", f"{checkpoint_location}/raw_events") \
            .trigger(processingTime="5 seconds") \
            .queryName("raw_event_stream") \
            .start()
        
        metrics_1min_query = parsed_df \
            .withWatermark("event_time", "2 minutes") \
            .groupBy(
                window(col("event_time"), "1 minute"),
                col("event_type")
            ) \
            .agg(
                count("*").alias("event_count"),
                approx_count_distinct("user_id", 0.05).alias("unique_users"),
                avg("duration").alias("avg_duration"),
                sum("duration").alias("total_duration")
            ) \
            .select(
                col("window.start").alias("window_start"),
                col("window.end").alias("window_end"),
                col("event_type").alias("metric_key"),
                col("event_count").alias("metric_value"),
                lit("1min").alias("granularity"),
                col("unique_users"),
                col("avg_duration"),
                col("total_duration")
            ) \
            .writeStream \
            .format("foreachBatch") \
            .foreachBatch(self._process_1min_metrics) \
            .option("checkpointLocation", f"{checkpoint_location}/metrics_1min") \
            .trigger(processingTime="10 seconds") \
            .queryName("metrics_1min") \
            .start()
        
        online_users_query = parsed_df \
            .withWatermark("event_time", "3 minutes") \
            .groupBy(window(col("event_time"), "1 minute")) \
            .agg(
                approx_count_distinct("user_id", 0.05).alias("online_users"),
                count("*").alias("total_events")
            ) \
            .select(
                lit("online_users").alias("metric_key"),
                col("online_users").alias("metric_value"),
                col("window.start").alias("window_start"),
                col("window.end").alias("window_end"),
                lit("1min").alias("granularity"),
                col("total_events")
            ) \
            .writeStream \
            .format("foreachBatch") \
            .foreachBatch(self._process_online_users) \
            .option("checkpointLocation", f"{checkpoint_location}/online_users") \
            .trigger(processingTime="5 seconds") \
            .queryName("online_users") \
            .start()
        
        device_realtime_query = parsed_df \
            .withWatermark("event_time", "3 minutes") \
            .groupBy(
                window(col("event_time"), "5 minutes"),
                col("device_type")
            ) \
            .agg(
                count("*").alias("event_count"),
                approx_count_distinct("user_id", 0.05).alias("unique_users")
            ) \
            .select(
                col("device_type").alias("metric_key"),
                col("unique_users").alias("metric_value"),
                col("window.start").alias("window_start"),
                col("window.end").alias("window_end"),
                lit("5min").alias("granularity"),
                col("event_count")
            ) \
            .writeStream \
            .format("foreachBatch") \
            .foreachBatch(self._process_device_realtime) \
            .option("checkpointLocation", f"{checkpoint_location}/device_realtime") \
            .trigger(processingTime="10 seconds") \
            .queryName("device_realtime") \
            .start()
        
        print("[OK] All streaming queries started")
        print("  - raw_event_stream (5s trigger)")
        print("  - metrics_1min (10s trigger)")
        print("  - online_users (5s trigger)")
        print("  - device_realtime (10s trigger)")
        
        try:
            self.spark.streams.awaitAnyTermination()
        except KeyboardInterrupt:
            print("\n[INFO] Stopping streaming queries...")
            for query in self.spark.streams.active:
                query.stop()
            print("[OK] All streaming queries stopped")
    
    def process_socket_stream(self, host="localhost", port=9999,
                              checkpoint_location="/tmp/spark_realtime_checkpoint"):
        print("=" * 60)
        print("REALTIME METRICS PROCESSOR - SOCKET STREAM")
        print(f"Socket: {host}:{port}")
        print("=" * 60)
        
        schema = self._get_log_schema()
        
        lines = self.spark \
            .readStream \
            .format("socket") \
            .option("host", host) \
            .option("port", port) \
            .load()
        
        parsed_df = lines \
            .select(
                from_json(col("value"), schema).alias("data")
            ) \
            .select("data.*") \
            .filter(col("user_id").isNotNull() & col("event_type").isNotNull()) \
            .withColumn("event_time", to_timestamp(col("event_time"))) \
            .withColumn("processed_time", current_timestamp()) \
            .filter(col("event_time").isNotNull())
        
        raw_stream_query = parsed_df \
            .select(
                "user_id", "event_type", "device_type",
                "province", "city", "duration", "event_time", "processed_time"
            ) \
            .writeStream \
            .format("foreachBatch") \
            .foreachBatch(self._process_raw_batch) \
            .option("checkpointLocation", f"{checkpoint_location}/raw_events") \
            .trigger(processingTime="5 seconds") \
            .queryName("raw_event_stream") \
            .start()
        
        metrics_1min_query = parsed_df \
            .withWatermark("event_time", "2 minutes") \
            .groupBy(
                window(col("event_time"), "1 minute"),
                col("event_type")
            ) \
            .agg(
                count("*").alias("event_count"),
                approx_count_distinct("user_id", 0.05).alias("unique_users"),
                avg("duration").alias("avg_duration"),
                sum("duration").alias("total_duration")
            ) \
            .select(
                col("window.start").alias("window_start"),
                col("window.end").alias("window_end"),
                col("event_type").alias("metric_key"),
                col("event_count").alias("metric_value"),
                lit("1min").alias("granularity"),
                col("unique_users"),
                col("avg_duration"),
                col("total_duration")
            ) \
            .writeStream \
            .format("foreachBatch") \
            .foreachBatch(self._process_1min_metrics) \
            .option("checkpointLocation", f"{checkpoint_location}/metrics_1min") \
            .trigger(processingTime="10 seconds") \
            .queryName("metrics_1min") \
            .start()
        
        online_users_query = parsed_df \
            .withWatermark("event_time", "3 minutes") \
            .groupBy(window(col("event_time"), "1 minute")) \
            .agg(
                approx_count_distinct("user_id", 0.05).alias("online_users"),
                count("*").alias("total_events")
            ) \
            .select(
                lit("online_users").alias("metric_key"),
                col("online_users").alias("metric_value"),
                col("window.start").alias("window_start"),
                col("window.end").alias("window_end"),
                lit("1min").alias("granularity"),
                col("total_events")
            ) \
            .writeStream \
            .format("foreachBatch") \
            .foreachBatch(self._process_online_users) \
            .option("checkpointLocation", f"{checkpoint_location}/online_users") \
            .trigger(processingTime="5 seconds") \
            .queryName("online_users") \
            .start()
        
        print("[OK] All streaming queries started")
        
        try:
            self.spark.streams.awaitAnyTermination()
        except KeyboardInterrupt:
            print("\n[INFO] Stopping streaming queries...")
            for query in self.spark.streams.active:
                query.stop()
    
    def process_file_stream(self, log_directory, checkpoint_location="/tmp/spark_realtime_checkpoint"):
        print("=" * 60)
        print("REALTIME METRICS PROCESSOR - FILE STREAM")
        print(f"Watching directory: {log_directory}")
        print("=" * 60)
        
        schema = self._get_log_schema()
        
        file_df = self.spark \
            .readStream \
            .schema(schema) \
            .option("maxFilesPerTrigger", 10) \
            .option("latestFirst", "true") \
            .option("cleanSource", "archive") \
            .option("sourceArchiveDir", f"{log_directory}/_archive") \
            .json(log_directory)
        
        parsed_df = file_df \
            .filter(col("user_id").isNotNull() & col("event_type").isNotNull()) \
            .withColumn("event_time", to_timestamp(col("event_time"))) \
            .withColumn("processed_time", current_timestamp()) \
            .filter(col("event_time").isNotNull())
        
        raw_stream_query = parsed_df \
            .select(
                "user_id", "event_type", "device_type",
                "province", "city", "duration", "event_time", "processed_time"
            ) \
            .writeStream \
            .format("foreachBatch") \
            .foreachBatch(self._process_raw_batch) \
            .option("checkpointLocation", f"{checkpoint_location}/raw_events") \
            .trigger(processingTime="5 seconds") \
            .queryName("raw_event_stream") \
            .start()
        
        metrics_1min_query = parsed_df \
            .withWatermark("event_time", "2 minutes") \
            .groupBy(
                window(col("event_time"), "1 minute"),
                col("event_type")
            ) \
            .agg(
                count("*").alias("event_count"),
                approx_count_distinct("user_id", 0.05).alias("unique_users"),
                avg("duration").alias("avg_duration"),
                sum("duration").alias("total_duration")
            ) \
            .select(
                col("window.start").alias("window_start"),
                col("window.end").alias("window_end"),
                col("event_type").alias("metric_key"),
                col("event_count").alias("metric_value"),
                lit("1min").alias("granularity"),
                col("unique_users"),
                col("avg_duration"),
                col("total_duration")
            ) \
            .writeStream \
            .format("foreachBatch") \
            .foreachBatch(self._process_1min_metrics) \
            .option("checkpointLocation", f"{checkpoint_location}/metrics_1min") \
            .trigger(processingTime="10 seconds") \
            .queryName("metrics_1min") \
            .start()
        
        online_users_query = parsed_df \
            .withWatermark("event_time", "3 minutes") \
            .groupBy(window(col("event_time"), "1 minute")) \
            .agg(
                approx_count_distinct("user_id", 0.05).alias("online_users"),
                count("*").alias("total_events")
            ) \
            .select(
                lit("online_users").alias("metric_key"),
                col("online_users").alias("metric_value"),
                col("window.start").alias("window_start"),
                col("window.end").alias("window_end"),
                lit("1min").alias("granularity"),
                col("total_events")
            ) \
            .writeStream \
            .format("foreachBatch") \
            .foreachBatch(self._process_online_users) \
            .option("checkpointLocation", f"{checkpoint_location}/online_users") \
            .trigger(processingTime="5 seconds") \
            .queryName("online_users") \
            .start()
        
        device_realtime_query = parsed_df \
            .withWatermark("event_time", "3 minutes") \
            .groupBy(
                window(col("event_time"), "5 minutes"),
                col("device_type")
            ) \
            .agg(
                count("*").alias("event_count"),
                approx_count_distinct("user_id", 0.05).alias("unique_users")
            ) \
            .select(
                col("device_type").alias("metric_key"),
                col("unique_users").alias("metric_value"),
                col("window.start").alias("window_start"),
                col("window.end").alias("window_end"),
                lit("5min").alias("granularity"),
                col("event_count")
            ) \
            .writeStream \
            .format("foreachBatch") \
            .foreachBatch(self._process_device_realtime) \
            .option("checkpointLocation", f"{checkpoint_location}/device_realtime") \
            .trigger(processingTime="10 seconds") \
            .queryName("device_realtime") \
            .start()
        
        print("[OK] All streaming queries started")
        
        try:
            self.spark.streams.awaitAnyTermination()
        except KeyboardInterrupt:
            print("\n[INFO] Stopping streaming queries...")
            for query in self.spark.streams.active:
                query.stop()
    
    def _process_raw_batch(self, batch_df, batch_id):
        if batch_df.count() == 0:
            return
        
        try:
            self._insert_into_mysql(batch_df, "realtime_event_stream", "append")
            row_count = batch_df.count()
            print(f"[BATCH {batch_id}] Processed {row_count} raw events")
        except Exception as e:
            print(f"[ERROR] Raw batch {batch_id} failed: {str(e)[:200]}")
    
    def _process_1min_metrics(self, batch_df, batch_id):
        if batch_df.count() == 0:
            return
        
        try:
            metrics_df = batch_df.select(
                "metric_key", "metric_value",
                "window_start", "window_end", "granularity"
            )
            self._insert_into_mysql(metrics_df, "realtime_metrics", "append")
            
            batch_df.show(5, truncate=False)
            print(f"[BATCH {batch_id}] Inserted 1-min metrics")
        except Exception as e:
            print(f"[ERROR] 1min metrics batch {batch_id} failed: {str(e)[:200]}")
    
    def _process_online_users(self, batch_df, batch_id):
        if batch_df.count() == 0:
            return
        
        try:
            metrics_df = batch_df.select(
                "metric_key", "metric_value",
                "window_start", "window_end", "granularity"
            )
            self._insert_into_mysql(metrics_df, "realtime_metrics", "append")
            
            batch_df.show(5, truncate=False)
            print(f"[BATCH {batch_id}] Online users updated")
        except Exception as e:
            print(f"[ERROR] Online users batch {batch_id} failed: {str(e)[:200]}")
    
    def _process_device_realtime(self, batch_df, batch_id):
        if batch_df.count() == 0:
            return
        
        try:
            metrics_df = batch_df.select(
                "metric_key", "metric_value",
                "window_start", "window_end", "granularity"
            )
            self._insert_into_mysql(metrics_df, "realtime_metrics", "append")
            print(f"[BATCH {batch_id}] Device realtime metrics updated")
        except Exception as e:
            print(f"[ERROR] Device realtime batch {batch_id} failed: {str(e)[:200]}")
    
    def stop(self):
        self.running = False
        for query in self.spark.streams.active:
            query.stop()
        self.spark.stop()
        print("[OK] Realtime processor stopped")


class SimulatedRealtimeSource:
    def __init__(self, mysql_config=None):
        self.mysql_config = mysql_config or {
            'host': 'localhost',
            'port': 3306,
            'user': 'root',
            'password': '123456',
            'database': 'data_platform',
            'charset': 'utf8mb4',
            'autocommit': True
        }
        self.running = True
    
    def start(self, interval=2, events_per_batch=50):
        import pymysql
        import random
        
        event_types = ['page_view', 'click', 'add_to_cart', 'checkout', 'purchase',
                       'search', 'share', 'favorite', 'comment', 'login']
        device_types = ['mobile', 'desktop', 'tablet']
        provinces = ['北京', '上海', '广东', '浙江', '江苏', '四川', '湖北', '福建', '山东', '河南']
        cities_map = {
            '北京': ['北京'], '上海': ['上海'], '广东': ['广州', '深圳', '东莞'],
            '浙江': ['杭州', '宁波', '温州'], '江苏': ['南京', '苏州', '无锡'],
            '四川': ['成都', '绵阳'], '湖北': ['武汉', '宜昌'],
            '福建': ['福州', '厦门'], '山东': ['济南', '青岛'],
            '河南': ['郑州', '洛阳']
        }
        
        print(f"[START] Simulated realtime source: {events_per_batch} events per {interval}s")
        
        conn = pymysql.connect(**self.mysql_config)
        
        try:
            while self.running:
                now = datetime.now()
                batch_data = []
                
                for _ in range(events_per_batch):
                    user_id = f"user_{random.randint(1, 5000):05d}"
                    event_type = random.choices(event_types, 
                                                weights=[40, 25, 12, 8, 5, 5, 2, 1, 1, 1])[0]
                    device_type = random.choice(device_types)
                    province = random.choice(provinces)
                    city = random.choice(cities_map[province])
                    duration = random.randint(1, 600) if event_type != 'login' else 0
                    
                    event_time = now - timedelta(seconds=random.randint(0, 60))
                    
                    batch_data.append((user_id, event_type, device_type, province, city,
                                       duration, event_time))
                
                with conn.cursor() as cursor:
                    cursor.executemany(
                        """INSERT INTO realtime_event_stream 
                           (user_id, event_type, device_type, province, city, duration, event_time)
                           VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                        batch_data
                    )
                
                self._update_realtime_metrics(conn, now)
                
                print(f"[{now.strftime('%H:%M:%S')}] Generated {len(batch_data)} events")
                time.sleep(interval)
                
        except KeyboardInterrupt:
            print("\n[INFO] Stopping simulated source...")
        finally:
            conn.close()
    
    def _update_realtime_metrics(self, conn, now):
        import pymysql
        
        with conn.cursor() as cursor:
            cursor.execute("SET SESSION max_execution_time = 5000")
            
            cursor.execute("""
                SELECT COUNT(*) as total_events,
                       COUNT(DISTINCT user_id) as online_users,
                       AVG(duration) as avg_duration
                FROM realtime_event_stream
                WHERE event_time >= %s
            """, (now - timedelta(minutes=1),))
            
            result = cursor.fetchone()
            
            if result and result[0] > 0:
                window_start = now - timedelta(minutes=1)
                window_end = now
                
                cursor.execute("""
                    INSERT INTO realtime_metrics 
                    (metric_key, metric_value, window_start, window_end, granularity)
                    VALUES (%s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE metric_value = VALUES(metric_value)
                """, ('online_users', result[1], window_start, window_end, '1min'))
                
                cursor.execute("""
                    INSERT INTO realtime_metrics 
                    (metric_key, metric_value, window_start, window_end, granularity)
                    VALUES (%s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE metric_value = VALUES(metric_value)
                """, ('events_per_min', result[0], window_start, window_end, '1min'))
                
                if result[2]:
                    cursor.execute("""
                        INSERT INTO realtime_metrics 
                        (metric_key, metric_value, window_start, window_end, granularity)
                        VALUES (%s, %s, %s, %s, %s)
                        ON DUPLICATE KEY UPDATE metric_value = VALUES(metric_value)
                    """, ('avg_duration', round(result[2], 2), window_start, window_end, '1min'))
            
            cursor.execute("""
                SELECT event_type, COUNT(*) as cnt
                FROM realtime_event_stream
                WHERE event_time >= %s
                GROUP BY event_type
            """, (now - timedelta(minutes=1),))
            
            event_results = cursor.fetchall()
            for row in event_results:
                cursor.execute("""
                    INSERT INTO realtime_metrics 
                    (metric_key, metric_value, window_start, window_end, granularity)
                    VALUES (%s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE metric_value = VALUES(metric_value)
                """, (f"event_{row[0]}", row[1], now - timedelta(minutes=1), now, '1min'))
            
            cursor.execute("""
                SELECT device_type, COUNT(DISTINCT user_id) as cnt
                FROM realtime_event_stream
                WHERE event_time >= %s
                GROUP BY device_type
            """, (now - timedelta(minutes=5),))
            
            device_results = cursor.fetchall()
            for row in device_results:
                cursor.execute("""
                    INSERT INTO realtime_metrics 
                    (metric_key, metric_value, window_start, window_end, granularity)
                    VALUES (%s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE metric_value = VALUES(metric_value)
                """, (f"device_{row[0]}", row[1], now - timedelta(minutes=5), now, '5min'))
        
        conn.commit()
    
    def stop(self):
        self.running = False


def main():
    source_type = sys.argv[1] if len(sys.argv) > 1 else "simulate"
    
    if source_type == "kafka":
        brokers = sys.argv[2] if len(sys.argv) > 2 else "localhost:9092"
        topic = sys.argv[3] if len(sys.argv) > 3 else "user_behavior"
        processor = RealtimeMetricsProcessor()
        processor.process_kafka_stream(brokers, topic)
    elif source_type == "socket":
        host = sys.argv[2] if len(sys.argv) > 2 else "localhost"
        port = int(sys.argv[3]) if len(sys.argv) > 3 else 9999
        processor = RealtimeMetricsProcessor()
        processor.process_socket_stream(host, port)
    elif source_type == "file":
        log_dir = sys.argv[2] if len(sys.argv) > 2 else "/tmp/realtime_logs"
        processor = RealtimeMetricsProcessor()
        processor.process_file_stream(log_dir)
    elif source_type == "simulate":
        print("=" * 60)
        print("SIMULATED REALTIME DATA SOURCE")
        print("This simulates real-time events without Spark Streaming.")
        print("Use for development and testing.")
        print("=" * 60)
        simulator = SimulatedRealtimeSource()
        simulator.start(interval=2, events_per_batch=50)
    else:
        print("Usage: python realtime_processor.py [kafka|socket|file|simulate] [args...]")
        print("  kafka   - Read from Kafka topic")
        print("  socket  - Read from TCP socket")
        print("  file    - Watch directory for new files")
        print("  simulate - Generate simulated data (default)")
        sys.exit(1)


if __name__ == "__main__":
    main()
