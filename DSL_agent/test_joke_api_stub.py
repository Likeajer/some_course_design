from __future__ import annotations

import argparse
import importlib.util
import os
import sys
from pathlib import Path


def _import_interpreter() -> type:
    try:
        from intelligent_dsl_interpreter import IntelligentDSLInterpreter  # type: ignore

        return IntelligentDSLInterpreter
    except Exception:
        pass

    here = Path(__file__).resolve().parent
    candidates = [here / "intelligent_dsl_interpreter.py", here / "1_intelligent_dsl_interpreter.py"]
    for p in candidates:
        if p.exists():
            spec = importlib.util.spec_from_file_location("intelligent_dsl_interpreter", str(p))
            assert spec and spec.loader
            mod = importlib.util.module_from_spec(spec)
            sys.modules["intelligent_dsl_interpreter"] = mod
            spec.loader.exec_module(mod)
            return getattr(mod, "IntelligentDSLInterpreter")

    raise RuntimeError("找不到 IntelligentDSLInterpreter。")


def _conv(user_text: str):
    return [{"role": "user", "content": user_text}]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--api-key", default=None, help="DeepSeek API Key（可选；也可用环境变量 DEEPSEEK_API_KEY）")
    ap.add_argument("--scripts-dir", default=None, help="DSL 目录（默认脚本所在目录）")
    ap.add_argument("--text", default="讲个笑话", help="用户输入")
    ap.add_argument("--confidence", type=float, default=0.3, help="意图置信度（<=0.8 将走 llm_enhance）")
    args = ap.parse_args()

    # 优先命令行，其次环境变量
    api_key = args.api_key or os.getenv("DEEPSEEK_API_KEY")
    if not api_key:
        raise SystemExit("请提供 --api-key 或设置环境变量 DEEPSEEK_API_KEY")

    IntelligentDSLInterpreter = _import_interpreter()

    scripts_dir = Path(args.scripts_dir).resolve() if args.scripts_dir else Path(__file__).resolve().parent

    # 重要：确保 joke.dsl 在 scripts_dir 中
    if not (scripts_dir / "joke.dsl").exists():
        raise SystemExit(f"找不到 {scripts_dir/'joke.dsl'}，请把 joke.dsl 放到 scripts_dir 或用 --scripts-dir 指定")

    itp = IntelligentDSLInterpreter(scripts_dir=str(scripts_dir), api_key=api_key)

    intent_result = {
        "intent": "joke",
        "confidence": float(args.confidence),
        "entities": {},
    }

    print("[INFO] scripts_dir:", scripts_dir)
    print("[INFO] intent_result:", intent_result)
    print("[INFO] user_text:", args.text)

    resp = itp.execute(intent_result, _conv(args.text))
    print("[RESPONSE]", resp)


if __name__ == "__main__":
    main()
