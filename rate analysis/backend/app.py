"""Flask API for Food Delivery Delay & Rating Analysis dashboard."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
except ImportError:
    pass

from flask import Flask, jsonify, request
from flask_cors import CORS

from config import CSV_PATH, ML_BUNDLE_PATH, MODEL_PATH, SQLITE_PATH
from services.analytics import (
    compute_insights,
    compute_kpis,
    correlation_figure,
    correlation_heatmap_figure,
    delay_categories_figure,
    distance_satisfaction_figure,
    hour_delay_figure,
    rating_distribution_figure,
    restaurant_efficiency_figure,
    restaurant_prep_figure,
    restaurant_rankings_table,
    sentiment_satisfaction_figure,
    traffic_impact_figure,
    weather_impact_figure,
)
from services.data_service import apply_filters, csv_to_sqlite, get_dataframe
from services.groq_service import groq_chat
from services.ml_service import (
    feature_importance_table,
    predict_order_outcomes,
    recommendation_lines,
    train_ml_bundle,
    train_rating_model,
)

app = Flask(__name__)
CORS(app, resources={r"/api/*": {"origins": "*"}})


def _ensure_data():
    if not SQLITE_PATH.exists() and CSV_PATH.exists():
        csv_to_sqlite()


def _init_models():
    _ensure_data()
    if ML_BUNDLE_PATH.exists():
        return
    try:
        train_ml_bundle(get_dataframe())
        return
    except Exception:
        pass
    if not MODEL_PATH.exists():
        try:
            train_rating_model(get_dataframe())
        except Exception:
            pass


_init_models()


@app.route("/api/health")
def health():
    out = {"status": "ok"}
    out["ml_bundle"] = ML_BUNDLE_PATH.exists()
    out["groq_configured"] = bool(
        __import__("os").environ.get("GROQ_API_KEY", "").strip()
    )
    return jsonify(out)


@app.route("/api/meta")
def meta():
    _ensure_data()
    df = get_dataframe()
    return jsonify(
        {
            "order_count": len(df),
            "cities": ["All"] + sorted(df["city_type"].dropna().unique().tolist()),
            "order_types": ["All"]
            + sorted(df["order_type"].dropna().unique().tolist()),
            "weather": ["All"]
            + sorted(df["weather_conditions"].dropna().unique().tolist()),
            "traffic_density": sorted(df["traffic_density"].dropna().unique().tolist()),
            "festivals": sorted(df["festival"].dropna().unique().tolist()),
            "vehicle_condition_max": int(df["vehicle_condition"].max()),
        }
    )


def _filtered_frames():
    _ensure_data()
    full = get_dataframe()
    city = request.args.get("city", "All")
    order_type = request.args.get("order_type", "All")
    weather = request.args.get("weather", "All")
    filt = apply_filters(full, city, order_type, weather)
    return filt, full


@app.route("/api/kpis")
def kpis():
    df, baseline = _filtered_frames()
    return jsonify(compute_kpis(df, baseline))


@app.route("/api/charts/correlation")
def chart_correlation():
    df, _ = _filtered_frames()
    return jsonify(correlation_figure(df))


@app.route("/api/charts/correlation_heatmap")
def chart_correlation_heatmap():
    df, _ = _filtered_frames()
    return jsonify(correlation_heatmap_figure(df))


@app.route("/api/charts/traffic_impact")
def chart_traffic_impact():
    df, _ = _filtered_frames()
    return jsonify(traffic_impact_figure(df))


@app.route("/api/charts/weather_impact")
def chart_weather_impact():
    df, _ = _filtered_frames()
    return jsonify(weather_impact_figure(df))


@app.route("/api/charts/delay_categories")
def chart_delay_categories():
    df, _ = _filtered_frames()
    return jsonify(delay_categories_figure(df))


@app.route("/api/charts/sentiment")
def chart_sentiment():
    df, _ = _filtered_frames()
    return jsonify(sentiment_satisfaction_figure(df))


@app.route("/api/charts/distance")
def chart_distance():
    df, _ = _filtered_frames()
    return jsonify(distance_satisfaction_figure(df))


@app.route("/api/charts/restaurants")
def chart_restaurants():
    df, _ = _filtered_frames()
    return jsonify(restaurant_prep_figure(df))


@app.route("/api/charts/restaurant_efficiency")
def chart_restaurant_efficiency():
    df, _ = _filtered_frames()
    return jsonify(restaurant_efficiency_figure(df))


@app.route("/api/analytics/restaurant_rankings")
def analytics_restaurant_rankings():
    df, _ = _filtered_frames()
    return jsonify({"rankings": restaurant_rankings_table(df)})


@app.route("/api/charts/hour")
def chart_hour():
    df, _ = _filtered_frames()
    return jsonify(hour_delay_figure(df))


@app.route("/api/charts/rating_dist")
def chart_rating_dist():
    df, _ = _filtered_frames()
    return jsonify(rating_distribution_figure(df))


@app.route("/api/insights")
def insights():
    df, baseline = _filtered_frames()
    return jsonify({"insights": compute_insights(df, baseline)})


@app.route("/api/insights/groq", methods=["POST"])
def insights_groq():
    df, baseline = _filtered_frames()
    kpis = compute_kpis(df, baseline)
    bullets = compute_insights(df, baseline)
    extra = ""
    if request.is_json and request.json:
        extra = str(request.json.get("extra_context", "") or "")

    sys_prompt = (
        "You are an operations analyst for a food delivery platform (Swiggy/Zomato style). "
        "Give concise, actionable bullet recommendations to reduce delays and improve ratings. "
        "Use numbers when relevant. Use markdown bullet list."
    )
    user_blob = (
        f"Current KPIs (filtered slice): {kpis}\n\n"
        f"Existing data-driven notes:\n"
        + "\n".join(f"- {b}" for b in bullets)
        + (f"\n\nAdditional context from user:\n{extra}" if extra else "")
    )
    text = groq_chat(sys_prompt, user_blob)
    return jsonify({"text": text})


@app.route("/api/ml/train", methods=["POST"])
def ml_train():
    _ensure_data()
    df = get_dataframe()
    try:
        metrics = train_rating_model(df)
        return jsonify({"ok": True, "metrics": metrics})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


@app.route("/api/ml/train_bundle", methods=["POST"])
def ml_train_bundle():
    _ensure_data()
    df = get_dataframe()
    try:
        metrics = train_ml_bundle(df)
        return jsonify({"ok": True, "metrics": metrics})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


@app.route("/api/ml/predict", methods=["POST"])
def ml_predict():
    if not request.is_json:
        return jsonify({"error": "JSON body required"}), 400
    try:
        out = predict_order_outcomes(request.json)
        return jsonify(out)
    except Exception as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/ml/importance")
def ml_importance():
    return jsonify({"features": feature_importance_table()})


@app.route("/api/ml/recommendations")
def ml_recommendations():
    df, _ = _filtered_frames()
    return jsonify({"recommendations": recommendation_lines(df)})


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=5000,
        debug=True,
        use_reloader=True,
        reloader_type="stat",
    )
