"""Run from the repository root with python scripts/check_forecast.py."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from lib.forecast import forecast

for store in range(1, 55):
    result = forecast(store)
    assert result.shape == (138, 33)
    assert result.index.equals(pd.date_range("2017-08-16", "2017-12-31"))
    assert np.isfinite(result.values).all() and (result.values >= 0).all()
    if store == 1:
        # Reference total from the independently evaluated Project 2 tree export.
        np.testing.assert_allclose(result.loc["2017-09"].values.sum(), 297438.48033677)
        sample = forecast(store, 42)
        pd.testing.assert_frame_equal(sample.iloc[:16], result.iloc[:16])
        assert not sample.iloc[16:].equals(result.iloc[16:])
print("Verified all 54 stores, 138 dates and 33 families.")
