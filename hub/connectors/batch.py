"""Executa conectores do Hub com estado privado, orçamento e relatório por lote."""
import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ID = re.compile(r"[a-z0-9][a-z0-9-]*")
OPTION = re.compile(r"[a-z][a-z0-9-]*")
RESERVED = {"source", "max-calls", "database", "help"}


def plan(catalog):
    """Valida o manifesto inteiro antes de abrir o primeiro banco."""
    result = []
    seen = set()
    for job in catalog["jobs"]:
        name = job["id"]
        if not ID.fullmatch(name) or name in seen:
            raise ValueError("ID de job inválido ou duplicado")
        seen.add(name)
        if type(job["enabled"]) is not bool:
            raise ValueError("enabled deve ser booleano")
        if not job["enabled"]:
            continue
        script = catalog["adapters"][job["adapter"]]
        if not re.fullmatch(r"[a-z][a-z0-9_]*\.py", script) or script == "batch.py" or not (HERE / script).is_file():
            raise ValueError("Adaptador ausente ou inválido")
        if type(job["max_calls"]) is not int or job["max_calls"] < 1:
            raise ValueError("Orçamento do job inválido")
        options = []
        for key, value in job["options"].items():
            if not OPTION.fullmatch(key) or key in RESERVED or type(value) not in (str, int):
                raise ValueError("Opção do conector inválida")
            options.append(f"--{key}={value}")
        result.append((job, HERE / script, options))
    return result


def execute(jobs, directory, budget, runner=subprocess.run):
    report = {"started_at": datetime.now(timezone.utc).isoformat(), "max_calls": budget,
              "calls": 0, "jobs": []}
    remaining = budget
    for job, script, options in jobs:
        entry = {"job": job["id"], "source": job["source"]}
        report["jobs"].append(entry)
        limit = min(remaining, job["max_calls"])
        if limit == 0:
            entry.update(status="deferred", calls=0)
            continue
        command = [sys.executable, "-B", str(script), "--source", job["source"],
                   "--database", str(directory / (job["id"] + ".sqlite")), "--max-calls", str(limit), *options]
        try:
            proc = runner(command, capture_output=True, text=True, check=False)
            result = json.loads(proc.stdout)
            calls = result["calls"]
            status = result["status"]
            if (type(calls) is not int or not 0 <= calls <= limit or result["source"] != job["source"]
                    or (status, proc.returncode) not in {("complete", 0), ("partial", 2), ("failed", 2)}):
                raise ValueError("Resumo inválido")
            entry.update(result)
            report["calls"] += calls
            remaining -= calls
        except (ValueError, KeyError, TypeError, OSError):
            # O processo pode ter consultado a fonte antes de falhar ao emitir o resumo.
            entry.update(status="failed", calls=None, reserved_calls=limit, reason="Resumo indisponível")
            remaining -= limit
    report["remaining_budget"] = remaining
    report["status"] = "complete" if all(j["status"] == "complete" for j in report["jobs"]) else "partial"
    return report


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--catalog", type=Path, default=HERE / "pilot.json")
    cli.add_argument("--state-dir", type=Path, required=True)
    cli.add_argument("--max-calls", type=int, required=True)
    args = cli.parse_args()
    if args.max_calls < 1:
        cli.error("O orçamento deve ser positivo")
    os.umask(0o077)
    try:
        jobs = plan(json.loads(args.catalog.read_text()))
        args.state_dir.mkdir(parents=True, exist_ok=True)
        report = execute(jobs, args.state_dir, args.max_calls)
    except (ValueError, TypeError, KeyError, OSError) as exc:
        cli.error(str(exc))
    print(json.dumps(report, ensure_ascii=False))
    return 0 if report["status"] == "complete" else 2


if __name__ == "__main__":
    raise SystemExit(main())
