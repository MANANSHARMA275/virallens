# SQL practice: the ViralLens warehouse

30 questions, from easy to hard. Answers (DuckDB SQL) are in `practice_solutions.sql`, numbered to match.
Try each one yourself first.

## The tables
Database: `data/warehouse.duckdb` (build it with `cd warehouse && uv run dbt build`).

| Table | Grain (one row = ...) | Main columns |
| --- | --- | --- |
| `marts.fct_video_engagement` | one labelled video (106,192) | video_id, ecr, ecr_decile, has_title, has_description, title_length, hashtag_count, link_domain, is_downloaded |
| `marts.dim_video_media` | one downloaded, readable video (~4,500) | video_id, duration_s, duration_bucket, orientation, width_px, height_px, fps, has_audio, file_size_bytes |
| `staging.stg_train` | one labelled video | video_id, ecr, ecr_decile, text columns, feature columns |
| `staging.stg_val` | one unlabelled validation video (6,000) | video_id, text columns, feature columns (no ecr) |

Open a SQL prompt: `uv run python -c "import duckdb; duckdb.connect('data/warehouse.duckdb', read_only=True).sql('...').show()"`,
or use the runner: `uv run python sql/run_practice.py 7` runs solution 7.

Privacy rule: don't select title, description or download_link in your answers. Counts and statistics only.

## Easy: counting and filtering
1. How many rows are in `fct_video_engagement`?
2. How many of those videos were downloaded (`is_downloaded`)?
3. What are the average, minimum and maximum ECR?
4. How many videos have a title, and what percentage of all videos is that?
5. Count the videos per `link_domain`, largest first.
6. List the 10 longest videos in `dim_video_media` (video_id and duration in seconds).

## GROUP BY and HAVING
7. For each `ecr_decile`, show the number of videos and the mean ECR, ordered by decile.
8. Show the mean ECR for each combination of `has_title` and `has_description` (4 groups), with counts.
9. For each `hashtag_count` that appears in at least 1,000 videos, show the count and the mean ECR.
10. Show the mean ECR per `duration_bucket`, keeping only buckets with at least 200 videos.

## Joins
11. Join the two marts: what is the mean ECR and number of videos for each `orientation`?
12. For downloaded videos, what is the mean duration in each `ecr_decile`?
13. For each `duration_bucket`, what share of videos have ECR above 0.5?
14. Count the downloaded videos per `ecr_decile` and `link_domain`.

## Anti-joins (find what is missing)
15. Using `NOT EXISTS` (not the `is_downloaded` flag), count the labelled videos that have no row in `dim_video_media`.
16. How many validation videos (`stg_val`) have an Id that is not in `stg_train`?
17. Using a `LEFT JOIN ... IS NULL`, find downloaded videos that are not in `fct_video_engagement`. (The answer should be 0. Why?)

## Duplicates
18. Check `stg_train` for duplicate `video_id`s: show any id that appears more than once.
19. ECR has ties. Show the 10 ECR values shared by the most videos, and how many videos share each.
20. How many videos share their exact ECR value with at least one other video?

## CTEs (WITH ... AS)
21. With a CTE, put `title_length` into buckets (none, 1-20, 21-50, 51-100, 101+), then show each bucket's mean ECR and its difference from the overall mean ECR.
22. With a CTE, compute for each `link_domain` the share of its videos that are in the top ECR decile (9).

## Percentiles
23. What are the median and the 90th percentile of `duration_s`?
24. Show the ECR quartiles (25th, 50th, 75th percentile) for videos with a title vs without.
25. For each `orientation`, what is the median file size in MB?

## Window functions
26. With `ROW_NUMBER`, find the single longest downloaded video in each `ecr_decile`.
27. Rank all videos by ECR (highest first) with both `RANK` and `DENSE_RANK`. Show the first 50 rows and explain why the two columns differ.
28. With `NTILE(4)`, split downloaded videos into 4 equal groups by duration, and show each group's duration range and mean ECR.
29. For `hashtag_count` 0 to 10, show the mean ECR and, using `LAG`, the change from the previous hashtag count.
30. Build the cumulative distribution of duration: for each whole second of duration, the running percentage of downloaded videos at or below it. At which second does it first reach 50%?
