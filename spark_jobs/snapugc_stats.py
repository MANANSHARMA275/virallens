"""Spark job: summary tables over SnapUGC (train labels + video metadata).

Run:
    uv run python spark_jobs/snapugc_stats.py

Why Spark for ~106k rows? This data fits in pandas. The point is to practise the Spark API
(lazy DataFrames, groupBy, joins, window functions, partitioned output) on data we understand,
so the same code would scale to data that does NOT fit on one machine.

Reads   data/parquet/train.parquet, data/parquet/video_meta.parquet
Writes  data/spark/video_stats/ecr_decile=*/        one row per labelled video, partitioned by decile
        data/spark/decile_domain_stats/             one row per (ecr_decile, link_domain)
        data/spark/hashtag_trend/                   one row per hashtag_count (0-15)
"""

from __future__ import annotations

import os
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PARQUET = ROOT / "data" / "parquet"
OUT = ROOT / "data" / "spark"

# Spark runs on the Java Virtual Machine. Homebrew's Java 17 is "keg-only" (not on PATH),
# so point JAVA_HOME at it if nothing else is set.
HOMEBREW_JAVA = Path("/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home")
if "JAVA_HOME" not in os.environ and HOMEBREW_JAVA.exists():
    os.environ["JAVA_HOME"] = str(HOMEBREW_JAVA)

from pyspark.sql import SparkSession, Window  # noqa: E402
from pyspark.sql import functions as F  # noqa: E402


def make_spark() -> SparkSession:
    return (
        SparkSession.builder.appName("virallens-snapugc-stats")
        .master("local[2]")                          # 2 cores: leave room for the rest of the Mac
        .config("spark.driver.memory", "2g")         # 8 GB Mac: keep Spark to about 2 GB
        .config("spark.sql.shuffle.partitions", "8")  # default 200 is far too many for 100k rows
        .config("spark.ui.enabled", "false")         # no web server left listening on a port
        # Spark's driver talks to itself over the network. This Mac's hostname doesn't resolve to an
        # address (UnresolvedAddressException), so pin it to localhost; nothing listens on the network.
        .config("spark.driver.bindAddress", "127.0.0.1")
        .config("spark.driver.host", "localhost")
        .config("spark.sql.session.timeZone", "UTC")
        .getOrCreate()
    )


def main() -> None:
    start = time.time()
    spark = make_spark()
    spark.sparkContext.setLogLevel("WARN")

    # 1. Read and clean types --------------------------------------------------
    train = spark.read.parquet(str(PARQUET / "train.parquet")).select(
        F.col("Id").cast("string").alias("video_id"),
        F.col("ECR").cast("double").alias("ecr"),
        F.col("ecr_decile").cast("int"),
        F.col("has_title").cast("boolean"),
        F.col("has_description").cast("boolean"),
        F.col("title_length").cast("int"),
        F.col("hashtag_count").cast("int"),
        F.col("link_domain").cast("string"),
    )
    rows_in = train.count()
    # Drop duplicate Ids (a "snapshot" seen twice). We expect none, but a pipeline should not assume.
    train = train.dropDuplicates(["video_id"])
    rows_dedup = train.count()

    meta = spark.read.parquet(str(PARQUET / "video_meta.parquet")).select(
        F.col("Id").cast("string").alias("video_id"),
        F.col("duration_s").cast("double"),
        F.col("has_audio").cast("boolean"),
        (F.col("height") > F.col("width")).alias("is_vertical"),
    )

    # 2. Join: every labelled video, with metadata when we downloaded it --------
    videos = train.join(meta, on="video_id", how="left").withColumn(
        "is_downloaded", F.col("duration_s").isNotNull()
    )

    # 3. Window functions --------------------------------------------------------
    # percent_rank within each domain: where does this video sit among videos from the same server?
    by_domain = Window.partitionBy("link_domain").orderBy("ecr")
    # Duration quartile within each decile (downloaded videos only; others stay null).
    by_decile_duration = Window.partitionBy("ecr_decile").orderBy("duration_s")
    videos = videos.withColumn("ecr_rank_in_domain", F.percent_rank().over(by_domain)).withColumn(
        "duration_quartile_in_decile",
        F.when(F.col("is_downloaded"), F.ntile(4).over(by_decile_duration)),
    )

    # 4. Aggregations --------------------------------------------------------------
    decile_domain = videos.groupBy("ecr_decile", "link_domain").agg(
        F.count("*").alias("videos"),
        F.round(F.avg("ecr"), 4).alias("mean_ecr"),
        F.round(F.avg(F.col("has_title").cast("int")), 4).alias("share_with_title"),
        F.round(F.avg("hashtag_count"), 3).alias("mean_hashtags"),
        F.sum(F.col("is_downloaded").cast("int")).alias("downloaded"),
        F.round(F.percentile_approx("duration_s", 0.5), 2).alias("median_duration_s"),
    )

    hashtag = (
        videos.where(F.col("hashtag_count") <= 15)
        .groupBy("hashtag_count")
        .agg(F.count("*").alias("videos"), F.avg("ecr").alias("mean_ecr"))
    )
    # LAG over the whole (tiny) table: change in mean ECR from one hashtag count to the next.
    hashtag = hashtag.withColumn(
        "change_from_previous",
        F.col("mean_ecr") - F.lag("mean_ecr").over(Window.orderBy("hashtag_count")),
    )

    # 5. Write partitioned Parquet ------------------------------------------------
    # partitionBy writes one folder per decile (ecr_decile=0/, ecr_decile=1/, ...), so a reader
    # that only needs decile 9 can skip the other folders entirely ("partition pruning").
    videos.write.mode("overwrite").partitionBy("ecr_decile").parquet(str(OUT / "video_stats"))
    decile_domain.coalesce(1).write.mode("overwrite").parquet(str(OUT / "decile_domain_stats"))
    hashtag.coalesce(1).write.mode("overwrite").parquet(str(OUT / "hashtag_trend"))

    # 6. Report ------------------------------------------------------------------------
    tracker = spark.sparkContext.statusTracker()
    job_ids = tracker.getJobIdsForGroup()
    stage_ids = sorted({s for j in job_ids if (info := tracker.getJobInfo(j)) for s in info.stageIds})
    written = spark.read.parquet(str(OUT / "video_stats"))
    print(f"rows read: {rows_in:,} | after dropDuplicates: {rows_dedup:,} (removed {rows_in - rows_dedup})")
    print(f"video_stats rows: {written.count():,} in {written.select('ecr_decile').distinct().count()} partitions")
    print(f"downloaded videos joined: {written.where('is_downloaded').count():,}")
    print(f"decile_domain_stats rows: {decile_domain.count()} | hashtag_trend rows: {hashtag.count()}")
    print(f"spark jobs: {len(job_ids)}, stages: {len(stage_ids)}")
    print(f"runtime: {time.time() - start:.1f} s")
    print("\nPhysical plan for decile_domain_stats (read bottom-up):")
    decile_domain.explain(mode="simple")
    spark.stop()


if __name__ == "__main__":
    main()
