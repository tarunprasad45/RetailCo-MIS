"""
RetailCo MIS — Script 02
ETL Pipeline
  Extract  → reads all raw CSVs
  Transform → cleans, standardises, enriches, calculates KPIs
  Load     → writes processed CSVs + populates SQLite database

Tables created in retailco_mis.db:
  fact_orders          — cleaned order-level sales fact table
  dim_products         — product dimension
  dim_customers        — customer dimension
  dim_employees        — employee dimension
  sales_monthly        — aggregated monthly sales with KPIs
  sales_targets        — targets vs actuals by region/category/month
  employee_performance — monthly employee KPIs
  expenses             — department expense ledger
  kpi_summary          — executive KPI snapshot per month
"""

import pandas as pd
import numpy as np
import sqlite3
from pathlib import Path

ROOT      = Path(__file__).resolve().parent.parent
RAW       = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
DB_PATH   = ROOT / "data" / "retailco_mis.db"

# ─────────────────────────────────────────────────────────────────────────────
# EXTRACT
# ─────────────────────────────────────────────────────────────────────────────
print("── EXTRACT ──────────────────────────────────────")
ss      = pd.read_csv(RAW / "superstore.csv", encoding="latin1")
targets = pd.read_csv(RAW / "sales_targets.csv")
emps    = pd.read_csv(RAW / "employees.csv")
perf    = pd.read_csv(RAW / "employee_performance.csv")
expenses= pd.read_csv(RAW / "expenses.csv")

print(f"  superstore:           {len(ss):>6} rows")
print(f"  sales_targets:        {len(targets):>6} rows")
print(f"  employees:            {len(emps):>6} rows")
print(f"  employee_performance: {len(perf):>6} rows")
print(f"  expenses:             {len(expenses):>6} rows")

# ─────────────────────────────────────────────────────────────────────────────
# TRANSFORM — fact_orders
# ─────────────────────────────────────────────────────────────────────────────
print("\n── TRANSFORM ────────────────────────────────────")

df = ss.copy()

# Standardise dates
df["Order Date"] = pd.to_datetime(df["Order Date"], format="mixed")
df["Ship Date"]  = pd.to_datetime(df["Ship Date"],  format="mixed")

# Remove duplicates
before = len(df)
df.drop_duplicates(subset="Row ID", inplace=True)
print(f"  Deduplication: {before - len(df)} rows removed ({len(df)} remain)")

# Derived time fields
df["year"]          = df["Order Date"].dt.year
df["month"]         = df["Order Date"].dt.month
df["quarter"]       = df["Order Date"].dt.quarter
df["year_month"]    = df["Order Date"].dt.to_period("M").astype(str)
df["year_quarter"]  = df["Order Date"].dt.to_period("Q").astype(str)
df["days_to_ship"]  = (df["Ship Date"] - df["Order Date"]).dt.days

# Calculated financials
df["gross_margin"]  = (df["Profit"] / df["Sales"].replace(0, np.nan)).round(4)
df["profit_flag"]   = (df["Profit"] < 0).astype(int)   # 1 = loss-making order
df["discount_band"] = pd.cut(
    df["Discount"],
    bins=[-0.001, 0, 0.2, 0.4, 1.0],
    labels=["No Discount", "Low (0-20%)", "Mid (20-40%)", "High (40%+)"]
)

# Rename for clarity
df.rename(columns={
    "Row ID":        "row_id",
    "Order ID":      "order_id",
    "Order Date":    "order_date",
    "Ship Date":     "ship_date",
    "Ship Mode":     "ship_mode",
    "Customer ID":   "customer_id",
    "Customer Name": "customer_name",
    "Segment":       "segment",
    "Country":       "country",
    "City":          "city",
    "State":         "state",
    "Postal Code":   "postal_code",
    "Region":        "region",
    "Product ID":    "product_id",
    "Category":      "category",
    "Sub-Category":  "sub_category",
    "Product Name":  "product_name",
    "Sales":         "sales",
    "Quantity":      "quantity",
    "Discount":      "discount",
    "Profit":        "profit",
}, inplace=True)

fact_orders = df[[
    "row_id","order_id","order_date","ship_date","ship_mode",
    "customer_id","customer_name","segment",
    "country","city","state","postal_code","region",
    "product_id","category","sub_category","product_name",
    "sales","quantity","discount","profit",
    "year","month","quarter","year_month","year_quarter",
    "days_to_ship","gross_margin","profit_flag","discount_band"
]]
print(f"  fact_orders ready:    {len(fact_orders)} rows, {len(fact_orders.columns)} cols")

# ─────────────────────────────────────────────────────────────────────────────
# TRANSFORM — dimension tables
# ─────────────────────────────────────────────────────────────────────────────
dim_products = (
    fact_orders[["product_id","product_name","category","sub_category"]]
    .drop_duplicates("product_id")
    .reset_index(drop=True)
)
print(f"  dim_products:         {len(dim_products)} unique products")

dim_customers = (
    fact_orders[["customer_id","customer_name","segment","region","state","city"]]
    .drop_duplicates("customer_id")
    .reset_index(drop=True)
)
print(f"  dim_customers:        {len(dim_customers)} unique customers")

# ─────────────────────────────────────────────────────────────────────────────
# TRANSFORM — monthly sales aggregation
# ─────────────────────────────────────────────────────────────────────────────
monthly = (
    fact_orders.groupby(["year_month","year","month","quarter","region","category"])
    .agg(
        total_orders   = ("order_id",  "nunique"),
        total_sales    = ("sales",     "sum"),
        total_profit   = ("profit",    "sum"),
        total_quantity = ("quantity",  "sum"),
        avg_discount   = ("discount",  "mean"),
        loss_orders    = ("profit_flag","sum"),
    )
    .reset_index()
)
monthly["profit_margin_pct"] = (monthly["total_profit"] / monthly["total_sales"] * 100).round(2)
monthly["avg_discount"]      = monthly["avg_discount"].round(4)
monthly.sort_values(["year_month","region","category"], inplace=True)

# Month-over-month growth per region+category
monthly.sort_values(["region","category","year_month"], inplace=True)
monthly["sales_mom_growth_pct"] = (
    monthly.groupby(["region","category"])["total_sales"]
    .pct_change() * 100
).round(2)
monthly["profit_mom_growth_pct"] = (
    monthly.groupby(["region","category"])["total_profit"]
    .pct_change() * 100
).round(2)
print(f"  sales_monthly:        {len(monthly)} rows")

# ─────────────────────────────────────────────────────────────────────────────
# TRANSFORM — sales targets enrichment (variance analysis)
# ─────────────────────────────────────────────────────────────────────────────
targets.rename(columns={
    "actual_sales":            "actual_sales",
    "target_sales":            "target_sales",
    "target_achievement_pct":  "target_achievement_pct",
    "Region":                  "region",
    "Category":                "category",
}, inplace=True)

targets["variance_abs"]      = (targets["actual_sales"] - targets["target_sales"]).round(2)
targets["variance_pct"]      = ((targets["variance_abs"] / targets["target_sales"]) * 100).round(2)
targets["status"]            = targets["target_achievement_pct"].apply(
    lambda x: "On Target" if x >= 100 else ("Near Miss" if x >= 90 else "Below Target")
)
print(f"  sales_targets:        {len(targets)} rows  |  "
      f"Below Target: {(targets['status']=='Below Target').sum()}")

# ─────────────────────────────────────────────────────────────────────────────
# TRANSFORM — employee performance enrichment
# ─────────────────────────────────────────────────────────────────────────────
perf["conversion_rate"] = (
    perf["leads_converted"] / perf["leads_generated"].replace(0, np.nan) * 100
).round(2)
perf["revenue_per_call"] = (
    perf["revenue_generated"] / perf["calls_made"].replace(0, np.nan)
).round(2)
perf["performance_band"] = pd.cut(
    perf["productivity_score"],
    bins=[0, 60, 75, 88, 100],
    labels=["Low", "Developing", "Solid", "Star"]
)
print(f"  employee_performance: {len(perf)} rows")

# ─────────────────────────────────────────────────────────────────────────────
# TRANSFORM — expenses enrichment
# ─────────────────────────────────────────────────────────────────────────────
expenses["variance_abs"] = (expenses["amount"] - expenses["budget"]).round(2)
expenses["variance_pct"] = (expenses["variance_abs"] / expenses["budget"] * 100).round(2)
expenses["over_budget"]  = (expenses["amount"] > expenses["budget"]).astype(int)
print(f"  expenses:             {len(expenses)} rows  |  "
      f"Over budget: {expenses['over_budget'].sum()}")

# ─────────────────────────────────────────────────────────────────────────────
# TRANSFORM — executive KPI summary (one row per month)
# ─────────────────────────────────────────────────────────────────────────────
kpi = (
    fact_orders.groupby(["year_month","year","month","quarter"])
    .agg(
        total_revenue   = ("sales",     "sum"),
        total_profit    = ("profit",    "sum"),
        total_orders    = ("order_id",  "nunique"),
        total_customers = ("customer_id","nunique"),
        total_quantity  = ("quantity",  "sum"),
        avg_order_value = ("sales",     "mean"),
        loss_orders     = ("profit_flag","sum"),
    )
    .reset_index()
)
kpi["overall_margin_pct"] = (kpi["total_profit"] / kpi["total_revenue"] * 100).round(2)
kpi["avg_order_value"]    = kpi["avg_order_value"].round(2)
kpi.sort_values("year_month", inplace=True)
kpi["revenue_mom_growth_pct"] = (kpi["total_revenue"].pct_change() * 100).round(2)

# Best and worst region per month
region_monthly = (
    fact_orders.groupby(["year_month","region"])["sales"].sum().reset_index()
)
best  = region_monthly.loc[region_monthly.groupby("year_month")["sales"].idxmax(), ["year_month","region"]].rename(columns={"region":"best_region"})
worst = region_monthly.loc[region_monthly.groupby("year_month")["sales"].idxmin(), ["year_month","region"]].rename(columns={"region":"worst_region"})
kpi = kpi.merge(best, on="year_month").merge(worst, on="year_month")

# Target achievement from targets table
monthly_target_ach = (
    targets.groupby("year_month")["target_achievement_pct"].mean().reset_index()
    .rename(columns={"target_achievement_pct":"avg_target_achievement_pct"})
)
kpi = kpi.merge(monthly_target_ach, on="year_month", how="left")
kpi["avg_target_achievement_pct"] = kpi["avg_target_achievement_pct"].round(2)

print(f"  kpi_summary:          {len(kpi)} rows")

# ─────────────────────────────────────────────────────────────────────────────
# SAVE PROCESSED CSVs
# ─────────────────────────────────────────────────────────────────────────────
fact_orders.to_csv(PROCESSED / "fact_orders.csv", index=False)
dim_products.to_csv(PROCESSED / "dim_products.csv", index=False)
dim_customers.to_csv(PROCESSED / "dim_customers.csv", index=False)
monthly.to_csv(PROCESSED / "sales_monthly.csv", index=False)
targets.to_csv(PROCESSED / "sales_targets.csv", index=False)
perf.to_csv(PROCESSED / "employee_performance.csv", index=False)
expenses.to_csv(PROCESSED / "expenses.csv", index=False)
kpi.to_csv(PROCESSED / "kpi_summary.csv", index=False)
emps.to_csv(PROCESSED / "employees.csv", index=False)
print("\n── PROCESSED CSVs saved ─────────────────────────")

# ─────────────────────────────────────────────────────────────────────────────
# LOAD — SQLite
# ─────────────────────────────────────────────────────────────────────────────
print("\n── LOAD → SQLite ────────────────────────────────")
conn = sqlite3.connect(DB_PATH)

table_map = {
    "fact_orders":          fact_orders,
    "dim_products":         dim_products,
    "dim_customers":        dim_customers,
    "dim_employees":        emps,
    "sales_monthly":        monthly,
    "sales_targets":        targets,
    "employee_performance": perf,
    "expenses":             expenses,
    "kpi_summary":          kpi,
}

for name, frame in table_map.items():
    frame.to_sql(name, conn, if_exists="replace", index=False)
    print(f"  ✓ {name:<26} {len(frame):>6} rows loaded")

conn.close()
print(f"\n  Database: {DB_PATH}")
print("  ETL complete.")
