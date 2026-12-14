"""工具路由正确率评测（C2 ≥90% / R-34 / D-05）。

用法：
  python scripts/eval_routing.py --mode rule   # 规则路由基线，现在可跑，无需凭据
  python scripts/eval_routing.py --mode llm    # 真实 LLM P-01，需先配 LLM_* 环境变量

输出逐条判定与总正确率；llm 模式未配置端点时明确报错退出，不伪造结果。
评测集：tests/eval/routing_cases.json（一期标注基线）。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

CASES = Path(__file__).resolve().parents[1] / "tests" / "eval" / "routing_cases.json"

_LLM = None  # 模块级单例，避免每条问句重建 OpenAI client


def _get_llm():
    global _LLM
    if _LLM is None:
        from app.core.container import _make_llm
        _LLM = _make_llm()
    return _LLM


def _extract_intent(text: str) -> str:
    """与生产 ChatGraph 共用同一提取逻辑，保证评测代表生产。"""
    from app.contracts.prompts import extract_intent_type
    return extract_intent_type(text)


def load_cases() -> list[dict]:
    return json.loads(CASES.read_text(encoding="utf-8"))["cases"]


def rule_route(q: str) -> str:
    from app.services.graphs.chat_graph import route_by_rules
    return route_by_rules(q)


def llm_route(q: str) -> str:
    from app.contracts.dto import PromptBundle
    from app.contracts.prompts import build_p01_system_prompt

    llm = _get_llm()
    if not getattr(llm, "_client", None):
        raise RuntimeError("LLM 未配置：请先设置 LLM_BASE_URL / LLM_API_KEY / LLM_MODEL（.env）")
    # 与生产 ChatGraph 共用同一 prompt 构造，保证「评测代表生产」。
    prompt = PromptBundle(
        system_prompt=build_p01_system_prompt(),
        user_prompt=q, template_id="P-01",
    )
    res = llm.complete(prompt, 0)
    return _extract_intent(res.content)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["rule", "llm"], default="rule")
    args = ap.parse_args()

    cases = load_cases()
    route = rule_route if args.mode == "rule" else llm_route
    ok = 0
    rows = []
    for i, c in enumerate(cases, 1):
        if args.mode == "llm":
            print(f"  [{i}/{len(cases)}] {c['q'][:20]}...", flush=True)
        try:
            got = route(c["q"])
        except Exception as exc:
            print(f"[ERROR] {c['q']}: {exc}", file=sys.stderr)
            return 2
        hit = got == c["intent"]
        ok += hit
        rows.append((hit, c["q"], c["intent"], got))

    for hit, q, want, got in rows:
        print(f"[{'OK ' if hit else 'BAD'}] {q!r:40} 期望={want:10} 实得={got}")
    rate = ok / len(cases) if cases else 0
    model_note = ""
    if args.mode == "llm":
        from app.core.config import get_settings
        model_note = f"（模型 {get_settings().llm_model}）"
    print(f"\n[{args.mode.upper()}] 路由正确率 = {ok}/{len(cases)} = {rate:.1%}{model_note}")
    if args.mode == "rule":
        print("注：规则基线仅供对照；C2 ≥90% 达标判定以 --mode llm + 人工复核为准。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
