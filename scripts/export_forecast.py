"""Offline export of Project 2's fitted sklearn 1.7.1 pipeline to browser data."""
import hashlib
import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

# MuhammadTahirHussain-Official/Project-2-scikit-learn-ML-Pipeline @ f2296ea
model, source = map(Path, sys.argv[1:])
if hashlib.sha256(model.read_bytes()).hexdigest() != "ef32a52a78875ee553773b443fd9518f70373080bc887e4c07f38957623e21db":
    raise ValueError("Unexpected model")
pipe = joblib.load(model)
reg = pipe[-1]
cats = pipe[0].named_transformers_["categories"].categories_
# HistGradientBoosting internally moves categorical features to the front.
for values, codes in zip(cats, reg._preprocessor.named_transformers_["encoder"].categories_):
    np.testing.assert_array_equal(codes, np.arange(len(values)))

trees = []
for tree, in reg._predictors:
    rows = []
    for node in tree.nodes:
        if node["is_leaf"]:
            rows.append(float(node["value"]))
        else:
            split = (tree.raw_left_cat_bitsets[node["bitset_idx"]][:2].tolist()
                     if node["is_categorical"] else float(node["num_threshold"]))
            rows.append([int(node["feature_idx"]), split, int(node["left"]), int(node["right"])])
    trees.append(rows)

stores = pd.read_csv(source / "stores.csv", dtype=str).set_index("store_nbr")
h = pd.read_csv(source / "holidays_events.csv")
h = h[h.date >= "2017-07-01"]
holidays = h[~h.transferred & ~h.type.isin(["Event", "Work Day"])]
schedule = pd.read_csv(source / "test.csv")
data = dict(base=float(reg._baseline_prediction.item()), trees=trees,
            categories=[c.tolist() for c in cats], stores={})
for number, s in stores.iterrows():
    def dates(locale, place):
        return holidays.loc[(holidays.locale == locale) & (holidays.locale_name == place), "date"].tolist()

    promos = schedule[schedule.store_nbr == int(number)].pivot(index="date", columns="family", values="onpromotion")
    assert promos.index.tolist() == pd.date_range("2017-08-16", "2017-08-31").strftime("%Y-%m-%d").tolist()
    data["stores"][number] = dict(identity=[number, s.city, s.state, s.type, s.cluster],
        regional=dates("Regional", s.state), local=dates("Local", s.city),
        promos=promos[cats[1]].to_numpy(dtype=int).tolist())
data.update(national=sorted(set(dates("National", "Ecuador"))),
            events=h.loc[h.type == "Event", "date"].tolist(),
            work=h.loc[h.type == "Work Day", "date"].tolist(),
            oil=float(pd.read_csv(source / "oil.csv").set_index("date").loc["2017-08-15", "dcoilwtico"]))
Path("forecast.json").write_text(json.dumps(data, separators=(",", ":"), allow_nan=False))
