"""Aggregations and Plotly figure specs for the dashboard API."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio

from config import DELIVERY_TARGET_MIN


def _figure_dict(fig: go.Figure) -> dict:
    """JSON-safe for Flask `jsonify` (`to_plotly_json` can leave numpy arrays)."""
    return json.loads(pio.to_json(fig))


def _sample_df(df: pd.DataFrame, n: int = 2000) -> pd.DataFrame:
    if len(df) <= n:
        return df
    return df.sample(n=n, random_state=42)


def compute_kpis(df: pd.DataFrame, baseline: pd.DataFrame) -> dict:
    on_time_mask = df["delay_category"] == "On Time"
    on_time_pct = float(on_time_mask.mean() * 100) if len(df) else 0.0

    avg_delivery = float(df["delivery_time_min"].mean()) if len(df) else 0.0
    avg_rating = float(df["customer_rating"].mean()) if len(df) else 0.0
    avg_prep = float(df["prep_time_min"].mean()) if len(df) else 0.0

    prep_share = 0.0
    if len(df) and df["delivery_time_min"].sum() > 0:
        prep_share = float(
            df["prep_time_min"].sum() / df["delivery_time_min"].sum() * 100
        )

    base_del = float(baseline["delivery_time_min"].mean()) if len(baseline) else 0.0
    base_rat = float(baseline["customer_rating"].mean()) if len(baseline) else 0.0
    base_on = (
        float((baseline["delay_category"] == "On Time").mean() * 100)
        if len(baseline)
        else 0.0
    )
    base_prep = float(baseline["prep_time_min"].mean()) if len(baseline) else 0.0

    half = len(df) // 2
    rating_delta_month = 0.0
    ontime_delta_month = 0.0
    if half > 10:
        df_sorted = df.sort_values("order_id")
        first = df_sorted.iloc[:half]
        second = df_sorted.iloc[half:]
        rating_delta_month = float(
            second["customer_rating"].mean() - first["customer_rating"].mean()
        )
        ontime_delta_month = float(
            (second["delay_category"] == "On Time").mean()
            - (first["delay_category"] == "On Time").mean()
        ) * 100

    vs_target_delivery = avg_delivery - DELIVERY_TARGET_MIN

    delay_pct = round(100.0 - on_time_pct, 1)
    satisfaction_score = round((avg_rating / 5.0) * 100.0, 1) if len(df) else 0.0

    return {
        "order_count": int(len(df)),
        "avg_delivery_time_min": round(avg_delivery, 1),
        "avg_customer_rating": round(avg_rating, 2),
        "on_time_pct": round(on_time_pct, 1),
        "delay_pct": delay_pct,
        "satisfaction_score": satisfaction_score,
        "avg_prep_time_min": round(avg_prep, 1),
        "prep_share_of_delivery_pct": round(prep_share, 1),
        "vs_target_delivery_min": round(vs_target_delivery, 1),
        "vs_baseline_rating": round(avg_rating - base_rat, 2),
        "vs_baseline_on_time_pp": round(on_time_pct - base_on, 1),
        "vs_baseline_prep_min": round(avg_prep - base_prep, 1),
        "pseudo_rating_trend_vs_split": round(rating_delta_month, 2),
        "pseudo_ontime_trend_pp": round(ontime_delta_month, 1),
    }


def _empty_chart_figure(message: str, height: int = 360) -> dict:
    """Plotly.js often hides annotation-only figures; keep one invisible trace."""
    fig = go.Figure(
        data=[
            go.Scatter(
                x=[0],
                y=[0],
                mode="markers",
                marker=dict(size=0, opacity=0),
                showlegend=False,
                hoverinfo="skip",
            )
        ]
    )
    fig.add_annotation(
        text=message,
        xref="paper",
        yref="paper",
        x=0.5,
        y=0.5,
        showarrow=False,
        font=dict(size=14, color="#64748b"),
    )
    fig.update_layout(
        height=height,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(visible=False),
        yaxis=dict(visible=False),
        margin=dict(l=20, r=20, t=40, b=20),
        showlegend=False,
    )
    return _figure_dict(fig)


def correlation_figure(df: pd.DataFrame) -> dict:
    d = _sample_df(df, 2500)
    if len(d) == 0:
        return _empty_chart_figure("No orders in this slice for correlation.")

    x = d["delivery_time_min"].values.astype(float)
    y = d["customer_rating"].values.astype(float)

    coef = 0.0
    trend: go.Scatter | None = None
    if len(d) > 1 and np.nanstd(x) > 1e-9 and np.nanstd(y) > 1e-9:
        cmat = np.corrcoef(x, y)[0, 1]
        coef = float(cmat) if np.isfinite(cmat) else 0.0
        z = np.polyfit(x, y, 1)
        xa0, xa1 = float(np.nanmin(x)), float(np.nanmax(x))
        pad = max(2.0, (xa1 - xa0) * 0.06)
        line_x = np.linspace(xa0 - pad, xa1 + pad, 50)
        line_y = z[0] * line_x + z[1]
        trend = go.Scatter(
            x=line_x,
            y=line_y,
            mode="lines",
            line=dict(color="#ef4444", width=2, dash="dash"),
            name="Trend",
        )

    xa_min, xa_max = float(np.nanmin(x)), float(np.nanmax(x))
    x_pad = max(2.0, (xa_max - xa_min) * 0.05)
    x_range = [max(0.0, xa_min - x_pad), xa_max + x_pad]

    scatter = go.Scatter(
        x=x,
        y=y,
        mode="markers",
        marker=dict(size=6, color="rgba(59,130,246,0.35)", line=dict(width=0)),
        name="Orders",
        hovertemplate="Delivery %{x:.0f} min<br>Rating %{y:.1f}<extra></extra>",
    )
    traces: list = [scatter]
    if trend is not None:
        traces.append(trend)

    r_txt = f"{coef:.2f}" if np.isfinite(coef) else "n/a"
    layout = go.Layout(
        margin=dict(l=40, r=20, t=40, b=40),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#e2e8f0"),
        title=dict(
            text=f"Delivery time vs rating (r = {r_txt})",
            font=dict(size=14),
        ),
        xaxis=dict(
            title="Delivery time (min)",
            gridcolor="rgba(148,163,184,0.2)",
            range=x_range,
        ),
        yaxis=dict(
            title="Customer rating",
            gridcolor="rgba(148,163,184,0.2)",
            range=[1, 5],
        ),
        showlegend=False,
        height=360,
    )
    fig = go.Figure(data=traces, layout=layout)
    return _figure_dict(fig)


def distance_satisfaction_figure(df: pd.DataFrame) -> dict:
    if len(df) == 0:
        return _empty_chart_figure("No orders in this slice.")
    order_b = ["0-3 km", "3-6 km", "6-10 km", "10+ km"]
    grp = (
        df.groupby("distance_bucket", observed=False)["customer_rating"]
        .mean()
        .reindex(order_b)
    )
    colors = ["#22c55e", "#4ade80", "#86efac", "#bbf7d0"]
    fig = go.Figure(
        data=[
            go.Bar(
                x=list(grp.index.astype(str)),
                y=grp.values,
                marker_color=colors[: len(grp)],
                text=[f"{v:.2f}" if pd.notna(v) else "" for v in grp.values],
                textposition="outside",
                hovertemplate="%{x}<br>Avg rating %{y:.2f}<extra></extra>",
            )
        ]
    )
    fig.update_layout(
        margin=dict(l=40, r=20, t=40, b=40),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#e2e8f0"),
        title=dict(text="Distance vs avg satisfaction (rating)", font=dict(size=14)),
        yaxis=dict(
            title="Avg rating",
            gridcolor="rgba(148,163,184,0.2)",
            range=[0, 5.5],
        ),
        xaxis=dict(title="Distance bucket"),
        height=360,
    )
    return _figure_dict(fig)


def restaurant_prep_figure(df: pd.DataFrame, top_n: int = 10) -> dict:
    grp = (
        df.groupby("restaurant_name")["prep_time_min"]
        .mean()
        .sort_values(ascending=False)
        .head(top_n)
    )
    fig = go.Figure(
        data=[
            go.Bar(
                x=grp.values,
                y=grp.index.astype(str),
                orientation="h",
                marker_color="#f97316",
                hovertemplate="%{y}<br>Avg prep %{x:.1f} min<extra></extra>",
            )
        ]
    )
    fig.update_layout(
        margin=dict(l=120, r=20, t=40, b=40),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#e2e8f0"),
        title=dict(text="Top restaurants by avg prep time (min)", font=dict(size=14)),
        xaxis=dict(title="Minutes", gridcolor="rgba(148,163,184,0.2)"),
        yaxis=dict(autorange="reversed"),
        height=max(320, top_n * 28),
    )
    return _figure_dict(fig)


def hour_delay_figure(df: pd.DataFrame) -> dict:
    grp = df.groupby("hour_of_day")["delivery_time_min"].mean().sort_index()
    fig = go.Figure(
        data=[
            go.Scatter(
                x=grp.index.astype(int),
                y=grp.values,
                mode="lines+markers",
                fill="tozeroy",
                fillcolor="rgba(244,63,94,0.15)",
                line=dict(color="#f43f5e", width=2),
                marker=dict(size=8, color="#fb7185"),
                hovertemplate="Hour %{x}:00<br>Avg delivery %{y:.1f} min<extra></extra>",
            )
        ]
    )
    fig.update_layout(
        margin=dict(l=40, r=20, t=40, b=40),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#e2e8f0"),
        title=dict(
            text="Hour of day vs avg delivery time (proxy hour from order id)",
            font=dict(size=14),
        ),
        xaxis=dict(
            title="Hour (10–20)",
            tickmode="linear",
            dtick=1,
            gridcolor="rgba(148,163,184,0.2)",
        ),
        yaxis=dict(title="Avg delivery (min)", gridcolor="rgba(148,163,184,0.2)"),
        height=360,
    )
    return _figure_dict(fig)


def rating_distribution_figure(df: pd.DataFrame) -> dict:
    if len(df) == 0:
        return _empty_chart_figure("No ratings in this slice.", height=340)
    counts = df["customer_rating"].dropna().value_counts().sort_index()
    if counts.empty:
        return _empty_chart_figure("No ratings in this slice.", height=340)
    labels = [f"{int(i)}★" for i in counts.index]
    colors = ["#ef4444", "#f97316", "#eab308", "#86efac", "#15803d"]
    fig = go.Figure(
        data=[
            go.Pie(
                labels=labels,
                values=counts.values,
                hole=0.55,
                marker=dict(colors=colors[: len(labels)]),
                sort=False,
                hovertemplate="%{label}<br>%{percent}<extra></extra>",
            )
        ]
    )
    fig.update_layout(
        margin=dict(l=20, r=20, t=40, b=20),
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#e2e8f0"),
        title=dict(text="Rating distribution", font=dict(size=14)),
        showlegend=True,
        legend=dict(orientation="v", font=dict(size=11)),
        height=340,
    )
    return _figure_dict(fig)


def correlation_heatmap_figure(df: pd.DataFrame) -> dict:
    cols = [
        "prep_time_min",
        "delivery_time_min",
        "distance_km",
        "customer_rating",
        "delivery_person_rating",
        "multiple_deliveries",
        "vehicle_condition",
    ]
    d = df[cols].dropna()
    if len(d) < 30:
        return _empty_chart_figure(
            "Not enough complete rows for a correlation heatmap in this slice.",
            height=420,
        )

    corr = d.corr(numeric_only=True)
    labels = [c.replace("_", " ") for c in corr.columns]
    fig = go.Figure(
        data=[
            go.Heatmap(
                z=corr.values,
                x=labels,
                y=labels,
                colorscale="RdBu",
                zmid=0,
                zmin=-1,
                zmax=1,
                hovertemplate="%{y} vs %{x}<br>r = %{z:.2f}<extra></extra>",
            )
        ]
    )
    fig.update_layout(
        margin=dict(l=100, r=80, t=48, b=40),
        title=dict(text="Numeric feature correlation heatmap", font=dict(size=14)),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#334155"),
        height=420,
    )
    return _figure_dict(fig)


def traffic_impact_figure(df: pd.DataFrame) -> dict:
    grp = df.groupby("traffic_density")["delivery_time_min"].mean().sort_values()
    fig = go.Figure(
        data=[
            go.Bar(
                x=grp.index.astype(str),
                y=grp.values,
                marker_color="#6366f1",
                hovertemplate="%{x}<br>Avg delivery %{y:.1f} min<extra></extra>",
            )
        ]
    )
    fig.update_layout(
        title=dict(text="Traffic density vs avg delivery time", font=dict(size=14)),
        xaxis=dict(title="Traffic"),
        yaxis=dict(title="Avg delivery (min)", gridcolor="rgba(148,163,184,0.35)"),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#334155"),
        height=360,
        margin=dict(l=48, r=24, t=48, b=48),
    )
    return _figure_dict(fig)


def weather_impact_figure(df: pd.DataFrame) -> dict:
    grp = df.groupby("weather_conditions")["delivery_time_min"].mean().sort_values()
    fig = go.Figure(
        data=[
            go.Bar(
                x=grp.index.astype(str),
                y=grp.values,
                marker_color="#0ea5e9",
                hovertemplate="%{x}<br>Avg delivery %{y:.1f} min<extra></extra>",
            )
        ]
    )
    fig.update_layout(
        title=dict(text="Weather vs avg delivery time", font=dict(size=14)),
        xaxis=dict(title="Weather"),
        yaxis=dict(title="Avg delivery (min)", gridcolor="rgba(148,163,184,0.35)"),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#334155"),
        height=360,
        margin=dict(l=48, r=24, t=48, b=48),
    )
    return _figure_dict(fig)


def delay_categories_figure(df: pd.DataFrame) -> dict:
    order_cats = ["On Time", "Slight Delay", "Moderate Delay", "Severe Delay"]
    vc = df["delay_category"].value_counts().reindex(order_cats).fillna(0)
    fig = go.Figure(
        data=[
            go.Bar(
                x=[str(i) for i in vc.index],
                y=vc.values,
                marker_color=["#22c55e", "#eab308", "#f97316", "#dc2626"][: len(vc)],
                hovertemplate="%{x}<br>Orders %{y}<extra></extra>",
            )
        ]
    )
    fig.update_layout(
        title=dict(text="Orders by delay category", font=dict(size=14)),
        xaxis=dict(title="Delay category"),
        yaxis=dict(title="Order count", gridcolor="rgba(148,163,184,0.35)"),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#334155"),
        height=360,
        margin=dict(l=48, r=24, t=48, b=48),
    )
    return _figure_dict(fig)


def sentiment_satisfaction_figure(df: pd.DataFrame) -> dict:
    if len(df) == 0:
        return _empty_chart_figure("No orders in this slice.", height=340)
    sat_order = ["Happy", "Neutral", "Unhappy"]
    sat = df["satisfaction_level"].value_counts().reindex(sat_order).fillna(0)
    fig = go.Figure(
        data=[
            go.Bar(
                name="Satisfaction level",
                x=sat.index.astype(str),
                y=sat.values,
                marker_color=["#15803d", "#ca8a04", "#b91c1c"],
                hovertemplate="%{x}<br>%{y} orders<extra></extra>",
            )
        ]
    )
    fig.update_layout(
        title=dict(text="Satisfaction level distribution", font=dict(size=14)),
        xaxis=dict(title="Level"),
        yaxis=dict(title="Orders", gridcolor="rgba(148,163,184,0.35)"),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#334155"),
        height=340,
        margin=dict(l=48, r=24, t=48, b=48),
    )
    return _figure_dict(fig)


def restaurant_efficiency_figure(df: pd.DataFrame) -> dict:
    d = _sample_df(df, 1500)
    fig = go.Figure(
        data=[
            go.Scatter(
                x=d["prep_time_min"],
                y=d["delivery_time_min"],
                mode="markers",
                marker=dict(
                    size=6,
                    color=d["customer_rating"],
                    colorscale="Viridis",
                    cmin=1,
                    cmax=5,
                    colorbar=dict(title="Rating"),
                    showscale=True,
                ),
                text=d["restaurant_name"],
                hovertemplate="Prep %{x} min<br>Delivery %{y} min<br>Rating %{marker.color:.1f}<extra>%{text}</extra>",
            )
        ]
    )
    fig.update_layout(
        title=dict(text="Efficiency: prep vs delivery (color = rating)", font=dict(size=14)),
        xaxis=dict(title="Prep time (min)", gridcolor="rgba(148,163,184,0.35)"),
        yaxis=dict(title="Delivery time (min)", gridcolor="rgba(148,163,184,0.35)"),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#334155"),
        height=380,
        margin=dict(l=48, r=80, t=48, b=48),
    )
    return _figure_dict(fig)


def restaurant_rankings_table(df: pd.DataFrame, top_n: int = 12) -> list[dict]:
    g = (
        df.groupby("restaurant_name")
        .agg(
            orders=("order_id", "count"),
            avg_prep=("prep_time_min", "mean"),
            avg_delivery=("delivery_time_min", "mean"),
            avg_rating=("customer_rating", "mean"),
        )
        .reset_index()
    )
    g["efficiency_score"] = (
        g["avg_rating"] * 20 - (g["avg_prep"] + g["avg_delivery"]) / 10
    )
    g = g.sort_values("efficiency_score", ascending=False).head(top_n)
    rows = []
    for _, r in g.iterrows():
        rows.append(
            {
                "restaurant_name": str(r["restaurant_name"]),
                "orders": int(r["orders"]),
                "avg_prep_min": round(float(r["avg_prep"]), 1),
                "avg_delivery_min": round(float(r["avg_delivery"]), 1),
                "avg_rating": round(float(r["avg_rating"]), 2),
                "efficiency_score": round(float(r["efficiency_score"]), 2),
            }
        )
    return rows


def compute_insights(df: pd.DataFrame, baseline: pd.DataFrame) -> list[str]:
    insights: list[str] = []
    if len(df) < 20:
        return ["Not enough rows for insights under current filters."]

    avg_all = float(baseline["customer_rating"].mean())
    slow = df[df["delivery_time_min"] > 45]
    if len(slow):
        r_slow = slow["customer_rating"].mean()
        drop_pct = int(round((1 - r_slow / avg_all) * 100)) if avg_all > 0 else 0
        insights.append(
            f"Orders over 45 min average {r_slow:.1f}★ vs {avg_all:.1f}★ overall "
            f"({drop_pct}% lower satisfaction)."
        )

    if df["delivery_time_min"].sum() > 0:
        prep_pct = (
            df["prep_time_min"].sum() / df["delivery_time_min"].sum() * 100
        )
        insights.append(
            f"Restaurant prep accounts for about {prep_pct:.0f}% of total delivery duration."
        )

    rainy = df[df["weather_conditions"] == "Rainy"]
    non_rain = df[df["weather_conditions"] != "Rainy"]
    if len(rainy) > 30 and len(non_rain) > 30:
        d_delay = rainy["delivery_time_min"].mean() - non_rain["delivery_time_min"].mean()
        d_rat = rainy["customer_rating"].mean() - non_rain["customer_rating"].mean()
        insights.append(
            f"Rainy conditions add ~{d_delay:.1f} min to avg delivery and "
            f"{d_rat:+.1f}★ vs non-rainy orders in this slice."
        )

    return insights[:5]
