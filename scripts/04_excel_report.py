"""
RetailCo MIS — Script 04
Auto-Generated Excel MIS Report
Sheets: Executive Summary, Sales Performance, Target vs Actual,
        Employee Performance, Operations & Expenses, Exception Alerts
"""

import pandas as pd
import sqlite3
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils.dataframe import dataframe_to_rows
from openpyxl.formatting.rule import ColorScaleRule, CellIsRule

ROOT    = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "retailco_mis.db"
OUT     = ROOT / "reports" / "RetailCo_MIS_Report.xlsx"

conn = sqlite3.connect(DB_PATH)
kpi      = pd.read_sql("SELECT * FROM kpi_summary ORDER BY year_month", conn)
sales_p  = pd.read_sql("SELECT * FROM mis_sales_performance ORDER BY year_quarter,region,category", conn)
targets  = pd.read_sql("SELECT * FROM sales_targets ORDER BY year_month,region,category", conn)
emp_perf = pd.read_sql("SELECT * FROM employee_performance", conn)
ops      = pd.read_sql("SELECT * FROM mis_operations ORDER BY year_month,region,department", conn)
alerts   = pd.read_sql("SELECT * FROM mis_exception_alerts ORDER BY year_month", conn)
emps     = pd.read_sql("SELECT * FROM dim_employees", conn)
conn.close()

# ── Colours ───────────────────────────────────────────────────────────────────
C_DARK_BLUE  = "1F3864"
C_MID_BLUE   = "2E5FA3"
C_LIGHT_BLUE = "D6E4F7"
C_ACCENT     = "F4A024"
C_GREEN      = "1E7145"
C_LT_GREEN   = "E2EFDA"
C_RED        = "C00000"
C_LT_RED     = "FFDAD9"
C_YELLOW     = "FFEB9C"
C_GREY       = "F2F2F2"
C_WHITE      = "FFFFFF"

def hfill(h): return PatternFill("solid", fgColor=h)
def fnt(bold=False, color="000000", size=10, italic=False):
    return Font(name="Calibri", bold=bold, color=color, size=size, italic=italic)
def tborder():
    s = Side(style="thin", color="BFBFBF")
    return Border(left=s, right=s, top=s, bottom=s)
def cal(): return Alignment(horizontal="center", vertical="center", wrap_text=True)
def lal(): return Alignment(horizontal="left",   vertical="center", wrap_text=True)

def title_row(ws, title, sub="", span="A1:J1"):
    ws.merge_cells(span)
    ws[span.split(":")[0]].value = title
    ws[span.split(":")[0]].font  = fnt(bold=True, color=C_WHITE, size=14)
    ws[span.split(":")[0]].fill  = hfill(C_DARK_BLUE)
    ws[span.split(":")[0]].alignment = cal()
    ws.row_dimensions[1].height = 34
    if sub:
        sub_span = span.replace("1","2")
        ws.merge_cells(sub_span)
        ws[sub_span.split(":")[0]].value = sub
        ws[sub_span.split(":")[0]].font  = fnt(italic=True, color="595959", size=9)
        ws[sub_span.split(":")[0]].fill  = hfill(C_GREY)
        ws[sub_span.split(":")[0]].alignment = cal()
        ws.row_dimensions[2].height = 16

def write_df(ws, df, start_row, hdr_bg=C_MID_BLUE, col_widths=None):
    for r_i, row in enumerate(dataframe_to_rows(df, index=False, header=True), start=start_row):
        for c_i, val in enumerate(row, start=1):
            cell = ws.cell(row=r_i, column=c_i, value=val)
            cell.border    = tborder()
            cell.alignment = cal()
            if r_i == start_row:
                cell.fill = hfill(hdr_bg)
                cell.font = fnt(bold=True, color=C_WHITE, size=9)
            else:
                cell.font = fnt(size=9)
                cell.fill = hfill(C_WHITE if (r_i-start_row)%2==1 else C_GREY)
    if col_widths:
        for col_letter, w in col_widths.items():
            ws.column_dimensions[col_letter].width = w
    return r_i

wb = Workbook()
wb.remove(wb.active)

# ══════════════════════════════════════════════════════════════════════════════
# SHEET 1 — EXECUTIVE SUMMARY
# ══════════════════════════════════════════════════════════════════════════════
ws1 = wb.create_sheet("Executive Summary")
title_row(ws1, "RetailCo MIS — Executive Summary",
          "Auto-generated management report | Figures in USD", "A1:H1")

kpi17       = kpi[kpi["year"]==2017]
total_rev   = kpi17["total_revenue"].sum()
total_prof  = kpi17["total_profit"].sum()
tot_orders  = kpi17["total_orders"].sum()
avg_margin  = total_prof / total_rev * 100
avg_tgt     = kpi17["avg_target_achievement_pct"].mean()
best_reg    = kpi17["best_region"].mode()[0]
worst_reg   = kpi17["worst_region"].mode()[0]
rev_growth  = kpi["revenue_mom_growth_pct"].dropna().mean()

cards = [
    ("Total Revenue 2017",    f"${total_rev:,.0f}",    C_MID_BLUE,  C_LIGHT_BLUE),
    ("Total Profit 2017",     f"${total_prof:,.0f}",   C_GREEN,     C_LT_GREEN),
    ("Profit Margin",         f"{avg_margin:.1f}%",    C_GREEN,     C_LT_GREEN),
    ("Total Orders 2017",     f"{tot_orders:,}",       C_MID_BLUE,  C_LIGHT_BLUE),
    ("Target Achievement",    f"{avg_tgt:.1f}%",       C_RED if avg_tgt<95 else C_GREEN, C_LT_RED if avg_tgt<95 else C_LT_GREEN),
    ("Best Region",           best_reg,                C_ACCENT,    C_YELLOW),
    ("Worst Region",          worst_reg,               C_RED,       C_LT_RED),
    ("Avg MoM Growth",        f"{rev_growth:+.1f}%",   C_MID_BLUE,  C_LIGHT_BLUE),
]

ws1.row_dimensions[4].height = 14
ws1.merge_cells("A4:H4")
ws1["A4"].value = "  2017 KEY PERFORMANCE INDICATORS"
ws1["A4"].font  = fnt(bold=True, color=C_MID_BLUE, size=11)
ws1["A4"].alignment = lal()

for i, (label, value, lc, vc) in enumerate(cards):
    col   = (i % 4) * 2 + 1
    row_l = 5 + (i // 4) * 3
    row_v = row_l + 1
    ws1.merge_cells(start_row=row_l, start_column=col, end_row=row_l, end_column=col+1)
    ws1.merge_cells(start_row=row_v, start_column=col, end_row=row_v, end_column=col+1)
    lbl = ws1.cell(row=row_l, column=col, value=label)
    val = ws1.cell(row=row_v, column=col, value=value)
    lbl.fill=hfill(lc); lbl.font=fnt(bold=True,color=C_WHITE,size=9); lbl.alignment=cal()
    val.fill=hfill(vc); val.font=fnt(bold=True,size=13); val.alignment=cal()
    ws1.row_dimensions[row_l].height = 18
    ws1.row_dimensions[row_v].height = 26

# Monthly KPI table
ws1.row_dimensions[12].height = 10
ws1.merge_cells("A13:H13")
ws1["A13"].value = "  MONTHLY TREND (2017)"
ws1["A13"].font  = fnt(bold=True, color=C_MID_BLUE, size=11)
ws1["A13"].alignment = lal()
ws1.row_dimensions[13].height = 18

trend_cols = ["year_month","total_revenue","total_profit","total_orders",
              "overall_margin_pct","avg_target_achievement_pct",
              "revenue_mom_growth_pct","best_region"]
trend_df = kpi17[trend_cols].copy()
trend_df.columns = ["Month","Revenue","Profit","Orders","Margin%","Target Ach%","MoM Growth%","Best Region"]
trend_df["Revenue"] = trend_df["Revenue"].map("${:,.0f}".format)
trend_df["Profit"]  = trend_df["Profit"].map("${:,.0f}".format)

last_row = write_df(ws1, trend_df, 14, hdr_bg=C_DARK_BLUE,
    col_widths={"A":14,"B":14,"C":14,"D":10,"E":10,"F":13,"G":13,"H":14})

# Conditional format: MoM Growth% column (col G = 7)
from openpyxl.utils import get_column_letter
g_col = get_column_letter(7)
ws1.conditional_formatting.add(
    f"{g_col}15:{g_col}{last_row}",
    ColorScaleRule(start_type="min", start_color="F8696B",
                   mid_type="num", mid_value=0, mid_color="FFEB84",
                   end_type="max", end_color="63BE7B")
)
for col in ["A","B","C","D","E","F","G","H"]:
    ws1.column_dimensions[col].width = 15

# ══════════════════════════════════════════════════════════════════════════════
# SHEET 2 — SALES PERFORMANCE
# ══════════════════════════════════════════════════════════════════════════════
ws2 = wb.create_sheet("Sales Performance")
title_row(ws2, "RetailCo MIS — Sales Performance by Region & Category",
          "Quarterly breakdown | Revenue, Profit, Target Achievement", "A1:J1")

sp_cols = ["year_quarter","region","category","total_sales","total_profit",
           "profit_margin_pct","total_orders","avg_discount","q_target_ach_pct",
           "sales_yoy_growth_pct","top_salesperson"]
sp_df = sales_p[sp_cols].copy()
sp_df["total_sales"]   = sp_df["total_sales"].round(0)
sp_df["total_profit"]  = sp_df["total_profit"].round(0)
sp_df.columns = ["Quarter","Region","Category","Sales","Profit","Margin%",
                 "Orders","Avg Disc%","Target Ach%","YoY Growth%","Top Salesperson"]

last_row = write_df(ws2, sp_df, 4, hdr_bg=C_DARK_BLUE,
    col_widths={"A":12,"B":10,"C":16,"D":14,"E":14,"F":10,"G":9,"H":10,"I":12,"J":12,"K":20})

# Color scale on Target Ach% (col I)
ws2.conditional_formatting.add(f"I5:I{last_row}",
    ColorScaleRule(start_type="num",start_value=70,start_color="F8696B",
                   mid_type="num",mid_value=95,mid_color="FFEB84",
                   end_type="num",end_value=115,end_color="63BE7B"))

# ══════════════════════════════════════════════════════════════════════════════
# SHEET 3 — TARGET vs ACTUAL (VARIANCE ANALYSIS)
# ══════════════════════════════════════════════════════════════════════════════
ws3 = wb.create_sheet("Target vs Actual")
title_row(ws3, "RetailCo MIS — Target vs Actual Variance Analysis",
          "Monthly | Region | Category | Status coding: Green=On Target, Yellow=Near Miss, Red=Below Target", "A1:I1")

tgt_cols = ["year_month","region","category","actual_sales","target_sales",
            "variance_abs","variance_pct","target_achievement_pct","status"]
tgt_df = targets[tgt_cols].copy()
tgt_df["actual_sales"] = tgt_df["actual_sales"].round(0)
tgt_df["target_sales"] = tgt_df["target_sales"].round(0)
tgt_df["variance_abs"] = tgt_df["variance_abs"].round(0)
tgt_df.columns = ["Month","Region","Category","Actual Sales","Target Sales",
                  "Variance $","Variance %","Achievement %","Status"]

last_row = write_df(ws3, tgt_df, 4, hdr_bg=C_DARK_BLUE,
    col_widths={"A":12,"B":10,"C":16,"D":14,"E":14,"F":14,"G":12,"H":13,"I":13})

# Status column conditional formatting (col I)
green_rule  = CellIsRule(operator="equal",formula=['"On Target"'],  fill=hfill(C_LT_GREEN),  font=fnt(color=C_GREEN,bold=True))
yellow_rule = CellIsRule(operator="equal",formula=['"Near Miss"'],  fill=hfill(C_YELLOW),    font=fnt(color="9C5700",bold=True))
red_rule    = CellIsRule(operator="equal",formula=['"Below Target"'],fill=hfill(C_LT_RED),   font=fnt(color=C_RED,bold=True))
for rule in [green_rule, yellow_rule, red_rule]:
    ws3.conditional_formatting.add(f"I5:I{last_row}", rule)

# Color scale on Achievement% (col H)
ws3.conditional_formatting.add(f"H5:H{last_row}",
    ColorScaleRule(start_type="num",start_value=60,start_color="F8696B",
                   mid_type="num",mid_value=95,mid_color="FFEB84",
                   end_type="num",end_value=115,end_color="63BE7B"))

# ══════════════════════════════════════════════════════════════════════════════
# SHEET 4 — EMPLOYEE PERFORMANCE
# ══════════════════════════════════════════════════════════════════════════════
ws4 = wb.create_sheet("Employee Performance")
title_row(ws4, "RetailCo MIS — Employee Performance",
          "Annual summary | Top & Bottom performers | KPI breakdown", "A1:J1")

# Annual rollup per employee
ann_emp = (
    emp_perf.groupby(["employee_id","employee_name","region"])
    .agg(
        total_revenue    = ("revenue_generated","sum"),
        total_calls      = ("calls_made","sum"),
        total_leads      = ("leads_generated","sum"),
        total_converted  = ("leads_converted","sum"),
        avg_attendance   = ("attendance_pct","mean"),
        avg_productivity = ("productivity_score","mean"),
    )
    .reset_index()
)
ann_emp["conversion_rate"] = (ann_emp["total_converted"]/ann_emp["total_leads"].replace(0,1)*100).round(1)
ann_emp["avg_productivity"] = ann_emp["avg_productivity"].round(1)
ann_emp["avg_attendance"]   = ann_emp["avg_attendance"].round(1)
ann_emp = ann_emp.merge(emps[["employee_id","title"]], on="employee_id", how="left")
ann_emp.sort_values("total_revenue", ascending=False, inplace=True)
ann_emp["rank"] = range(1, len(ann_emp)+1)

emp_cols = ["rank","employee_name","region","title","total_revenue","total_calls",
            "total_converted","conversion_rate","avg_attendance","avg_productivity"]
emp_show = ann_emp[emp_cols].copy()
emp_show["total_revenue"] = emp_show["total_revenue"].round(0)
emp_show.columns = ["Rank","Employee","Region","Title","Revenue","Calls",
                    "Converted","Conv Rate%","Attendance%","Productivity"]

last_row = write_df(ws4, emp_show, 4, hdr_bg=C_DARK_BLUE,
    col_widths={"A":6,"B":20,"C":10,"D":20,"E":14,"F":9,"G":11,"H":11,"I":12,"J":13})

# Highlight top 5 (gold) and bottom 3 (red) rows
for r in range(5, 10):  # top 5
    for c in range(1, 11):
        ws4.cell(row=r, column=c).fill = hfill("FFF2CC")
        ws4.cell(row=r, column=c).font = fnt(bold=True, size=9)
for r in range(last_row-2, last_row+1):  # bottom 3
    for c in range(1, 11):
        ws4.cell(row=r, column=c).fill = hfill(C_LT_RED)

# Productivity color scale
ws4.conditional_formatting.add(f"J5:J{last_row}",
    ColorScaleRule(start_type="min",start_color="F8696B",
                   mid_type="percentile",mid_value=50,mid_color="FFEB84",
                   end_type="max",end_color="63BE7B"))

# ══════════════════════════════════════════════════════════════════════════════
# SHEET 5 — OPERATIONS & EXPENSES
# ══════════════════════════════════════════════════════════════════════════════
ws5 = wb.create_sheet("Operations & Expenses")
title_row(ws5, "RetailCo MIS — Operations & Expense Analysis",
          "Department spend vs budget | Variance analysis by region", "A1:J1")

# Annual dept summary
ops["year"] = pd.to_datetime(ops["year_month"]).dt.year
ann_ops = (
    ops.groupby(["year","region","department"])
    .agg(
        total_spend      = ("total_spend","sum"),
        total_budget     = ("total_budget","sum"),
        over_budget_mths = ("over_budget_flag","sum"),
    )
    .reset_index()
)
ann_ops["variance_abs"] = (ann_ops["total_spend"] - ann_ops["total_budget"]).round(0)
ann_ops["variance_pct"] = (ann_ops["variance_abs"] / ann_ops["total_budget"] * 100).round(1)
ann_ops["efficiency"]   = (ann_ops["total_budget"] / ann_ops["total_spend"] * 100).round(1)
ann_ops["total_spend"]  = ann_ops["total_spend"].round(0)
ann_ops["total_budget"] = ann_ops["total_budget"].round(0)
ann_ops.columns = ["Year","Region","Department","Spend","Budget",
                   "Over-Bgt Months","Variance $","Variance %","Efficiency%"]

last_row = write_df(ws5, ann_ops, 4, hdr_bg=C_DARK_BLUE,
    col_widths={"A":7,"B":10,"C":14,"D":14,"E":14,"F":16,"G":14,"H":12,"I":13})

# Red = overspend, green = underspend on Variance%
ws5.conditional_formatting.add(f"H5:H{last_row}",
    ColorScaleRule(start_type="num",start_value=-20,start_color="63BE7B",
                   mid_type="num",mid_value=0,mid_color="FFEB84",
                   end_type="num",end_value=30,end_color="F8696B"))

# ══════════════════════════════════════════════════════════════════════════════
# SHEET 6 — EXCEPTION ALERTS
# ══════════════════════════════════════════════════════════════════════════════
ws6 = wb.create_sheet("Exception Alerts")
title_row(ws6, "RetailCo MIS — Exception Alerts & Business Flags",
          "Auto-detected issues | Critical → High → Medium priority", "A1:D1")

alerts_show = alerts[["year_month","alert_type","severity","detail"]].copy()
alerts_show.columns = ["Month","Alert Type","Severity","Detail"]
last_row = write_df(ws6, alerts_show, 4, hdr_bg=C_RED,
    col_widths={"A":12,"B":25,"C":10,"D":70})

# Severity colour coding
crit_rule   = CellIsRule(operator="equal",formula=['"Critical"'], fill=hfill(C_LT_RED),  font=fnt(color=C_RED,bold=True))
high_rule   = CellIsRule(operator="equal",formula=['"High"'],     fill=hfill("FFE0CC"),   font=fnt(color="C55A11",bold=True))
medium_rule = CellIsRule(operator="equal",formula=['"Medium"'],   fill=hfill(C_YELLOW),   font=fnt(color="9C5700",bold=True))
for rule in [crit_rule, high_rule, medium_rule]:
    ws6.conditional_formatting.add(f"C5:C{last_row}", rule)

# Left-align detail column
for row in ws6.iter_rows(min_row=5, max_row=last_row, min_col=4, max_col=4):
    for cell in row:
        cell.alignment = lal()

# ── Tab colours ───────────────────────────────────────────────────────────────
ws1.sheet_properties.tabColor = C_DARK_BLUE
ws2.sheet_properties.tabColor = C_MID_BLUE
ws3.sheet_properties.tabColor = "1E7145"
ws4.sheet_properties.tabColor = "F4A024"
ws5.sheet_properties.tabColor = "595959"
ws6.sheet_properties.tabColor = "C00000"

# ── Freeze panes ──────────────────────────────────────────────────────────────
for ws in [ws2, ws3, ws4, ws5, ws6]:
    ws.freeze_panes = "A5"

wb.save(OUT)
print(f"✓ Excel report saved: {OUT}")
print(f"  Sheets: {[s.title for s in wb.worksheets]}")
