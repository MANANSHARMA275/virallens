-- Grain: one row per labelled video (every Id in train_data.csv, 106,192 rows).
-- The "fact" we care about is engagement: the ECR hook score.
-- Text flags and the downloaded flag let us slice ECR without joining anything else.
select
    t.video_id,
    t.ecr,
    t.ecr_decile,
    t.has_title,
    t.has_description,
    t.title_length,
    t.hashtag_count,
    t.link_domain,
    -- True when we have a readable video file for this Id (left join: most Ids have none).
    m.video_id is not null as is_downloaded
from {{ ref('stg_train') }} as t
left join {{ ref('stg_video_meta') }} as m
    on t.video_id = m.video_id
