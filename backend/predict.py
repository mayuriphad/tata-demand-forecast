"""
predict.py
-----------
Simple script-style entry point for a single demand prediction.

Usage
=====
    python3 predict.py
        -> runs the example input below and prints the prediction.

    python3 predict.py '{"model":"Nexon","city":"Pune","fuel_price":105,
                          "festival_flag":1,"marketing_spend":250000,
                          "economic_index":110}'
        -> runs a prediction for the given JSON input.

Any fields not supplied (rainfall, vehicle price, inventory, etc.) are
filled in automatically using realistic historical defaults for the given
city/model — see forecast_engine.get_defaults().

Output
======
    {"predicted_demand": 12500}
"""

import json
import sys

from forecast_engine import load_artifacts, predict_demand

EXAMPLE_INPUT = {
    "model": "Nexon",
    "city": "Pune",
    "fuel_price": 105,
    "festival_flag": 1,
    "marketing_spend": 250000,
    "economic_index": 110,
}


def main():
    if len(sys.argv) > 1:
        input_dict = json.loads(sys.argv[1])
    else:
        input_dict = EXAMPLE_INPUT

    pipeline, feature_cols, dataset = load_artifacts()
    predicted = predict_demand(input_dict, pipeline, feature_cols, dataset)

    print(json.dumps({"predicted_demand": predicted}))


if __name__ == "__main__":
    main()
