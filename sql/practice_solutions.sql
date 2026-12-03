-- Solutions to practice_questions.md (DuckDB SQL).
-- Each solution starts with a "-- Qnn" line so sql/run_practice.py can run them one by one.

-- Q01
-- COUNT(*) counts rows; the grain of this table is one labelled video.
select count(*) as videos
from marts.fct_video_engagement;

-- Q02
-- A boolean can be used directly as a filter.
select count(*) as downloaded_videos
from marts.fct_video_engagement
where is_downloaded;

-- Q03
-- Aggregate functions summarise a whole column into one value.
select avg(ecr) as mean_ecr, min(ecr) as min_ecr, max(ecr) as max_ecr
from marts.fct_video_engagement;

-- Q04
-- count_if counts rows where a condition is true; dividing by count(*) gives a share.
select
    count_if(has_title) as with_title,
    round(100.0 * count_if(has_title) / count(*), 2) as pct_with_title
from marts.fct_video_engagement;

-- Q05
-- GROUP BY makes one row per domain; ORDER BY ... DESC puts the biggest first.
select link_domain, count(*) as videos
from marts.fct_video_engagement
group by link_domain
order by videos desc;

-- Q06
-- ORDER BY + LIMIT is the simplest "top N".
select video_id, duration_s
from marts.dim_video_media
order by duration_s desc
limit 10;

-- Q07
-- One row per decile; mean ECR should rise from about 0.05 to about 0.95.
select ecr_decile, count(*) as videos, round(avg(ecr), 3) as mean_ecr
from marts.fct_video_engagement
group by ecr_decile
order by ecr_decile;

-- Q08
-- Grouping by two columns gives one row per combination.
select has_title, has_description, count(*) as videos, round(avg(ecr), 3) as mean_ecr
from marts.fct_video_engagement
group by has_title, has_description
order by has_title, has_description;

-- Q09
-- HAVING filters groups after aggregation (WHERE filters rows before).
select hashtag_count, count(*) as videos, round(avg(ecr), 3) as mean_ecr
from marts.fct_video_engagement
group by hashtag_count
having count(*) >= 1000
order by hashtag_count;

-- Q10
-- ECR lives in the fact table and duration_bucket in the dimension, so join on video_id first.
select m.duration_bucket, count(*) as videos, round(avg(f.ecr), 3) as mean_ecr
from marts.dim_video_media as m
join marts.fct_video_engagement as f using (video_id)
group by m.duration_bucket
having count(*) >= 200
order by m.duration_bucket;

-- Q11
-- An inner join keeps only videos present in both tables (the downloaded ones).
select m.orientation, count(*) as videos, round(avg(f.ecr), 3) as mean_ecr
from marts.fct_video_engagement as f
join marts.dim_video_media as m using (video_id)
group by m.orientation
order by videos desc;

-- Q12
-- Same join, grouped by the fact table's decile.
select f.ecr_decile, count(*) as videos, round(avg(m.duration_s), 1) as mean_duration_s
from marts.fct_video_engagement as f
join marts.dim_video_media as m using (video_id)
group by f.ecr_decile
order by f.ecr_decile;

-- Q13
-- avg() of a true/false condition (cast to int) is the share of rows where it is true.
select
    m.duration_bucket,
    count(*) as videos,
    round(100.0 * avg(cast(f.ecr > 0.5 as integer)), 1) as pct_above_half
from marts.dim_video_media as m
join marts.fct_video_engagement as f using (video_id)
group by m.duration_bucket
order by m.duration_bucket;

-- Q14
-- Filter to downloaded rows, then group by two columns.
select ecr_decile, link_domain, count(*) as downloaded_videos
from marts.fct_video_engagement
where is_downloaded
group by ecr_decile, link_domain
order by ecr_decile, link_domain;

-- Q15
-- Anti-join: keep rows for which NO matching row exists in the other table.
select count(*) as not_downloaded
from marts.fct_video_engagement as f
where not exists (
    select 1 from marts.dim_video_media as m where m.video_id = f.video_id
);

-- Q16
-- The same idea with NOT IN (safe here because video_id is never null).
select count(*) as val_ids_not_in_train
from staging.stg_val
where video_id not in (select video_id from staging.stg_train);

-- Q17
-- LEFT JOIN keeps every downloaded video; where nothing matched, the right side is NULL.
-- 0 rows expected: we only downloaded Ids picked from train (and dbt's relationships test checks it).
select m.video_id
from marts.dim_video_media as m
left join marts.fct_video_engagement as f using (video_id)
where f.video_id is null;

-- Q18
-- The classic duplicate check: group by the key and keep groups bigger than 1.
select video_id, count(*) as copies
from staging.stg_train
group by video_id
having count(*) > 1;

-- Q19
-- Ties: group by the value itself, not by the Id.
select ecr, count(*) as videos_sharing_value
from marts.fct_video_engagement
group by ecr
having count(*) > 1
order by videos_sharing_value desc, ecr
limit 10;

-- Q20
-- A window COUNT over each ECR value tells every row how many rows share its value.
select count(*) as videos_with_tied_ecr
from (
    select ecr, count(*) over (partition by ecr) as same_value
    from marts.fct_video_engagement
)
where same_value > 1;

-- Q21
-- The CTE builds the buckets once; the main query compares each bucket with the overall mean.
with bucketed as (
    select
        ecr,
        case
            when title_length = 0 then '1 none'
            when title_length <= 20 then '2 1-20'
            when title_length <= 50 then '3 21-50'
            when title_length <= 100 then '4 51-100'
            else '5 101+'
        end as title_bucket   -- the number prefix keeps the buckets in a sensible order
    from marts.fct_video_engagement
),
overall as (
    select avg(ecr) as overall_mean from marts.fct_video_engagement
)
select
    title_bucket,
    count(*) as videos,
    round(avg(ecr), 3) as mean_ecr,
    round(avg(ecr) - any_value(overall_mean), 3) as diff_from_overall
from bucketed
cross join overall
group by title_bucket
order by title_bucket;

-- Q22
-- The CTE counts per domain; the final select turns counts into a share.
with per_domain as (
    select
        link_domain,
        count(*) as videos,
        count_if(ecr_decile = 9) as top_decile_videos
    from marts.fct_video_engagement
    group by link_domain
)
select
    link_domain,
    videos,
    top_decile_videos,
    round(100.0 * top_decile_videos / videos, 1) as pct_in_top_decile
from per_domain
order by link_domain;

-- Q23
-- quantile_cont interpolates between values; median() is the same as the 0.5 quantile.
select
    round(median(duration_s), 1) as median_s,
    round(quantile_cont(duration_s, 0.9), 1) as p90_s
from marts.dim_video_media;

-- Q24
-- Percentiles per group: the aggregate runs once for each has_title value.
select
    has_title,
    round(quantile_cont(ecr, 0.25), 3) as p25,
    round(quantile_cont(ecr, 0.50), 3) as p50,
    round(quantile_cont(ecr, 0.75), 3) as p75
from marts.fct_video_engagement
group by has_title
order by has_title;

-- Q25
-- Convert bytes to MB (1 MB = 1,000,000 bytes) inside the aggregate.
select orientation, count(*) as videos, round(median(file_size_bytes) / 1e6, 2) as median_mb
from marts.dim_video_media
group by orientation
order by videos desc;

-- Q26
-- ROW_NUMBER restarts at 1 in every decile; keeping row 1 gives the top video per group.
select ecr_decile, video_id, duration_s
from (
    select
        f.ecr_decile,
        m.video_id,
        m.duration_s,
        row_number() over (partition by f.ecr_decile order by m.duration_s desc, m.video_id) as rn
    from marts.dim_video_media as m
    join marts.fct_video_engagement as f using (video_id)
)
where rn = 1
order by ecr_decile;

-- Q27
-- Ties get the same RANK, and RANK then skips numbers (1,1,1,4); DENSE_RANK never skips (1,1,1,2).
-- Many videos share the top ECR value, so RANK jumps a lot while DENSE_RANK goes 1, 2, 3...
select
    video_id,
    ecr,
    rank() over (order by ecr desc) as rnk,
    dense_rank() over (order by ecr desc) as dense_rnk
from marts.fct_video_engagement
order by ecr desc, video_id
limit 50;

-- Q28
-- NTILE(4) deals rows out into 4 groups of (almost) equal size, in duration order.
with quartiles as (
    select
        m.duration_s,
        f.ecr,
        ntile(4) over (order by m.duration_s) as duration_quartile
    from marts.dim_video_media as m
    join marts.fct_video_engagement as f using (video_id)
)
select
    duration_quartile,
    count(*) as videos,
    round(min(duration_s), 1) as min_s,
    round(max(duration_s), 1) as max_s,
    round(avg(ecr), 3) as mean_ecr
from quartiles
group by duration_quartile
order by duration_quartile;

-- Q29
-- LAG looks at the previous row (in hashtag_count order), so we can subtract it.
with per_count as (
    select hashtag_count, count(*) as videos, avg(ecr) as mean_ecr
    from marts.fct_video_engagement
    where hashtag_count <= 10
    group by hashtag_count
)
select
    hashtag_count,
    videos,
    round(mean_ecr, 3) as mean_ecr,
    round(mean_ecr - lag(mean_ecr) over (order by hashtag_count), 3) as change_from_previous
from per_count
order by hashtag_count;

-- Q30
-- A running SUM over ordered groups gives a cumulative count; dividing by the total gives a share.
with per_second as (
    select floor(duration_s)::integer as second, count(*) as videos
    from marts.dim_video_media
    group by 1
),
cumulative as (
    select
        second,
        videos,
        sum(videos) over (order by second) as videos_so_far,
        100.0 * sum(videos) over (order by second) / sum(videos) over () as cum_pct
    from per_second
)
select second, videos, videos_so_far, round(cum_pct, 1) as cum_pct,
       -- the first second where the running share reaches 50%:
       min(case when cum_pct >= 50 then second end) over () as first_second_at_50pct
from cumulative
order by second;
