"""把 run_case 的报告 dict 渲染成一份自包含的中文离线 HTML（单文件，无外链、无脚本）。"""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

_CSS = """
:root{--bg:#f6f7f9;--card:#fff;--ink:#1c2430;--muted:#6b7684;--line:#e3e7ec;--ok:#0f8a4f;--okbg:#e8f6ee;--warn:#b26a00;--warnbg:#fdf3e2;--bad:#c0392b;--badbg:#fdecea;--blue:#1e5eff;--bluebg:#eaf1ff}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.65 -apple-system,"Segoe UI","Microsoft YaHei",sans-serif}
.wrap{max-width:980px;margin:0 auto;padding:28px 20px 60px}
h1{font-size:22px;margin:0 0 6px}
h2{font-size:16px;margin:28px 0 10px;padding-left:10px;border-left:4px solid var(--blue)}
.sub{color:var(--muted);font-size:13px;margin-bottom:16px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin:14px 0}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px}
.card .k{font-size:12px;color:var(--muted)}
.card .v{font-size:22px;font-weight:700;margin-top:2px}
.badge{display:inline-block;padding:2px 10px;border-radius:999px;font-size:12px;font-weight:600}
.b-ok{background:var(--okbg);color:var(--ok)}.b-warn{background:var(--warnbg);color:var(--warn)}.b-bad{background:var(--badbg);color:var(--bad)}.b-info{background:var(--bluebg);color:var(--blue)}
table{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);border-radius:10px;overflow:hidden;font-size:13.5px}
th,td{padding:8px 10px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{background:#f0f3f7;font-weight:600;font-size:12.5px;color:#3c4756}
tr:last-child td{border-bottom:none}
code{font-family:Consolas,"SFMono-Regular",monospace;font-size:12.5px;background:#f1f3f6;padding:1px 5px;border-radius:4px}
pre{background:#0f172a;color:#dbe4f0;padding:12px 14px;border-radius:10px;overflow:auto;font-size:12.5px;line-height:1.5}
details{margin-top:6px}
summary{cursor:pointer;color:var(--blue);font-size:13px}
.muted{color:var(--muted)}
.tag{display:inline-block;font-size:11.5px;padding:1px 7px;border-radius:6px;background:#eef1f5;color:#3c4756;margin-right:4px}
.foot{margin-top:34px;color:var(--muted);font-size:12px;border-top:1px solid var(--line);padding-top:12px}
"""


def _esc(x: Any) -> str:
    return html.escape("" if x is None else str(x))


def _verdict(s: dict[str, Any]) -> tuple[str, str]:
    cleared = sum((s.get("cleared") or {}).values())
    remaining_fixable = {k: v for k, v in (s.get("remaining") or {}).items() if "Netlist Error" not in k and "No Connection" not in k}
    if cleared and not remaining_fixable:
        return "修复成功：可自动修项已清零", "b-ok"
    if cleared and remaining_fixable:
        return f"部分修复：仍有 {sum(remaining_fixable.values())} 条需人工", "b-warn"
    if not cleared and not remaining_fixable:
        return "无需修复：未发现可自动处理项", "b-info"
    return "未修复：存在需人工处理的违规", "b-bad"


def _delta_table(summary: dict[str, Any]) -> str:
    keys = sorted(set((summary.get("before") or {}).keys()) | set((summary.get("after") or {}).keys()))
    rows = []
    for k in keys:
        b = (summary.get("before") or {}).get(k, 0)
        a = (summary.get("after") or {}).get(k, 0)
        diff = b - a
        if diff > 0:
            tag = f'<span class="badge b-ok">−{diff}</span>'
        elif diff == 0:
            tag = '<span class="muted">—</span>'
        else:
            tag = f'<span class="badge b-bad">+{-diff}</span>'
        rule, _, etype = k.partition(" | ")
        rows.append(f"<tr><td><code>{_esc(rule)}</code></td><td>{_esc(etype)}</td><td>{b}</td><td>{a}</td><td>{tag}</td></tr>")
    return "".join(rows)


def _actions_table(report: dict[str, Any]) -> str:
    apply = report.get("apply") or {}
    rows = []
    for a in apply.get("applied", []):
        before, after = a.get("before"), a.get("after")
        chg = " ".join(f"{k}: {v}" for k, v in (before or {}).items())
        chg2 = " ".join(f"{k}: {v}" for k, v in (after or {}).items())
        rows.append(
            f"<tr><td><span class='tag'>{_esc(a.get('rule') or '')}</span>{_esc(a.get('kind'))}</td>"
            f"<td><code>{_esc(a.get('id'))}</code></td><td>{_esc(chg)}</td><td>{_esc(chg2)}</td>"
            f"<td>{'<span class=badge b-ok>ok</span>' if a.get('ok') else '<span class=badge b-bad>失败</span>'}</td></tr>"
        )
    for lp in apply.get("loops", []):
        trace = lp.get("trace") or []
        trace_txt = "\n".join(
            f"step={t.get('step')}  w={t.get('w')}  inThisTrack={t.get('mine')}  total={t.get('total')}" for t in trace
        )
        verdict_cls = "b-ok" if lp.get("verdict") == "FIXED" else ("b-warn" if lp.get("verdict") == "MANUAL" else "b-bad")
        rows.append(
            f"<tr><td><span class='tag'>{_esc(lp.get('rule') or '')}</span>track（二分收敛）</td>"
            f"<td><code>{_esc(lp.get('id'))}</code></td><td>w: {_esc(lp.get('startW'))}</td><td>w: {_esc(lp.get('finalW'))}</td>"
            f"<td><span class='badge {verdict_cls}'>{_esc(lp.get('verdict'))}</span>"
            f"<details><summary>原生 DRC 复验轨迹（{len(trace)} 步）</summary><pre>{_esc(trace_txt)}</pre></details></td></tr>"
        )
    if not rows:
        return '<tr><td colspan="5" class="muted">本案例没有产生任何修改动作（零动作）。</td></tr>'
    return "".join(rows)


def _remaining_table(after: dict[str, Any]) -> str:
    vs = after.get("violations") or []
    if not vs:
        return '<tr><td colspan="5" class="muted">无剩余违规。</td></tr>'
    rows = []
    for v in vs[:50]:
        pos = v.get("position") or {}
        rows.append(
            f"<tr><td><code>{_esc(v.get('ruleName'))}</code></td><td>{_esc(v.get('errorType'))}</td>"
            f"<td>({_esc(pos.get('x'))}, {_esc(pos.get('y'))})</td>"
            f"<td><code>{_esc(v.get('obj1'))}</code> / <code>{_esc(v.get('obj2') or '')}</code></td>"
            f"<td>{_esc(v.get('minDistance') if v.get('minDistance') is not None else '')} / {_esc(v.get('clearance') if v.get('clearance') is not None else '')}</td></tr>"
        )
    if len(vs) > 50:
        rows.append(f'<tr><td colspan="5" class="muted">… 其余 {len(vs) - 50} 条省略</td></tr>')
    return "".join(rows)


def _skipped_list(plan: dict[str, Any]) -> str:
    sk = plan.get("skipped") or []
    if not sk:
        return '<span class="muted">无</span>'
    items = "".join(f"<li><code>{_esc(s.get('rule'))}</code> <code>{_esc(s.get('id'))}</code> — {_esc(s.get('reason'))}</li>" for s in sk)
    return f"<ul style='margin:4px 0 0 18px;padding:0'>{items}</ul>"


def _model_compat_section(matrix: dict[str, Any] | None) -> str:
    """多模型只读复核解释层章节；没有调用过模型时不渲染。"""
    if not matrix:
        return ""
    rows = []
    for item in matrix.get("results") or []:
        if not item.get("ok"):
            rows.append(
                f"<tr><td><code>{_esc(item.get('provider'))}</code></td><td colspan='4'>"
                f"<span class='badge b-bad'>失败</span> {_esc(item.get('error'))}</td></tr>"
            )
            continue
        r = item["result"]
        rv = r.get("review") or {}
        risks = "；".join(rv.get("residual_risks") or []) or "无"
        actions = "；".join(rv.get("manual_actions") or []) or "无"
        rows.append(
            f"<tr><td><code>{_esc(r.get('vendor'))}</code><br><span class='muted'>{_esc(r.get('model'))}</span></td>"
            f"<td>{_esc(rv.get('root_cause'))}</td><td>{_esc(rv.get('fix_summary'))}</td>"
            f"<td>风险：{_esc(risks)}<br>人工：{_esc(actions)}</td>"
            f"<td><span class='badge b-ok'>schema 通过</span> {_esc(rv.get('confidence'))}<br>"
            f"<span class='muted'>{_esc(r.get('elapsedSec'))}s · {_esc(r.get('protocol'))}</span></td></tr>"
        )
    return f"""
  <h2>六、多模型复核解释层（只读，不参与图元修改）</h2>
  <p class="muted">同一任务（{_esc(matrix.get('task'))}）、同一 prompt 与 JSON schema，实测 {_esc(matrix.get('passed'))}/{_esc(matrix.get('tested'))} 家通过。模型输出仅作解释，确定性修复结论完全来自原生 DRC。</p>
  <table>
    <tr><th>厂商 / 模型</th><th>根因</th><th>修复摘要</th><th>残留风险 / 人工建议</th><th>校验</th></tr>
    {''.join(rows)}
  </table>
"""


def render_html(report: dict[str, Any]) -> str:
    s = report["summary"]
    verdict, vcls = _verdict(s)
    src = report["source"]
    limits = report.get("limits") or {}
    plan = report.get("plan") or {}
    fixable_cleared = sum((s.get("cleared") or {}).values())
    cards = [
        ("修复前违规总数", s.get("beforeTotal")),
        ("修复后违规总数", s.get("afterTotal")),
        ("已清零（可自动修）", fixable_cleared),
        ("修改动作（直接 / 二分）", f"{len(plan.get('ops') or [])} / {len(plan.get('loops') or [])}"),
        ("耗时（秒）", report.get("elapsedSec")),
    ]
    cards_html = "".join(f'<div class="card"><div class="k">{_esc(k)}</div><div class="v">{_esc(v)}</div></div>' for k, v in cards)

    limits_rows = "".join(
        f"<tr><td><code>{_esc(k)}</code></td><td>{_esc(v)}</td></tr>"
        for k, v in [
            ("规则配置", limits.get("ruleConfigName")),
            ("最小线宽 minTrackWidthMm", limits.get("minTrackWidthMm")),
            ("最小孔径 viaHoleMinMm", limits.get("viaHoleMinMm")),
            ("最小过孔外径 viaOuterMinMm", limits.get("viaOuterMinMm")),
            ("换算后下限（mil）", f"线宽 {plan.get('targets', {}).get('min_track_width_mil')} / 孔径 {plan.get('targets', {}).get('via_min_hole_mil')} / 外径 {plan.get('targets', {}).get('via_min_outer_mil')}"),
        ]
    )

    plan_json = json.dumps({"ops": plan.get("ops"), "loops": plan.get("loops")}, ensure_ascii=False, indent=2)
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>修复报告 · {_esc(report.get('case'))}</title>
<style>{_CSS}</style>
</head>
<body>
<div class="wrap">
  <h1>版图工艺违规修复报告 <span class="badge {vcls}" style="vertical-align:middle">{_esc(verdict)}</span></h1>
  <div class="sub">案例 <code>{_esc(report.get('case'))}</code> · 生成时间 {_esc(report.get('generatedAt'))} · 工具 lceda-dfm-fixer（嘉立创EDA 专业版 CLI 驱动）</div>

  <div class="cards">{cards_html}</div>

  <h2>一、修复前后对比（按 规则键 | 错误类型 归类）</h2>
  <table>
    <tr><th>ruleName</th><th>errorType</th><th>修复前</th><th>修复后</th><th>变化</th></tr>
    {_delta_table(s)}
  </table>

  <h2>二、修改动作与原生 DRC 复验</h2>
  <table>
    <tr><th>规则 / 类型</th><th>图元 ID</th><th>修改前</th><th>修改后</th><th>结果 / 复验轨迹</th></tr>
    {_actions_table(report)}
  </table>
  <details>
    <summary>查看计划原文（ops / loops）</summary>
    <pre>{_esc(plan_json)}</pre>
  </details>
  <div class="muted" style="margin-top:8px;font-size:13px">未纳入自动修复（交人工）：{_skipped_list(plan)}</div>

  <h2>三、修复后仍然存在的违规</h2>
  <table>
    <tr><th>ruleName</th><th>errorType</th><th>位置（mil）</th><th>关联对象</th><th>minDistance / clearance</th></tr>
    {_remaining_table(report.get('after') or {})}
  </table>

  <h2>四、规则阈值来源（读自工程当前 DRC 配置，不是写死的）</h2>
  <table>
    <tr><th>项</th><th>值</th></tr>
    {limits_rows}
  </table>

  <h2>五、原件保护</h2>
  <table>
    <tr><th>项</th><th>值</th></tr>
    <tr><td>原始工程</td><td><code>{_esc(src.get('project'))}</code></td></tr>
    <tr><td>操作副本</td><td><code>{_esc(src.get('workProject'))}</code></td></tr>
    <tr><td>原件目录树 SHA-256（前）</td><td><code>{_esc(src.get('originalTreeSha256Before'))}</code></td></tr>
    <tr><td>原件目录树 SHA-256（后）</td><td><code>{_esc(src.get('originalTreeSha256After'))}</code></td></tr>
    <tr><td>原件是否未被改动</td><td>{'<span class="badge b-ok">是</span>' if src.get('originalUntouched') else '<span class="badge b-bad">否</span>'}</td></tr>
  </table>

  {_model_compat_section(report.get('modelCompat'))}

  <div class="foot">
    复现：<code>python -m lceda_fixer run --project &lt;工程.eprj3&gt; --out report.json</code> → <code>python -m lceda_fixer report --in report.json --out report.html</code><br>
    本报告完全离线生成，数据来自嘉立创EDA 专业版原生 DRC（<code>PCB_Drc.checkDetailed</code>）与图元读写接口（<code>PCB_PrimitiveLine/Via</code>）。
  </div>
</div>
</body>
</html>
"""


def write_html(report: dict[str, Any], out_path: str | Path) -> Path:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(render_html(report), encoding="utf-8")
    return out_path
