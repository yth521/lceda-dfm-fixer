"""命令行入口：python -m lceda_fixer <doctor|run|inject> ..."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import model_compat
from .bridge import Bridge, LcedaError
from .pipeline import inject_case, run_case, write_report
from .report import write_html


def _fmt_summary(report: dict) -> str:
    s = report["summary"]
    lines = [
        f"案例            : {report['case']}",
        f"修复前          : total={s['beforeTotal']}  {s['before']}",
        f"修复后          : total={s['afterTotal']}  {s['after']}",
        f"已清零          : {s['cleared'] or '无'}",
        f"计划 ops/loops  : {len(report['plan']['ops'])} / {len(report['plan']['loops'])}",
    ]
    if report.get("apply"):
        for a in report["apply"].get("applied", []):
            lines.append(f"  apply {a['kind']} {a['id']}: {a['before']} -> {a['after']} ok={a['ok']}")
        for lp in report["apply"].get("loops", []):
            lines.append(f"  loop  track {lp['id']}: {lp['startW']} -> {lp['finalW']} {lp['verdict']} (trace {len(lp['trace'])})")
    lines.append(f"原件未被改动    : {report['source']['originalUntouched']}")
    return "\n".join(lines)


def cmd_doctor(bridge: Bridge, args: argparse.Namespace) -> int:
    info = bridge.ensure_service()
    print(json.dumps(info, ensure_ascii=False))
    return 0


def cmd_run(bridge: Bridge, args: argparse.Namespace) -> int:
    bridge.ensure_service()
    report = run_case(
        bridge,
        args.project,
        args.workdir,
        fix=not args.no_fix,
        save=not args.no_save,
        tag=args.tag,
    )
    if args.out:
        out = write_report(report, args.out)
        write_html(report, out.with_suffix(".html"))
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(_fmt_summary(report))
    return 0


def cmd_inject(bridge: Bridge, args: argparse.Namespace) -> int:
    """在干净副本上注入已知缺陷，用于生成测试案例（夹具）。"""
    bridge.ensure_service()
    ops = json.loads(args.ops_json)
    out = inject_case(bridge, args.project, ops, args.out_dir)
    if args.out:
        write_report(out, args.out)
    raw = out["apply"]
    print(
        json.dumps(
            {
                "injectedProject": out["injectedProject"],
                "applied": raw.get("applied"),
                "verify": (raw.get("verify") or {}).get("totalCount"),
            },
            ensure_ascii=False,
        )
    )
    return 0


def cmd_report(bridge: Bridge, args: argparse.Namespace) -> int:
    data = json.loads(Path(args.inp).read_text(encoding="utf-8"))
    out = write_html(data, args.out)
    print(f"HTML 报告已写入 {out}")
    return 0


def cmd_explain(bridge: Bridge, args: argparse.Namespace) -> int:
    """对已有 run 报告跑多模型只读复核解释层（不碰 EDA 客户端）。"""
    data = json.loads(Path(args.inp).read_text(encoding="utf-8"))
    keys = [k.strip() for k in args.providers.split(",") if k.strip()]
    matrix = model_compat.run_matrix(
        data,
        keys,
        api_base=args.api_base,
        api_key=args.api_key,
        model=args.model,
        timeout_s=args.timeout,
    )
    if args.out:
        out = write_report(matrix, args.out)
        print(f"多模型复核矩阵已写入 {out}")
    if args.attach:
        data["modelCompat"] = matrix
        target = Path(args.inp)
        write_report(data, target)
        write_html(data, target.with_suffix(".html"))
        print(f"已写回 {target} 与 {target.with_suffix('.html')}")
    for r in matrix["results"]:
        if r["ok"]:
            v = r["result"]
            print(f"[PASS] {v['vendor']} / {v['model']} · schema 通过 · {v['elapsedSec']}s")
        else:
            print(f"[FAIL] {r['provider']} · {r['error']}")
    print(f"{matrix['passed']}/{matrix['tested']} 家通过")
    return 0 if matrix["passed"] == matrix["tested"] else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="lceda_fixer", description="嘉立创EDA 版图工艺违规 检测→修复→原生复验")
    parser.add_argument("--exe", default=None, help="lceda-pro CLI 路径（默认取 PATH 或 LCEDA_PRO_CLI）")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("doctor", help="检查客户端服务是否连通（必要时自动 activate）")

    p_run = sub.add_parser("run", help="对 .eprj3 工程跑完整闭环（只在副本上修改）")
    p_run.add_argument("--project", required=True, help=".eprj3 工程文件路径")
    p_run.add_argument("--workdir", default="out/work", help="副本目录（默认 out/work）")
    p_run.add_argument("--out", default=None, help="报告 JSON 输出路径")
    p_run.add_argument("--tag", default=None, help="案例名（写进报告）")
    p_run.add_argument("--no-fix", action="store_true", help="只体检不修改")
    p_run.add_argument("--no-save", action="store_true", help="修改后不落盘（仅内存验证）")
    p_run.add_argument("--json", action="store_true", help="直接打印完整报告 JSON")

    p_rep = sub.add_parser("report", help="把 run 的 JSON 报告渲染成离线中文 HTML")
    p_rep.add_argument("--in", dest="inp", required=True, help="run 产出的 JSON 报告")
    p_rep.add_argument("--out", required=True, help="HTML 输出路径")

    p_inj = sub.add_parser("inject", help="在副本上注入已知缺陷，生成测试案例")
    p_inj.add_argument("--project", required=True)
    p_inj.add_argument("--ops-json", required=True, help='JSON 数组，如 [{"kind":"track","id":"...","changes":{"lineWidth":3}}]')
    p_inj.add_argument("--out-dir", required=True)
    p_inj.add_argument("--out", default=None)

    p_exp = sub.add_parser("explain", help="对已有报告跑多模型只读复核解释层（OpenAI 兼容协议）")
    p_exp.add_argument("--in", dest="inp", required=True, help="run 产出的 JSON 报告")
    p_exp.add_argument("--providers", default="workbuddy,deepseek,minimax", help="逗号分隔，支持 custom:<vendor>:<base_url>:<model>")
    p_exp.add_argument("--api-base", default=None, help="覆盖所有厂商的 base_url（本地网关/回放用）")
    p_exp.add_argument("--api-key", default=None, help="覆盖所有厂商的 api_key（建议走环境变量）")
    p_exp.add_argument("--model", default=None, help="覆盖所有厂商的 model")
    p_exp.add_argument("--timeout", type=float, default=60.0)
    p_exp.add_argument("--out", default=None, help="矩阵结果 JSON 输出路径")
    p_exp.add_argument("--attach", action="store_true", help="把矩阵写回报告 JSON 并重渲染 HTML")

    args = parser.parse_args(argv)
    bridge = Bridge(exe=args.exe)
    try:
        if args.cmd == "doctor":
            return cmd_doctor(bridge, args)
        if args.cmd == "run":
            return cmd_run(bridge, args)
        if args.cmd == "inject":
            return cmd_inject(bridge, args)
        if args.cmd == "report":
            return cmd_report(bridge, args)
        if args.cmd == "explain":
            return cmd_explain(bridge, args)
    except LcedaError as exc:
        print(f"[CLI 错误] {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # noqa: BLE001 —— CLI 顶层兜底，打印后非零退出
        print(f"[错误] {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
