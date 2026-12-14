"""回答可接受率评测（C2 ≥85% · 50 条人工勾选 · D-05 收口后续）。

用法：
  python scripts/eval_answer.py --generate   # 跑真实链路生成50条答案 + 评分表HTML/CSV
  python scripts/eval_answer.py --score      # 读人工勾选导出的 scores.json 算可接受率

流程：
  1) --generate 用 TestClient 走 /api/v1/chat/messages 完整链路（P-01 路由 → 工具/RAG/闲聊 → 回答），
     每条问题独立会话，避免多轮上下文污染单条判定；导出 eval_answer_report.html（勾选表）与
     eval_answer_results.json（原始答案+来源+rubric）。
  2) 人工在 HTML 里逐条勾"可接受/不可接受"，点"导出评分结果"下载 answer_scores.json，
     放到本脚本同目录（或 --scores 指定路径）。
  3) --score 读 answer_scores.json 统计：可接受率 = 可接受数 / 已评分数；未勾满不判达标。

评分口径：一条答案可接受，当且仅当满足该条 rubric.must 全部项、不含 rubric.must_not 任一项。
rubric 随答案一同展示在评分表，评分有据可依，不凭感觉。
不伪造达标数据：未评分的条目不计入分母，未勾满50条不下"达标"结论。
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

HERE = Path(__file__).resolve().parent
CASES = HERE.parent / "tests" / "eval" / "answer_cases.json"
RESULTS = HERE / "eval_answer_results.json"
REPORT = HERE / "eval_answer_report.html"
CSV_OUT = HERE / "eval_answer_report.csv"
SCORES = HERE / "answer_scores.json"

API = "/api/v1"


def load_cases() -> list[dict]:
    return json.loads(CASES.read_text(encoding="utf-8"))["cases"]


def generate() -> int:
    from fastapi.testclient import TestClient
    from app.main import create_app

    cases = load_cases()
    client = TestClient(create_app())

    # 真实演示登录入口拿单一全范围用户 token——保证每条问题的可见数据一致。
    # /chat/messages 限流 20 次/60 秒；评测按 ~3.2s/条主动限速（远低于阈值），
    # 429 退避仅作兜底。
    login = client.post(f"{API}/auth/login/demo", json={"username": "chenlx"})
    if login.status_code != 200 or login.json().get("code") != 0:
        print(f"[ERROR] 演示登录失败: {login.status_code} {login.text[:200]}", file=sys.stderr)
        return 2
    token = login.json()["data"]["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    results = []
    for i, c in enumerate(cases, 1):
        print(f"  [{i}/{len(cases)}] {c['id']} {c['q'][:18]}...", flush=True)
        # 每条独立会话，避免历史上下文干扰
        sess = client.post(f"{API}/chat/sessions", json={"title": f"eval-{c['id']}"}, headers=headers)
        sid = (sess.json().get("data") or {}).get("session_id")
        started = time.monotonic()
        answer, sources, err = "", [], None
        # 批量易触发应用层限流（429），指数退避重试 3 次；真实失败才记录
        for attempt in range(4):
            try:
                r = client.post(
                    f"{API}/chat/messages",
                    json={"session_id": sid, "content": c["q"]},
                    headers=headers,
                )
                body = r.json()
                code = body.get("code")
                if code == 42901 or "频繁" in str(body.get("message", "")) or r.status_code == 429:
                    if attempt < 3:
                        time.sleep(2 ** attempt)
                        continue
                    err = f"rate-limited after retries: {body.get('message')}"
                    break
                data = body.get("data") or {}
                answer = data.get("answer", "")
                sources = data.get("sources") or []
                err = None if code == 0 else f"code={code}: {body.get('message')}"
                break
            except Exception as exc:  # 单条失败不中断整批
                if attempt < 3:
                    time.sleep(2 ** attempt)
                    continue
                err = f"{type(exc).__name__}: {exc}"
        elapsed = int((time.monotonic() - started) * 1000)
        # 主动限速：保证任意 60s 窗口内请求数 < 20（限流阈值），避免 429。
        if elapsed < 3200:
            time.sleep((3200 - elapsed) / 1000)
        results.append({
            "id": c["id"], "q": c["q"], "intent": c["intent"],
            "rubric": c["rubric"], "answer": answer,
            "sources": [s.get("doc_id") for s in sources if isinstance(s, dict)],
            "elapsed_ms": elapsed, "error": err,
            "score": None,  # 人工填写
        })

    RESULTS.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_html(results)
    _write_csv(results)
    errs = sum(1 for r in results if r["error"])
    print(f"\n已生成 {len(results)} 条答案（失败 {errs} 条），耗时合计 "
          f"{sum(r['elapsed_ms'] for r in results) / 1000:.1f}s")
    print(f"评分表: {REPORT}")
    print(f"原始结果: {RESULTS}")
    print("请在评分表逐条勾选后点『导出评分结果』，再运行 --score。")
    return 0


def _rubric_text(r: dict) -> str:
    must = "；".join(r.get("must") or []) or "—"
    must_not = "；".join(r.get("must_not") or []) or "—"
    return f"<b>须含：</b>{must}<br><b>不得：</b>{must_not}"


def _write_html(results: list[dict]) -> None:
    rows = []
    for r in results:
        ans = (r["answer"] or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        q = r["q"].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        err = f'<span style="color:#c0392b">[错误 {r["error"]}]</span>' if r["error"] else ""
        rows.append(f"""<tr data-id="{r['id']}">
<td class="id">{r['id']}<br><span class="tag">{r['intent']}</span></td>
<td class="q">{q}<div class="rubric">{_rubric_text(r['rubric'])}</div></td>
<td class="ans">{err}{ans}<div class="src">来源: {', '.join(r['sources']) or '—'} · {r['elapsed_ms']}ms</div></td>
<td class="pick"><label><input type="radio" name="s_{r['id']}" value="1"> 可接受</label>
<label><input type="radio" name="s_{r['id']}" value="0"> 不可接受</label></td>
</tr>""")
    html = f"""<!doctype html><html lang="zh"><head><meta charset="utf-8">
<title>回答可接受率评分表（50条）</title>
<style>
body{{font-family:-apple-system,'Segoe UI',sans-serif;margin:24px;color:#222;background:#fafafa}}
h1{{font-size:20px}} .hint{{color:#666;font-size:13px;margin-bottom:16px}}
table{{border-collapse:collapse;width:100%;background:#fff;font-size:13px}}
th,td{{border:1px solid #ddd;padding:8px;vertical-align:top;text-align:left}}
th{{background:#f0f0f0}} .id{{width:70px;font-weight:600}} .q{{width:28%}} .ans{{width:48%}}
.pick{{width:110px;white-space:nowrap}} .tag{{font-size:11px;color:#888;font-weight:400}}
.rubric{{font-size:11px;color:#555;background:#f6f6f6;padding:4px 6px;margin-top:6px;border-radius:4px}}
.src{{font-size:11px;color:#999;margin-top:6px}}
button{{padding:10px 18px;font-size:14px;background:#2c7be5;color:#fff;border:0;border-radius:4px;cursor:pointer}}
#summary{{margin:16px 0;font-size:16px;font-weight:600}}
</style></head><body>
<h1>回答可接受率评分表（50 条）</h1>
<p class="hint">逐条判断：满足「须含」全部项、且不出现「不得」任一项 → 勾「可接受」。未勾的条目不计入分母。勾完点导出，再运行 <code>python scripts/eval_answer.py --score</code>。</p>
<div id="summary">已评分 0 / 50</div>
<button onclick="exportScores()">导出评分结果</button>
<table><thead><tr><th>编号</th><th>问题 / 评分要点</th><th>实际回答</th><th>判定</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table>
<script>
function refresh(){{
  let n=document.querySelectorAll('input[type=radio]:checked').length;
  document.getElementById('summary').textContent='已评分 '+n+' / 50';
}}
document.querySelectorAll('input[type=radio]').forEach(x=>x.addEventListener('change',refresh));
function exportScores(){{
  const o={{}};
  document.querySelectorAll('input[type=radio]:checked').forEach(x=>{{
    o[x.name.replace('s_','')]=parseInt(x.value);
  }});
  const unscored=[...document.querySelectorAll('tr[data-id]')]
    .filter(tr=>!document.querySelector('input[name="s_'+tr.dataset.id+'"]:checked'))
    .map(tr=>tr.dataset.id);
  const blob=new Blob([JSON.stringify({{scores:o,unscored:unscored}},null,2)],{{type:'application/json'}});
  const a=document.createElement('a');a.href=URL.createObjectURL(blob);
  a.download='answer_scores.json';a.click();
  alert('已导出 answer_scores.json（已评 '+Object.keys(o).length+' 条，未评 '+unscored.length+' 条）。\\n请将文件放到 backend/scripts/ 后运行 --score。');
}}
</script></body></html>"""
    REPORT.write_text(html, encoding="utf-8")


def _write_csv(results: list[dict]) -> None:
    with CSV_OUT.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["id", "intent", "question", "answer", "sources", "elapsed_ms", "error",
                    "rubric_must", "rubric_must_not", "score"])
        for r in results:
            w.writerow([r["id"], r["intent"], r["q"], r["answer"], "|".join(r["sources"]),
                        r["elapsed_ms"], r["error"] or "",
                        "|".join(r["rubric"]["must"]), "|".join(r["rubric"]["must_not"]), ""])


def score(scores_path: Path) -> int:
    if not RESULTS.exists():
        print(f"[ERROR] 先运行 --generate: {RESULTS} 不存在", file=sys.stderr)
        return 2
    if not scores_path.exists():
        print(f"[ERROR] 评分结果不存在: {scores_path}\n请先在 HTML 勾选并导出 answer_scores.json 放到 scripts/ 目录", file=sys.stderr)
        return 2
    results = json.loads(RESULTS.read_text(encoding="utf-8"))
    payload = json.loads(scores_path.read_text(encoding="utf-8"))
    scores = payload.get("scores", {})
    total = len(results)
    scored = [(r, scores[r["id"]]) for r in results if r["id"] in scores]
    n = len(scored)
    if n == 0:
        print("[ERROR] 没有任何已评分条目", file=sys.stderr)
        return 2
    ok = sum(1 for _, v in scored if int(v) == 1)
    rate = ok / n
    by_intent: dict[str, list[int]] = {}
    for r, v in scored:
        by_intent.setdefault(r["intent"], []).append(int(v))
    print(f"回答可接受率 = {ok}/{n} = {rate:.1%}（总 {total} 条，未评 {total - n} 条）")
    for intent, vals in sorted(by_intent.items()):
        print(f"  {intent:14} {sum(vals)}/{len(vals)} = {sum(vals)/len(vals):.1%}")
    if n < total:
        print(f"⚠ 未勾满 {total} 条（缺 {total-n} 条），本次为部分样本，不作最终达标结论。")
    elif rate >= 0.85:
        print("✅ 已达 C2 ≥85% 达标线（50 条全部评分）。")
    else:
        print(f"❌ 低于 C2 ≥85% 达标线（{rate:.1%}），需分析不可接受条目并迭代。")
    # 列出不可接受条目供定位
    bad = [(r["id"], r["q"], r["answer"]) for r, v in scored if int(v) == 0]
    if bad:
        print("\n不可接受条目：")
        for bid, q, ans in bad:
            print(f"  {bid} {q[:20]} → {ans[:60]}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--generate", action="store_true", help="跑真实链路生成答案与评分表")
    ap.add_argument("--score", action="store_true", help="读评分结果算可接受率")
    ap.add_argument("--scores", type=Path, default=SCORES, help="评分结果 JSON 路径")
    args = ap.parse_args()
    if args.generate:
        return generate()
    if args.score:
        return score(args.scores)
    ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
