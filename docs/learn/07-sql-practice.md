# 07 — SQL practice set

## 1. What we did
We wrote 30 SQL questions about our own warehouse (`sql/practice_questions.md`), from simple counts to
window functions, and a working DuckDB answer for each (`sql/practice_solutions.sql`).
A small runner (`sql/run_practice.py`) runs every answer read-only and reports errors; all 30 run.

## 2. Why we did it
SQL is asked in almost every data interview. Practising on data you know well (ECR, deciles, durations)
means you can check whether an answer *makes sense*, not only whether it runs.

## 3. How it works
- Each solution starts with a marker line `-- Q07`. The runner splits the file on those markers with a
  regular expression, so each piece is one query.
- `uv run python sql/run_practice.py` runs all 30 and prints the row count of each, or the error.
- `uv run python sql/run_practice.py 27` prints query 27 and shows its result table.
- The connection is `read_only=True`, so practice can never damage the warehouse.

## 4. New concepts
- **JOIN**: combine rows from two tables that share a key. Example: `fct_video_engagement join dim_video_media using (video_id)`.
- **GROUP BY / HAVING**: one row per group; HAVING filters groups after aggregation. Example: hashtag counts with 1,000+ videos (Q9).
- **CTE (`WITH`)**: a named sub-query you can read top to bottom. Example: title-length buckets in Q21.
- **Anti-join**: find rows with no match. Example: labelled videos that were not downloaded (Q15).
- **Window function**: a calculation over related rows that keeps every row. Example: `row_number() over (partition by ecr_decile ...)` (Q26).
- **RANK vs DENSE_RANK**: both give ties the same number; RANK then skips (1,1,3), DENSE_RANK doesn't (1,1,2). Example: 45 videos tie at the top ECR (Q27).
- **NTILE(n)**: split ordered rows into n equal groups. Example: duration quartiles (Q28).
- **LAG**: the value from the previous row. Example: change in mean ECR per extra hashtag (Q29).
- **Percentile (`quantile_cont`)**: the value below which a given share of rows falls. Example: the 90th percentile of duration (Q23).

## 5. What could go wrong
| Problem | How to avoid it |
| --- | --- |
| A join double-counts rows | Know the grain: both marts have one row per video_id, so the join is 1-to-1. |
| `NOT IN` with a NULL in the list returns nothing | Prefer `NOT EXISTS`; `NOT IN` is safe here only because video_id is never null. |
| WHERE on an aggregate | Use HAVING for conditions on `count(*)`, `avg(...)`. |
| Ties give unstable "top 1" results | Add a tie-breaker to ORDER BY (Q26 sorts by video_id too). |
| Showing private text | Questions only select Ids and numbers, never titles or links. |

## 6. Interview questions
1. **WHERE vs HAVING?** WHERE filters rows before grouping; HAVING filters groups after aggregation.
2. **How do you find duplicates?** `group by key having count(*) > 1`.
3. **Two ways to write an anti-join?** `NOT EXISTS (...)` or `LEFT JOIN ... WHERE right.key IS NULL` (and `NOT IN` if no NULLs).
4. **ROW_NUMBER vs RANK vs DENSE_RANK?** ROW_NUMBER is always unique; RANK gives ties the same rank and skips; DENSE_RANK gives ties the same rank without gaps.
5. **Why use a CTE?** To name intermediate steps so a long query reads top to bottom and each step can be checked alone.
