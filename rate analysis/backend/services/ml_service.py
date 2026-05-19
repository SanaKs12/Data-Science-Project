"""ML bundle: rating (XGB), delivery time (XGB), severity (RF), predictions, feature importance."""

from __future__ import annotations

import pickle

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, mean_absolute_error, r2_score
from sklearn.model_selection import train_test_split
from xgboost import XGBRegressor

from config import ML_BUNDLE_PATH, MODEL_PATH


def _encode_rating_features(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    base = df[
        [
            "prep_time_min",
            "delivery_time_min",
            "distance_km",
            "multiple_deliveries",
            "vehicle_condition",
            "weather_conditions",
            "city_type",
            "traffic_density",
            "festival",
        ]
    ].copy()
    encoded = pd.get_dummies(
        base,
        columns=["weather_conditions", "city_type", "traffic_density", "festival"],
    )
    return encoded, list(encoded.columns)


def _encode_delivery_features(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    base = df[
        [
            "prep_time_min",
            "distance_km",
            "multiple_deliveries",
            "vehicle_condition",
            "weather_conditions",
            "city_type",
            "traffic_density",
            "festival",
        ]
    ].copy()
    encoded = pd.get_dummies(
        base,
        columns=["weather_conditions", "city_type", "traffic_density", "festival"],
    )
    return encoded, list(encoded.columns)


def train_rating_only(df: pd.DataFrame) -> dict:
    df = df.dropna(subset=["customer_rating"])
    if len(df) < 100:
        raise ValueError("Need at least 100 rows to train.")

    X, feature_names = _encode_rating_features(df)
    y = df["customer_rating"].values.astype(float)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42
    )

    model = XGBRegressor(
        n_estimators=200,
        max_depth=5,
        learning_rate=0.08,
        subsample=0.9,
        colsample_bytree=0.9,
        random_state=42,
        n_jobs=-1,
    )
    model.fit(X_train, y_train)
    pred = model.predict(X_test)
    metrics = {
        "mae": round(float(mean_absolute_error(y_test, pred)), 4),
        "r2": round(float(r2_score(y_test, pred)), 4),
        "n_train": int(len(X_train)),
        "n_test": int(len(X_test)),
    }

    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(MODEL_PATH, "wb") as f:
        pickle.dump({"model": model, "feature_names": feature_names, "metrics": metrics}, f)

    return metrics


def train_ml_bundle(df: pd.DataFrame) -> dict:
    df = df.dropna(
        subset=[
            "customer_rating",
            "delivery_time_min",
            "prep_time_min",
            "distance_km",
            "delay_category",
        ]
    )
    if len(df) < 200:
        raise ValueError("Need at least 200 rows to train bundle.")

    Xr, names_r = _encode_rating_features(df)
    yr = df["customer_rating"].values.astype(float)

    Xd, names_d = _encode_delivery_features(df)
    yd = df["delivery_time_min"].values.astype(float)

    ys = df["delay_category"].astype(str)

    Xr_train, Xr_test, yr_train, yr_test = train_test_split(
        Xr, yr, test_size=0.2, random_state=42
    )
    Xd_train, Xd_test, yd_train, yd_test = train_test_split(
        Xd, yd, test_size=0.2, random_state=42
    )
    Xs_train, Xs_test, ys_train, ys_test = train_test_split(
        Xd, ys, test_size=0.2, random_state=42
    )

    rating_model = XGBRegressor(
        n_estimators=200,
        max_depth=5,
        learning_rate=0.08,
        subsample=0.9,
        colsample_bytree=0.9,
        random_state=42,
        n_jobs=-1,
    )
    rating_model.fit(Xr_train, yr_train)

    delivery_model = XGBRegressor(
        n_estimators=180,
        max_depth=6,
        learning_rate=0.08,
        subsample=0.9,
        colsample_bytree=0.9,
        random_state=43,
        n_jobs=-1,
    )
    delivery_model.fit(Xd_train, yd_train)

    severity_model = RandomForestClassifier(
        n_estimators=150,
        max_depth=12,
        random_state=44,
        n_jobs=-1,
        class_weight="balanced_subsample",
    )
    severity_model.fit(Xs_train, ys_train)

    metrics = {
        "rating_mae": round(
            float(mean_absolute_error(yr_test, rating_model.predict(Xr_test))), 4
        ),
        "rating_r2": round(float(r2_score(yr_test, rating_model.predict(Xr_test))), 4),
        "delivery_mae": round(
            float(mean_absolute_error(yd_test, delivery_model.predict(Xd_test))), 4
        ),
        "severity_acc": round(
            float(accuracy_score(ys_test, severity_model.predict(Xs_test))),
            4,
        ),
    }

    bundle = {
        "rating": {"model": rating_model, "feature_names": names_r},
        "delivery": {"model": delivery_model, "feature_names": names_d},
        "severity": {
            "model": severity_model,
            "feature_names": names_d,
            "classes": list(severity_model.classes_),
        },
        "metrics": metrics,
    }

    ML_BUNDLE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(ML_BUNDLE_PATH, "wb") as f:
        pickle.dump(bundle, f)

    with open(MODEL_PATH, "wb") as f:
        pickle.dump(
            {
                "model": rating_model,
                "feature_names": names_r,
                "metrics": {
                    "mae": metrics["rating_mae"],
                    "r2": metrics["rating_r2"],
                },
            },
            f,
        )

    return metrics


def load_ml_bundle():
    if ML_BUNDLE_PATH.exists():
        with open(ML_BUNDLE_PATH, "rb") as f:
            return pickle.load(f)
    return None


def load_model_bundle():
    if MODEL_PATH.exists():
        with open(MODEL_PATH, "rb") as f:
            return pickle.load(f)
    return None


def feature_importance_table(top_k: int = 12) -> list[dict]:
    bundle = load_ml_bundle()
    if bundle:
        model = bundle["rating"]["model"]
        names = bundle["rating"]["feature_names"]
    else:
        legacy = load_model_bundle()
        if not legacy:
            return []
        model = legacy["model"]
        names = legacy["feature_names"]
    imp = model.feature_importances_
    pairs = sorted(zip(names, imp), key=lambda x: -x[1])[:top_k]
    return [{"feature": n, "importance": round(float(i), 5)} for n, i in pairs]


def _row_df(payload: dict) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "prep_time_min": float(payload.get("prep_time_min", 15)),
                "distance_km": float(payload.get("distance_km", 5)),
                "multiple_deliveries": int(payload.get("multiple_deliveries", 0)),
                "vehicle_condition": int(payload.get("vehicle_condition", 1)),
                "weather_conditions": str(payload.get("weather_conditions", "Sunny")),
                "city_type": str(payload.get("city_type", "Metropolitan")),
                "traffic_density": str(payload.get("traffic_density", "Medium")),
                "festival": str(payload.get("festival", "No")),
            }
        ]
    )


def predict_order_outcomes(payload: dict) -> dict:
    bundle = load_ml_bundle()
    if not bundle:
        raise RuntimeError("ML bundle missing. Restart backend or POST /api/ml/train_bundle.")

    row = _row_df(payload)
    Xd, _ = _encode_delivery_features(row)
    Xd = Xd.reindex(columns=bundle["delivery"]["feature_names"], fill_value=0)
    pred_delivery = float(bundle["delivery"]["model"].predict(Xd)[0])

    row2 = row.copy()
    row2["delivery_time_min"] = pred_delivery
    Xr, _ = _encode_rating_features(row2)
    Xr = Xr.reindex(columns=bundle["rating"]["feature_names"], fill_value=0)
    pred_rating = float(bundle["rating"]["model"].predict(Xr)[0])
    pred_rating = max(1.0, min(5.0, pred_rating))

    Xs = Xd.reindex(columns=bundle["severity"]["feature_names"], fill_value=0)
    sev_model = bundle["severity"]["model"]
    severity_label = str(sev_model.predict(Xs)[0])
    proba = float(np.max(sev_model.predict_proba(Xs)[0]))

    if payload.get("delivery_time_min") is not None:
        row2["delivery_time_min"] = float(payload["delivery_time_min"])
        Xr2, _ = _encode_rating_features(row2)
        Xr2 = Xr2.reindex(columns=bundle["rating"]["feature_names"], fill_value=0)
        pred_rating = float(bundle["rating"]["model"].predict(Xr2)[0])
        pred_rating = max(1.0, min(5.0, pred_rating))

    return {
        "predicted_delivery_time_min": round(pred_delivery, 1),
        "predicted_customer_rating": round(pred_rating, 2),
        "predicted_delay_severity": severity_label,
        "severity_confidence": round(proba, 3),
        "used_delivery_override": payload.get("delivery_time_min") is not None,
    }


def recommendation_lines(df: pd.DataFrame) -> list[str]:
    lines: list[str] = []

    imp_tbl = feature_importance_table(8)
    hot = {row["feature"]: row["importance"] for row in imp_tbl}

    def mention(fname: str, template: str) -> None:
        if fname in hot and hot[fname] > 0.02:
            lines.append(template)

    mention(
        "delivery_time_min",
        "Prioritize routes and rider allocation to shave minutes off delivery_time_min — model treats it as a top driver of rating.",
    )
    mention(
        "prep_time_min",
        "Work with high prep-delay kitchens on mise-en-place and peak staffing; prep_time_min ranks highly in the rating model.",
    )
    mention(
        "distance_km",
        "Consider tighter delivery radii or cloud kitchens for distant zones where distance_km hurts ratings.",
    )

    rain = df["weather_conditions"] == "Rainy"
    if rain.any() and (~rain).any():
        delta = df.loc[rain, "delivery_time_min"].mean() - df.loc[~rain, "delivery_time_min"].mean()
        if delta > 2:
            lines.append(
                f"Rainy-day playbook: avg delivery is {delta:.1f} min slower — surge staffing or extend ETAs proactively."
            )

    if not lines:
        lines.append(
            "Retrain the model after collecting timestamps; current drivers still highlight delay and distance effects."
        )

    seen = set()
    uniq = []
    for L in lines:
        if L not in seen:
            seen.add(L)
            uniq.append(L)
    return uniq[:6]


def train_rating_model(df: pd.DataFrame) -> dict:
    return train_rating_only(df)
