#!/usr/bin/env python3
"""Validate OSLab bridge JSON envelopes and execution evidence."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

try:
    import pwd
except ImportError:  # pragma: no cover - Windows local validation only.
    pwd = None  # type: ignore[assignment]


EXECUTE_REQUIRED = ["task_id", "from_department", "to_department", "goal"]
REWORK_REQUIRED = ["task_id", "from_department", "to_department", "stage", "blocking_issues"]
RESULT_REQUIRED = [
    "schema_version",
    "task_id",
    "stage",
    "from_department",
    "to_department",
    "status",
    "summary",
    "changed_files",
    "commands",
    "build",
    "tests",
    "runtime",
    "evidence_paths",
    "known_risks",
    "suggestions",
    "next_actions",
]
VALID_STATUSES = {"PASS", "FAIL", "BLOCKED", "PARTIAL"}
VALID_STAGE_BY_KIND = {
    "execute": {"execute", "guard_rework"},
    "result": {"execute_result"},
}
ERROR_MARKERS = [
    "HTTP 401",
    "authentication_error",
    "invalid api key",
    "permission denied",
    "rate limit",
    "ECONNREFUSED",
    "EADDRINUSE",
    "schema validation failed",
    "compile failed",
    "test failed",
]
UNSAFE_EXECUTE_PATTERNS = [
    (
        r"pkill\s+[^;\n]*-f\s+['\"]?qemu-system",
        "Use oslab-safe-kill-qemu or pgrep -f '[q]emu-system-riscv64' | xargs kill; raw pkill -f can kill its own tool shell.",
    ),
]


def issue(code: str, severity: str, message: str) -> dict[str, str]:
    return {"code": code, "severity": severity, "message": message}


def load_json(path: Path) -> tuple[dict[str, Any] | None, list[dict[str, str]]]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        return None, [issue("invalid_json", "P1", f"Invalid JSON: {exc}")]
    if not isinstance(data, dict):
        return None, [issue("json_not_object", "P1", "Top-level JSON must be an object")]
    return data, []


def is_nonempty_string(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def validate_execute(data: dict[str, Any]) -> list[dict[str, str]]:
    issues: list[dict[str, str]] = []
    stage = data.get("stage", "execute")
    required = REWORK_REQUIRED if stage == "guard_rework" else EXECUTE_REQUIRED
    for key in required:
        if not is_nonempty_string(data.get(key)):
            if key == "blocking_issues" and isinstance(data.get(key), list) and data.get(key):
                continue
            issues.append(issue(f"missing_{key}", "P1", f"Missing or empty required field: {key}"))
    if data.get("to_department") != "long":
        issues.append(issue("wrong_to_department", "P1", "execute JSON must target to_department=long"))
    if data.get("from_department") != "root":
        issues.append(issue("wrong_from_department", "P2", "execute JSON should come from from_department=root"))
    if stage not in VALID_STAGE_BY_KIND["execute"]:
        issues.append(issue("wrong_stage", "P2", f"Unexpected execute stage: {stage!r}"))
    if stage == "guard_rework":
        if not isinstance(data.get("blocking_issues"), list) or not data.get("blocking_issues"):
            issues.append(issue("bad_blocking_issues", "P1", "guard_rework requires non-empty blocking_issues array"))
        if "recommendations" in data and not isinstance(data["recommendations"], list):
            issues.append(issue("bad_recommendations", "P2", "recommendations must be an array when present"))
        if "original_task" not in data and "payload" not in data:
            issues.append(issue("missing_original_task", "P2", "guard_rework should include original_task or payload for actionable rework"))
        if "original_task" in data and not isinstance(data["original_task"], dict):
            issues.append(issue("bad_original_task", "P2", "original_task must be an object when present"))
    for key in ["allowed_ops", "forbidden_ops", "acceptance", "evidence_required"]:
        if key in data and not isinstance(data[key], list):
            issues.append(issue(f"bad_{key}", "P2", f"{key} must be an array when present"))
    text = json.dumps(data, ensure_ascii=False)
    for pattern, message in UNSAFE_EXECUTE_PATTERNS:
        if re.search(pattern, text, re.I):
            issues.append(issue("unsafe_self_matching_kill", "P1", message))
    return issues


def validate_result(data: dict[str, Any], check_evidence: bool) -> list[dict[str, str]]:
    issues: list[dict[str, str]] = []
    for key in RESULT_REQUIRED:
        if key not in data:
            issues.append(issue(f"missing_{key}", "P1", f"Missing required result field: {key}"))
    if data.get("stage") not in VALID_STAGE_BY_KIND["result"]:
        issues.append(issue("wrong_stage", "P1", "result JSON must use stage=execute_result"))
    if data.get("from_department") != "long":
        issues.append(issue("wrong_from_department", "P1", "result JSON must come from from_department=long"))
    if data.get("to_department") != "root":
        issues.append(issue("wrong_to_department", "P1", "result JSON must target to_department=root"))
    if data.get("status") not in VALID_STATUSES:
        issues.append(issue("bad_status", "P1", f"status must be one of {sorted(VALID_STATUSES)}"))

    list_fields = ["changed_files", "commands", "evidence_paths", "known_risks", "suggestions", "next_actions"]
    for key in list_fields:
        if key in data and not isinstance(data[key], list):
            issues.append(issue(f"bad_{key}", "P1", f"{key} must be an array"))
    for key in ["build", "tests", "runtime"]:
        if key in data and not isinstance(data[key], dict):
            issues.append(issue(f"bad_{key}", "P1", f"{key} must be an object"))

    for idx, command in enumerate(data.get("commands", [])):
        if not isinstance(command, dict):
            issues.append(issue("bad_command", "P1", f"commands[{idx}] must be an object"))
            continue
        cmd_text = command.get("cmd")
        if not is_nonempty_string(cmd_text):
            issues.append(issue("bad_command_cmd", "P2", f"commands[{idx}].cmd missing"))
        elif looks_like_ambiguous_compile_pipe(str(cmd_text)):
            issues.append(issue(
                "ambiguous_compile_exit_code",
                "P2",
                f"commands[{idx}].cmd may record tee exit code instead of compiler exit code; use pipefail or PIPESTATUS",
            ))
        if not isinstance(command.get("exit_code"), int):
            issues.append(issue("bad_command_exit", "P2", f"commands[{idx}].exit_code must be integer"))

    status = data.get("status")
    if status == "PASS":
        if not data.get("commands"):
            issues.append(issue("pass_without_commands", "P1", "PASS result must include command evidence"))
        if not data.get("evidence_paths"):
            issues.append(issue("pass_without_evidence", "P1", "PASS result must include evidence_paths"))
    elif status in {"FAIL", "BLOCKED", "PARTIAL"}:
        summary = str(data.get("summary") or "")
        if "AGENT_RUNTIME_FAILURE" in summary:
            issues.append(issue(
                "agent_runtime_failure",
                "P2",
                "Long agent/runtime failed before usable structured execution evidence; root manager must report BLOCKED or dispatch guarded rework, not local READY.",
            ))
        if "No response text in agent output" in summary:
            issues.append(issue(
                "agent_empty_payload",
                "P2",
                "OpenClaw returned no payload text; this is a bridge/agent response failure that requires rework.",
            ))
        if "timed out" in summary.lower() or "timeout" in summary.lower():
            issues.append(issue(
                "agent_timeout",
                "P2",
                "Long execution timed out; root manager must not replace it with local execution.",
            ))

    text = json.dumps(data, ensure_ascii=False)
    for marker in ERROR_MARKERS:
        if marker.lower() in text.lower() and status == "PASS":
            issues.append(issue("pass_with_error_marker", "P1", f"PASS result contains error marker: {marker}"))

    if check_evidence:
        issues.extend(validate_evidence_paths(data))
    return issues


def validate_result_source(path: Path) -> list[dict[str, str]]:
    """Bridge result files must be produced by the long-side worker."""
    issues: list[dict[str, str]] = []
    try:
        resolved = path.resolve()
        if "/srv/oslab/bridge/from_long/" not in str(resolved):
            return issues
        if pwd is None:
            return issues
        owner = pwd.getpwuid(resolved.stat().st_uid).pw_name
    except Exception as exc:  # noqa: BLE001
        return [issue("source_owner_check_failed", "P2", f"Could not check result file owner: {exc}")]
    if owner != "long":
        issues.append(issue(
            "wrong_file_owner",
            "P1",
            f"Bridge result files in from_long must be owned by long, got owner={owner}",
        ))
    return issues


def validate_evidence_paths(data: dict[str, Any]) -> list[dict[str, str]]:
    issues: list[dict[str, str]] = []
    evidence_paths = [p for p in data.get("evidence_paths", []) if isinstance(p, str)]
    for idx, raw_path in enumerate(data.get("evidence_paths", [])):
        if not isinstance(raw_path, str) or not raw_path.strip():
            issues.append(issue("bad_evidence_path", "P2", f"evidence_paths[{idx}] must be non-empty string"))
            continue
        path = Path(os.path.expanduser(raw_path))
        if not path.exists():
            issues.append(issue("missing_evidence_path", "P1", f"Evidence path does not exist: {raw_path}"))
        elif path.is_file() and path.stat().st_size == 0:
            issues.append(issue("empty_evidence_file", "P2", f"Evidence file is empty: {raw_path}"))
    for section in ["build", "tests"]:
        value = data.get(section, {})
        if not isinstance(value, dict):
            continue
        log_ref = value.get("log_ref")
        section_status = value.get("status")
        if section_status == "PASS" and is_nonempty_string(log_ref):
            path = resolve_evidence_path(str(log_ref), evidence_paths)
            if not path.exists():
                issues.append(issue(f"missing_{section}_log", "P1", f"{section}.log_ref does not exist: {log_ref}"))
            elif path.is_file() and path.stat().st_size == 0:
                issues.append(issue(f"empty_{section}_log", "P2", f"{section}.log_ref is empty: {log_ref}"))
            elif section == "build" and not build_log_has_success_marker(path):
                issues.append(issue(
                    "missing_build_success_marker",
                    "P2",
                    f"build.log_ref should contain COMPILE_SUCCESS for successful builds: {log_ref}",
                ))
        elif section_status == "PASS":
            issues.append(issue(f"missing_{section}_log_ref", "P1", f"{section}.status=PASS requires log_ref"))
    return issues


def looks_like_ambiguous_compile_pipe(cmd: str) -> bool:
    lowered = cmd.lower()
    if "gcc" not in lowered and "clang" not in lowered and "make" not in lowered:
        return False
    if "| tee" not in lowered or "echo exit_code=$?" not in lowered:
        return False
    return "pipefail" not in lowered and "pipestatus" not in lowered


def build_log_has_success_marker(path: Path) -> bool:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        return False
    return "COMPILE_SUCCESS" in text


def resolve_evidence_path(raw_path: str, evidence_paths: list[str]) -> Path:
    path = Path(os.path.expanduser(raw_path))
    if path.is_absolute() or path.exists():
        return path
    for candidate in evidence_paths:
        candidate_path = Path(os.path.expanduser(candidate))
        if candidate_path.name == path.name or str(candidate_path).endswith(raw_path):
            return candidate_path
    return path


def verdict(issues: list[dict[str, str]]) -> str:
    if any(item["severity"] == "P1" for item in issues):
        return "FAIL"
    if issues:
        return "WARN"
    return "PASS"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--kind", choices=["execute", "result"], required=True)
    parser.add_argument("--check-evidence", action="store_true")
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()

    data, issues = load_json(args.path)
    if data is not None:
        if args.kind == "execute":
            issues.extend(validate_execute(data))
        else:
            issues.extend(validate_result_source(args.path))
            issues.extend(validate_result(data, args.check_evidence))

    out = {
        "path": str(args.path),
        "kind": args.kind,
        "verdict": verdict(issues),
        "issue_count": len(issues),
        "issues": issues,
    }
    if args.as_json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print(f"{out['verdict']}: {args.path} ({len(issues)} issues)")
        for item in issues:
            print(f"- {item['severity']} {item['code']}: {item['message']}")
    return 0 if out["verdict"] in {"PASS", "WARN"} else 1


if __name__ == "__main__":
    sys.exit(main())
