"""
Optional offline EDA: writes PNGs using Matplotlib + Seaborn (SQLite source).
Run from project root: python backend/scripts/eda_plots.py
"""

from pathlib import Path

import sqlite3

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "data" / "food_delivery.db"
OUT = ROOT / "outputs"
OUT.mkdir(exist_ok=True)


def main():
    if not DB.exists():
        print(f"Missing {DB}; run Flask once to create SQLite.")
        return
    conn = sqlite3.connect(DB)
    df = pd.read_sql("SELECT * FROM orders", conn)
    conn.close()
    sns.set_theme(style="whitegrid")
    plt.figure(figsize=(8, 5))
    sns.scatterplot(
        data=df.sample(min(2000, len(df)), random_state=42),
        x="delivery_time_min",
        y="customer_rating",
        alpha=0.35,
        hue="weather_conditions",
    )
    plt.title("Delivery time vs rating (sample)")
    plt.tight_layout()
    plt.savefig(OUT / "scatter_delivery_rating.png", dpi=120)
    plt.close()

    agg = (
        df.groupby("distance_bucket", observed=False)["customer_rating"]
        .mean()
        .reset_index()
    )
    plt.figure(figsize=(8, 5))
    sns.barplot(data=agg, x="distance_bucket", y="customer_rating", palette="Greens_d")
    plt.title("Avg rating by distance bucket")
    plt.tight_layout()
    plt.savefig(OUT / "bar_distance_rating.png", dpi=120)
    plt.close()
    print(f"Saved plots under {OUT}")


if __name__ == "__main__":
    main()
