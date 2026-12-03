-- Grain: one row per downloaded, readable video (about 4,500 rows).
-- Describes the video file itself: length, shape, sound. Join to fct_video_engagement on video_id.
select
    video_id,
    duration_s,
    -- Buckets make charts and GROUP BYs readable. Edges chosen for short-form video:
    -- Snapchat clips are mostly 5-60 s.
    case
        when duration_s < 10 then '0-10s'
        when duration_s < 20 then '10-20s'
        when duration_s < 30 then '20-30s'
        when duration_s < 45 then '30-45s'
        else '45s+'
    end as duration_bucket,
    case
        when height_px > width_px then 'vertical'
        when height_px < width_px then 'horizontal'
        else 'square'
    end as orientation,
    width_px,
    height_px,
    fps,
    has_audio,
    file_size_bytes
from {{ ref('stg_video_meta') }}
