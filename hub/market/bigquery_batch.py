"""Resumable, local GAL diagnostic automation. No publication or storage migration."""
import argparse
import datetime as dt
import json
import re
import sqlite3
from pathlib import Path

from hub.market.bigquery_discovery import discover, MAX_BYTES, TABLE

PILOT_START = dt.date(2026, 11, 1)
PILOT_END = dt.date(2026, 11, 30)
MAX_BATCH_BUDGET = 30 * MAX_BYTES

def days_between(start, end):
    if not PILOT_START <= start <= end <= PILOT_END:
        raise ValueError("interval must be within November 2026")
    return [start + dt.timedelta(days=i) for i in range((end-start).days+1)]

def open_ledger(path, project, budget):
    if type(budget) is not int or not 0 < budget <= MAX_BATCH_BUDGET:
        raise ValueError("explicit pilot budget outside policy")
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=30, isolation_level=None)
    try:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS config (id INTEGER PRIMARY KEY CHECK(id=1), project TEXT NOT NULL, budget INTEGER NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS days (day TEXT PRIMARY KEY, state TEXT NOT NULL, reserved INTEGER NOT NULL, result TEXT)")
        db.execute("INSERT OR IGNORE INTO config VALUES (1, ?, ?)", (project, budget))
        if db.execute("SELECT project,budget FROM config WHERE id=1").fetchone() != (project,budget):
            raise ValueError("ledger project or budget changed; review existing reservations")
        db.commit()
        return db
    except Exception:
        db.rollback()
        db.close()
        raise

def reserve(db, day, cap, budget):
    """Reserve worst-case bytes BEFORE submitting a live query. Never auto-retry uncertain jobs."""
    db.execute("BEGIN IMMEDIATE")
    try:
        row = db.execute("SELECT state,result FROM days WHERE day=?", (day,)).fetchone()
        if row:
            if row[0] == "complete":
                db.commit()
                return "cached", json.loads(row[1])
            raise RuntimeError("day has unresolved reservation; inspect BigQuery job history before any retry")
        if db.execute("SELECT COUNT(*) FROM days WHERE state!='complete'").fetchone()[0]:
            raise RuntimeError("unresolved reservation exists; inspect BigQuery job history")
        used = db.execute("SELECT COALESCE(SUM(reserved),0) FROM days").fetchone()[0]
        limit = min(cap, budget-used)
        if limit <= 0:
            db.commit()
            return "budget_exhausted", None
        db.execute("INSERT INTO days VALUES (?, 'reserved', ?, NULL)", (day,limit))
        db.commit()
        return "reserved", limit
    except Exception:
        db.rollback()
        raise

def finish(db, day, reserved, result):
    if result["status"] == "blocked_cost_cap":
        # discover only returns this before submitting a live query.
        db.execute("DELETE FROM days WHERE day=? AND state='reserved'", (day,))
        return
    billed = result.get("billed_bytes")
    if result["status"] != "index_diagnostic_only" or type(billed) is not int or not 0 <= billed <= reserved:
        raise RuntimeError("unverified billing or result; reservation retained")
    db.execute("UPDATE days SET state='complete', reserved=?, result=? WHERE day=? AND state='reserved'",
               (billed,json.dumps(result,ensure_ascii=False),day))

def run_batch(client, bq, *, project, start, end, execute=False, cap=MAX_BYTES,
              budget=None, ledger=None, month_approved=False, query=discover):
    days = days_between(start,end)
    if type(cap) is not int or not 0 < cap <= MAX_BYTES:
        raise ValueError("per-day cap outside policy")
    if execute and (ledger is None or budget is None):
        raise ValueError("live queries require explicit budget and persistent local ledger")
    if execute and len(days)>1 and not month_approved:
        raise ValueError("multi-day live pilot requires explicit approval after day-one validation")
    db = open_ledger(ledger,project,budget) if execute else None
    report = {"dataset":TABLE,"project":project,"start":start.isoformat(),"end":end.isoformat(),
              "mode":"live_diagnostic" if execute else "dry_run",
              "dateBasis":"gal_index_date","coverageBasis":"observed_index_not_editorial_census",
              "publishable":False,"days":[],"status":"complete"}
    try:
        for day in days:
            key = day.isoformat()
            if not execute:
                result = query(client,bq,day,False,cap)
                report["days"].append(result)
                if result["status"] != "dry_run_only":
                    report["status"] = result["status"]
                    break
                continue
            state,value = reserve(db,key,cap,budget)
            if state == "cached":
                report["days"].append({**value,"reused_checkpoint":True})
                continue
            if state == "budget_exhausted":
                report["status"] = state
                break
            try:
                result = query(client,bq,day,True,value)
                finish(db,key,value,result)
            except Exception:
                # Keep full reservation even when cancellation or billing is uncertain.
                report["days"].append({"gal_date":key,"status":"unresolved_reservation","sources":None})
                report["status"]="unresolved_reservation"
                break
            report["days"].append(result)
            if result["status"] != "index_diagnostic_only":
                report["status"] = result["status"]
                break
        if db is not None:
            report["ledger_reserved_or_billed_bytes"] = db.execute("SELECT COALESCE(SUM(reserved),0) FROM days").fetchone()[0]
            report["ledger_budget_bytes"] = budget
        report["days_not_attempted"] = len(days)-len(report["days"])
        return report
    finally:
        if db is not None:
            db.close()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project",required=True)
    parser.add_argument("--start",type=dt.date.fromisoformat,default=PILOT_START)
    parser.add_argument("--end",type=dt.date.fromisoformat,default=PILOT_START)
    parser.add_argument("--execute",action="store_true")
    parser.add_argument("--month-pilot-approved",action="store_true")
    parser.add_argument("--budget-gib",type=int)
    parser.add_argument("--ledger",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    if not re.fullmatch(r"[a-z][a-z0-9-]{4,28}[a-z0-9]",args.project):
        parser.error("invalid Google Cloud project")
    days=days_between(args.start,args.end)
    if args.execute and (not args.ledger or not args.budget_gib or not 0<args.budget_gib<=150):
        parser.error("live query requires --ledger and --budget-gib (1..150)")
    if args.execute and len(days)>1 and not args.month_pilot_approved:
        parser.error("multi-day live pilot requires --month-pilot-approved after day-one acceptance")
    if args.ledger and args.ledger.resolve()==args.output.resolve():
        parser.error("ledger and output must be separate")
    # Reserve the output path before any cloud call; never overwrite a report.
    args.output.parent.mkdir(parents=True,exist_ok=True)
    from google.cloud import bigquery
    with args.output.open("x",encoding="utf-8") as out:
        result=run_batch(bigquery.Client(project=args.project),bigquery,project=args.project,
                         start=args.start,end=args.end,execute=args.execute,
                         budget=args.budget_gib*1024**3 if args.budget_gib else None,
                         ledger=args.ledger,month_approved=args.month_pilot_approved)
        json.dump(result,out,ensure_ascii=False,indent=2)
    print(result["status"],"days",len(result["days"]))
    return 0 if result["status"]=="complete" else 1

if __name__=="__main__":
    raise SystemExit(main())
