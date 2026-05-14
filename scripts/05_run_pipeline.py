"""
RetailCo MIS — Script 05
Automation Runner

Runs the full pipeline in sequence:
  01_generate_synthetic_data.py  (skip if raw files already exist)
  02_etl_pipeline.py
  03_mis_engine.py
  04_excel_report.py

Usage:
  python scripts/05_run_pipeline.py            # full run
  python scripts/05_run_pipeline.py --force    # regenerate synthetic data too
  python scripts/05_run_pipeline.py --report   # Excel report only

Logs run details to reports/pipeline_log.txt
"""

import subprocess
import sys
import time
from pathlib import Path
from datetime import datetime

ROOT    = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
RAW     = ROOT / "data" / "raw"
LOG     = ROOT / "reports" / "pipeline_log.txt"

STEPS = [
    ("01_generate_synthetic_data.py", "Generating synthetic data"),
    ("02_etl_pipeline.py",            "Running ETL pipeline"),
    ("03_mis_engine.py",              "Running MIS logic engine"),
    ("04_excel_report.py",            "Generating Excel report"),
]

force  = "--force"  in sys.argv
report_only = "--report" in sys.argv

def log(msg, also_print=True):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG, "a") as f:
        f.write(line + "\n")
    if also_print:
        print(line)

log("=" * 60)
log(f"RetailCo MIS Pipeline started  (args: {sys.argv[1:] or 'default'})")

success = True
for script, description in STEPS:
    # Skip data generation if files exist and --force not set
    if script == "01_generate_synthetic_data.py" and not force:
        needed = ["sales_targets.csv","employees.csv",
                  "employee_performance.csv","expenses.csv"]
        if all((RAW / f).exists() for f in needed):
            log(f"  SKIP  {script} (raw files already exist; use --force to regenerate)")
            continue

    # Skip non-report steps if --report only
    if report_only and script != "04_excel_report.py":
        log(f"  SKIP  {script} (--report mode)")
        continue

    log(f"  START {description} ({script})")
    t0 = time.time()
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / script)],
        capture_output=True, text=True, cwd=str(ROOT)
    )
    elapsed = time.time() - t0

    if result.returncode == 0:
        log(f"  DONE  {script}  ({elapsed:.1f}s)")
    else:
        log(f"  FAIL  {script}  ({elapsed:.1f}s)")
        log(f"        STDERR: {result.stderr[:300]}")
        success = False
        break

    # Print script output
    for line in result.stdout.strip().split("\n"):
        if line.strip():
            log(f"        {line}", also_print=True)

if success:
    log("Pipeline completed successfully.")
    log(f"Report: {ROOT / 'reports' / 'RetailCo_MIS_Report.xlsx'}")
else:
    log("Pipeline FAILED. Check log above.")
    sys.exit(1)
