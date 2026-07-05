"""
train_model.py
----------------
Loads tata_motors_demand_dataset.csv, builds a complete preprocessing +
XGBoost Regressor pipeline, evaluates it, and saves the fitted pipeline to
demand_forecast_model.pkl.

Pipeline stages
================
1. Load data
2. Clean / handle missing values
3. Feature engineering (cyclical month encoding, price ratios, momentum)
4. Train/test split (time-based — train on earlier months, test on the most
   recent months, which mirrors how the model will actually be used in
   production: forecasting demand it has never seen)
5. Preprocessing inside a sklearn ColumnTransformer
     - numeric   -> median imputation + StandardScaler
     - categorical -> most-frequent imputation + one-hot encoding
6. XGBoost Regressor wrapped together with the preprocessor in a single
   sklearn Pipeline, so predict.py / the API can call .predict() directly
   on raw, human-readable input.
7. Evaluate with MAE, RMSE, R^2
8. Persist the whole pipeline with joblib
"""

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBRegressor

DATA_PATH = "tata_motors_demand_dataset.csv"
MODEL_PATH = "demand_forecast_model.pkl"

NUMERIC_FEATURES = [
    "year", "fuel_price", "diesel_price", "rainfall_mm", "avg_temperature",
    "marketing_spend", "inventory_available", "previous_month_sales",
    "three_month_avg_sales", "competitor_discount_index", "vehicle_price",
    "economic_index", "month_sin", "month_cos", "demand_momentum",
    "price_to_economic_ratio",
]
CATEGORICAL_FEATURES = ["city", "model", "vehicle_segment", "festival_name", "festival_flag"]
TARGET = "demand_units"


def load_data(path):
    print(f"Loading dataset from '{path}'...")
    df = pd.read_csv(path, parse_dates=["date"])
    print(f"Loaded {len(df):,} rows, {len(df.columns)} columns.")
    return df


def handle_missing_values(df):
    """Basic missing-value handling at the dataframe level before the
    ColumnTransformer's own imputers run (belt-and-braces, and lets us drop
    rows where the TARGET itself is missing, which imputers must never do)."""
    before = len(df)
    df = df.dropna(subset=[TARGET])
    dropped = before - len(df)
    if dropped:
        print(f"Dropped {dropped} rows with missing target value.")

    # festival_name has no missing values by construction ("No Festival"),
    # but guard against it anyway for robustness on new data.
    if "festival_name" in df.columns:
        df["festival_name"] = df["festival_name"].fillna("No Festival")
    return df


def engineer_features(df):
    """Add a handful of engineered features that help a tree model capture
    seasonality and relative-value relationships."""
    df = df.copy()
    df["month_sin"] = np.sin(2 * np.pi * df["month"] / 12)
    df["month_cos"] = np.cos(2 * np.pi * df["month"] / 12)

    df["demand_momentum"] = df["previous_month_sales"] - df["three_month_avg_sales"]

    # Avoid divide-by-zero on a missing/zero economic_index
    safe_econ = df["economic_index"].replace(0, np.nan)
    df["price_to_economic_ratio"] = df["vehicle_price"] / safe_econ

    df["festival_flag"] = df["festival_flag"].astype(str)  # treat as categorical
    return df


def time_based_split(df, test_months=8):
    """Split chronologically: the most recent `test_months` calendar months
    become the held-out test set. This avoids leaking future information
    into training and reflects the real forecasting use-case."""
    df = df.sort_values("date")
    cutoff_date = df["date"].drop_duplicates().sort_values().iloc[-test_months * 2]
    train_df = df[df["date"] < cutoff_date]
    test_df = df[df["date"] >= cutoff_date]
    print(f"Train: {len(train_df):,} rows (up to {train_df['date'].max().date()})")
    print(f"Test:  {len(test_df):,} rows (from {test_df['date'].min().date()} "
          f"to {test_df['date'].max().date()})")
    return train_df, test_df


def build_pipeline():
    numeric_pipeline = Pipeline(steps=[
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
    ])
    categorical_pipeline = Pipeline(steps=[
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("onehot", OneHotEncoder(handle_unknown="ignore")),
    ])
    preprocessor = ColumnTransformer(transformers=[
        ("num", numeric_pipeline, NUMERIC_FEATURES),
        ("cat", categorical_pipeline, CATEGORICAL_FEATURES),
    ])

    model = XGBRegressor(
        n_estimators=400,
        max_depth=6,
        learning_rate=0.05,
        subsample=0.85,
        colsample_bytree=0.85,
        reg_lambda=1.0,
        random_state=42,
        n_jobs=-1,
    )

    pipeline = Pipeline(steps=[
        ("preprocessor", preprocessor),
        ("model", model),
    ])
    return pipeline


def evaluate(pipeline, X_test, y_test):
    preds = pipeline.predict(X_test)
    mae = mean_absolute_error(y_test, preds)
    rmse = np.sqrt(mean_squared_error(y_test, preds))
    r2 = r2_score(y_test, preds)

    print("\n" + "=" * 40)
    print("MODEL EVALUATION (held-out test months)")
    print("=" * 40)
    print(f"MAE  : {mae:,.2f} units")
    print(f"RMSE : {rmse:,.2f} units")
    print(f"R2   : {r2:.4f}")
    print("=" * 40)
    return mae, rmse, r2


def print_feature_importance(pipeline, top_n=12):
    model = pipeline.named_steps["model"]
    preprocessor = pipeline.named_steps["preprocessor"]
    cat_names = list(preprocessor.named_transformers_["cat"]
                      .named_steps["onehot"].get_feature_names_out(CATEGORICAL_FEATURES))
    feature_names = NUMERIC_FEATURES + cat_names
    importances = model.feature_importances_
    order = np.argsort(importances)[::-1][:top_n]

    print(f"\nTop {top_n} feature importances:")
    for idx in order:
        print(f"  {feature_names[idx]:<35} {importances[idx]:.4f}")


def main():
    df = load_data(DATA_PATH)
    df = handle_missing_values(df)
    df = engineer_features(df)

    feature_cols = NUMERIC_FEATURES + CATEGORICAL_FEATURES
    train_df, test_df = time_based_split(df, test_months=8)

    X_train, y_train = train_df[feature_cols], train_df[TARGET]
    X_test, y_test = test_df[feature_cols], test_df[TARGET]

    print("\nTraining XGBoost Regressor...")
    pipeline = build_pipeline()
    pipeline.fit(X_train, y_train)

    evaluate(pipeline, X_test, y_test)
    print_feature_importance(pipeline)

    joblib.dump({"pipeline": pipeline, "feature_cols": feature_cols}, MODEL_PATH)
    print(f"\nSaved trained pipeline to '{MODEL_PATH}'")


if __name__ == "__main__":
    main()
