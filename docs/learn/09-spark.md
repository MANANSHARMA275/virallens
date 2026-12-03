# 09 — Spark

## 1. What we did
We wrote `spark_jobs/snapugc_stats.py`, a PySpark job that reads our train Parquet and the video metadata, cleans
types, drops duplicate Ids, joins the two, adds window-function columns, computes summary tables, and writes Parquet
**partitioned by ECR decile** to `data/spark/`. Its summary table is a dbt source with its own mart
(`mart_decile_domain_stats`). On the full data it reads 106,192 rows (0 duplicates), joins 4,500 downloaded videos,
writes 10 partitions, and runs 21 Spark jobs with 40 stages in about 11-60 s.

**Honest note on the data choice.** The plan was the YouTube Trending archive (Illinois Databank). Its website answers
automated requests with HTTP 403 (Forbidden), both from a script and from a page reader, so we couldn't check its license
or file list, or download it by script. Following the plan's fallback, the job runs the same kinds of Spark operations
on our own SnapUGC tables instead. Our data is small enough for pandas; the point is to learn Spark's model on data we
understand, so the same code would scale to data that doesn't fit on one machine.

## 2. Why we did it
Spark splits work across many cores or machines. Even locally it teaches the ideas every big-data tool uses:
lazy plans, shuffles, partitions, broadcast joins and window functions.

## 3. How it works
1. **Setup.** `JAVA_HOME` is pointed at Homebrew's Java 17 (Spark runs on the Java Virtual Machine, and this Java isn't
   on PATH). The session runs locally on 2 cores with 2 GB of driver memory, 8 shuffle partitions (default 200 is far
   too many for 100k rows), no web UI, and the driver bound to `localhost` (this Mac's hostname doesn't resolve).
2. **Read and clean.** `spark.read.parquet(...)` then `select(F.col(...).cast(...).alias(...))`.
3. **Deduplicate.** `dropDuplicates(["video_id"])`: removed 0, but a pipeline shouldn't assume.
4. **Join.** LEFT join with the video metadata, so all 106,192 videos stay; `is_downloaded` marks the 4,500 with a file.
5. **Window functions.**
   - `percent_rank()` over videos *in the same link domain*, ordered by ECR.
   - `ntile(4)` over videos *in the same decile*, ordered by duration (duration quartiles).
   - `lag()` over hashtag counts: change in mean ECR from one count to the next.
6. **Aggregate.** `groupBy("ecr_decile", "link_domain")` with counts, means, shares and an approximate median.
7. **Write.** `partitionBy("ecr_decile")` creates folders `ecr_decile=0/` ... `ecr_decile=9/`.

**Reading the plan (`explain()`), bottom-up, for the summary table:**
- *FileScan parquet*: reads only the columns needed (column pruning).
- *SortAggregate + Exchange hashpartitioning(video_id)*: the `dropDuplicates`, which needs all rows with the same Id
  together, so Spark **shuffles** rows across partitions by Id.
- *BroadcastExchange + BroadcastHashJoin*: the metadata table is small, so Spark copies it to every task instead of
  shuffling the big table: a **broadcast join**.
- *HashAggregate (partial) -> Exchange hashpartitioning(ecr_decile, link_domain) -> HashAggregate (final)*:
  each partition pre-aggregates, then only the small partial results are shuffled and combined.
Each Exchange (shuffle) is a stage boundary; that's why 21 actions produce 40 stages.

## 4. New concepts
- **Spark / PySpark**: an engine that splits data processing across many cores or machines; PySpark is its Python API.
- **Driver / executor**: the driver plans the work; executors do it. Locally, both live in one process.
- **Lazy evaluation**: transformations only build a plan; nothing runs until an action. Example: `count()` or `write`.
- **Action vs transformation**: `select`, `join` are transformations; `count`, `write` are actions (each starts a job).
- **Job / stage / task**: an action starts a job; shuffles cut it into stages; each stage runs one task per partition.
- **Shuffle (Exchange)**: moving rows between partitions so matching keys meet. Example: grouping by decile and domain.
- **Broadcast join**: copy a small table to every task to avoid shuffling the big one. Example: the 4,500-row metadata.
- **Window function**: a calculation over related rows that keeps every row. Example: `ntile(4)` within each decile.
- **Partitioned output**: one folder per value of a column. Example: `ecr_decile=9/` can be read alone.
- **JVM / JAVA_HOME**: Spark runs on Java; `JAVA_HOME` tells programs where Java is installed.

## 5. What could go wrong, and how it's handled
| Problem | How it's handled |
| --- | --- |
| Java not found | `JAVA_HOME` set to Homebrew's Java 17 if not already set. |
| `UnresolvedAddressException` at start-up | Driver bound to `127.0.0.1` / `localhost`. |
| Spark using too much of an 8 GB Mac | 2 cores, 2 GB driver memory, 8 shuffle partitions. |
| A web server left listening | `spark.ui.enabled=false`; `spark.stop()` at the end. |
| Re-running doubles the output | `mode("overwrite")`. |
| Duplicate Ids | `dropDuplicates`, with the count reported. |
| dbt reading stale Spark output | Pipeline order: Spark before dbt. |

## 6. Interview questions
1. **What is lazy evaluation and why does Spark use it?** Transformations only describe the work; Spark sees the whole plan before running, so it can prune columns, push filters and pick join strategies.
2. **What is a shuffle, and why is it expensive?** Rows are moved between partitions (over the network in a cluster) so equal keys meet; it costs disk, network and memory, and marks a stage boundary.
3. **When does Spark broadcast a join?** When one side is small (under a size threshold): it ships that side to every task and skips shuffling the big side.
4. **Why partition output by a column?** Readers that filter on that column can skip whole folders (partition pruning). Choose a column with few distinct values; partitioning by Id would create 106k tiny folders.
5. **Why use Spark on 106k rows?** You wouldn't in production; here it's practice, and the same code scales unchanged to data that doesn't fit on one machine.
