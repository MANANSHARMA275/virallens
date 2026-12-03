-- Grain: one row per downloaded video that ffprobe could read.
-- Staging rule: only rename and cast.
select
    cast("Id" as varchar)               as video_id,
    cast(duration_s as double)          as duration_s,
    cast(width as integer)              as width_px,
    cast(height as integer)             as height_px,
    cast(fps as double)                 as fps,
    cast(has_audio as boolean)          as has_audio,
    cast(file_size_bytes as bigint)     as file_size_bytes
from {{ source('parquet', 'video_meta') }}
