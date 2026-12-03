-- Grain: one row per (ecr_decile, link_domain) pair: 10 deciles x 2 domains = 20 rows.
-- Built by Spark (spark_jobs/snapugc_stats.py); dbt only renames, orders and tests it.
select
    cast(ecr_decile as tinyint)    as ecr_decile,
    cast(link_domain as varchar)   as link_domain,
    cast(videos as bigint)         as videos,
    mean_ecr,
    share_with_title,
    mean_hashtags,
    cast(downloaded as bigint)     as downloaded_videos,
    median_duration_s
from {{ source('spark', 'decile_domain_stats') }}
