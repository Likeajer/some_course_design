#!/usr/bin/env python3
"""Generate root-side OSLab deliverables from a long result, then run release gate."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


BRIDGE_FROM_LONG = Path("/srv/oslab/bridge/from_long")
DEPT_ROOT = Path("/root/dept_root")


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def run_schema(result_path: Path) -> dict[str, Any]:
    proc = subprocess.run(
        ["oslab-bridge-schema", str(result_path), "--kind", "result", "--check-evidence", "--json"],
        text=True,
        capture_output=True,
        check=False,
        timeout=60,
    )
    try:
        data = json.loads(proc.stdout)
    except Exception:  # noqa: BLE001
        data = {"verdict": "FAIL", "issue_count": 1, "issues": [{"code": "bad_schema_output", "severity": "P1", "message": proc.stdout[:500]}]}
    data["returncode"] = proc.returncode
    if proc.stderr:
        data["stderr"] = proc.stderr[:1000]
    return data


def paths(task_id: str) -> dict[str, Path]:
    return {
        "docs_dir": DEPT_ROOT / "docs" / task_id,
        "analysis_dir": DEPT_ROOT / "results" / "analysis" / task_id,
        "audit_dir": DEPT_ROOT / "evidence" / "reports" / task_id,
    }


def rel_list(items: list[Any]) -> str:
    if not items:
        return "- None\n"
    return "".join(f"- `{item}`\n" for item in items)


def command_table(commands: list[dict[str, Any]]) -> str:
    if not commands:
        return "| Command | Exit | Summary | Log |\n|---|---:|---|---|\n"
    rows = ["| Command | Exit | Summary | Log |", "|---|---:|---|---|"]
    for cmd in commands:
        rows.append(
            f"| `{str(cmd.get('cmd', '')).replace('|', '/')}` | {cmd.get('exit_code')} | "
            f"{cmd.get('summary', '')} | `{cmd.get('log_ref', '')}` |"
        )
    return "\n".join(rows) + "\n"


def write_readme(path: Path, result: dict[str, Any], schema: dict[str, Any]) -> None:
    task_id = result.get("task_id", "unknown")
    text = f"""# {task_id} README

## Status

- Long status: `{result.get('status')}`
- Schema verdict: `{schema.get('verdict')}`
- Summary: {result.get('summary', '')}

## Commands

{command_table(result.get('commands', []) or [])}

## Runtime Notes

{rel_list((result.get('runtime') or {}).get('notes', []) or [])}

## Evidence

{rel_list(result.get('evidence_paths', []) or [])}

## Known Risks

{rel_list(result.get('known_risks', []) or [])}

## Suggestions

{rel_list(result.get('suggestions', []) or [])}
"""
    path.write_text(text, encoding="utf-8")


def write_analysis(path: Path, result: dict[str, Any], schema: dict[str, Any]) -> None:
    text = f"""# Analysis Pack - {result.get('task_id')}

## Verdict Inputs

- Long status: `{result.get('status')}`
- Schema verdict: `{schema.get('verdict')}`
- Schema issues: `{schema.get('issue_count')}`

## Implementation Summary

{result.get('summary', '')}

## Build

```json
{json.dumps(result.get('build', {}), ensure_ascii=False, indent=2)}
```

## Tests

```json
{json.dumps(result.get('tests', {}), ensure_ascii=False, indent=2)}
```

## Evidence Index

{rel_list(result.get('evidence_paths', []) or [])}
"""
    path.write_text(text, encoding="utf-8")


def write_audit(path: Path, result: dict[str, Any], schema: dict[str, Any]) -> None:
    gate = "PASS" if result.get("status") == "PASS" and schema.get("verdict") == "PASS" else "CONDITIONAL_PASS" if schema.get("verdict") == "WARN" else "REJECT"
    text = f"""# Audit Report - {result.get('task_id')}

## Gate

- postflight_gate: `{gate}`
- long_status: `{result.get('status')}`
- schema_verdict: `{schema.get('verdict')}`
- schema_issue_count: `{schema.get('issue_count')}`

## Schema Issues

```json
{json.dumps(schema.get('issues', []), ensure_ascii=False, indent=2)}
```

## Checks

- Result JSON exists: yes
- Evidence paths count: {len(result.get('evidence_paths', []) or [])}
- Command count: {len(result.get('commands', []) or [])}
- Build status: `{(result.get('build') or {}).get('status')}`
- Tests status: `{(result.get('tests') or {}).get('status')}`
"""
    path.write_text(text, encoding="utf-8")


def write_agent_chain_placeholder(path: Path, task_id: str) -> None:
    if path.exists() and path.stat().st_size > 0:
        return
    data = {
        "schema_version": "oslab.agent_chain.v1",
        "task_id": task_id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "generated_by": "oslab-root-finalize",
        "status": "DRAFT",
        "note": "Placeholder only. This does not prove code_analyst/readme_writer/release_guard sessions ran.",
        "stages": {
            "postflight_guard": {"status": "MISSING", "artifact": ""},
            "code_analyst": {"status": "MISSING", "artifact": ""},
            "readme_writer": {"status": "MISSING", "artifact": ""},
            "release_guard": {"status": "MISSING", "artifact": ""},
        },
    }
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task_id")
    parser.add_argument("--result", type=Path)
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()

    task_id = args.task_id
    result_path = args.result or BRIDGE_FROM_LONG / f"{task_id}.result.json"
    result = read_json(result_path)
    schema = run_schema(result_path)
    p = paths(task_id)
    for directory in p.values():
        directory.mkdir(parents=True, exist_ok=True)

    long_copy = p["audit_dir"] / "long_result.json"
    schema_path = p["audit_dir"] / "schema_result.json"
    shutil.copy2(result_path, long_copy)
    schema_path.write_text(json.dumps(schema, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    readme_path = p["docs_dir"] / "README.md"
    analysis_path = p["analysis_dir"] / "analysis_pack.md"
    audit_path = p["audit_dir"] / "audit_report.md"
    manifest_path = p["docs_dir"] / "manifest.json"
    agent_chain_path = p["audit_dir"] / "agent_chain_status.json"
    write_readme(readme_path, result, schema)
    write_analysis(analysis_path, result, schema)
    write_audit(audit_path, result, schema)
    write_agent_chain_placeholder(agent_chain_path, task_id)

    manifest = {
        "schema_version": "oslab.root_manifest.v1",
        "task_id": task_id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "long_result_path": str(result_path),
        "readme_path": str(readme_path),
        "analysis_path": str(analysis_path),
        "audit_path": str(audit_path),
        "agent_chain_status_path": str(agent_chain_path),
        "schema_result_path": str(schema_path),
        "long_result_copy": str(long_copy),
        "schema_verdict": schema.get("verdict"),
        "long_status": result.get("status"),
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    release_path = p["audit_dir"] / "release_gate.json"
    gate_proc = subprocess.run(
        ["oslab-release-gate", task_id, "--result", str(result_path), "--output", str(release_path), "--json"],
        text=True,
        capture_output=True,
        check=False,
    )
    try:
        gate = json.loads(gate_proc.stdout)
    except Exception:  # noqa: BLE001
        gate = {"final_status": "BLOCKED", "blocking_issues": ["release_gate_output_invalid"], "raw": gate_proc.stdout}

    out = {
        "task_id": task_id,
        "final_status": gate.get("final_status"),
        "release_gate_path": str(release_path),
        "manifest_path": str(manifest_path),
        "readme_path": str(readme_path),
        "analysis_path": str(analysis_path),
        "audit_path": str(audit_path),
        "agent_chain_status_path": str(agent_chain_path),
        "long_result_path": str(result_path),
        "schema_result_path": str(schema_path),
        "blocking_issues": gate.get("blocking_issues", []),
    }
    if args.as_json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["final_status"] == "READY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
