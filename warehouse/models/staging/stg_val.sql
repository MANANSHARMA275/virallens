-- Grain: one row per unlabelled validation video (one Id). There is no ECR column.
-- Staging rule: only rename and cast.
select
    cast("Id" as varchar)              as video_id,
    cast("Title" as varchar)           as title,
    cast("Description" as varchar)     as description,
    cast("Download_link" as varchar)   as download_link,
    cast(has_title as boolean)         as has_title,
    cast(has_description as boolean)   as has_description,
    cast(title_length as integer)      as title_length,
    cast(hashtag_count as integer)     as hashtag_count,
    cast(link_domain as varchar)       as link_domain
from {{ source('parquet', 'val') }}
