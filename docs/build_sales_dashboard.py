"""Rebuild the offline Part 4 dashboard from the local cleaning checkpoint."""
from pathlib import Path
import json
import pandas as pd

root = Path(__file__).resolve().parents[1]
df = checkpoint_frame if "checkpoint_frame" in globals() else pd.read_pickle(root / "files/preparation_checkpoint.pkl")
daily = df.groupby(["store_nbr", "date"], observed=True, as_index=False).agg(
    sales=("sales","sum"), promo=("onpromotion","sum"), oil=("oil_price","first"),
    oilfill=("oil_price_missing","first"), missing=("transactions_missing","first"),
    holiday=("is_holiday","max"), event=("is_event","max"),
    name=("holiday_description","first"), quake=("is_earthquake_period","max"))
daily["date"] = pd.to_datetime(daily.date)
daily["month"] = daily.date.dt.strftime("%Y-%m")
daily["weekend"] = daily.date.dt.dayofweek >= 5
def summarize(g):
    days = g.groupby("date",sort=False)
    total = g.sales.sum()
    dates = g.date.drop_duplicates()
    special = g.holiday.eq(1) | g.event.eq(1)
    names = g.loc[special,"name"].astype(str).drop_duplicates().tolist()
    return dict(s=float(total), n=len(dates), end=int(dates.max().day),
        w=int(g.loc[g.weekend,"date"].nunique()), promo=int(g.promo.sum()),
        h=int(g.loc[g.holiday.eq(1),"date"].nunique()), e=int(g.loc[g.event.eq(1),"date"].nunique()),
        names=names[:6], oil=round(float(days.oil.first().mean()),2),
        oilfill=int(days.oilfill.first().sum()), q=int(days.quake.max().sum()),
        gap=int((g.missing.eq(1)&g.sales.gt(0)).sum()), zero=int(g.sales.eq(0).sum()))
records={}
for (s,m),g in daily.groupby(["store_nbr","month"],observed=True):
    records.setdefault(str(s),{})[m]=summarize(g)
records["All stores"]={m:summarize(g) for m,g in daily.groupby("month")}
template = Path(__file__).with_name("sales_dashboard_template.html").read_text(encoding="utf-8")
out=root/"notebooks/monthly_sales_dashboard.html"
out.write_text(template.replace("__DATA__",json.dumps(records,allow_nan=False,separators=(",",":")).replace("<","\\u003c")),encoding="utf-8")
print(out)
