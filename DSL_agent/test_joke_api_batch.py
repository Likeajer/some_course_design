from __future__ import annotations

import argparse
import importlib.util
import os
import sys
import time
from pathlib import Path


def _import_interpreter() -> type:
    try:
        from intelligent_dsl_interpreter import IntelligentDSLInterpreter  # type: ignore

        return IntelligentDSLInterpreter
    except Exception:
        pass

    here = Path(__file__).resolve().parent
    p = here / "1_intelligent_dsl_interpreter.py"
    if not p.exists():
        raise RuntimeError("找不到 intelligent_dsl_interpreter.py 或 1_intelligent_dsl_interpreter.py")

    spec = importlib.util.spec_from_file_location("intelligent_dsl_interpreter", str(p))
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules["intelligent_dsl_interpreter"] = mod
    spec.loader.exec_module(mod)
    return getattr(mod, "IntelligentDSLInterpreter")


def _conv(user_text: str):
    return [{"role": "user", "content": user_text}]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=5)
    ap.add_argument("--sleep", type=float, default=0.0, help="每次请求间隔（秒），避免限流")
    ap.add_argument("--scripts-dir", default=None)
    ap.add_argument("--text", default="讲个笑话")
    ap.add_argument("--confidence", type=float, default=0.2)
    args = ap.parse_args()

    api_key = os.getenv("DEEPSEEK_API_KEY")
    if not api_key:
        raise SystemExit("请设置环境变量 DEEPSEEK_API_KEY")

    IntelligentDSLInterpreter = _import_interpreter()
    scripts_dir = Path(args.scripts_dir).resolve() if args.scripts_dir else Path(__file__).resolve().parent

    if not (scripts_dir / "joke.dsl").exists():
        raise SystemExit(f"找不到 {scripts_dir/'joke.dsl'}")

    itp = IntelligentDSLInterpreter(scripts_dir=str(scripts_dir), api_key=api_key)

    ok = 0
    fails = 0
    times = []

    for k in range(args.n):
        intent_result = {"intent": "joke", "confidence": float(args.confidence), "entities": {}}
        t0 = time.time()
        try:
            resp = itp.execute(intent_result, _conv(args.text))
            dt = time.time() - t0
            times.append(dt)
            ok += 1
            print(f"[{k+1}/{args.n}] OK  {dt:.2f}s  resp_head={resp[:60]!r}")
        except Exception as e:
            dt = time.time() - t0
            times.append(dt)
            fails += 1
            print(f"[{k+1}/{args.n}] FAIL {dt:.2f}s  err={e}")

        if args.sleep > 0:
            time.sleep(args.sleep)

    if times:
        avg = sum(times) / len(times)
        p95 = sorted(times)[int(0.95 * (len(times)-1))]
    else:
        avg = 0
        p95 = 0

    print("==== SUMMARY ====")
    print("ok   :", ok)
    print("fails:", fails)
    print(f"avg  : {avg:.2f}s")
    print(f"p95  : {p95:.2f}s")


if __name__ == "__main__":
    main()
#在线测试桩（调用deepseek api