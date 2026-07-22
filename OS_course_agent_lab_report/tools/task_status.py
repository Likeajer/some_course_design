#!/usr/bin/env python3
"""Report machine status for an OSLab task without inventing progress."""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path
from typing import Any

try:
    import pwd
except ImportError:  # pragma: no cover - Windows local validation only.
    pwd = None  # type: ignore[assignment]


BRIDGE = Path("/srv/oslab/bridge")
FROM_LONG = BRIDGE / "from_long"
TO_LONG = BRIDGE / "to_long"
ARCHIVE = BRIDGE / "archive"
DEPT_ROOT = Path("/root/dept_root")


def read_json(path: Path) -> dict[str, Any] | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


def file_owner(path: Path | None) -> str | None:
    if not path or not path.exists():
        return None
    try:
        if pwd is None:
            return None
        return pwd.getpwuid(path.stat().st_uid).pw_name
    except Exception:  # noqa: BLE001
        return None


def result_source_valid(path: Path | None, result: dict[str, Any] | None) -> bool:
    if not path or not path.exists() or result is None:
        return False
    owner = file_owner(path)
    return owner == "long" and result.get("from_department") == "long" and result.get("to_department") == "root"


def newest(paths: list[Path]) -> Path | None:
    existing = [p for p in paths if p.exists()]
    if not existing:
        return None
    return max(existing, key=lambda p: p.stat().st_mtime)


def find_task(task_or_prefix: str) -> tuple[str, Path | None]:
    exact = FROM_LONG / f"{task_or_prefix}.result.json"
    if exact.exists():
        return task_or_prefix, exact
    matches = sorted(FROM_LONG.glob(f"{task_or_prefix}*.result.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    if matches:
        data = read_json(matches[0]) or {}
        return str(data.get("task_id") or matches[0].name.removesuffix(".result.json")), matches[0]
    return task_or_prefix, None


def run_schema(path: Path | None) -> dict[str, Any] | None:
    if not path or not path.exists():
        return None
    cmd = ["oslab-bridge-schema", str(path), "--kind", "result", "--check-evidence", "--json"]
    try:
        proc = subprocess.run(cmd, check=False, text=True, capture_output=True, timeout=60)
        data = json.loads(proc.stdout)
        data["returncode"] = proc.returncode
        return data
    except Exception as exc:  # noqa: BLE001
        return {"verdict": "FAIL", "issue_count": 1, "issues": [{"code": "schema_tool_error", "message": str(exc)}]}


def gate_path(task_id: str) -> Path:
    return DEPT_ROOT / "evidence" / "reports" / task_id / "release_gate.json"


def queued_paths(task_id: str) -> list[str]:
    return [str(p) for p in sorted(TO_LONG.glob(f"{task_id}*.json"))]


def archive_paths(task_id: str) -> list[str]:
    return [str(p) for p in sorted(ARCHIVE.glob(f"*{task_id}*.json"), key=lambda item: item.stat().st_mtime, reverse=True)[:5]]


def decide_machine_status(
    long_status: str | None,
    schema: dict[str, Any] | None,
    gate: dict[str, Any] | None,
    source_valid: bool,
) -> str:
    if long_status and not source_valid:
        return "INVALID_BRIDGE_SOURCE"
    if gate and gate.get("final_status"):
        return str(gate["final_status"])
    if long_status in {None, ""}:
        return "WAITING"
    if long_status != "PASS":
        return "BLOCKED"
    verdict = (schema or {}).get("verdict")
    if verdict == "PASS":
        return "LONG_PASS_NEEDS_ROOT_FINALIZE"
    if verdict == "WARN":
        return "DRAFT"
    if verdict == "FAIL":
        return "BLOCKED"
    return "DRAFT"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task_or_prefix", help="Exact task_id or prefix such as LAB6-T2")
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()

    task_id, result_path = find_task(args.task_or_prefix)
    result = read_json(result_path) if result_path else None
    schema = run_schema(result_path)
    gate = read_json(gate_path(task_id))
    long_status = result.get("status") if result else None
    owner = file_owner(result_path)
    source_valid = result_source_valid(result_path, result)
    out = {
        "task_id": task_id,
        "machine_status": decide_machine_status(long_status, schema, gate, source_valid),
        "long_status": long_status,
        "long_summary": result.get("summary") if result else None,
        "failure_code": result.get("failure_code") if result else None,
        "long_result_path": str(result_path) if result_path else None,
        "long_result_owner": owner,
        "long_result_source_valid": source_valid,
        "schema_verdict": schema.get("verdict") if schema else None,
        "schema_issue_count": schema.get("issue_count") if schema else None,
        "schema_issues": schema.get("issues", []) if schema else [],
        "release_gate_path": str(gate_path(task_id)) if gate_path(task_id).exists() else None,
        "release_gate_status": gate.get("final_status") if gate else None,
        "queued_paths": queued_paths(task_id),
        "archive_paths": archive_paths(task_id),
        "status_rule": "Only release_gate_status=READY may be reported to the user as READY. from_long results must be owned by long and declare long -> root.",
    }
    if args.as_json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print(f"{out['task_id']}: {out['machine_status']}")
        print(f"long={long_status} schema={out['schema_verdict']} gate={out['release_gate_status']}")
        if out["long_summary"]:
            print(out["long_summary"])
    return 0 if out["machine_status"] == "READY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
