#!/usr/bin/env python
# -*- coding: utf-8 -*-
import os
import sys
import time
from datetime import datetime, timedelta
from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.functions import (
    col, count, countDistinct, sum, avg, max as spark_max, min as spark_min,
    lit, when, datediff, current_date, row_number, desc, broadcast,
    approx_count_distinct, ntile, percentile_approx, coalesce, first
)
from pyspark.sql.window import Window
from pyspark.sql.types import (
    StructType, StructField, StringType, IntegerType,
    DoubleType, DateType, DecimalType
)
from pyspark import StorageLevel


class UserSegmentAnalyzer:
    SEGMENT_CONFIGS = {
        'rfm': {
            'name': 'RFM分群',
            'segments': {
                'champion': '重要价值用户',
                'loyal': '重要保持用户',
                'potential': '重要发展用户',
                'new_user': '新用户',
                'at_risk': '重要挽留用户',
                'hibernating': '一般用户',
                'lost': '流失用户'
            }
        },
        'activity': {
            'name': '活跃度分群',
            'segments': {
                'super_active': '超活跃',
                'high_active': '高活跃',
                'medium_active': '中活跃',
                'low_active': '低活跃',
                'inactive': '不活跃'
            }
        },
        'behavior': {
            'name': '行为偏好分群',
            'segments': {
                'browser': '浏览型',
                'shopper': '购物型',
                'social': '社交型',
                'mixed': '综合型'
            }
        }
    }
    
    def __init__(self, spark_config=None, enable_optimization=True):
        self.enable_optimization = enable_optimization
        self.spark = self._create_spark_session(spark_config)
        self.mysql_config = self._load_mysql_config()
    
    def _create_spark_session(self, config):
        builder = SparkSession.builder \
            .appName("UserSegmentAnalyzer") \
            .config("spark.driver.memory", "4g") \
            .config("spark.executor.memory", "8g") \
            .config("spark.executor.cores", "2") \
            .config("spark.sql.shuffle.partitions", "100") \
            .config("spark.sql.adaptive.enabled", "true") \
            .config("spark.sql.adaptive.skewJoin.enabled", "true") \
            .config("spark.sql.autoBroadcastJoinThreshold", "50MB") \
            .config("spark.serializer", "org.apache.spark.serializer.KryoSerializer") \
            .config("spark.sql.parquet.compression.codec", "snappy")
        
        if config:
            for k, v in config.items():
                builder.config(k, v)
        
        spark = builder.getOrCreate()
        spark.sparkContext.setLogLevel("WARN")
        return spark
    
    def _load_mysql_config(self):
        return {
            'url': 'jdbc:mysql://localhost:3306/data_platform?useSSL=false&characterEncoding=utf8&serverTimezone=Asia/Shanghai&rewriteBatchedStatements=true',
            'user': 'root',
            'password': '123456',
            'driver': 'com.mysql.cj.jdbc.Driver',
            'batchsize': '3000',
            'numPartitions': '5',
            'fetchsize': '3000'
        }
    
    def _insert_into_mysql(self, df, table_name, mode="append", retry_count=3):
        for attempt in range(retry_count):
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
                    .option("truncate", "true") \
                    .mode(mode) \
                    .save()
                
                print(f"[OK] Inserted {row_count} rows into {table_name}")
                return
            except Exception as e:
                if attempt < retry_count - 1:
                    wait_time = (attempt + 1) * 5
                    print(f"[WARN] Insert failed (attempt {attempt+1}/{retry_count}), retrying in {wait_time}s...")
                    time.sleep(wait_time)
                else:
                    print(f"[ERROR] Failed to insert into {table_name} after {retry_count} attempts")
                    raise e
    
    def load_user_behavior(self, log_path, start_date=None, end_date=None):
        schema = StructType([
            StructField("user_id", StringType(), False),
            StructField("event_type", StringType(), False),
            StructField("device_type", StringType(), True),
            StructField("duration", IntegerType(), True),
            StructField("event_time", StringType(), False)
        ])
        
        df = self.spark.read.schema(schema).json(log_path)
        df = df.withColumn("event_time", col("event_time").cast("timestamp"))
        df = df.withColumn("event_date", col("event_time").cast(DateType()))
        
        if start_date:
            df = df.filter(col("event_date") >= lit(start_date))
        if end_date:
            df = df.filter(col("event_date") <= lit(end_date))
        
        df = df.filter(col("user_id").isNotNull())
        
        if self.enable_optimization:
            df = df.repartition(100, "user_id")
            if df.count() > 500000:
                df = df.persist(StorageLevel.MEMORY_AND_DISK_SER)
            else:
                df = df.cache()
        
        print(f"[OK] Loaded {df.count():,} behavior records")
        return df
    
    def calculate_rfm_scores(self, df):
        print("\n[1/3] Calculating RFM scores...")
        
        reference_date = df.select(spark_max("event_date")).collect()[0][0]
        if reference_date is None:
            reference_date = datetime.now().date()
        
        rfm_df = df.groupBy("user_id").agg(
            datediff(lit(reference_date), spark_max("event_date")).alias("recency_days"),
            count("*").alias("frequency"),
            sum(when(col("event_type") == "purchase", 1).otherwise(0)).alias("monetary_count"),
            sum(coalesce(col("duration"), lit(0))).alias("total_duration"),
            countDistinct("event_date").alias("active_days"),
            spark_min("event_date").alias("first_active_date"),
            spark_max("event_date").alias("last_active_date"),
            countDistinct("event_type").alias("event_variety")
        )
        
        r_window = Window.orderBy(desc("recency_days"))
        f_window = Window.orderBy("frequency")
        m_window = Window.orderBy("monetary_count")
        
        rfm_scored = rfm_df \
            .withColumn("r_score", ntile(5).over(r_window)) \
            .withColumn("f_score", ntile(5).over(f_window)) \
            .withColumn("m_score", ntile(5).over(m_window))
        
        rfm_scored = rfm_scored.withColumn("r_score", 6 - col("r_score"))
        rfm_scored = rfm_scored.withColumn("rfm_total", col("r_score") + col("f_score") + col("m_score"))
        
        rfm_scored = rfm_scored.withColumn(
            "segment_name",
            when((col("r_score") >= 4) & (col("f_score") >= 4) & (col("m_score") >= 4), lit("champion"))
            .when((col("r_score") >= 3) & (col("f_score") >= 3) & (col("m_score") >= 3), lit("loyal"))
            .when((col("r_score") >= 4) & (col("f_score") <= 2), lit("new_user"))
            .when((col("r_score") >= 3) & (col("f_score") >= 2) & (col("m_score") <= 2), lit("potential"))
            .when((col("r_score") <= 2) & (col("f_score") >= 3), lit("at_risk"))
            .when((col("r_score") <= 2) & (col("f_score") <= 2) & (col("m_score") >= 3), lit("hibernating"))
            .otherwise(lit("lost"))
        )
        
        if self.enable_optimization:
            rfm_scored = rfm_scored.persist(StorageLevel.MEMORY_AND_DISK_SER)
        
        print(f"[OK] RFM scores calculated for {rfm_scored.count():,} users")
        return rfm_scored
    
    def calculate_activity_segments(self, df):
        print("\n[2/3] Calculating activity segments...")
        
        activity_df = df.groupBy("user_id").agg(
            countDistinct("event_date").alias("active_days"),
            count("*").alias("total_events"),
            avg("duration").alias("avg_session_duration"),
            spark_max("event_date").alias("last_active_date"),
            spark_min("event_date").alias("first_active_date"),
            sum(when(col("event_type") == "purchase", 1).otherwise(0)).alias("purchase_count"),
            first("device_type").alias("preferred_device"),
            first("event_type").alias("preferred_event")
        )
        
        total_days = df.select(countDistinct("event_date")).collect()[0][0] or 1
        
        activity_df = activity_df.withColumn(
            "activity_ratio",
            (col("active_days") / lit(total_days)) * 100
        )
        
        activity_df = activity_df.withColumn(
            "segment_name",
            when(col("activity_ratio") >= 60, lit("super_active"))
            .when(col("activity_ratio") >= 30, lit("high_active"))
            .when(col("activity_ratio") >= 10, lit("medium_active"))
            .when(col("activity_ratio") >= 3, lit("low_active"))
            .otherwise(lit("inactive"))
        )
        
        activity_df = activity_df.withColumn(
            "avg_daily_events",
            (col("total_events") / col("active_days")).cast("decimal(10,2)")
        )
        
        if self.enable_optimization:
            activity_df = activity_df.persist(StorageLevel.MEMORY_AND_DISK_SER)
        
        print(f"[OK] Activity segments calculated for {activity_df.count():,} users")
        return activity_df
    
    def calculate_behavior_segments(self, df):
        print("\n[3/3] Calculating behavior preference segments...")
        
        event_pivot = df.groupBy("user_id").pivot(
            "event_type",
            ["page_view", "click", "add_to_cart", "checkout", "purchase",
             "search", "share", "favorite", "comment"]
        ).agg(count("*").alias("cnt"))
        
        event_cols = ["page_view", "click", "add_to_cart", "checkout", "purchase",
                      "search", "share", "favorite", "comment"]
        
        for c in event_cols:
            if c not in event_pivot.columns:
                event_pivot = event_pivot.withColumn(c, lit(0))
            else:
                event_pivot = event_pivot.withColumn(c, coalesce(col(c), lit(0)))
        
        event_pivot = event_pivot.withColumn("total_events",
            sum([col(c) for c in event_cols if c in event_pivot.columns])
        )
        
        event_pivot = event_pivot.filter(col("total_events") > 0)
        
        for c in event_cols:
            if c in event_pivot.columns:
                event_pivot = event_pivot.withColumn(
                    f"{c}_ratio",
                    (col(c) / col("total_events") * 100).cast("decimal(5,2)")
                )
        
        behavior_df = event_pivot.withColumn(
            "segment_name",
            when(
                (col("page_view_ratio") >= 50) & 
                (coalesce(col("purchase_ratio"), lit(0)) < 5),
                lit("browser")
            )
            .when(
                (coalesce(col("purchase_ratio"), lit(0)) >= 10) | 
                (coalesce(col("add_to_cart_ratio"), lit(0)) >= 15),
                lit("shopper")
            )
            .when(
                (coalesce(col("share_ratio"), lit(0)) >= 10) | 
                (coalesce(col("comment_ratio"), lit(0)) >= 10) |
                (coalesce(col("favorite_ratio"), lit(0)) >= 10),
                lit("social")
            )
            .otherwise(lit("mixed"))
        )
        
        behavior_df = behavior_df.select(
            "user_id", "segment_name",
            col("total_events"),
            col("page_view_cnt").alias("page_views") if "page_view_cnt" in behavior_df.columns else lit(0).alias("page_views"),
            col("click_cnt").alias("clicks") if "click_cnt" in behavior_df.columns else lit(0).alias("clicks")
        )
        
        print(f"[OK] Behavior segments calculated for {behavior_df.count():,} users")
        return behavior_df
    
    def build_user_segments(self, df, segment_type="all"):
        print("=" * 60)
        print("USER SEGMENTATION ANALYSIS")
        print(f"Segment type: {segment_type}")
        print("=" * 60)
        
        stat_date = datetime.now().date()
        all_segments = []
        all_summaries = []
        
        if segment_type in ("all", "rfm"):
            rfm_df = self.calculate_rfm_scores(df)
            
            rfm_segment = rfm_df.select(
                "user_id",
                lit("rfm").alias("segment_type"),
                "segment_name",
                col("r_score").alias("recency_score"),
                col("f_score").alias("frequency_score"),
                col("m_score").alias("monetary_score"),
                when(col("segment_name").isin(["champion", "loyal"]), lit("high"))
                .when(col("segment_name").isin(["potential", "new_user"]), lit("medium"))
                .otherwise(lit("low")).alias("activity_level"),
                col("frequency").alias("total_events"),
                col("total_duration"),
                col("monetary_count").alias("total_purchases"),
                (col("frequency") / col("active_days")).cast("decimal(10,2)").alias("avg_daily_events"),
                col("active_days"),
                col("last_active_date"),
                col("first_active_date"),
                lit(None).cast("string").alias("preferred_device"),
                lit(None).cast("string").alias("preferred_event"),
                lit(stat_date).alias("stat_date")
            )
            all_segments.append(rfm_segment)
            
            rfm_summary = rfm_df.groupBy("segment_name").agg(
                count("*").alias("user_count"),
                avg("recency_days").cast("decimal(10,2)").alias("avg_recency"),
                avg("frequency").cast("decimal(10,2)").alias("avg_frequency"),
                avg("monetary_count").cast("decimal(10,2)").alias("avg_monetary"),
                avg("frequency").cast("decimal(10,2)").alias("avg_events"),
                avg("total_duration").cast("decimal(10,2)").alias("avg_duration"),
                avg("monetary_count").cast("decimal(10,2)").alias("avg_purchases"),
                (sum(when(col("monetary_count") > 0, 1).otherwise(0)) / count("*") * 100)
                    .cast("decimal(5,2)").alias("purchase_rate"),
                lit(0).cast("decimal(5,2)").alias("retention_rate")
            ).withColumn("segment_type", lit("rfm")) \
             .withColumn("stat_date", lit(stat_date))
            
            all_summaries.append(rfm_summary)
            print(f"  RFM segments: {rfm_segment.count():,} users")
        
        if segment_type in ("all", "activity"):
            activity_df = self.calculate_activity_segments(df)
            
            activity_segment = activity_df.select(
                "user_id",
                lit("activity").alias("segment_type"),
                "segment_name",
                lit(0).alias("recency_score"),
                lit(0).alias("frequency_score"),
                lit(0).alias("monetary_score"),
                when(col("segment_name") == "super_active", lit("high"))
                .when(col("segment_name").isin(["high_active", "medium_active"]), lit("medium"))
                .otherwise(lit("low")).alias("activity_level"),
                "total_events",
                (col("avg_session_duration") * col("active_days")).cast("int").alias("total_duration"),
                col("purchase_count").alias("total_purchases"),
                col("avg_daily_events"),
                "active_days",
                "last_active_date",
                "first_active_date",
                "preferred_device",
                "preferred_event",
                lit(stat_date).alias("stat_date")
            )
            all_segments.append(activity_segment)
            
            activity_summary = activity_df.groupBy("segment_name").agg(
                count("*").alias("user_count"),
                lit(0).cast("decimal(10,2)").alias("avg_recency"),
                avg("total_events").cast("decimal(10,2)").alias("avg_frequency"),
                lit(0).cast("decimal(10,2)").alias("avg_monetary"),
                avg("total_events").cast("decimal(10,2)").alias("avg_events"),
                avg("avg_session_duration").cast("decimal(10,2)").alias("avg_duration"),
                avg("purchase_count").cast("decimal(10,2)").alias("avg_purchases"),
                (sum(when(col("purchase_count") > 0, 1).otherwise(0)) / count("*") * 100)
                    .cast("decimal(5,2)").alias("purchase_rate"),
                avg("activity_ratio").cast("decimal(5,2)").alias("retention_rate")
            ).withColumn("segment_type", lit("activity")) \
             .withColumn("stat_date", lit(stat_date))
            
            all_summaries.append(activity_summary)
            print(f"  Activity segments: {activity_segment.count():,} users")
        
        if segment_type in ("all", "behavior"):
            behavior_df = self.calculate_behavior_segments(df)
            
            behavior_segment = behavior_df.select(
                "user_id",
                lit("behavior").alias("segment_type"),
                "segment_name",
                lit(0).alias("recency_score"),
                lit(0).alias("frequency_score"),
                lit(0).alias("monetary_score"),
                lit("medium").alias("activity_level"),
                col("total_events"),
                lit(0).alias("total_duration"),
                lit(0).alias("total_purchases"),
                lit(0).cast("decimal(10,2)").alias("avg_daily_events"),
                lit(0).alias("active_days"),
                lit(None).cast("date").alias("last_active_date"),
                lit(None).cast("date").alias("first_active_date"),
                lit(None).cast("string").alias("preferred_device"),
                lit(None).cast("string").alias("preferred_event"),
                lit(stat_date).alias("stat_date")
            )
            all_segments.append(behavior_segment)
            
            behavior_summary = behavior_df.groupBy("segment_name").agg(
                count("*").alias("user_count"),
                lit(0).cast("decimal(10,2)").alias("avg_recency"),
                avg("total_events").cast("decimal(10,2)").alias("avg_frequency"),
                lit(0).cast("decimal(10,2)").alias("avg_monetary"),
                avg("total_events").cast("decimal(10,2)").alias("avg_events"),
                lit(0).cast("decimal(10,2)").alias("avg_duration"),
                lit(0).cast("decimal(10,2)").alias("avg_purchases"),
                lit(0).cast("decimal(5,2)").alias("purchase_rate"),
                lit(0).cast("decimal(5,2)").alias("retention_rate")
            ).withColumn("segment_type", lit("behavior")) \
             .withColumn("stat_date", lit(stat_date))
            
            all_summaries.append(behavior_summary)
            print(f"  Behavior segments: {behavior_segment.count():,} users")
        
        from functools import reduce
        combined_segments = reduce(lambda a, b: a.union(b), all_segments)
        combined_summaries = reduce(lambda a, b: a.union(b), all_summaries)
        
        return combined_segments, combined_summaries
    
    def run_segmentation(self, log_path, start_date=None, end_date=None, segment_type="all"):
        print("=" * 70)
        print("USER SEGMENTATION ANALYSIS")
        print(f"Log path: {log_path}")
        print(f"Date range: {start_date} to {end_date}")
        print(f"Segment type: {segment_type}")
        print("=" * 70)
        
        try:
            df = self.load_user_behavior(log_path, start_date, end_date)
            
            segments_df, summaries_df = self.build_user_segments(df, segment_type)
            
            print("\n[SAVING] Writing user segments to MySQL...")
            self._insert_into_mysql(segments_df, "user_segment", "overwrite")
            
            print("[SAVING] Writing segment summaries to MySQL...")
            self._insert_into_mysql(summaries_df, "segment_summary", "overwrite")
            
            print("\n" + "=" * 70)
            print("USER SEGMENTATION COMPLETED SUCCESSFULLY!")
            print("=" * 70)
            
        finally:
            self.spark.stop()


def main():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    log_path = os.path.join(base_dir, "data", "raw_logs", "*.json")
    
    end_date = datetime.now().date()
    start_date = end_date - timedelta(days=30)
    
    segment_type = "all"
    if len(sys.argv) > 1 and sys.argv[1] in ("rfm", "activity", "behavior", "all"):
        segment_type = sys.argv[1]
    
    analyzer = UserSegmentAnalyzer()
    analyzer.run_segmentation(
        log_path,
        start_date=start_date.strftime("%Y-%m-%d"),
        end_date=end_date.strftime("%Y-%m-%d"),
        segment_type=segment_type
    )

if __name__ == "__main__":
    main()
