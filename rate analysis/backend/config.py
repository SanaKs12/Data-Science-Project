from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = PROJECT_ROOT / "food_delivery_customer_satisfaction_dataset.csv"
SQLITE_PATH = PROJECT_ROOT / "data" / "food_delivery.db"
MODEL_PATH = Path(__file__).resolve().parent / "models" / "rating_xgb.pkl"
ML_BUNDLE_PATH = Path(__file__).resolve().parent / "models" / "ml_bundle.pkl"

DELIVERY_TARGET_MIN = 35.0

# Groq (optional): set GROQ_API_KEY in environment for /api/insights/groq
GROQ_MODEL = "llama-3.3-70b-versatile"
