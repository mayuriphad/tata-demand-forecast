"""
generate_dataset.py
--------------------
Generates a realistic SYNTHETIC (dummy) Tata Motors vehicle demand dataset
for training a demand-forecasting ML model.

Design notes
============
The brief asks for "monthly data, Jan 2018 - Dec 2025" across 7 models x 8
cities, but also for a MINIMUM of 10,000 rows. A pure one-row-per-month grain
only yields 7 * 8 * 96 = 5,376 rows. To satisfy both constraints honestly,
each calendar month is simulated as a true monthly time series first (so
seasonality, trend, festivals, lag features etc. are all computed at the
correct monthly grain), and is then split into two realistic bi-monthly
sales snapshots (1st-15th and 16th-end) per city/model/month. This doubles
the row count to 10,752 rows while keeping `year` / `month` as the true
calendar month and keeping monthly-level features (previous_month_sales,
three_month_avg_sales, inventory_available) consistent across both halves
of the same month.

Output: tata_motors_demand_dataset.csv
"""

import numpy as np
import pandas as pd

# ----------------------------------------------------------------------
# Reproducibility
# ----------------------------------------------------------------------
np.random.seed(42)

# ----------------------------------------------------------------------
# Static reference data
# ----------------------------------------------------------------------
CITIES = ["Pune", "Mumbai", "Delhi", "Bangalore", "Chennai",
          "Hyderabad", "Kolkata", "Ahmedabad"]

MODELS = ["Nexon", "Punch", "Harrier", "Safari", "Tiago", "Tigor", "Altroz"]

SEGMENT_MAP = {
    "Nexon": "Compact SUV",
    "Punch": "Micro SUV",
    "Harrier": "Mid-size SUV",
    "Safari": "Mid-size SUV (7-seater)",
    "Tiago": "Hatchback",
    "Tigor": "Sedan",
    "Altroz": "Premium Hatchback",
}

# Relative base monthly demand weight per model (reflects rough market share)
MODEL_BASE_DEMAND = {
    "Nexon": 260, "Punch": 235, "Harrier": 95, "Safari": 75,
    "Tiago": 205, "Tigor": 115, "Altroz": 150,
}

# Approx ex-showroom base price in INR (2018 baseline, inflated over years)
MODEL_BASE_PRICE = {
    "Nexon": 750_000, "Punch": 600_000, "Harrier": 1_500_000, "Safari": 1_600_000,
    "Tiago": 550_000, "Tigor": 650_000, "Altroz": 700_000,
}

SUV_MODELS = {"Nexon", "Punch", "Harrier", "Safari"}

# Relative market-size weight per city
CITY_WEIGHT = {
    "Mumbai": 1.35, "Delhi": 1.30, "Bangalore": 1.20, "Pune": 1.05,
    "Chennai": 1.00, "Hyderabad": 1.00, "Kolkata": 0.85, "Ahmedabad": 0.90,
}

# Cities that experience a strong June-September monsoon (SUV demand boost)
HEAVY_MONSOON_CITIES = {"Mumbai", "Pune", "Kolkata", "Hyderabad", "Bangalore"}
# Chennai gets its main rains Oct-Dec (north-east monsoon)
NE_MONSOON_CITIES = {"Chennai"}

# Average temperature model: (winter_min, summer_max) per city, degrees C
CITY_TEMP_RANGE = {
    "Delhi": (8, 41), "Mumbai": (19, 33), "Bangalore": (15, 30),
    "Chennai": (21, 38), "Hyderabad": (15, 38), "Kolkata": (13, 35),
    "Ahmedabad": (11, 41), "Pune": (12, 34),
}

# Diwali month per year (based on real lunar-calendar Diwali dates)
DIWALI_MONTH_BY_YEAR = {
    2018: 11, 2019: 10, 2020: 11, 2021: 11,
    2022: 10, 2023: 11, 2024: 11, 2025: 10,
}

# Year-on-year overall market trend multiplier (captures EV/SUV-led growth,
# the 2020 COVID demand shock and the post-COVID recovery)
YEAR_TREND = {
    2018: 1.00, 2019: 1.04, 2020: 0.78, 2021: 0.92,
    2022: 1.08, 2023: 1.18, 2024: 1.27, 2025: 1.35,
}

# Approx average petrol price (INR/litre) per year in India
PETROL_PRICE_BY_YEAR = {
    2018: 76, 2019: 73, 2020: 81, 2021: 96,
    2022: 106, 2023: 102, 2024: 100, 2025: 98,
}

FESTIVAL_RULES = {
    # month -> (festival_name, boost) applied broadly across all cities
    3: ("Holi", 0.12),
}
CITY_FESTIVAL_RULES = {
    # city -> {month: (festival_name, boost)}
    "Mumbai": {9: ("Ganesh Chaturthi", 0.18)},
    "Pune": {9: ("Ganesh Chaturthi", 0.20)},
    "Kolkata": {10: ("Durga Puja", 0.22)},
    "Chennai": {1: ("Pongal", 0.15)},
}

START_YEAR, END_YEAR = 2018, 2025
MONTHS = list(range(1, 13))
YEARS = list(range(START_YEAR, END_YEAR + 1))


def festival_for(city, year, month):
    """Return (festival_flag, festival_name, boost) for a given city/year/month."""
    diwali_month = DIWALI_MONTH_BY_YEAR[year]
    if month == diwali_month:
        return 1, "Diwali", 0.40
    if month in FESTIVAL_RULES:
        name, boost = FESTIVAL_RULES[month]
        return 1, name, boost
    city_rules = CITY_FESTIVAL_RULES.get(city, {})
    if month in city_rules:
        name, boost = city_rules[month]
        return 1, name, boost
    return 0, "No Festival", 0.0


def rainfall_for(city, month):
    """Synthetic monthly rainfall (mm) by city, following Indian monsoon patterns."""
    if city in HEAVY_MONSOON_CITIES and month in (6, 7, 8, 9):
        base = {6: 220, 7: 320, 8: 290, 9: 180}[month]
        spread = 60
    elif city in NE_MONSOON_CITIES and month in (10, 11, 12):
        base = {10: 260, 11: 300, 12: 120}[month]
        spread = 50
    elif month in (6, 7, 8, 9):
        # light pre/monsoon rainfall elsewhere (e.g. Delhi, Ahmedabad)
        base = {6: 60, 7: 140, 8: 130, 9: 80}[month]
        spread = 35
    else:
        base = 8
        spread = 6
    return max(0.0, np.random.normal(base, spread))


def temperature_for(city, month):
    """Synthetic average monthly temperature using a sinusoidal seasonal curve."""
    tmin, tmax = CITY_TEMP_RANGE[city]
    mid = (tmin + tmax) / 2
    amp = (tmax - tmin) / 2
    # Peak heat around May (month 5), coolest around January (month 1)
    phase = (month - 5) / 12 * 2 * np.pi
    seasonal = -np.cos(phase)
    temp = mid + amp * seasonal
    return round(temp + np.random.normal(0, 1.3), 1)


def build_monthly_frame():
    """Build the true (city, model, year, month) monthly base table."""
    rows = []
    for year in YEARS:
        for month in MONTHS:
            for city in CITIES:
                for model in MODELS:
                    rows.append((year, month, city, model))
    df = pd.DataFrame(rows, columns=["year", "month", "city", "model"])
    df["date"] = pd.to_datetime(dict(year=df.year, month=df.month, day=1))
    df = df.sort_values(["city", "model", "date"]).reset_index(drop=True)
    return df


def simulate(df):
    n = len(df)

    df["vehicle_segment"] = df["model"].map(SEGMENT_MAP)

    # --- Macro / environmental features ---------------------------------
    df["fuel_price"] = df.apply(
        lambda r: round(PETROL_PRICE_BY_YEAR[r.year] + np.random.normal(0, 1.5), 2), axis=1)
    df["diesel_price"] = round(df["fuel_price"] * 0.90 + np.random.normal(0, 1.0, n), 2)

    df["rainfall_mm"] = df.apply(lambda r: round(rainfall_for(r.city, r.month), 1), axis=1)
    df["avg_temperature"] = df.apply(lambda r: temperature_for(r.city, r.month), axis=1)

    fest = df.apply(lambda r: festival_for(r.city, r.year, r.month), axis=1, result_type="expand")
    df["festival_flag"] = fest[0].astype(int)
    df["festival_name"] = fest[1]
    df["_festival_boost"] = fest[2]

    df["economic_index"] = df.apply(
        lambda r: round(
            100 * YEAR_TREND[r.year] ** 0.6 + np.random.normal(0, 2.0), 1
        ), axis=1)

    df["competitor_discount_index"] = np.clip(
        np.round(30 + (df["year"] - START_YEAR) * 2.5 + np.random.normal(0, 10, n), 1), 0, 100)

    # --- Model / segment specific features -------------------------------
    base_spend = df["model"].map(
        lambda m: 180_000 if m in SUV_MODELS else 110_000)
    df["marketing_spend"] = np.round(
        base_spend * (1 + df["_festival_boost"]) * np.random.uniform(0.75, 1.25, n), -2)

    years_since_start = df["year"] - START_YEAR
    df["vehicle_price"] = df.apply(
        lambda r: round(MODEL_BASE_PRICE[r.model] * (1.035 ** (r.year - START_YEAR))
                         * np.random.uniform(0.99, 1.02), -2), axis=1)

    # --- Core demand simulation -------------------------------------------
    base_pop = df["model"].map(MODEL_BASE_DEMAND)
    city_w = df["city"].map(CITY_WEIGHT)
    year_trend = df["year"].map(YEAR_TREND)

    is_suv = df["model"].isin(SUV_MODELS)
    is_monsoon_month = df["month"].isin([6, 7, 8, 9])
    monsoon_boost = np.where(is_suv & is_monsoon_month, 0.22,
                              np.where(~is_suv & is_monsoon_month, -0.06, 0.0))

    fuel_effect = np.clip(1 - 0.0045 * (df["fuel_price"] - 85), 0.65, 1.15)
    marketing_effect = np.clip(
        0.85 + 0.30 * np.sqrt(df["marketing_spend"] / base_spend), 0.8, 1.45)
    economic_effect = df["economic_index"] / 100
    competitor_effect = np.clip(1 - 0.0035 * (df["competitor_discount_index"] - 50), 0.8, 1.15)
    festival_effect = 1 + df["_festival_boost"]

    raw_demand = (
        base_pop * city_w * year_trend
        * festival_effect
        * (1 + monsoon_boost)
        * fuel_effect
        * marketing_effect
        * economic_effect
        * competitor_effect
    )
    noise = np.random.normal(0, 0.08, n) * raw_demand
    monthly_demand = np.clip(np.round(raw_demand + noise), 5, None)
    df["_monthly_demand"] = monthly_demand.astype(int)

    # --- Lag / rolling features computed on the TRUE monthly series ------
    df = df.sort_values(["city", "model", "date"]).reset_index(drop=True)
    grp = df.groupby(["city", "model"])["_monthly_demand"]
    df["previous_month_sales"] = grp.shift(1)
    df["three_month_avg_sales"] = grp.transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean())

    # First month per series has no history -> seed with a sensible estimate
    df["previous_month_sales"] = df["previous_month_sales"].fillna(df["_monthly_demand"] * 0.9)
    df["three_month_avg_sales"] = df["three_month_avg_sales"].fillna(df["_monthly_demand"] * 0.9)
    df["previous_month_sales"] = df["previous_month_sales"].round().astype(int)
    df["three_month_avg_sales"] = df["three_month_avg_sales"].round(1)

    # --- Inventory: replenished off the recent demand trend, occasional shortages ---
    inv_factor = np.random.uniform(1.05, 1.35, n)
    shortage_mask = np.random.rand(n) < 0.08  # ~8% of months simulate a stock shortage
    inv_factor = np.where(shortage_mask, np.random.uniform(0.55, 0.85, n), inv_factor)
    df["inventory_available"] = np.round(
        df["three_month_avg_sales"] * inv_factor + np.random.normal(0, 5, n)).clip(0).astype(int)

    return df


def split_into_biweekly(df):
    """Split each true-monthly row into two realistic sub-month sales snapshots
    (1st-15th and 16th-end of month) while preserving monthly-level features."""
    n = len(df)
    split_ratio = np.random.uniform(0.42, 0.58, n)

    first = df.copy()
    second = df.copy()

    first["date"] = pd.to_datetime(dict(year=df.year, month=df.month, day=1))
    second["date"] = pd.to_datetime(dict(year=df.year, month=df.month, day=16))

    first["demand_units"] = np.round(df["_monthly_demand"] * split_ratio).astype(int)
    second["demand_units"] = (df["_monthly_demand"] - first["demand_units"]).astype(int)

    # Small realistic intra-month jitter on a few continuously varying features
    for half, sign in [(first, -1), (second, 1)]:
        half["fuel_price"] = round(half["fuel_price"] + sign * np.random.uniform(0, 0.6, n), 2)
        half["marketing_spend"] = (half["marketing_spend"] * np.random.uniform(0.9, 1.1, n)).round(-2)
        half["rainfall_mm"] = (half["rainfall_mm"] * np.random.uniform(0.85, 1.15, n)).clip(0).round(1)

    out = pd.concat([first, second], ignore_index=True)
    out = out.sort_values(["city", "model", "date"]).reset_index(drop=True)
    return out


def inject_missing_values(df, frac=0.015):
    """Randomly null out a small fraction of values in a few columns so the
    downstream ML pipeline has real missing-value handling to perform."""
    cols_to_corrupt = ["rainfall_mm", "avg_temperature", "marketing_spend",
                        "competitor_discount_index", "vehicle_price"]
    rng = np.random.default_rng(7)
    for col in cols_to_corrupt:
        mask = rng.random(len(df)) < frac
        df.loc[mask, col] = np.nan
    return df


def main():
    print("Building monthly calendar grid (city x model x month)...")
    df = build_monthly_frame()

    print("Simulating demand-driving features and target demand...")
    df = simulate(df)

    print("Splitting each month into two bi-monthly sales snapshots...")
    df = split_into_biweekly(df)

    print("Injecting a small amount of realistic missing data...")
    df = inject_missing_values(df)

    df = df.drop(columns=["_festival_boost", "_monthly_demand"])

    column_order = [
        "date", "year", "month", "city", "model", "vehicle_segment",
        "fuel_price", "diesel_price", "rainfall_mm", "avg_temperature",
        "festival_flag", "festival_name", "marketing_spend",
        "inventory_available", "previous_month_sales", "three_month_avg_sales",
        "competitor_discount_index", "vehicle_price", "economic_index",
        "demand_units",
    ]
    df = df[column_order]

    out_path = "tata_motors_demand_dataset.csv"
    df.to_csv(out_path, index=False)

    print(f"\nDone. Saved {len(df):,} rows x {len(df.columns)} columns to '{out_path}'")
    print(f"Date range: {df['date'].min().date()} to {df['date'].max().date()}")
    print(f"Cities: {df['city'].nunique()}  |  Models: {df['model'].nunique()}")
    print(f"Missing values per column:\n{df.isna().sum()[df.isna().sum() > 0]}")


if __name__ == "__main__":
    main()
