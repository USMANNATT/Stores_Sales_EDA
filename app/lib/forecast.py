"""Project 2 sklearn 1.7.1 tree export, evaluated without loading pickle on the server."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

from lib import manager


@st.cache_resource
def model():
    return json.loads(Path(__file__).with_suffix(".json").read_text())


def predict(features, fitted):
    # First six features are ordinal categories. Each split uses two 32-bit masks.
    score = np.full(features.shape[1], fitted["base"])

    def visit(tree, index, rows):
        node = tree[index]
        if not isinstance(node, list):
            score[rows] += node
            return
        column, split, left, right = node
        values = features[column, rows]
        if column < 6:
            codes = values.astype(int)
            mask = (np.asarray(split, dtype=np.int64)[codes // 32] >> (codes % 32)) & 1
            mask = mask.astype(bool)
        else:
            mask = values <= split
        if mask.any():
            visit(tree, left, rows[mask])
        if not mask.all():
            visit(tree, right, rows[~mask])

    rows = np.arange(len(score))
    for tree in fitted["trees"]:
        visit(tree, 0, rows)
    return np.maximum(0, np.expm1(score))


@st.cache_data(max_entries=64, show_spinner=False)
def forecast(store, seed=None):
    fitted = model()
    meta = fitted["stores"][str(store)]
    categories = fitted["categories"]
    families = categories[1]
    dates = pd.date_range("2017-08-16", "2017-12-31")
    history = manager.store_rows(store)
    history = history[history.date < dates[0]]
    pools = history.groupby(["family", history.date.dt.weekday], observed=True).onpromotion
    rng = np.random.default_rng(seed)
    promo = np.empty((len(dates), len(families)))
    for i, family in enumerate(families):
        for weekday in range(7):
            values = pools.get_group((family, weekday)).dropna().to_numpy()
            if not len(values):
                raise ValueError("Missing promotion history")
            mask = dates.weekday == weekday
            promo[mask, i] = (np.floor(values.mean() + .5) if seed is None
                              else rng.choice(values, size=mask.sum()))
    promo[:16] = meta["promos"]
    national = pd.DatetimeIndex(fitted["national"])
    following = national[national.searchsorted(dates).clip(max=len(national)-1)]
    previous = national[national.searchsorted(dates, side="right")-1]
    calendar = [
        dates.year, dates.month, dates.day, dates.weekday, dates.dayofyear,
        dates.isocalendar().week, (dates - pd.Timestamp("2013-01-01")).days,
        dates.weekday >= 5, (dates.day == 15) | dates.is_month_end, dates.is_month_start,
        (359 - dates.dayofyear) % 365, np.zeros(len(dates)), dates.isin(national),
        dates.isin(pd.to_datetime(meta["regional"])), dates.isin(pd.to_datetime(meta["local"])),
        dates.isin(pd.to_datetime(fitted["events"])), dates.isin(pd.to_datetime(fitted["work"])),
        np.full(len(dates), fitted["oil"]), np.clip((following-dates).days, 0, 30),
        np.clip((dates-previous).days, 0, 30),
    ]
    identity = meta["identity"].copy()
    identity.insert(1, families[0])
    codes = [np.full(promo.size, cat.index(value)) for cat, value in zip(categories, identity)]
    codes[1] = np.tile(np.arange(len(families)), len(dates))
    features = np.vstack([*codes, promo.ravel(), np.log1p(promo.ravel()),
                          np.repeat(np.asarray(calendar, dtype=float), len(families), axis=1)])
    units = predict(features, fitted).reshape(promo.shape)
    return pd.DataFrame(units, index=dates, columns=families)
