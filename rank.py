"""Rank outlets so each BDM sees the most important ones first. Run after clean.py."""
import os
import sqlite3
import pandas as pd

TODAY = pd.Timestamp("2026-07-31")  # the data ends here
LATEST = "2026-07"

with sqlite3.connect(os.getenv("DB_PATH", "visits.db")) as db:
    outlets = pd.read_sql("select * from outlets", db).set_index("outlet_code")
    billing = pd.read_sql("select * from billing", db)
    visits = pd.read_sql("select * from visits", db)

    # A month with no billing row counts as zero
    monthly = billing.pivot_table(index="outlet_code", columns="month", values="value",
                                  aggfunc="sum", fill_value=0)
    monthly = monthly.reindex(outlets.index, fill_value=0)
    outlets["latest_value"] = monthly[LATEST]
    outlets["earlier_avg"] = monthly.drop(columns=LATEST).mean(axis=1).round()

    last = pd.to_datetime(visits.groupby("outlet_code")["visit_date"].max())
    outlets["days_since_visit"] = (TODAY - last).dt.days.reindex(outlets.index).fillna(999).astype(int)

    # Money lost counts in full, usual size counts for less, and a long gap raises both
    drop = (outlets["earlier_avg"] - outlets["latest_value"]).clip(lower=0)
    gap = outlets["days_since_visit"].clip(upper=60) / 60
    outlets["score"] = ((drop + 0.3 * outlets["earlier_avg"]) * (1 + gap)).round()

    def reason(row):
        avg, now = row["earlier_avg"], row["latest_value"]
        if avg == 0 and now == 0:
            text = "No billing in 6 months"
        elif now == 0:
            text = f"Stopped: usually Rs {avg:,.0f} a month, nothing in July"
        elif now < 0.7 * avg:
            text = f"Down: Rs {now:,.0f} in July against usual Rs {avg:,.0f}"
        else:
            text = f"Billing: Rs {now:,.0f} in July"
        days = row["days_since_visit"]
        return text + (". Never visited" if days == 999 else f". Visited {days} days ago")

    outlets["reason"] = outlets.apply(reason, axis=1)

    ranked = outlets.reset_index().sort_values(["town", "score", "days_since_visit"],
                                               ascending=[True, False, False])
    ranked["rank_in_town"] = ranked.groupby("town").cumcount() + 1
    ranked = ranked.merge(pd.read_sql("select bdm_code, territory from bdms", db),
                          left_on="town", right_on="territory", how="left")
    cols = ["bdm_code", "town", "rank_in_town", "outlet_code", "outlet_name", "type",
            "latest_value", "earlier_avg", "days_since_visit", "score", "reason"]
    ranked[cols].to_sql("priority", db, if_exists="replace", index=False)

print("outlets ranked:", len(ranked), "| without a BDM:", ranked["bdm_code"].isna().sum())
print(ranked[ranked["town"] == "Madurai"].head(5)[["rank_in_town", "outlet_code", "reason"]].to_string(index=False))
