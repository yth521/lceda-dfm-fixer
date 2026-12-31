#!/usr/bin/env python
"""端到端跑全部案例，并对 before/after 做硬断言。

前置：
    1) 客户端在跑（脚本会自动 ensure_service）
    2) 已执行过 `python scripts/make_fixtures.py`（生成夹具）

用法（仓库根目录）：
    PYTHONPATH=src python scripts/run_cases.py
    PYTHONPATH=src python scripts/run_cases.py --case case3_spacing_wide

产物：
    out/reports/<case_id>.json    每个案例的完整报告（before / plan / apply / after / summary）
    out/reports/summary.json      汇总 + 断言结果
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from lceda_fixer.bridge import Bridge  # noqa: E402
from lceda_fixer.pipeline import run_case, write_report  # noqa: E402
from lceda_fixer.report import write_html  # noqa: E402

SPEC = json.loads((ROOT / "fixtures" / "cases.json").read_text(encoding="utf-8"))


def project_for(case_id: str, ops: list) -> Path:
    base = SPEC["base"]
    name = Path(base["subdir"]).name
    if ops:
        p = ROOT / "out" / "fixtures" / case_id / name / base["project"]
    else:
        p = ROOT / "out" / "base" / name / base["project"]
    if not p.exists():
        raise SystemExit(f"找不到工程 {p}（先跑 scripts/make_fixtures.py）")
    return p


def check(case: dict, report: dict) -> list[str]:
    errs: list[str] = []
    cleared = report["summary"]["cleared"]
    remaining = report["summary"]["remaining"]
    if cleared != case["expectCleared"]:
        errs.append(f"cleared 期望 {case['expectCleared']} 实际 {cleared}")
    if remaining != case["expectRemaining"]:
        errs.append(f"remaining 期望 {case['expectRemaining']} 实际 {remaining}")
    if not report["source"]["originalUntouched"]:
        errs.append("原件目录哈希前后不一致（不应改动原件）")
    if case["ops"] and not (report["plan"]["ops"] or report["plan"]["loops"]):
        errs.append("有缺陷但没产出任何修复动作")
    if not case["ops"] and (report["plan"]["ops"] or report["plan"]["loops"]):
        errs.append("干净基线不应产生修复动作")
    return errs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", default=None, help="只跑指定案例")
    args = ap.parse_args()

    bridge = Bridge()
    bridge.ensure_service()

    summary = []
    failed = 0
    for case in SPEC["cases"]:
        if args.case and case["id"] != args.case:
            continue
        proj = project_for(case["id"], case["ops"])
        report = run_case(bridge, proj, ROOT / "out" / "work", tag=case["id"])
        write_report(report, ROOT / "out" / "reports" / f"{case['id']}.json")
        write_html(report, ROOT / "out" / "reports" / f"{case['id']}.html")
        errs = check(case, report)
        failed += bool(errs)
        detail = []
        for a in (report.get("apply") or {}).get("applied", []):
            detail.append(f"apply {a['kind']} {a['id'][-6:]}: {a['before']} -> {a['after']}")
        for lp in (report.get("apply") or {}).get("loops", []):
            detail.append(f"loop  track {lp['id'][-6:]}: {lp['startW']} -> {lp['finalW']} {lp['verdict']}")
        summary.append(
            {
                "case": case["id"],
                "title": case["title"],
                "beforeTotal": report["summary"]["beforeTotal"],
                "afterTotal": report["summary"]["afterTotal"],
                "cleared": report["summary"]["cleared"],
                "remaining": report["summary"]["remaining"],
                "actions": detail,
                "assertOk": not errs,
                "errors": errs,
                "elapsedSec": report["elapsedSec"],
                "report": str((ROOT / "out" / "reports" / f"{case['id']}.json").relative_to(ROOT)),
            }
        )
        flag = "PASS" if not errs else "FAIL"
        print(f"[{flag}] {case['id']}: total {report['summary']['beforeTotal']} -> {report['summary']['afterTotal']} | cleared={report['summary']['cleared']} | {detail}")
        for e in errs:
            print(f"       ! {e}")

    out = ROOT / "out" / "reports" / "summary.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n{len(summary) - failed}/{len(summary)} 通过；汇总写入 {out}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
