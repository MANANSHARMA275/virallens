-- Grain: one row per labelled training video (one Id).
-- Staging rule: only rename (to snake_case) and cast types. No filtering, no business logic.
select
    cast("Id" as varchar)              as video_id,
    cast("Title" as varchar)           as title,
    cast("Description" as varchar)     as description,
    cast("Download_link" as varchar)   as download_link,
    cast("ECR" as double)              as ecr,
    cast(ecr_decile as tinyint)        as ecr_decile,
    cast(has_title as boolean)         as has_title,
    cast(has_description as boolean)   as has_description,
    cast(title_length as integer)      as title_length,
    cast(hashtag_count as integer)     as hashtag_count,
    cast(link_domain as varchar)       as link_domain
from {{ source('parquet', 'train') }}
