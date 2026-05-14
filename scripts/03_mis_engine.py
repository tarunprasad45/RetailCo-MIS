"""
RetailCo MIS — Script 03
MIS Logic Engine

Produces four analytical outputs saved to data/processed/:
  1. mis_sales_performance.csv    — region × category sales intelligence
  2. mis_inventory_proxy.csv      — product movement & stock health signals
  3. mis_operations.csv           — expense variance & operational efficiency
  4. mis_exception_alerts.csv     — auto-flagged business issues
  5. mis_forecast.csv             — 3-month forward sales forecast (moving average)

All outputs are also written back to the SQLite database.
"""

import pandas as pd
import numpy as np
import sqlite3
from pathlib import Path

ROOT      = Path(__file__).resolve().parent.parent
PROCESSED = ROOT / "data" / "processed"
DB_PATH   = ROOT / "data" / "retailco_mis.db"

conn = sqlite3.connect(DB_PATH)

# ── Load processed tables ─────────────────────────────────────────────────────
fact     = pd.read_sql("SELECT * FROM fact_orders",          conn)
targets  = pd.read_sql("SELECT * FROM sales_targets",        conn)
perf     = pd.read_sql("SELECT * FROM employee_performance", conn)
expenses = pd.read_sql("SELECT * FROM expenses",             conn)
kpi      = pd.read_sql("SELECT * FROM kpi_summary",          conn)
emps     = pd.read_sql("SELECT * FROM dim_employees",        conn)

# ─────────────────────────────────────────────────────────────────────────────
# 1. MIS SALES PERFORMANCE
# ─────────────────────────────────────────────────────────────────────────────
print("── 1. Sales Performance MIS ─────────────────────")

# Region × Category × Quarter rollup
sales_perf = (
    fact.groupby(["year","quarter","year_quarter","region","category"])
    .agg(
        total_sales       = ("sales",     "sum"),
        total_profit      = ("profit",    "sum"),
        total_orders      = ("order_id",  "nunique"),
        total_units       = ("quantity",  "sum"),
        unique_customers  = ("customer_id","nunique"),
        avg_discount      = ("discount",  "mean"),
        loss_orders       = ("profit_flag","sum"),
    )
    .reset_index()
)
sales_perf["profit_margin_pct"]  = (sales_perf["total_profit"] / sales_perf["total_sales"] * 100).round(2)
sales_perf["avg_order_value"]    = (sales_perf["total_sales"]  / sales_perf["total_orders"]).round(2)
sales_perf["loss_order_pct"]     = (sales_perf["loss_orders"]  / sales_perf["total_orders"] * 100).round(2)
sales_perf["avg_discount"]       = (sales_perf["avg_discount"] * 100).round(2)

# Region rank within each quarter
sales_perf["region_rank"] = (
    sales_perf.groupby("year_quarter")["total_sales"]
    .rank(ascending=False, method="dense")
    .astype(int)
)

# YoY growth: compare same quarter prior year
sales_perf.sort_values(["region","category","year","quarter"], inplace=True)
sales_perf["sales_yoy_growth_pct"] = (
    sales_perf.groupby(["region","category","quarter"])["total_sales"]
    .pct_change() * 100
).round(2)

# Merge target achievement
tgt_q = (
    targets.copy()
)
tgt_q["year_quarter"] = pd.PeriodIndex(tgt_q["year_month"], freq="M").to_timestamp().to_period("Q").astype(str)
tgt_q = (
    tgt_q.groupby(["year_quarter","region","category"])
    .agg(actual_sales_t=("actual_sales","sum"), target_sales_t=("target_sales","sum"))
    .reset_index()
)
tgt_q["q_target_ach_pct"] = (tgt_q["actual_sales_t"] / tgt_q["target_sales_t"] * 100).round(2)

sales_perf = sales_perf.merge(
    tgt_q[["year_quarter","region","category","q_target_ach_pct"]],
    on=["year_quarter","region","category"], how="left"
)

# Top salesperson per region per quarter (from employee_performance)
perf["year_quarter"] = pd.PeriodIndex(perf["year_month"], freq="M").to_timestamp().to_period("Q").astype(str)
top_emp = (
    perf.groupby(["year_quarter","region","employee_name"])["revenue_generated"]
    .sum()
    .reset_index()
)
top_emp = (
    top_emp.loc[top_emp.groupby(["year_quarter","region"])["revenue_generated"].idxmax()]
    [["year_quarter","region","employee_name","revenue_generated"]]
    .rename(columns={"employee_name":"top_salesperson","revenue_generated":"top_emp_revenue"})
)
sales_perf = sales_perf.merge(top_emp, on=["year_quarter","region"], how="left")

sales_perf.to_csv(PROCESSED / "mis_sales_performance.csv", index=False)
print(f"  Rows: {len(sales_perf)}  |  Cols: {len(sales_perf.columns)}")
print(f"  Regions below 90% target: {(sales_perf['q_target_ach_pct'] < 90).sum()}")


# ─────────────────────────────────────────────────────────────────────────────
# 2. MIS INVENTORY PROXY
#    (Superstore has no physical stock; we derive inventory health from order behaviour)
# ─────────────────────────────────────────────────────────────────────────────
print("\n── 2. Inventory MIS ─────────────────────────────")

# Product-level annual summary
inv = (
    fact.groupby(["year","category","sub_category","product_id","product_name"])
    .agg(
        units_sold       = ("quantity",  "sum"),
        total_revenue    = ("sales",     "sum"),
        total_profit     = ("profit",    "sum"),
        order_count      = ("order_id",  "nunique"),
        avg_discount_pct = ("discount",  "mean"),
        avg_days_to_ship = ("days_to_ship","mean"),
    )
    .reset_index()
)
inv["revenue_per_unit"]   = (inv["total_revenue"] / inv["units_sold"]).round(2)
inv["profit_per_unit"]    = (inv["total_profit"]  / inv["units_sold"]).round(2)
inv["avg_discount_pct"]   = (inv["avg_discount_pct"] * 100).round(2)
inv["avg_days_to_ship"]   = inv["avg_days_to_ship"].round(1)

# Velocity classification (within sub-category, by year)
inv["velocity_rank"] = inv.groupby(["year","sub_category"])["units_sold"].rank(ascending=False, method="dense").astype(int)
inv["velocity_pct"]  = inv.groupby(["year","sub_category"])["units_sold"].rank(pct=True).round(3)
inv["velocity_band"] = pd.cut(
    inv["velocity_pct"],
    bins=[0, 0.25, 0.60, 0.85, 1.01],
    labels=["Dead Stock", "Slow Mover", "Regular", "Fast Mover"]
)

# Profitability flag
inv["margin_pct"]     = (inv["total_profit"] / inv["total_revenue"] * 100).round(2)
inv["margin_flag"]    = inv["margin_pct"].apply(
    lambda x: "High Margin" if x > 20 else ("Breakeven" if x >= 0 else "Loss Making")
)

# Restock signal: fast mover + high discount → at risk of stockout
inv["restock_signal"] = (
    (inv["velocity_band"] == "Fast Mover") &
    (inv["avg_discount_pct"] > 15)
).map({True: "⚠ Monitor Stock", False: "OK"})

inv.to_csv(PROCESSED / "mis_inventory_proxy.csv", index=False)
print(f"  Rows: {len(inv)}")
print(f"  Fast Movers: {(inv['velocity_band']=='Fast Mover').sum()}")
print(f"  Dead Stock items: {(inv['velocity_band']=='Dead Stock').sum()}")
print(f"  Loss-making products: {(inv['margin_flag']=='Loss Making').sum()}")


# ─────────────────────────────────────────────────────────────────────────────
# 3. MIS OPERATIONS
# ─────────────────────────────────────────────────────────────────────────────
print("\n── 3. Operations MIS ────────────────────────────")

# Department × Region expense analysis
ops = (
    expenses.groupby(["year_month","region","department"])
    .agg(
        total_spend  = ("amount",      "sum"),
        total_budget = ("budget",      "sum"),
        over_budget_lines = ("over_budget","sum"),
        total_lines  = ("amount",      "count"),
    )
    .reset_index()
)
ops["budget_variance_abs"] = (ops["total_spend"] - ops["total_budget"]).round(2)
ops["budget_variance_pct"] = (ops["budget_variance_abs"] / ops["total_budget"] * 100).round(2)
ops["over_budget_flag"]    = (ops["total_spend"] > ops["total_budget"]).astype(int)
ops["efficiency_score"]    = (ops["total_budget"] / ops["total_spend"].replace(0, np.nan) * 100).clip(0, 120).round(2)

# Attach region sales for spend-to-revenue ratio
rev_monthly = fact.groupby(["year_month","region"])["sales"].sum().reset_index().rename(columns={"sales":"region_revenue"})
ops = ops.merge(rev_monthly, on=["year_month","region"], how="left")
ops["spend_to_revenue_pct"] = (ops["total_spend"] / ops["region_revenue"].replace(0, np.nan) * 100).round(2)

# YoY period tag
ops["year_month_dt"] = pd.to_datetime(ops["year_month"])
ops["year"]  = ops["year_month_dt"].dt.year
ops["month"] = ops["year_month_dt"].dt.month
ops.drop(columns=["year_month_dt"], inplace=True)

ops.to_csv(PROCESSED / "mis_operations.csv", index=False)
print(f"  Rows: {len(ops)}")
print(f"  Over-budget dept-months: {ops['over_budget_flag'].sum()}")
worst_dept = ops.groupby("department")["budget_variance_pct"].mean().idxmax()
print(f"  Worst avg overspend dept: {worst_dept}")


# ─────────────────────────────────────────────────────────────────────────────
# 4. EXCEPTION ALERTS
# ─────────────────────────────────────────────────────────────────────────────
print("\n── 4. Exception Alerts ──────────────────────────")

alerts = []

# A. Missed targets (below 85%)
missed = targets[targets["target_achievement_pct"] < 85][
    ["year_month","region","category","target_achievement_pct","variance_abs"]
].copy()
missed["alert_type"]     = "Missed Sales Target"
missed["severity"]       = missed["target_achievement_pct"].apply(
    lambda x: "Critical" if x < 70 else "High"
)
missed["detail"] = missed.apply(
    lambda r: f"{r['region']} / {r['category']}: {r['target_achievement_pct']:.1f}% of target (gap ${abs(r['variance_abs']):,.0f})",
    axis=1
)
alerts.append(missed[["year_month","alert_type","severity","detail"]])

# B. Declining revenue (MoM drop > 20%)
kpi_sorted = kpi.sort_values("year_month")
declining = kpi_sorted[kpi_sorted["revenue_mom_growth_pct"] < -20][
    ["year_month","total_revenue","revenue_mom_growth_pct"]
].copy()
declining["alert_type"] = "Revenue Decline"
declining["severity"]   = "High"
declining["detail"] = declining.apply(
    lambda r: f"Company-wide revenue dropped {abs(r['revenue_mom_growth_pct']):.1f}% MoM to ${r['total_revenue']:,.0f}",
    axis=1
)
alerts.append(declining[["year_month","alert_type","severity","detail"]])

# C. Over-budget departments (>15% overspend)
over_budget = ops[ops["budget_variance_pct"] > 15][
    ["year_month","region","department","budget_variance_pct","budget_variance_abs"]
].copy()
over_budget["alert_type"] = "Budget Overrun"
over_budget["severity"]   = over_budget["budget_variance_pct"].apply(
    lambda x: "Critical" if x > 30 else "Medium"
)
over_budget["detail"] = over_budget.apply(
    lambda r: f"{r['department']} ({r['region']}): {r['budget_variance_pct']:.1f}% over budget (${r['budget_variance_abs']:,.0f})",
    axis=1
)
alerts.append(over_budget[["year_month","alert_type","severity","detail"]])

# D. Low productivity employees (score < 60 for 2+ consecutive months)
perf_sorted = perf.sort_values(["employee_id","year_month"])
perf_sorted["low_perf"] = (perf_sorted["productivity_score"] < 60).astype(int)
perf_sorted["consec"]   = perf_sorted.groupby("employee_id")["low_perf"].transform(
    lambda s: s * (s.groupby((s != s.shift()).cumsum()).cumcount() + 1)
)
low_emp = perf_sorted[perf_sorted["consec"] >= 2][
    ["year_month","employee_name","region","productivity_score"]
].copy()
low_emp["alert_type"] = "Low Employee Productivity"
low_emp["severity"]   = "Medium"
low_emp["detail"] = low_emp.apply(
    lambda r: f"{r['employee_name']} ({r['region']}): productivity score {r['productivity_score']:.0f} — 2+ consecutive low months",
    axis=1
)
alerts.append(low_emp[["year_month","alert_type","severity","detail"]])

# E. High loss-order rate (>25% of orders unprofitable in a region-month)
loss_check = (
    fact.groupby(["year_month","region"])
    .agg(total=("order_id","nunique"), losses=("profit_flag","sum"))
    .reset_index()
)
loss_check["loss_rate"] = (loss_check["losses"] / loss_check["total"] * 100).round(2)
high_loss = loss_check[loss_check["loss_rate"] > 25].copy()
high_loss["alert_type"] = "High Loss-Order Rate"
high_loss["severity"]   = "High"
high_loss["detail"] = high_loss.apply(
    lambda r: f"{r['region']}: {r['loss_rate']:.1f}% of orders unprofitable ({r['losses']} of {r['total']})",
    axis=1
)
alerts.append(high_loss[["year_month","alert_type","severity","detail"]])

# Combine all alerts
all_alerts = pd.concat(alerts, ignore_index=True)
all_alerts.sort_values(
    ["year_month", "severity"],
    key=lambda c: c.map({"Critical":0,"High":1,"Medium":2,"Low":3}) if c.name=="severity" else c,
    inplace=True
)

all_alerts.to_csv(PROCESSED / "mis_exception_alerts.csv", index=False)
print(f"  Total alerts: {len(all_alerts)}")
print(all_alerts["severity"].value_counts().to_string())
print(all_alerts["alert_type"].value_counts().to_string())


# ─────────────────────────────────────────────────────────────────────────────
# 5. FORECAST — 3-month rolling average per region × category
# ─────────────────────────────────────────────────────────────────────────────
print("\n── 5. Forecasting ───────────────────────────────")

monthly_sales = pd.read_sql("SELECT * FROM sales_monthly", conn)
monthly_sales.sort_values(["region","category","year_month"], inplace=True)

# 3-month simple moving average
monthly_sales["sma3_forecast"] = (
    monthly_sales.groupby(["region","category"])["total_sales"]
    .transform(lambda s: s.rolling(3, min_periods=2).mean().shift(1))
).round(2)

monthly_sales["forecast_error_pct"] = (
    (monthly_sales["total_sales"] - monthly_sales["sma3_forecast"]) /
    monthly_sales["sma3_forecast"].replace(0, np.nan) * 100
).round(2)

# Build 3-month forward forecast rows (beyond the data)
from pandas.tseries.offsets import MonthEnd
last_month = pd.Period(monthly_sales["year_month"].max(), freq="M")

forecast_rows = []
for (region, category), grp in monthly_sales.groupby(["region","category"]):
    last3 = grp.sort_values("year_month").tail(3)["total_sales"].values
    for i in range(1, 4):
        fwd_period = last_month + i
        forecast_rows.append({
            "year_month":      str(fwd_period),
            "region":          region,
            "category":        category,
            "total_sales":     None,
            "sma3_forecast":   round(float(np.mean(last3)), 2),
            "forecast_error_pct": None,
            "row_type":        "Forecast",
        })
    monthly_sales.loc[monthly_sales["region"]==region, "row_type"] = "Actual"

forecast_df = pd.concat(
    [monthly_sales.assign(row_type=monthly_sales.get("row_type","Actual")),
     pd.DataFrame(forecast_rows)],
    ignore_index=True
)
forecast_df = forecast_df[["year_month","region","category","total_sales","sma3_forecast","forecast_error_pct","row_type"]]
forecast_df.to_csv(PROCESSED / "mis_forecast.csv", index=False)
print(f"  Rows (actual + forward): {len(forecast_df)}")
print(f"  Forward forecast months: 3 (through {forecast_df.tail(1)['year_month'].values[0]})")


# ─────────────────────────────────────────────────────────────────────────────
# WRITE ALL MIS OUTPUTS TO SQLITE
# ─────────────────────────────────────────────────────────────────────────────
print("\n── Writing MIS tables to SQLite ─────────────────")
mis_tables = {
    "mis_sales_performance": sales_perf,
    "mis_inventory_proxy":   inv,
    "mis_operations":        ops,
    "mis_exception_alerts":  all_alerts,
    "mis_forecast":          forecast_df,
}
for name, df in mis_tables.items():
    df.to_sql(name, conn, if_exists="replace", index=False)
    print(f"  ✓ {name}")

conn.close()
print("\n  MIS Engine complete.")
