from __future__ import annotations

import argparse
import importlib.util
import shutil
import sys
import tempfile
import types
from pathlib import Path


# -----------------------------
# 1) Dummy models.get_api_client
# -----------------------------
class _DummyAPIClient:
    def simple_chat(self, user_prompt: str, system_prompt: str | None = None) -> str:
        return "（DUMMY_LLM）"


def _install_dummy_models_module() -> None:
    """把 sys.modules['models'] 替换成 dummy，避免解释器去请求真实 API。"""
    dummy_models = types.ModuleType("models")

    def get_api_client(api_key=None):
        return _DummyAPIClient()

    dummy_models.get_api_client = get_api_client
    sys.modules["models"] = dummy_models


# -----------------------------
# 2) 动态导入 IntelligentDSLInterpreter
# -----------------------------
def _import_intelligent_interpreter() -> type:
    # 优先正常 import
    try:
        from intelligent_dsl_interpreter import IntelligentDSLInterpreter  # type: ignore

        return IntelligentDSLInterpreter
    except Exception:
        pass

    # 回退：按文件路径加载
    here = Path(__file__).resolve().parent
    candidates = [
        here / "intelligent_dsl_interpreter.py",
        here / "1_intelligent_dsl_interpreter.py",
    ]

    for p in candidates:
        if p.exists():
            spec = importlib.util.spec_from_file_location("intelligent_dsl_interpreter", str(p))
            if spec and spec.loader:
                mod = importlib.util.module_from_spec(spec)
                sys.modules["intelligent_dsl_interpreter"] = mod
                spec.loader.exec_module(mod)
                return getattr(mod, "IntelligentDSLInterpreter")

    raise RuntimeError("找不到 IntelligentDSLInterpreter。请确认文件名/位置。")


def _copy_dsl_into_dir(dst_dir: Path) -> None:
    here = Path(__file__).resolve().parent
    src = here / "purchase.dsl"
    if not src.exists():
        raise RuntimeError("找不到 purchase.dsl，请把它放在 test_stub.py 同目录")
    shutil.copy2(src, dst_dir / "purchase.dsl")


def _conv(user_text: str):
    return [{"role": "user", "content": user_text}]


def _run_case(interpreter, name: str, intent_result: dict, user_text: str, must_contain: list[str] | None = None):

    print(f"[CASE] {name}")
    print("- intent_result:", intent_result)
    print("- user_text:", user_text)

    resp = interpreter.execute(intent_result, _conv(user_text))
    print("[RESPONSE]", resp)

    if must_contain:
        for s in must_contain:
            assert s in resp, f"用例 {name} 断言失败：响应里没有包含 {s!r}"
    return resp


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", action="store_true", help="保留临时脚本目录")
    args = ap.parse_args()

    _install_dummy_models_module()
    IntelligentDSLInterpreter = _import_intelligent_interpreter()

    tmp = tempfile.TemporaryDirectory(prefix="dsl_test_")
    scripts_dir = Path(tmp.name)
    _copy_dsl_into_dir(scripts_dir)

    print("[INFO] scripts_dir =", scripts_dir)

    interpreter = IntelligentDSLInterpreter(scripts_dir=str(scripts_dir), api_key="DUMMY")

    # ---------- Sanity：labels & purchase_start actions 是否被解析 ----------
    purchase = interpreter.rules_cache.get("purchase")
    assert purchase is not None, "未加载到 purchase 脚本（purchase.dsl 文件名必须是 purchase.dsl）"

    labels = purchase.get("labels", {})
    assert "purchase_start" in labels, "purchase_start label 未被解析到 labels 中"

    purchase_start_rule = purchase["rules"][labels["purchase_start"]]
    actions = purchase_start_rule.get("actions", [])

    # 入口规则至少应包含：CALL analyze_sentiment + 多个 JMP_IF + 一个 JMP
    assert len(actions) >= 6, f"purchase_start 动作数异常：{len(actions)}（应 >= 6）"

    # ---------- Case 1：product + quantity（无价格） ----------
    _run_case(
        interpreter,
        name="partial info (product+quantity, no price)",
        intent_result={
            "intent": "purchase",
            "confidence": 0.99,
            "entities": {"product": "手机", "quantity": "两个"},
        },
        user_text="我想买两个手机",
        must_contain=["手机", "价格"],
    )

    # ---------- Case 2：product + quantity + unit_price ----------
    _run_case(
        interpreter,
        name="complete info (product+quantity+unit_price)",
        intent_result={
            "intent": "purchase",
            "confidence": 0.99,
            "entities": {"product": "手机", "quantity": "两个", "unit_price": "3000元"},
        },
        user_text="我想买两个手机，单价3000元",
        must_contain=["订单","请回复"],
    )

    # ---------- Case 3：非 purchase => fallback ----------
    r3 = _run_case(
        interpreter,
        name="non-purchase => fallback",
        intent_result={"intent": "greeting", "confidence": 0.99, "entities": {}},
        user_text="你好",
    )
    assert r3.strip(), "fallback 响应为空"

    print("[OK] test_stub.py 所有用例通过 ✅")

    if args.keep:
        print(f"[KEEP] 临时脚本目录未删除：{scripts_dir}")
    else:
        tmp.cleanup()


if __name__ == "__main__":
    main()
#离线测试桩