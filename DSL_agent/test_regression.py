from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path


class _DummyAPIClient:
    def simple_chat(self, user_prompt: str, system_prompt: str | None = None) -> str:
        return "（DUMMY_LLM）"


def _install_dummy_models_module() -> None:
    dummy_models = types.ModuleType("models")

    def get_api_client(api_key=None):
        return _DummyAPIClient()

    dummy_models.get_api_client = get_api_client
    sys.modules["models"] = dummy_models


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
    _install_dummy_models_module()
    IntelligentDSLInterpreter = _import_interpreter()

    here = Path(__file__).resolve().parent
    scripts_dir = here

    itp = IntelligentDSLInterpreter(scripts_dir=str(scripts_dir), api_key="DUMMY")

    purchase = itp.rules_cache.get("purchase")
    if not purchase:
        print("[ERR] purchase 脚本未加载。请确认 purchase.dsl 与脚本同目录")
        return

    print("==== Parsed scripts summary ====")
    print("labels count:", len(purchase.get("labels", {})))
    print("rules count :", len(purchase.get("rules", [])))
    print("fallback    :", (purchase.get("fallback", "")[:80] + "...") if purchase.get("fallback") else "<empty>")

    # 打印每个 label 对应的 rule 动作数量（快速发现某条是 0）
    print("==== label -> actions_count ====")
    labels = purchase.get("labels", {})
    rules = purchase.get("rules", [])
    for label, idx in sorted(labels.items(), key=lambda x: x[1]):
        cnt = len(rules[idx].get("actions", []))
        print(f"{idx:03d}  {label:30s}  actions={cnt}")

    # 跑几条“流程关键字”用例，主要看跳转日志
    cases = [
        ("partial", {"intent": "purchase", "entities": {"product": "手机", "quantity": "两个"}}, "我想买两个手机"),
        ("complete", {"intent": "purchase", "entities": {"product": "手机", "quantity": "两个", "unit_price": "3000元"}}, "我想买两个手机，单价3000元"),
        ("confirm", {"intent": "purchase", "entities": {"action": "confirm"}}, "确认"),
        ("cancel", {"intent": "purchase", "entities": {}}, "取消"),
        ("status", {"intent": "purchase", "entities": {}}, "查询订单"),
    ]

    for name, intent_result, user_text in cases:

        print("[CASE]", name)
        resp = itp.execute(intent_result, _conv(user_text))
        print("[RESP]", resp)


if __name__ == "__main__":
    main()

