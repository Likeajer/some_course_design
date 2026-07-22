#!/usr/bin/env python3
"""Create or update a standard OSLab bridge trace manifest."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


STAGES = [
    "prompt",
    "preflight_guard",
    "long_execute",
    "long_result",
    "postflight_guard",
    "code_analyst",
    "readme_writer",
    "release_gate",
]


def read_json(path: Path) -> dict[str, Any] | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


def file_ref(path: Path) -> dict[str, Any]:
    exists = path.exists()
    stat = path.stat() if exists else None
    return {
        "path": str(path),
        "exists": exists,
        "size": stat.st_size if stat else None,
        "mtime": datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat() if stat else None,
    }


def detect_stage_files(trace_dir: Path) -> dict[str, dict[str, Any]]:
    mapping = {
        "prompt": ["00_root_manager_prompt.md"],
        "preflight_guard": ["02_guard_preflight.conclusion.md", "02_guard_preflight.conclusion.txt"],
        "long_execute": ["03_execute_delivered.json"],
        "long_result": ["03_long_result.json"],
        "postflight_guard": [
            "05_guard_postflight.out.md",
            "05_guard_postflight.conclusion.md",
            "08_guard_postflight.out.md",
            "08_guard_postflight.conclusion.md",
        ],
        "code_analyst": ["06_code_analyst.out.md", "09_code_analyst.out.md"],
        "readme_writer": ["07_readme_writer.out.md", "10_readme_writer.out.md"],
        "release_gate": ["08_manager_final.out.json", "11_manager_final.out.json"],
    }
    stages: dict[str, dict[str, Any]] = {}
    for stage in STAGES:
        refs = [file_ref(trace_dir / name) for name in mapping.get(stage, [])]
        stages[stage] = {
            "status": "PRESENT" if any(ref["exists"] for ref in refs) else "MISSING",
            "files": refs,
        }
    return stages


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trace-dir", required=True, type=Path)
    parser.add_argument("--task-id", required=True)
    parser.add_argument("--mode", default="unknown")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    trace_dir = args.trace_dir
    output = args.output or trace_dir / "manifest.json"
    long_result = read_json(trace_dir / "03_long_result.json") or {}
    final = read_json(trace_dir / "08_manager_final.out.json") or read_json(trace_dir / "11_manager_final.out.json") or {}

    manifest: dict[str, Any] = {
        "schema_version": "oslab.trace.v1",
        "task_id": args.task_id,
        "mode": args.mode,
        "trace_dir": str(trace_dir),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "stages": detect_stage_files(trace_dir),
        "long_result": {
            "status": long_result.get("status"),
            "stage": long_result.get("stage"),
            "schema_version": long_result.get("schema_version"),
            "evidence_count": len(long_result.get("evidence_paths", []) or []),
            "command_count": len(long_result.get("commands", []) or []),
        },
        "final": {
            "final_status": final.get("final_status"),
            "guard_final_gate": final.get("guard_final_gate"),
            "blocking_issue_count": len(final.get("blocking_issues", []) or []),
        },
    }
    output.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
