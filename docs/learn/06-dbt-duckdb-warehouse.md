# 06 — A warehouse with dbt and DuckDB

## 1. What we did
We built a small data warehouse in `warehouse/` with dbt, stored in one DuckDB file, `data/warehouse.duckdb`.
dbt reads our Parquet files (sources), makes clean staging tables, and builds two analysis tables (marts):
`fct_video_engagement` (one row per labelled video) and `dim_video_media` (one row per downloaded video).
`dbt build` also runs 21 data tests; all pass. `dbt docs generate` writes browsable documentation.

## 2. Why we did it
Notebooks are good for exploring, but the same numbers get recomputed in slightly different ways each time.
A warehouse defines each table once, in SQL, with tests that check the data every time it is rebuilt.
The dashboard and the SQL practice both read from it, so everyone sees the same numbers.

## 3. How it works
1. **`profiles.yml`** tells dbt where the database is: `../data/warehouse.duckdb`. DuckDB is just a file,
   so there is no server and no password.
2. **`_sources.yml`** declares the 3 Parquet files as *sources*, with `external_location` pointing at them.
3. **Staging models** (`stg_*.sql`) are `select cast(...) as new_name` from a source. Rule: rename and cast only,
   so if a number looks wrong later, we know staging didn't cause it.
4. **Marts**:
   - `fct_video_engagement` starts from `stg_train` and LEFT JOINs `stg_video_meta` to add `is_downloaded`.
     LEFT JOIN keeps all 106,192 videos, even the ones with no file.
   - `dim_video_media` adds `duration_bucket` and `orientation` with `case when` rules.
5. **`{{ ref('stg_train') }}`** instead of a table name tells dbt "this model depends on that one". dbt uses
   these references to build models in the right order (the DAG).
6. **Tests** in the `.yml` files: `unique`, `not_null`, `accepted_values`, `relationships`, and our own
   `value_between`. A dbt test is a query that returns the *bad* rows; 0 rows = pass.
7. All models are **tables**, not views: a view would store the relative path `../data/parquet/...`
   and break when the dashboard opens the database from another folder.

## 4. New concepts
- **Data warehouse**: a database organised for analysis. Example: `data/warehouse.duckdb`.
- **DuckDB**: a fast analytics database that lives in a single file, with no server. Example: the dashboard opens it read-only.
- **dbt**: a tool that builds tables from SQL `select` files, in dependency order, and tests them. Example: `uv run dbt build`.
- **Source**: raw input that dbt reads but doesn't build. Example: `train.parquet`.
- **Staging model**: a light, 1-to-1 clean-up of a source. Example: `stg_train` renames `Id` to `video_id`.
- **Mart**: a table ready for analysis. Example: `fct_video_engagement`.
- **Fact vs dimension**: facts hold measurements (ECR); dimensions hold descriptions you slice by (duration, orientation).
- **Grain**: what one row means. Example: "one row per labelled video".
- **`ref()` / DAG**: how dbt knows model order. Example: `fct_video_engagement` waits for `stg_train` and `stg_video_meta`.
- **Data test**: a query that finds rows breaking a rule. Example: `value_between` finds ECR < 0 or > 1.
- **Materialization**: how dbt saves a model (table or view). Example: all tables here.

## 5. What could go wrong, and how it's handled
| Problem | How it's handled |
| --- | --- |
| A duplicate Id sneaks in | `unique` test fails the build. |
| ECR outside 0-1 | `value_between` test fails. |
| A downloaded video with no label | `relationships` test fails. |
| A new duration that fits no bucket | `accepted_values` test on `duration_bucket` fails. |
| Database opened from another folder | Tables (not views) carry their data, not a path. |
| Dashboard accidentally writing | It connects with `read_only=True`. |
| Running dbt twice | Each table is rebuilt from scratch: same result. |

## 6. Interview questions
1. **What is the grain of `fct_video_engagement`, and why does it matter?**
   One row per labelled video. Knowing the grain tells you what `count(*)` means and stops joins from double-counting.
2. **Why keep staging models to "rename and cast" only?**
   So each layer has one job. If a number is wrong, you know which layer to look at.
3. **Why a LEFT JOIN for `is_downloaded`?**
   An inner join would drop the ~101k videos with no file; LEFT JOIN keeps them, with NULLs we turn into `false`.
4. **How does a dbt test work?**
   It's a query that selects rows breaking a rule. dbt runs it; any returned row means failure.
5. **Fact table vs dimension table?**
   Facts hold the measurements you aggregate (ECR); dimensions hold attributes you group or filter by (orientation, duration bucket).
