#!/usr/bin/env python3
"""Deterministic QEMU runner for rCore OS lab validation.

Runs qemu-system-riscv64 with a hard timeout, feeds optional stdin lines,
captures a log, kills the whole process group, and emits machine-readable JSON.
"""
import argparse
import json
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path
from datetime import datetime, timezone

ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def now_iso():
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def sha256_file(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def strip_ansi(s):
    return ANSI_RE.sub("", s)


def read_input(args):
    if args.input_file:
        return Path(args.input_file).read_text(encoding="utf-8")
    if args.input:
        return args.input
    return ""


def build_qemu_cmd(args, root):
    bios = root / args.bios
    os_bin = root / args.os_bin
    fs_img = root / args.fs_img
    cmd = [
        args.qemu_bin,
        "-machine", args.machine,
        "-bios", str(bios),
        "-nographic",
        "-device", f"loader,file={os_bin},addr={args.load_addr}",
    ]
    if args.with_fs:
        cmd += [
            "-drive", f"file={fs_img},if=none,format=raw,id=x0",
            "-device", "virtio-blk-device,drive=x0",
        ]
    if args.extra_qemu_arg:
        for item in args.extra_qemu_arg:
            cmd += item.split()
    return cmd


def kill_process_group(proc):
    if proc.poll() is not None:
        return
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    try:
        proc.wait(timeout=3)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.wait(timeout=3)


def main():
    p = argparse.ArgumentParser(description="Run rCore QEMU with hard timeout and marker checks")
    p.add_argument("--root", required=True, help="rCore-Tutorial-v3 root directory")
    p.add_argument("--log", required=True, help="Path to write QEMU combined stdout/stderr log")
    p.add_argument("--json-out", required=True, help="Path to write result JSON")
    p.add_argument("--timeout", type=int, default=90, help="Hard timeout seconds")
    p.add_argument("--input", default="", help="Text to feed to QEMU stdin")
    p.add_argument("--input-file", help="File containing stdin text")
    p.add_argument("--marker", action="append", default=[], help="Required marker substring; repeatable")
    p.add_argument("--forbid", action="append", default=["panic", "(?<!non-)fatal", "assert", "kernel trap fatal"], help="Forbidden regex/string; repeatable. Empty values are ignored.")
    p.add_argument("--qemu-bin", default="qemu-system-riscv64")
    p.add_argument("--machine", default="virt")
    p.add_argument("--bios", default="bootloader/rustsbi-qemu.bin")
    p.add_argument("--os-bin", default="os/target/riscv64gc-unknown-none-elf/release/os.bin")
    p.add_argument("--fs-img", default="user/target/riscv64gc-unknown-none-elf/release/fs.img")
    p.add_argument("--load-addr", default="0x80200000")
    p.add_argument("--with-fs", action="store_true", default=True)
    p.add_argument("--no-fs", action="store_false", dest="with_fs")
    p.add_argument("--extra-qemu-arg", action="append", default=[])
    p.add_argument("--tail-lines", type=int, default=120)
    args = p.parse_args()

    root = Path(args.root).resolve()
    log_path = Path(args.log).resolve()
    json_path = Path(args.json_out).resolve()
    log_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.parent.mkdir(parents=True, exist_ok=True)

    cmd = build_qemu_cmd(args, root)
    stdin_text = read_input(args)
    started = time.time()
    timed_out = False
    exit_code = None
    output = ""

    preflight = []
    for label, rel in [("root", "."), ("bios", args.bios), ("os_bin", args.os_bin)]:
        path = root / rel
        preflight.append({"label": label, "path": str(path), "exists": path.exists()})
    if args.with_fs:
        path = root / args.fs_img
        preflight.append({"label": "fs_img", "path": str(path), "exists": path.exists()})

    missing = [x for x in preflight if not x["exists"]]
    if missing:
        result = {
            "schema_version": "oslab.qemu_runner.v1",
            "status": "FAIL",
            "summary": "Missing required QEMU input files",
            "started_at": now_iso(),
            "duration_s": 0,
            "timeout_s": args.timeout,
            "timed_out": False,
            "exit_code": None,
            "command": cmd,
            "root": str(root),
            "log_path": str(log_path),
            "preflight": preflight,
            "markers": [],
            "forbidden_matches": [],
        }
        json_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(result, ensure_ascii=False))
        return 2

    with subprocess.Popen(
        cmd,
        cwd=str(root),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
        start_new_session=True,
        bufsize=1,
    ) as proc:
        try:
            output, _ = proc.communicate(input=stdin_text, timeout=args.timeout)
            exit_code = proc.returncode
        except subprocess.TimeoutExpired:
            timed_out = True
            kill_process_group(proc)
            try:
                remaining, _ = proc.communicate(timeout=2)
            except Exception:
                remaining = ""
            output = (output or "") + (remaining or "")
            exit_code = proc.returncode

    duration = round(time.time() - started, 3)
    clean = strip_ansi(output or "")
    log_path.write_text(output or "", encoding="utf-8", errors="replace")
    clean_log_path = log_path.with_suffix(log_path.suffix + ".clean")
    clean_log_path.write_text(clean, encoding="utf-8", errors="replace")

    marker_results = []
    for marker in args.marker:
        marker_results.append({"marker": marker, "present": marker in clean, "count": clean.count(marker)})

    forbidden_matches = []
    for pat in args.forbid:
        if not str(pat).strip():
            continue
        rx = re.compile(pat, re.IGNORECASE)
        matches = rx.findall(clean)
        if matches:
            forbidden_matches.append({"pattern": pat, "count": len(matches)})

    missing_markers = [m["marker"] for m in marker_results if not m["present"]]
    status = "PASS"
    if forbidden_matches:
        status = "FAIL"
    elif missing_markers:
        status = "PARTIAL"
    elif timed_out:
        # Timeout is acceptable only when all required markers appeared and no forbidden strings matched.
        status = "PASS"

    os_bin = root / args.os_bin
    artifact_hashes = {}
    if os_bin.exists():
        artifact_hashes["os_bin_sha256"] = sha256_file(os_bin)
        artifact_hashes["os_bin_mtime"] = datetime.fromtimestamp(os_bin.stat().st_mtime).isoformat()

    lines = clean.splitlines()
    tail = lines[-args.tail_lines:]
    result = {
        "schema_version": "oslab.qemu_runner.v1",
        "status": status,
        "summary": f"QEMU completed: status={status}, timed_out={timed_out}, missing_markers={len(missing_markers)}, forbidden={len(forbidden_matches)}",
        "started_at": now_iso(),
        "duration_s": duration,
        "timeout_s": args.timeout,
        "timed_out": timed_out,
        "exit_code": exit_code,
        "command": cmd,
        "stdin_len": len(stdin_text),
        "root": str(root),
        "log_path": str(log_path),
        "clean_log_path": str(clean_log_path),
        "json_path": str(json_path),
        "preflight": preflight,
        "artifact_hashes": artifact_hashes,
        "markers": marker_results,
        "missing_markers": missing_markers,
        "forbidden_matches": forbidden_matches,
        "tail": tail,
    }
    json_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False))
    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
