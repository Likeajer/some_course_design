---
name: oslab-qemu-runner
description: Deterministic rCore/QEMU validation for OS lab tasks. Use when OpenClaw or Codex needs to run rCore kernel/user experiments, capture QEMU logs, enforce hard timeouts, check runtime markers, avoid hand-written QEMU commands, or diagnose QEMU hangs in OS course labs.
---

# OSLab QEMU Runner

Use this skill for rCore/QEMU validation in OS lab tasks. Do not improvise QEMU shell pipelines when this skill applies.

## Rules

- Call `oslab-qemu-runner` instead of writing ad-hoc `qemu-system-riscv64` commands.
- Treat `strings os.bin` as build-artifact evidence only, never runtime evidence.
- Judge runtime success only from the runner JSON and captured QEMU log.
- Use hard timeouts: 60-120s for normal user/kernel tests, up to 180s only with a stated reason.
- If required markers are missing, return `PARTIAL` or `BLOCKED`; do not claim `PASS`.
- If QEMU times out but all required markers appeared and no forbidden markers appeared, timeout may still be acceptable.
- Do not run concurrent QEMU instances for the same workspace. Kill stale QEMU before rerun if necessary.

## Command

Preferred installed command on the cloud host:

```bash
oslab-qemu-runner \
  --root /home/long/codeAgent/projects/<task>/rCore-Tutorial-v3 \
  --timeout 90 \
  --input $'test_program\n' \
  --log /home/long/codeAgent/projects/<task>/run.log \
  --json-out /home/long/codeAgent/projects/<task>/qemu_result.json \
  --marker 'EXPECTED_RUNTIME_MARKER'
```

For multiple markers, repeat `--marker`.

## Result Interpretation

- `status=PASS`: every required marker appeared and no forbidden pattern appeared.
- `status=PARTIAL`: QEMU ran but some required markers were absent.
- `status=FAIL`: missing input files or forbidden runtime failures such as panic/fatal/assert.

Always include both `run.log` and `qemu_result.json` in `evidence_paths`.

## rCore Defaults

The runner defaults to:

- BIOS: `bootloader/rustsbi-qemu.bin`
- Kernel image: `os/target/riscv64gc-unknown-none-elf/release/os.bin`
- FS image: `user/target/riscv64gc-unknown-none-elf/release/fs.img`
- Load address: `0x80200000`
- QEMU binary: `qemu-system-riscv64`

Override only when the task explicitly uses different paths.

## Bridge Contract

For `oslab.bridge.v1` execute results:

- `commands[].cmd` must show the exact `oslab-qemu-runner` command.
- `tests.status` may be `PASS` only when runner JSON is `PASS`.
- `runtime.notes` should summarize missing markers and forbidden matches.
- `evidence_paths` must include the runner JSON, clean log, raw log, and relevant compile log.