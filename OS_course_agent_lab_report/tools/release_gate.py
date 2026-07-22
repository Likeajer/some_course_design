#!/usr/bin/env python3
"""Machine release gate for OSLab tasks.

READY is allowed only when long result, schema/evidence, and root-side
deliverables are all present and clean.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


BRIDGE_FROM_LONG = Path("/srv/oslab/bridge/from_long")
DEPT_ROOT = Path("/root/dept_root")


def read_json(path: Path) -> dict[str, Any] | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


def file_info(path: Path) -> dict[str, Any]:
    exists = path.exists()
    stat = path.stat() if exists else None
    return {
        "path": str(path),
        "exists": exists,
        "size": stat.st_size if stat else None,
        "non_empty": bool(stat and stat.st_size > 0),
    }


def run_schema(result_path: Path) -> dict[str, Any]:
    cmd = ["oslab-bridge-schema", str(result_path), "--kind", "result", "--check-evidence", "--json"]
    try:
        proc = subprocess.run(cmd, check=False, text=True, capture_output=True, timeout=60)
    except Exception as exc:  # noqa: BLE001
        return {
            "verdict": "FAIL",
            "issue_count": 1,
            "issues": [{"code": "schema_tool_error", "severity": "P1", "message": str(exc)}],
            "returncode": 127,
        }
    try:
        data = json.loads(proc.stdout)
    except Exception:  # noqa: BLE001
        data = {
            "verdict": "FAIL",
            "issue_count": 1,
            "issues": [{"code": "schema_output_invalid", "severity": "P1", "message": proc.stdout[:500]}],
        }
    data["returncode"] = proc.returncode
    if proc.stderr:
        data["stderr"] = proc.stderr[:1000]
    return data


def default_paths(task_id: str) -> dict[str, Path]:
    return {
        "readme": DEPT_ROOT / "docs" / task_id / "README.md",
        "manifest": DEPT_ROOT / "docs" / task_id / "manifest.json",
        "analysis": DEPT_ROOT / "results" / "analysis" / task_id / "analysis_pack.md",
        "audit": DEPT_ROOT / "evidence" / "reports" / task_id / "audit_report.md",
        "agent_chain": DEPT_ROOT / "evidence" / "reports" / task_id / "agent_chain_status.json",
        "release_gate": DEPT_ROOT / "evidence" / "reports" / task_id / "release_gate.json",
        "long_result_copy": DEPT_ROOT / "evidence" / "reports" / task_id / "long_result.json",
        "schema_result": DEPT_ROOT / "evidence" / "reports" / task_id / "schema_result.json",
    }


def agent_chain_ok(path: Path) -> tuple[bool, str]:
    data = read_json(path)
    if not isinstance(data, dict):
        return False, "agent_chain_status_invalid_json"
    if data.get("schema_version") != "oslab.agent_chain.v1":
        return False, "agent_chain_status_bad_schema"
    if data.get("generated_by") == "oslab-root-finalize":
        return False, "agent_chain_status_auto_generated"

    required = {
        "postflight_guard": {"PASS", "READY"},
        "code_analyst": {"PASS", "READY", "COMPLETE"},
        "readme_writer": {"PASS", "READY", "COMPLETE"},
        "release_guard": {"PASS", "READY"},
    }
    stages = data.get("stages")
    if not isinstance(stages, dict):
        return False, "agent_chain_status_missing_stages"
    for name, allowed in required.items():
        stage = stages.get(name)
        if not isinstance(stage, dict):
            return False, f"agent_chain_missing_{name}"
        status = str(stage.get("status") or "").upper()
        if status not in allowed:
            return False, f"agent_chain_{name}_not_ready:{status or 'missing'}"
        artifact = stage.get("artifact")
        if artifact:
            artifact_path = Path(str(artifact))
            if not artifact_path.exists() or artifact_path.stat().st_size == 0:
                return False, f"agent_chain_{name}_artifact_missing"
    return True, "agent_chain_ready"


def decide(long_status: str | None, schema: dict[str, Any], deliverables: dict[str, dict[str, Any]]) -> tuple[str, list[str]]:
    issues: list[str] = []
    schema_verdict = schema.get("verdict")
    if long_status != "PASS":
        issues.append(f"long_status_not_pass:{long_status}")
    if schema_verdict == "FAIL":
        issues.append("schema_fail")
    elif schema_verdict == "WARN":
        issues.append("schema_warn")
    elif schema_verdict != "PASS":
        issues.append(f"schema_unknown:{schema_verdict}")

    for name, info in deliverables.items():
        if name == "release_gate":
            continue
        if not info["exists"]:
            issues.append(f"missing_{name}")
        elif not info["non_empty"]:
            issues.append(f"empty_{name}")

    agent_info = deliverables.get("agent_chain")
    if agent_info and agent_info["exists"] and agent_info["non_empty"]:
        ok, reason = agent_chain_ok(Path(str(agent_info["path"])))
        if not ok:
            issues.append(reason)

    if any(item.startswith("long_status_not_pass") or item == "schema_fail" for item in issues):
        return "BLOCKED", issues
    if issues:
        return "DRAFT", issues
    return "READY", issues


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task_id")
    parser.add_argument("--result", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()

    task_id = args.task_id
    result_path = args.result or BRIDGE_FROM_LONG / f"{task_id}.result.json"
    result = read_json(result_path) or {}
    schema = run_schema(result_path) if result_path.exists() else {
        "verdict": "FAIL",
        "issue_count": 1,
        "issues": [{"code": "missing_result", "severity": "P1", "message": f"Missing {result_path}"}],
        "returncode": 1,
    }
    paths = default_paths(task_id)
    deliverables = {name: file_info(path) for name, path in paths.items()}
    final_status, blocking_issues = decide(result.get("status"), schema, deliverables)

    out = {
        "schema_version": "oslab.release_gate.v1",
        "task_id": task_id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "final_status": final_status,
        "long_status": result.get("status"),
        "long_result_path": str(result_path),
        "schema_verdict": schema.get("verdict"),
        "schema_issue_count": schema.get("issue_count"),
        "schema_result": schema,
        "deliverables": deliverables,
        "blocking_issues": blocking_issues,
        "ready_rule": "READY requires long PASS, schema PASS, non-empty root deliverables, and agent_chain_status proving postflight_guard/code_analyst/readme_writer/release_guard completed.",
    }

    output = args.output or paths["release_gate"]
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.as_json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print(output)
    return 0 if final_status == "READY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
