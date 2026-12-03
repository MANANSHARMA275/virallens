# 08 — A Streamlit dashboard

## 1. What we did
We built `ui/dashboard.py`, a web page made with Streamlit that reads the warehouse (read-only) and shows
two headline numbers and 4 charts: the ECR distribution, ECR by title length, ECR by link domain, and ECR by
video duration. Under each chart is a one-line finding that is **computed from the data**, so it stays true
when the data changes. We checked that it starts without errors.

## 2. Why we did it
A dashboard lets someone who doesn't write SQL see the main results in a minute.
It also proves the warehouse is useful: the page is just 4 short SQL queries on top of it.

## 3. How it works
1. `query(sql)` opens `data/warehouse.duckdb` with `read_only=True`, runs the SQL, and returns a pandas table.
   `@st.cache_data` remembers the result, so the query runs once, not on every click.
2. If the database is missing, the page shows a clear error and stops (`st.stop()`), instead of crashing.
3. `mean_ecr_chart()` draws bars (mean ECR per group) with Altair, plus a dashed line at 0.5, the
   average video. Hovering a bar shows the exact mean and the number of videos.
4. Each finding is an f-string filled from the query result, e.g. the lowest- and highest-scoring groups.
5. "Show the numbers as tables" gives the same numbers as tables, for anyone who can't read the chart.

**How we tested it**
- `streamlit.testing.v1.AppTest` runs the script without a browser and reports any exception: 0.
- We also started the real server headless and checked `/_stcore/health` returned 200, then stopped it.

## 4. New concepts
- **Streamlit**: a Python library that turns a script into a web page. Example: `uv run streamlit run ui/dashboard.py`.
- **Read-only connection**: a connection that can't change data. Example: `duckdb.connect(..., read_only=True)`.
- **Caching**: remembering a result to avoid recomputing it. Example: `@st.cache_data` on `query()`.
- **Altair**: a Python charting library with built-in hover tooltips. Example: the bar charts.
- **Reference line**: a line that gives the reader a comparison point. Example: the dashed line at ECR 0.5.
- **Headless**: running a server with no browser window. Example: our start-up check.

## 5. What could go wrong, and how it's handled
| Problem | How it's handled |
| --- | --- |
| Warehouse not built yet | Clear error message and `st.stop()`. |
| Dashboard changes data by mistake | Read-only connection. |
| Slow page on every click | Results cached with `@st.cache_data`. |
| Finding text goes stale after a data update | Findings are computed from the query results. |
| Colour-only meaning | One colour per chart; labels, tooltips and tables carry the numbers. |
| Showing private text | Queries return only counts and averages. |

## 6. Interview questions
1. **Why open the database read-only?** The dashboard only needs to read; read-only prevents accidental writes and lets other readers use the file at the same time.
2. **What does `@st.cache_data` do?** It stores a function's result for given inputs, so Streamlit's rerun-on-every-click doesn't re-query the database.
3. **Why compute the findings instead of typing them?** Typed text goes stale when data changes; computed text always matches the chart.
4. **How did you test a web app without clicking around?** Streamlit's `AppTest` ran the script and reported exceptions, and a headless start plus a health-check request confirmed the server works.
5. **Why draw a line at 0.5?** ECR is a rank, so 0.5 is the average video; the line shows at a glance which groups do better or worse.
