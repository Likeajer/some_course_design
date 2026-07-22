#!/usr/bin/env python3
"""Poll an OSLab bridge task until a machine terminal state is reached."""

from __future__ import annotations

import argparse
import json
import subprocess
import time
from pathlib import Path
from typing import Any


FROM_LONG = Path("/srv/oslab/bridge/from_long")


def run_json(cmd: list[str]) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run(cmd, check=False, text=True, capture_output=True)
    try:
        data = json.loads(proc.stdout)
    except Exception:  # noqa: BLE001
        data = {"error": "invalid_json_output", "stdout": proc.stdout[:1000], "stderr": proc.stderr[:1000]}
    return proc.returncode, data


def find_result(task_or_prefix: str) -> Path | None:
    exact = FROM_LONG / f"{task_or_prefix}.result.json"
    if exact.exists():
        return exact
    matches = sorted(FROM_LONG.glob(f"{task_or_prefix}*.result.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    return matches[0] if matches else None


def terminal(status: str | None) -> bool:
    return status in {"READY", "BLOCKED", "DRAFT", "REWORK_REQUIRED", "LONG_PASS_NEEDS_ROOT_FINALIZE"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task_or_prefix")
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--interval", type=int, default=5)
    parser.add_argument("--finalize", action="store_true", help="Run oslab-root-finalize once a result file exists")
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()

    deadline = time.time() + args.timeout
    last: dict[str, Any] = {}
    finalized = False

    while True:
        result_path = find_result(args.task_or_prefix)
        if args.finalize and result_path and not finalized:
            task_id = result_path.name.removesuffix(".result.json")
            subprocess.run(["oslab-root-finalize", task_id, "--json"], check=False, text=True, capture_output=True)
            finalized = True

        _, status = run_json(["oslab-task-status", args.task_or_prefix, "--json"])
        last = status
        machine_status = status.get("machine_status")
        release_status = status.get("release_gate_status")
        if release_status in {"READY", "BLOCKED", "DRAFT"} or terminal(machine_status):
            break
        if time.time() >= deadline:
            last["machine_status"] = "TIMEOUT_WAITING"
            last["status_rule"] = "Do not claim READY after wait timeout."
            break
        time.sleep(args.interval)

    if args.as_json:
        print(json.dumps(last, ensure_ascii=False, indent=2))
    else:
        print(f"{last.get('task_id', args.task_or_prefix)}: {last.get('machine_status')}")
        print(f"long={last.get('long_status')} schema={last.get('schema_verdict')} gate={last.get('release_gate_status')}")
        if last.get("long_result_path"):
            print(last["long_result_path"])
    return 0 if last.get("release_gate_status") == "READY" or last.get("machine_status") == "READY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
