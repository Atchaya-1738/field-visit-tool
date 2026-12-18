"""Clean the four CSV files in data/ and load them into visits.db."""
import os
import sqlite3
import pandas as pd

TOWNS = {"madras": "Chennai", "nellai": "Tirunelveli", "mdu": "Madurai", "cbe": "Coimbatore",
         "tanjore": "Thanjavur", "tiruchirappalli": "Trichy", "tiruppur": "Tirupur"}


import sys
with sqlite3.connect(os.getenv("DB_PATH", "visits.db")) as db:
    loaded = db.execute("select 1 from sqlite_master where name='outlets'").fetchone()
if loaded and "--reset" not in sys.argv:
    print("Database already loaded, keeping your changes")
    sys.exit(0)


def read(name):
    # Read everything as text so codes and phone numbers are not altered
    df = pd.read_csv(f"data/{name}.csv", dtype=str)
    df.columns = [c.lower().replace(" (mins)", "_mins").replace(" ", "_") for c in df.columns]
    return df


def town(value):
    key = str(value).strip().lower()
    return TOWNS.get(key, key.title())


def phone(value):
    digits = "".join(ch for ch in str(value) if ch.isdigit())
    return digits[-10:] if len(digits) >= 10 else None


def date(column):
    # The files mix 2026-07-04, 05/05/2026 (day first) and 22-Jul-21
    iso = pd.to_datetime(column, format="%Y-%m-%d", errors="coerce")
    slash = pd.to_datetime(column, format="%d/%m/%Y", errors="coerce")
    short = pd.to_datetime(column, format="%d-%b-%y", errors="coerce")
    return iso.fillna(slash).fillna(short).dt.strftime("%Y-%m-%d")


outlets, billing = read("outlets"), read("billing-monthly")
visits, bdms = read("visit-log"), read("bdms")

outlets["town"] = outlets["town"].map(town)
outlets["phone"] = outlets["phone"].map(phone)
outlets["onboarded"] = date(outlets["onboarded"])
outlets["status"] = outlets["status"].str.lower().fillna("unknown")
credit = outlets["credit_days"].replace("COD", "0").str.replace(" days", "")
outlets["credit_days"] = pd.to_numeric(credit).astype("Int64")
for col in ["latitude", "longitude"]:
    outlets[col] = pd.to_numeric(outlets[col])

for col in ["units", "value"]:
    billing[col] = billing[col].astype(int)

visits["visit_date"] = date(visits["visit_date"])
visits["duration_mins"] = pd.to_numeric(visits["duration_mins"])
purpose = visits["purpose"].str.lower().str.replace(" ", "")
visits["purpose"] = purpose.replace({"routine": "routinevisit"}).map({
    "routinevisit": "Routine visit", "followup": "Follow up", "collection": "Collection",
    "order": "Order", "complaint": "Complaint", "stockcheck": "Stock check",
    "newonboarding": "New onboarding"})
# Flag repeats (same BDM, outlet and day) instead of deleting them
visits["is_repeat"] = visits.duplicated(["bdm_code", "outlet_code", "visit_date"]).astype(int)

bdms["phone"] = bdms["phone"].map(phone)

with sqlite3.connect(os.getenv("DB_PATH", "visits.db")) as db:
    for name, df in [("outlets", outlets), ("billing", billing), ("visits", visits), ("bdms", bdms)]:
        df.to_sql(name, db, if_exists="replace", index=False)
        print(f"{name}: {len(df)} rows")

print("towns:", outlets["town"].nunique())
print("repeat visits flagged:", visits["is_repeat"].sum())
print("outlets without location:", outlets["latitude"].isna().sum())
