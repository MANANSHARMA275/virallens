# ViralLens warehouse (dbt + DuckDB)

A small analytics warehouse built with [dbt](https://docs.getdbt.com/) on [DuckDB](https://duckdb.org/).
The database is one local file: `data/warehouse.duckdb` (not committed).

## Run it
```bash
cd warehouse
uv run dbt build          # build every model and run every test
uv run dbt docs generate  # write the documentation site to warehouse/target/
uv run dbt docs serve     # open it in a browser (optional)
```
Inputs must exist first: `data/parquet/train.parquet`, `val.parquet` (from `virallens.data.ingest`)
and `video_meta.parquet` (from `virallens.data.video_meta`).

## Layers
```
Parquet files (sources)  ->  staging (rename + cast)  ->  marts (ready for analysis)
train.parquet                stg_train                      fct_video_engagement
val.parquet                  stg_val                        dim_video_media
video_meta.parquet           stg_video_meta
```

## Models

| Model | Schema | Grain: one row = | What it's for |
| --- | --- | --- | --- |
| `stg_train` | staging | one labelled training video | Typed, snake_case copy of train.parquet |
| `stg_val` | staging | one unlabelled validation video | Same for val.parquet (no ECR) |
| `stg_video_meta` | staging | one downloaded, readable video | Typed copy of the ffprobe metadata |
| `fct_video_engagement` | marts | one labelled video (all 106,192) | ECR, ecr_decile, text flags, link_domain, `is_downloaded` |
| `dim_video_media` | marts | one downloaded, readable video (~4,500) | duration, duration_bucket, orientation, has_audio, size |

Join the marts on `video_id`. Staging models only rename and cast; all logic (buckets, flags) lives in the marts.

## Tests (run by `dbt build`)
- `unique` and `not_null` on `video_id` in every model.
- `value_between` (custom test in `tests/generic/value_between.sql`): ECR must be between 0 and 1.
- `accepted_values` on `ecr_decile`, `duration_bucket` and `orientation`.
- `relationships`: every `dim_video_media.video_id` must exist in `fct_video_engagement`.

## Files
- `dbt_project.yml`: project settings (all models are tables, so the database works from any folder).
- `profiles.yml`: the connection (a local DuckDB file; no passwords).
- `macros/generate_schema_name.sql`: names the schemas plain `staging` and `marts`.
