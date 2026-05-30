#!/usr/bin/env python
# -*- coding: utf-8 -*-
import os
import sys
import time
import random
from datetime import datetime, timedelta
from functools import reduce
from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.functions import col, count, countDistinct, sum, avg, max, min, datediff, lit, when, row_number, to_date, desc, lag, first, coalesce, broadcast, expr, approx_count_distinct, concat
from pyspark.sql.window import Window
from pyspark.sql.types import StructType, StructField, StringType, IntegerType, TimestampType, DateType
from pyspark import StorageLevel

class PerformanceMonitor:
    def __init__(self):
        self.start_time = time.time()
        self.stages = {}
    
    def start_stage(self, stage_name):
        self.stages[stage_name] = {'start': time.time(), 'end': None, 'duration': None}
        print(f"\n{'='*60}")
        print(f"[STAGE START] {stage_name}")
        print(f"{'='*60}")
    
    def end_stage(self, stage_name, records_processed=0):
        if stage_name in self.stages:
            self.stages[stage_name]['end'] = time.time()
            self.stages[stage_name]['duration'] = self.stages[stage_name]['end'] - self.stages[stage_name]['start']
            self.stages[stage_name]['records'] = records_processed
            print(f"\n[STAGE END] {stage_name}")
            print(f"  Duration: {self.stages[stage_name]['duration']:.2f}s")
            if records_processed > 0:
                print(f"  Records: {records_processed:,}")
                print(f"  Throughput: {records_processed / self.stages[stage_name]['duration']:.0f} records/s")
    
    def print_summary(self):
        print(f"\n{'='*60}")
        print("PERFORMANCE SUMMARY")
        print(f"{'='*60}")
        total_duration = 0
        for stage, info in self.stages.items():
            if info['duration']:
                total_duration += info['duration']
                print(f"  {stage:<40} {info['duration']:>8.2f}s")
        print(f"{'='*60}")
        print(f"  TOTAL DURATION: {total_duration:.2f}s")
        print(f"  {'='*60}\n")

class UserBehaviorAnalyzer:
    def __init__(self, spark_config=None, enable_optimization=True):
        self.enable_optimization = enable_optimization
        self.monitor = PerformanceMonitor()
        self.spark = self._create_spark_session(spark_config)
        self.mysql_config = self._load_mysql_config()
        
    def _create_spark_session(self, config):
        self.monitor.start_stage("Creating Spark Session")
        
        builder = SparkSession.builder \
            .appName("UserBehaviorAnalyzer_Optimized")
        
        if self.enable_optimization:
            builder = builder \
                .config("spark.driver.memory", "8g") \
                .config("spark.driver.cores", "4") \
                .config("spark.executor.memory", "16g") \
                .config("spark.executor.cores", "4") \
                .config("spark.executor.instances", "4") \
                .config("spark.memory.fraction", "0.75") \
                .config("spark.memory.storageFraction", "0.25") \
                .config("spark.sql.shuffle.partitions", "200") \
                .config("spark.default.parallelism", "200") \
                .config("spark.sql.adaptive.enabled", "true") \
                .config("spark.sql.adaptive.skewJoin.enabled", "true") \
                .config("spark.sql.adaptive.coalescePartitions.enabled", "true") \
                .config("spark.sql.adaptive.localShuffleReader.enabled", "true") \
                .config("spark.sql.autoBroadcastJoinThreshold", "100MB") \
                .config("spark.serializer", "org.apache.spark.serializer.KryoSerializer") \
                .config("spark.kryoserializer.buffer.max", "512m") \
                .config("spark.kryo.registrationRequired", "false") \
                .config("spark.sql.inMemoryColumnarStorage.compressed", "true") \
                .config("spark.sql.inMemoryColumnarStorage.batchSize", "10000") \
                .config("spark.sql.parquet.compression.codec", "snappy") \
                .config("spark.io.compression.codec", "snappy") \
                .config("spark.rdd.compress", "true") \
                .config("spark.shuffle.compress", "true") \
                .config("spark.shuffle.spill.compress", "true") \
                .config("spark.shuffle.file.buffer", "64k") \
                .config("spark.reducer.maxSizeInFlight", "96MB") \
                .config("spark.network.timeout", "600s") \
                .config("spark.core.connection.ack.wait.timeout", "300s") \
                .config("spark.storage.blockManagerSlaveTimeoutMs", "300000") \
                .config("spark.sql.files.maxPartitionBytes", "128MB") \
                .config("spark.sql.files.openCostInBytes", "4MB") \
                .config("spark.sql.parquet.filterPushdown", "true") \
                .config("spark.sql.parquet.recordLevelFilter.enabled", "true") \
                .config("spark.task.cpus", "1") \
                .config("spark.speculation", "true") \
                .config("spark.speculation.multiplier", "2.5") \
                .config("spark.speculation.quantile", "0.9") \
                .config("spark.dynamicAllocation.enabled", "true") \
                .config("spark.dynamicAllocation.minExecutors", "2") \
                .config("spark.dynamicAllocation.maxExecutors", "8") \
                .config("spark.dynamicAllocation.executorIdleTimeout", "120s")
        
        if config:
            for k, v in config.items():
                builder.config(k, v)
                
        spark = builder.getOrCreate()
        
        if self.enable_optimization:
            spark.sparkContext.setLogLevel("WARN")
        
        self.monitor.end_stage("Creating Spark Session")
        return spark
    
    def _load_mysql_config(self):
        return {
            'url': 'jdbc:mysql://localhost:3306/data_platform?useSSL=false&characterEncoding=utf8&serverTimezone=Asia/Shanghai&rewriteBatchedStatements=true&useServerPrepStmts=true&cachePrepStmts=true&prepStmtCacheSize=1000&prepStmtCacheSqlLimit=2048&connectTimeout=60000&socketTimeout=60000',
            'user': 'root',
            'password': '123456',
            'driver': 'com.mysql.cj.jdbc.Driver',
            'batchsize': '5000',
            'numPartitions': '10',
            'fetchsize': '5000'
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
    
    def _salt_user_id(self, df, num_partitions=200):
        salt_expr = concat(lit(random.randint(0, num_partitions-1)), lit("_"), col("user_id"))
        return df.withColumn("salted_user_id", salt_expr)
    
    def _handle_data_skew(self, df, group_cols, skew_threshold=100000):
        if not self.enable_optimization:
            return df
        
        key_counts = df.groupBy(group_cols).count().filter(col("count") > skew_threshold)
        
        if key_counts.count() > 0:
            print(f"  [INFO] Detected {key_counts.count()} skewed keys, applying salting...")
            
            if "user_id" in group_cols:
                df = self._salt_user_id(df)
                df = df.withColumn("user_id_original", col("user_id"))
                df = df.withColumn("user_id", col("salted_user_id"))
            
        return df
    
    def _repartition_if_needed(self, df, num_partitions=None):
        if not self.enable_optimization:
            return df
        
        current_partitions = df.rdd.getNumPartitions()
        
        if num_partitions is None:
            count = df.count()
            target_partitions = max(200, min(2000, count // 50000))
        else:
            target_partitions = num_partitions
        
        if abs(current_partitions - target_partitions) > target_partitions * 0.3:
            print(f"  [INFO] Repartitioning from {current_partitions} to {target_partitions} partitions")
            df = df.repartition(target_partitions)
        
        return df
    
    def _optimize_cache(self, df, storage_level=None):
        if not self.enable_optimization:
            return df.cache()
        
        if storage_level is None:
            storage_level = StorageLevel.MEMORY_AND_DISK_SER
        
        count = df.count()
        
        if count > 1000000:
            print(f"  [INFO] Caching {count:,} records with {storage_level}")
            df = df.persist(storage_level)
        else:
            df = df.cache()
        
        return df
    
    def load_logs(self, log_path, start_date=None, end_date=None, incremental=False):
        self.monitor.start_stage("Loading Logs")
        
        schema = self._get_log_schema()
        
        reader = self.spark.read.schema(schema)
        
        if self.enable_optimization:
            reader = reader.option("mode", "DROPMALFORMED") \
                         .option("columnNameOfCorruptRecord", "_corrupt_record")
        
        df = reader.json(log_path)
        
        df = df.withColumn("event_time", col("event_time").cast(TimestampType()))
        df = df.withColumn("event_date", to_date(col("event_time")))
        
        if start_date:
            df = df.filter(col("event_date") >= lit(start_date))
        if end_date:
            df = df.filter(col("event_date") <= lit(end_date))
        
        df = df.filter(col("user_id").isNotNull() & 
                       col("event_time").isNotNull() & 
                       col("event_type").isNotNull())
        
        df = df.dropDuplicates(["user_id", "event_time", "event_type"])
        
        if self.enable_optimization:
            df = df.repartition(200, "event_date")
            
            if df.count() > 1000000:
                df = self._optimize_cache(df, StorageLevel.MEMORY_AND_DISK_SER)
            else:
                df = df.cache()
        
        total_records = df.count()
        print(f"Loaded {total_records:,} log records")
        
        self.monitor.end_stage("Loading Logs", total_records)
        return df
    
    def insert_into_mysql(self, df, table_name, mode="append", retry_count=3):
        self.monitor.start_stage(f"Inserting into {table_name}")
        
        if self.enable_optimization:
            total_rows = df.count()
            target_partitions = max(5, min(20, total_rows // 10000))
            df = df.repartition(target_partitions)
        
        for attempt in range(retry_count):
            try:
                writer = df.write \
                    .format("jdbc") \
                    .option("url", self.mysql_config['url']) \
                    .option("dbtable", table_name) \
                    .option("user", self.mysql_config['user']) \
                    .option("password", self.mysql_config['password']) \
                    .option("driver", self.mysql_config['driver']) \
                    .option("batchsize", self.mysql_config['batchsize']) \
                    .option("numPartitions", self.mysql_config['numPartitions']) \
                    .option("fetchsize", self.mysql_config['fetchsize']) \
                    .option("truncate", "true") \
                    .mode(mode)
                
                if mode == "overwrite":
                    writer = writer.option("truncate", "true")
                
                writer.save()
                
                print(f"Successfully inserted data into {table_name}")
                self.monitor.end_stage(f"Inserting into {table_name}", total_rows if self.enable_optimization else 0)
                return
                
            except Exception as e:
                if attempt < retry_count - 1:
                    wait_time = (attempt + 1) * 10
                    print(f"  [WARNING] Insert failed (attempt {attempt+1}/{retry_count}), retrying in {wait_time}s...")
                    print(f"  Error: {str(e)[:200]}")
                    time.sleep(wait_time)
                else:
                    print(f"  [ERROR] Failed to insert into {table_name} after {retry_count} attempts")
                    raise e
    
    def insert_behavior_logs(self, df):
        log_df = df.select(
            "user_id", "event_type", "page_url", "referrer_url",
            "device_type", "os", "browser", "ip_address",
            "country", "province", "city", "session_id",
            "duration", "event_time"
        )
        self.insert_into_mysql(log_df, "user_behavior_log", "append")
    
    def calculate_daily_activity(self, df):
        self.monitor.start_stage("Calculating Daily Activity")
        
        if self.enable_optimization:
            base_df = df.select("event_date", "user_id", "session_id", "duration")
            base_df = self._repartition_if_needed(base_df, 200)
        else:
            base_df = df
        
        daily_df = base_df.groupBy("event_date").agg(
            approx_count_distinct("user_id", rsd=0.05).alias("dau"),
            count("*").alias("pv"),
            approx_count_distinct("session_id", rsd=0.05).alias("uv"),
            avg("duration").alias("avg_duration")
        )
        
        if self.enable_optimization:
            daily_df = daily_df.checkpoint()
        
        daily_df = daily_df.orderBy("event_date")
        
        daily_df = daily_df.withColumn(
            "row_num",
            row_number().over(Window.orderBy("event_date"))
        )
        
        daily_df.cache()
        
        first_visit_df = df.select("user_id", "event_date") \
            .groupBy("user_id").agg(
                min("event_date").alias("first_visit_date")
            )
        
        if self.enable_optimization:
            first_visit_df = broadcast(first_visit_df)
        
        new_users_df = first_visit_df.groupBy("first_visit_date").agg(
            countDistinct("user_id").alias("new_users")
        )
        
        daily_df = daily_df.join(
            new_users_df,
            daily_df.event_date == new_users_df.first_visit_date,
            "left"
        )
        
        def calculate_rolling_uv(window_days, col_name):
            window_spec = Window.orderBy("event_date").rowsBetween(-(window_days-1), 0)
            
            daily_df.createOrReplaceTempView("daily_with_row")
            
            query = f"""
                SELECT 
                    t1.event_date,
                    COUNT(DISTINCT t2.user_id) as {col_name}
                FROM daily_with_row t1
                CROSS JOIN (
                    SELECT DISTINCT user_id, event_date
                    FROM base_df_view
                ) t2
                WHERE t2.event_date BETWEEN DATE_SUB(t1.event_date, {window_days-1}) AND t1.event_date
                GROUP BY t1.event_date
            """
            
            return self.spark.sql(query)
        
        if self.enable_optimization:
            user_dates_df = df.select("user_id", "event_date").distinct()
            user_dates_df.createOrReplaceTempView("user_dates")
            daily_df.createOrReplaceTempView("daily_dates")
            
            wau_query = """
                SELECT 
                    d.event_date,
                    approx_count_distinct(u.user_id, 0.05) as wau
                FROM daily_dates d
                LEFT JOIN user_dates u 
                    ON u.event_date BETWEEN DATE_SUB(d.event_date, 6) AND d.event_date
                GROUP BY d.event_date
            """
            
            mau_query = """
                SELECT 
                    d.event_date,
                    approx_count_distinct(u.user_id, 0.05) as mau
                FROM daily_dates d
                LEFT JOIN user_dates u 
                    ON u.event_date BETWEEN DATE_SUB(d.event_date, 29) AND d.event_date
                GROUP BY d.event_date
            """
            
            wau_df = self.spark.sql(wau_query).repartition(20)
            mau_df = self.spark.sql(mau_query).repartition(20)
            
            daily_df = daily_df.join(broadcast(wau_df), "event_date", "left")
            daily_df = daily_df.join(broadcast(mau_df), "event_date", "left")
        else:
            window_7d = Window.orderBy("event_date").rowsBetween(-6, 0)
            window_30d = Window.orderBy("event_date").rowsBetween(-29, 0)
            
            daily_df = daily_df.withColumn(
                "wau",
                countDistinct("user_id").over(window_7d)
            )
            daily_df = daily_df.withColumn(
                "mau",
                countDistinct("user_id").over(window_30d)
            )
        
        result_df = daily_df.select(
            col("event_date").alias("stat_date"),
            "dau", "wau", "mau", "pv", "uv",
            when(col("new_users").isNull(), 0).otherwise(col("new_users")).alias("new_users"),
            col("avg_duration").cast("decimal(10,2)"),
            lit(0).cast("decimal(5,2)").alias("bounce_rate")
        ).orderBy("stat_date")
        
        total_rows = result_df.count()
        self.monitor.end_stage("Calculating Daily Activity", total_rows)
        return result_df
    
    def calculate_retention_rate(self, df):
        self.monitor.start_stage("Calculating Retention Rate")
        
        if self.enable_optimization:
            base_df = df.select("user_id", "event_date").distinct()
            base_df = self._repartition_if_needed(base_df, 200)
            base_df = self._optimize_cache(base_df)
        else:
            base_df = df.select("user_id", "event_date").distinct()
        
        first_visit_df = base_df.groupBy("user_id").agg(
            min("event_date").alias("cohort_date")
        )
        
        if self.enable_optimization:
            first_visit_df = broadcast(first_visit_df)
        
        cohort_df = base_df.join(
            first_visit_df,
            "user_id",
            "inner"
        )
        
        if self.enable_optimization:
            cohort_df = self._repartition_if_needed(cohort_df, 200)
            cohort_df = self._optimize_cache(cohort_df)
        
        retention_df = cohort_df.groupBy("event_date", "cohort_date").agg(
            countDistinct("user_id").alias("active_users")
        )
        
        cohort_size_df = first_visit_df.groupBy("cohort_date").agg(
            countDistinct("user_id").alias("cohort_size")
        )
        
        if self.enable_optimization:
            cohort_size_df = broadcast(cohort_size_df)
        
        retention_df = retention_df.join(
            cohort_size_df,
            "cohort_date",
            "left"
        )
        
        retention_df = retention_df.withColumn(
            "days_since_cohort",
            datediff(col("event_date"), col("cohort_date"))
        )
        
        if self.enable_optimization:
            retention_df = retention_df.filter(col("days_since_cohort").isin([1, 3, 7, 14, 30]))
        
        pivot_df = retention_df.groupBy("event_date", "cohort_date", "cohort_size").pivot(
            "days_since_cohort", [1, 3, 7, 14, 30]
        ).agg(
            max("active_users").alias("active_users")
        )
        
        result_df = pivot_df.select(
            col("event_date").alias("stat_date"),
            "cohort_date",
            "cohort_size",
            when(col("1").isNull(), lit(0)).otherwise(
                (col("1") / col("cohort_size") * 100).cast("decimal(5,2)")
            ).alias("day_1_retention"),
            when(col("3").isNull(), lit(0)).otherwise(
                (col("3") / col("cohort_size") * 100).cast("decimal(5,2)")
            ).alias("day_3_retention"),
            when(col("7").isNull(), lit(0)).otherwise(
                (col("7") / col("cohort_size") * 100).cast("decimal(5,2)")
            ).alias("day_7_retention"),
            when(col("14").isNull(), lit(0)).otherwise(
                (col("14") / col("cohort_size") * 100).cast("decimal(5,2)")
            ).alias("day_14_retention"),
            when(col("30").isNull(), lit(0)).otherwise(
                (col("30") / col("cohort_size") * 100).cast("decimal(5,2)")
            ).alias("day_30_retention")
        ).filter(col("stat_date") >= col("cohort_date"))
        
        total_rows = result_df.count()
        self.monitor.end_stage("Calculating Retention Rate", total_rows)
        return result_df
    
    def calculate_conversion_funnel(self, df):
        self.monitor.start_stage("Calculating Conversion Funnel")
        
        funnel_steps = [
            ("page_view", 1),
            ("click", 2),
            ("add_to_cart", 3),
            ("checkout", 4),
            ("purchase", 5)
        ]
        
        if self.enable_optimization:
            pre_agg_df = df.filter(col("event_type").isin([s[0] for s in funnel_steps])) \
                .select("event_date", "event_type", "user_id") \
                .distinct()
            
            pre_agg_df = self._repartition_if_needed(pre_agg_df, 200)
            pre_agg_df = self._optimize_cache(pre_agg_df)
            
            pivot_df = pre_agg_df.groupBy("event_date", "user_id").pivot(
                "event_type", [s[0] for s in funnel_steps]
            ).agg(
                count("*").alias("cnt")
            )
            
            funnel_data = []
            for step_name, step_order in funnel_steps:
                step_df = pivot_df.groupBy("event_date").agg(
                    countDistinct(
                        when(col(step_name) > 0, col("user_id"))
                    ).alias("user_count")
                ).withColumn("step_name", lit(step_name)) \
                 .withColumn("step_order", lit(step_order)) \
                 .withColumn("funnel_name", lit("purchase_funnel"))
                
                funnel_data.append(step_df)
            
            funnel_df = reduce(lambda a, b: a.union(b), funnel_data)
            
        else:
            funnel_df = None
            
            dates = df.select("event_date").distinct()
            
            for step_name, step_order in funnel_steps:
                step_df = df.filter(col("event_type") == step_name) \
                    .groupBy("event_date").agg(
                        countDistinct("user_id").alias("user_count")
                    ).withColumn("step_name", lit(step_name)) \
                     .withColumn("step_order", lit(step_order)) \
                     .withColumn("funnel_name", lit("purchase_funnel"))
                
                if funnel_df is None:
                    funnel_df = step_df
                else:
                    funnel_df = funnel_df.union(step_df)
        
        if funnel_df is None or funnel_df.count() == 0:
            return None
        
        window_spec = Window.partitionBy("stat_date").orderBy("step_order")
        
        first_val = first("user_count").over(window_spec)
        prev_val = lag("user_count", 1).over(window_spec)
        
        funnel_df = funnel_df.select(
            col("event_date").alias("stat_date"),
            "funnel_name", "step_name", "step_order", "user_count"
        ).withColumn(
            "conversion_rate",
            (col("user_count") / first_val * 100).cast("decimal(5,2)")
        ).withColumn(
            "drop_off_rate",
            (lit(100) - col("user_count") / coalesce(prev_val, col("user_count")) * 100)
            .cast("decimal(5,2)")
        ).orderBy("stat_date", "step_order")
        
        total_rows = funnel_df.count()
        self.monitor.end_stage("Calculating Conversion Funnel", total_rows)
        return funnel_df
    
    def calculate_event_stats(self, df):
        self.monitor.start_stage("Calculating Event Stats")
        
        if self.enable_optimization:
            pre_agg = df.groupBy("event_date", "event_type", "user_id").agg(
                count("*").alias("pv_per_user"),
                avg("duration").alias("avg_dur_per_user")
            )
            
            pre_agg = self._repartition_if_needed(pre_agg, 200)
            pre_agg = self._optimize_cache(pre_agg)
            
            event_df = pre_agg.groupBy("event_date", "event_type").agg(
                sum("pv_per_user").alias("pv"),
                countDistinct("user_id").alias("uv"),
                avg("avg_dur_per_user").cast("decimal(10,2)").alias("avg_duration")
            )
        else:
            event_df = df.groupBy("event_date", "event_type").agg(
                count("*").alias("pv"),
                countDistinct("user_id").alias("uv"),
                avg("duration").cast("decimal(10,2)").alias("avg_duration")
            )
        
        event_df = event_df.select(
            col("event_date").alias("stat_date"),
            "event_type", "pv", "uv", "avg_duration"
        ).orderBy("stat_date", "event_type")
        
        total_rows = event_df.count()
        self.monitor.end_stage("Calculating Event Stats", total_rows)
        return event_df
    
    def calculate_device_stats(self, df):
        self.monitor.start_stage("Calculating Device Stats")
        
        if self.enable_optimization:
            pre_agg = df.groupBy("event_date", "device_type").agg(
                count("*").alias("pv"),
                approx_count_distinct("user_id", 0.05).alias("uv")
            )
            pre_agg = self._repartition_if_needed(pre_agg, 200)
            pre_agg = self._optimize_cache(pre_agg)
        else:
            pre_agg = df.groupBy("event_date", "device_type").agg(
                count("*").alias("pv"),
                countDistinct("user_id").alias("uv")
            )
        
        total_df = pre_agg.groupBy("event_date").agg(
            sum("pv").alias("total_pv")
        )
        
        if self.enable_optimization:
            total_df = broadcast(total_df)
        
        device_df = pre_agg.join(total_df, "event_date", "left")
        
        device_df = device_df.withColumn(
            "percentage",
            (col("pv") / col("total_pv") * 100).cast("decimal(5,2)")
        ).select(
            col("event_date").alias("stat_date"),
            "device_type", "pv", "uv", "percentage"
        ).orderBy("stat_date", desc("pv"))
        
        total_rows = device_df.count()
        self.monitor.end_stage("Calculating Device Stats", total_rows)
        return device_df
    
    def calculate_region_stats(self, df):
        self.monitor.start_stage("Calculating Region Stats")
        
        if self.enable_optimization:
            pre_agg = df.groupBy("event_date", "country", "province", "city").agg(
                count("*").alias("pv"),
                approx_count_distinct("user_id", 0.05).alias("uv")
            )
            pre_agg = self._repartition_if_needed(pre_agg, 200)
        else:
            pre_agg = df.groupBy("event_date", "country", "province", "city").agg(
                count("*").alias("pv"),
                countDistinct("user_id").alias("uv")
            )
        
        region_df = pre_agg.select(
            col("event_date").alias("stat_date"),
            "country", "province", "city", "pv", "uv"
        ).orderBy("stat_date", desc("pv"))
        
        total_rows = region_df.count()
        self.monitor.end_stage("Calculating Region Stats", total_rows)
        return region_df
    
    def run_full_analysis(self, log_path, start_date=None, end_date=None, incremental=False):
        print("=" * 70)
        print("USER BEHAVIOR ANALYSIS - OPTIMIZED")
        print(f"Optimization enabled: {self.enable_optimization}")
        print(f"Time range: {start_date} to {end_date}")
        print(f"Incremental mode: {incremental}")
        print("=" * 70)
        
        try:
            df = self.load_logs(log_path, start_date, end_date, incremental)
            
            if self.enable_optimization:
                self.spark.sparkContext.setCheckpointDir("/tmp/spark_checkpoints")
            
            print("\n[1/6] Calculating Daily Activity...")
            daily_activity = self.calculate_daily_activity(df)
            self.insert_into_mysql(daily_activity, "daily_activity", "overwrite")
            
            print("\n[2/6] Calculating Retention Rate...")
            retention = self.calculate_retention_rate(df)
            self.insert_into_mysql(retention, "retention_rate", "overwrite")
            
            print("\n[3/6] Calculating Conversion Funnel...")
            funnel = self.calculate_conversion_funnel(df)
            if funnel:
                self.insert_into_mysql(funnel, "conversion_funnel", "overwrite")
            
            print("\n[4/6] Calculating Event Stats...")
            event_stats = self.calculate_event_stats(df)
            self.insert_into_mysql(event_stats, "event_stats", "overwrite")
            
            print("\n[5/6] Calculating Device Stats...")
            device_stats = self.calculate_device_stats(df)
            self.insert_into_mysql(device_stats, "device_stats", "overwrite")
            
            print("\n[6/6] Calculating Region Stats...")
            region_stats = self.calculate_region_stats(df)
            self.insert_into_mysql(region_stats, "region_stats", "overwrite")
            
            df.unpersist()
            
            print("\n" + "=" * 70)
            print("ANALYSIS COMPLETED SUCCESSFULLY!")
            print("=" * 70)
            
            self.monitor.print_summary()
            
        finally:
            self.spark.stop()

def main():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    log_path = os.path.join(base_dir, "data", "raw_logs", "*.json")
    
    end_date = datetime.now().date()
    start_date = end_date - timedelta(days=30)
    
    incremental = "--incremental" in sys.argv
    enable_optimization = "--no-optimization" not in sys.argv
    
    analyzer = UserBehaviorAnalyzer(enable_optimization=enable_optimization)
    analyzer.run_full_analysis(
        log_path,
        start_date=start_date.strftime("%Y-%m-%d"),
        end_date=end_date.strftime("%Y-%m-%d"),
        incremental=incremental
    )

if __name__ == "__main__":
    main()
