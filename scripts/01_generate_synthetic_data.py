"""
RetailCo MIS — Script 01
Generates synthetic supporting tables keyed to the Superstore dataset:
  - sales_targets   (region × category × month)
  - employees       (20 sales reps across 4 regions)
  - employee_performance (monthly KPIs per rep)
  - expenses        (department × month × region)

All outputs saved to data/raw/ as CSV.
"""

import pandas as pd
import numpy as np
from pathlib import Path

np.random.seed(42)
ROOT = Path(__file__).resolve().parent.parent
RAW  = ROOT / "data" / "raw"

# ── Load superstore to anchor synthetic data ──────────────────────────────────
ss = pd.read_csv(RAW / "superstore.csv", encoding="latin1")
ss["Order Date"] = pd.to_datetime(ss["Order Date"], format="mixed")
ss["year_month"] = ss["Order Date"].dt.to_period("M")

REGIONS    = ["East", "West", "Central", "South"]
CATEGORIES = ["Furniture", "Office Supplies", "Technology"]
YEARS      = [2014, 2015, 2016, 2017]

# ── 1. SALES TARGETS ─────────────────────────────────────────────────────────
# Target = actual × a multiplier that creates realistic over/under performance
actual_monthly = (
    ss.groupby(["year_month", "Region", "Category"])["Sales"]
    .sum()
    .reset_index()
    .rename(columns={"Sales": "actual_sales"})
)
actual_monthly["year_month"] = actual_monthly["year_month"].astype(str)

# Targets are set at ~105–115% of prior-period actuals with noise
np.random.seed(7)
multipliers = np.random.uniform(1.05, 1.18, len(actual_monthly))
actual_monthly["target_sales"] = (actual_monthly["actual_sales"] * multipliers).round(2)
actual_monthly["target_achievement_pct"] = (
    actual_monthly["actual_sales"] / actual_monthly["target_sales"] * 100
).round(2)

actual_monthly.to_csv(RAW / "sales_targets.csv", index=False)
print(f"✓ sales_targets.csv  — {len(actual_monthly)} rows")

# ── 2. EMPLOYEES ─────────────────────────────────────────────────────────────
FIRST = ["James","Linda","Robert","Patricia","Michael","Barbara","William",
         "Elizabeth","David","Jennifer","Richard","Maria","Charles","Susan",
         "Joseph","Jessica","Thomas","Sarah","Christopher","Karen"]
LAST  = ["Smith","Johnson","Williams","Brown","Jones","Garcia","Miller",
         "Davis","Wilson","Martinez","Anderson","Taylor","Thomas","Jackson",
         "White","Harris","Martin","Thompson","Young","Robinson"]

np.random.seed(13)
employees = []
emp_id = 1001
for region in REGIONS:
    for i in range(5):   # 5 reps per region = 20 total
        first = FIRST[(emp_id - 1001) % len(FIRST)]
        last  = LAST[(emp_id - 1001) % len(LAST)]
        employees.append({
            "employee_id":   f"EMP{emp_id}",
            "employee_name": f"{first} {last}",
            "region":        region,
            "title":         np.random.choice(
                                ["Sales Rep", "Senior Sales Rep", "Account Executive"],
                                p=[0.5, 0.35, 0.15]),
            "hire_year":     np.random.randint(2010, 2016),
            "base_salary":   int(np.random.choice(
                                [45000, 50000, 55000, 60000, 65000, 70000],
                                p=[0.15, 0.25, 0.25, 0.20, 0.10, 0.05])),
        })
        emp_id += 1

emp_df = pd.DataFrame(employees)
emp_df.to_csv(RAW / "employees.csv", index=False)
print(f"✓ employees.csv      — {len(emp_df)} rows")

# ── 3. EMPLOYEE PERFORMANCE (monthly) ────────────────────────────────────────
# Build a monthly KPI record per employee for every month in the dataset
months = sorted(ss["year_month"].unique())
perf_rows = []

# Assign a "skill" coefficient per employee that persists across time
np.random.seed(21)
skill = {row["employee_id"]: np.random.uniform(0.75, 1.25)
         for _, row in emp_df.iterrows()}

for _, emp in emp_df.iterrows():
    eid = emp["employee_id"]
    sk  = skill[eid]
    region_sales = (
        actual_monthly[actual_monthly["Region"] == emp["region"]]
        .groupby("year_month")["actual_sales"]
        .sum()
    )
    for ym in months:
        base_rev = region_sales.get(str(ym), 0) / 5   # 5 reps share region
        noise    = np.random.normal(1.0, 0.12)
        revenue  = max(0, base_rev * sk * noise)
        calls    = int(np.random.normal(120 * sk, 15))
        leads    = int(calls * np.random.uniform(0.08, 0.18) * sk)
        converted = int(leads * np.random.uniform(0.25, 0.55))
        attendance = min(100, max(70, int(np.random.normal(93, 4))))
        productivity = round(min(100, max(40,
            0.35 * (revenue / (base_rev + 1) * 100) +
            0.25 * (converted / max(leads, 1) * 100) +
            0.20 * (calls / 120 * 100) +
            0.20 * attendance
        )), 1)
        perf_rows.append({
            "employee_id":      eid,
            "employee_name":    emp["employee_name"],
            "region":           emp["region"],
            "year_month":       str(ym),
            "calls_made":       max(calls, 0),
            "leads_generated":  max(leads, 0),
            "leads_converted":  max(converted, 0),
            "revenue_generated": round(revenue, 2),
            "attendance_pct":   attendance,
            "productivity_score": productivity,
        })

perf_df = pd.DataFrame(perf_rows)
perf_df.to_csv(RAW / "employee_performance.csv", index=False)
print(f"✓ employee_performance.csv — {len(perf_df)} rows")

# ── 4. EXPENSES ──────────────────────────────────────────────────────────────
DEPARTMENTS  = ["Sales", "Operations", "Marketing", "Logistics", "IT", "HR"]
EXPENSE_TYPES = {
    "Sales":      ["Travel", "Client Entertainment", "Commission Payout", "Sales Tools"],
    "Operations": ["Rent", "Utilities", "Maintenance", "Supplies"],
    "Marketing":  ["Advertising", "Events", "Digital Marketing", "Print"],
    "Logistics":  ["Shipping", "Warehousing", "Fleet", "Packaging"],
    "IT":         ["Software Licenses", "Hardware", "Cloud Services", "Support"],
    "HR":         ["Recruiting", "Training", "Benefits Admin", "Payroll Processing"],
}
BASE_EXPENSE = {
    "Sales": 18000, "Operations": 25000, "Marketing": 15000,
    "Logistics": 22000, "IT": 12000, "HR": 8000,
}

np.random.seed(99)
expense_rows = []
for ym in months:
    period = pd.Period(ym)
    for region in REGIONS:
        region_scale = {"East": 1.2, "West": 1.15, "Central": 0.95, "South": 0.90}[region]
        for dept in DEPARTMENTS:
            for exp_type in EXPENSE_TYPES[dept]:
                base   = BASE_EXPENSE[dept] / len(EXPENSE_TYPES[dept])
                amount = base * region_scale * np.random.uniform(0.80, 1.20)
                # Seasonal bump: Q4 spend is higher
                if period.month in [10, 11, 12]:
                    amount *= 1.15
                expense_rows.append({
                    "year_month":   ym,
                    "region":       region,
                    "department":   dept,
                    "expense_type": exp_type,
                    "amount":       round(amount, 2),
                    "budget":       round(base * region_scale * 1.05, 2),
                })

exp_df = pd.DataFrame(expense_rows)
exp_df.to_csv(RAW / "expenses.csv", index=False)
print(f"✓ expenses.csv       — {len(exp_df)} rows")

print("\nAll synthetic data generated successfully.")
