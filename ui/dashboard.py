"""ViralLens dashboard: 4 charts from the warehouse, each with a one-line finding.

Run:
    uv run streamlit run ui/dashboard.py

Reads data/warehouse.duckdb in read-only mode (build it first: cd warehouse && uv run dbt build).
Shows statistics only, never raw titles, descriptions or links.
"""

from pathlib import Path

import altair as alt
import duckdb
import pandas as pd
import streamlit as st

DB = Path(__file__).resolve().parents[1] / "data" / "warehouse.duckdb"
BLUE, GREY = "#257de0", "#9c9c9c"


@st.cache_data  # run each query once per session, not on every click
def query(sql: str) -> pd.DataFrame:
    # read_only=True: the dashboard can never change the warehouse, and it can be open
    # at the same time as other readers.
    with duckdb.connect(str(DB), read_only=True) as con:
        return con.sql(sql).df()


def mean_ecr_chart(df: pd.DataFrame, x: str, x_title: str, order: list[str] | None = None) -> alt.LayerChart:
    """Bars = mean ECR per group; dashed line = 0.5, the average video (ECR is a rank)."""
    bars = (
        alt.Chart(df)
        .mark_bar(color=BLUE, cornerRadiusTopLeft=4, cornerRadiusTopRight=4, size=36)
        .encode(
            x=alt.X(f"{x}:N", title=x_title, sort=order, axis=alt.Axis(labelAngle=0)),
            y=alt.Y("mean_ecr:Q", title="mean ECR", scale=alt.Scale(domain=[0, 0.75])),
            tooltip=[
                alt.Tooltip(f"{x}:N", title=x_title),
                alt.Tooltip("mean_ecr:Q", title="mean ECR", format=".3f"),
                alt.Tooltip("videos:Q", title="videos", format=","),
            ],
        )
    )
    average = alt.Chart(pd.DataFrame({"y": [0.5]})).mark_rule(color=GREY, strokeDash=[4, 4]).encode(y="y:Q")
    return (bars + average).properties(height=280)


st.set_page_config(page_title="ViralLens", layout="wide")
st.title("ViralLens: what goes with a strong hook?")
st.caption(
    "ECR = hook score, a rank from 0 to 1. The dashed line (0.5) is the average video. "
    "All differences are correlations: hints, not proof."
)

if not DB.exists():
    st.error(f"Warehouse not found at {DB}. Build it first: cd warehouse && uv run dbt build")
    st.stop()

totals = query("""
    select count(*) as videos, count_if(is_downloaded) as downloaded
    from marts.fct_video_engagement
""").iloc[0]
c1, c2 = st.columns(2)
c1.metric("Labelled videos", f"{totals.videos:,}")
c2.metric("Downloaded videos", f"{totals.downloaded:,}")

left, right = st.columns(2)

# 1. ECR distribution -------------------------------------------------------
with left:
    st.subheader("1. ECR distribution")
    hist = query("""
        select least(floor(ecr * 20), 19) / 20 as band_start, count(*) as videos
        from marts.fct_video_engagement
        group by 1 order by 1
    """)
    hist["band"] = hist["band_start"].map(lambda b: f"{b:.2f}-{b + 0.05:.2f}")
    chart = (
        alt.Chart(hist)
        .mark_bar(color=BLUE, cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
        .encode(
            x=alt.X("band:N", title="ECR band", axis=alt.Axis(labelAngle=-45)),
            y=alt.Y("videos:Q", title="videos"),
            tooltip=["band", alt.Tooltip("videos:Q", format=",")],
        )
        .properties(height=280)
    )
    st.altair_chart(chart, width="stretch")
    spread = (hist["videos"].max() - hist["videos"].min()) / hist["videos"].mean()
    st.markdown(
        f"**Finding:** every 0.05 band holds about {hist['videos'].mean():,.0f} videos "
        f"(max-min gap {spread:.0%} of the average): ECR is a uniform rank, so 0.5 is the natural baseline."
    )

# 2. Title length -----------------------------------------------------------
with right:
    st.subheader("2. Title length")
    order = ["none", "1-20", "21-50", "51-100", "101+"]
    titles = query("""
        select
            case when title_length = 0 then 'none'
                 when title_length <= 20 then '1-20'
                 when title_length <= 50 then '21-50'
                 when title_length <= 100 then '51-100'
                 else '101+' end as title_length,
            count(*) as videos, avg(ecr) as mean_ecr
        from marts.fct_video_engagement
        group by 1
    """)
    st.altair_chart(mean_ecr_chart(titles, "title_length", "title length (characters)", order), width="stretch")
    t = titles.set_index("title_length")["mean_ecr"]
    st.markdown(
        f"**Finding:** videos with no title average {t['none']:.2f} ECR; "
        f"with a title, {t.drop('none').min():.2f}-{t.drop('none').max():.2f}."
    )

left, right = st.columns(2)

# 3. Link domain ------------------------------------------------------------
with left:
    st.subheader("3. Link domain")
    domains = query("""
        select link_domain, count(*) as videos, avg(ecr) as mean_ecr,
               100.0 * count_if(ecr_decile = 9) / count(*) as pct_top_decile
        from marts.fct_video_engagement
        group by 1
    """)
    st.altair_chart(mean_ecr_chart(domains, "link_domain", "link domain"), width="stretch")
    d = domains.sort_values("mean_ecr")
    low, high = d.iloc[0], d.iloc[-1]
    st.markdown(
        f"**Finding:** {low.link_domain} videos average {low.mean_ecr:.2f} ECR vs {high.mean_ecr:.2f}; "
        f"only {low.pct_top_decile:.1f}% of them are in the top decile (vs {high.pct_top_decile:.1f}%)."
    )

# 4. Duration (downloaded subset) --------------------------------------------
with right:
    st.subheader("4. Video duration (downloaded videos)")
    order = ["0-10s", "10-20s", "20-30s", "30-45s", "45s+"]
    durations = query("""
        select m.duration_bucket, count(*) as videos, avg(f.ecr) as mean_ecr
        from marts.dim_video_media as m
        join marts.fct_video_engagement as f using (video_id)
        group by 1
    """)
    st.altair_chart(mean_ecr_chart(durations, "duration_bucket", "duration", order), width="stretch")
    du = durations.set_index("duration_bucket")
    best, worst = du["mean_ecr"].idxmax(), du["mean_ecr"].idxmin()
    st.markdown(
        f"**Finding:** {best} videos average {du.loc[best, 'mean_ecr']:.2f} ECR and {worst} videos "
        f"{du.loc[worst, 'mean_ecr']:.2f} (n = {du['videos'].sum():,} downloaded videos)."
    )

with st.expander("Show the numbers as tables"):
    st.dataframe(titles, hide_index=True)
    st.dataframe(domains, hide_index=True)
    st.dataframe(durations, hide_index=True)
