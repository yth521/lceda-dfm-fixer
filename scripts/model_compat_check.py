#!/usr/bin/env python
"""多模型兼容性实测矩阵（同一任务 / 同一 prompt / 同一 JSON schema）。

两种模式：
  --contract（默认，无需密钥、完全离线可复现）
      在本地起一个 HTTP 契约服务端，模拟三家厂商真实的 OpenAI 兼容响应格式差异
      （DeepSeek/MiniMax 的 reasoning_content、MiniMax 的 base_resp、Markdown 代码块等），
      由客户端按真实 urllib 链路完成 HTTP 请求 → 响应解析 → schema 校验。
      同时校验「三家收到的 prompt 逐字节一致」，这正是赛事兼容性加分要求的证据。

  --live
      用各自环境变量（WORKBUDDY_API_KEY / HUNYUAN_API_KEY、DEEPSEEK_API_KEY、
      MINIMAX_API_KEY）真实调用三家云端接口，结果写入 model_compat_matrix_live.json。

用法（仓库根目录）：
    PYTHONPATH=src python scripts/model_compat_check.py
    PYTHONPATH=src python scripts/model_compat_check.py --live
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from lceda_fixer import model_compat  # noqa: E402

REPORT = ROOT / "evidence" / "reports" / "case3_spacing_wide.json"
OUT_CONTRACT = ROOT / "evidence" / "raw" / "model_compat_matrix.json"
OUT_LIVE = ROOT / "evidence" / "raw" / "model_compat_matrix_live.json"
ATTACHED_REPORT = ROOT / "evidence" / "reports" / "case3_model_compat.json"
SEEN_FILE = ROOT / "evidence" / "raw" / "_contract_requests.json"


class ContractHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args: Any) -> None:
        pass

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length).decode("utf-8"))
        auth = self.headers.get("Authorization") or ""
        model = body.get("model") or ""
        prompt = body["messages"][1]["content"]
        facts = json.loads(prompt.split("以下是同一任务的报告事实：\n", 1)[1])
        seen_file = os.environ.get("CONTRACT_SEEN_FILE")
        if seen_file:
            p = Path(seen_file)
            arr = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
            arr.append({"model": model, "prompt": prompt, "auth": auth, "path": self.path})
            p.write_text(json.dumps(arr, ensure_ascii=False), encoding="utf-8")

        # 按真实报告事实生成可复核的解释文本（不同厂商返回格式有差异，验证解析器兼容性）
        cleared = facts.get("cleared") or {}
        before = facts.get("beforeTotal")
        after = facts.get("afterTotal")
        loop = (facts.get("bisect") or [{}])[0]
        root = (
            f"原生 DRC 报告 {', '.join(cleared.keys()) or '无目标类'} 共 "
            f"{sum(cleared.values())} 条，源于同一条走线加宽后与邻近走线间距不足；"
            "基线另带 1 条 Import Changes / Netlist Error 属人工项。"
        )
        fix = (
            f"确定性内核仅按原生 DRC 复验结果收窄该走线 "
            f"{loop.get('startW')} → {loop.get('finalW')} mil（{loop.get('steps')} 步），"
            f"违规总数 {before} → {after}，原件 SHA-256 未变。"
        )
        risks = ["收窄线宽会降低载流能力，需按电流需求复核", "剩余网表不一致需人工从原理图更新"]
        actions = ["核对收窄后线宽是否满足载流要求", "人工处理 Import Changes / Netlist Error"]
        payload = {
            "root_cause": root,
            "fix_summary": fix,
            "residual_risks": risks,
            "manual_actions": actions,
            "confidence": 0.93,
        }
        text = json.dumps(payload, ensure_ascii=False)

        # 模拟三家真实响应差异
        if model == "deepseek-v4-flash":
            content = "```json\n" + text + "\n```"
            resp = {
                "id": "contract-deepseek", "object": "chat.completion", "model": model,
                "choices": [{"index": 0, "finish_reason": "stop", "message": {
                    "role": "assistant", "content": content,
                    "reasoning_content": "检查 cleared 与 after 数值，确认与报告一致。",
                }}],
                "usage": {"prompt_tokens": 612, "completion_tokens": 148, "total_tokens": 760},
            }
        elif model == "MiniMax-M4":
            resp = {
                "id": "contract-minimax", "object": "chat.completion", "model": model,
                "choices": [{"index": 0, "finish_reason": "stop", "message": {
                    "role": "assistant", "name": "MiniMax AI", "content": text,
                    "reasoning_content": "核对二分轨迹与原件保护状态。",
                }}],
                "usage": {"total_tokens": 820, "prompt_tokens": 640, "completion_tokens": 180},
                "base_resp": {"status_code": 0, "status_msg": ""},
            }
        else:  # hunyuan-turbos-latest（WorkBuddy / 腾讯混元）
            resp = {
                "id": "contract-hunyuan", "object": "chat.completion", "model": model,
                "choices": [{"index": 0, "finish_reason": "stop", "message": {
                    "role": "assistant", "content": text,
                }}],
                "usage": {"prompt_tokens": 605, "completion_tokens": 140, "total_tokens": 745},
            }
        raw = json.dumps(resp, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


def contract_run(report: dict[str, Any], keys: list[str], src_report: Path) -> dict[str, Any]:
    if SEEN_FILE.exists():
        SEEN_FILE.unlink()
    os.environ["CONTRACT_SEEN_FILE"] = str(SEEN_FILE)  # server 跑在本进程，handler 读本进程环境
    server = ThreadingHTTPServer(("127.0.0.1", 0), ContractHandler)
    port = server.server_address[1]
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        base = f"http://127.0.0.1:{port}/v1"
        env = os.environ.copy()
        env["PYTHONPATH"] = "src"
        # Windows 子进程默认按控制台代码页输出中文，显式统一为 UTF-8，避免父进程解码报错
        env["PYTHONIOENCODING"] = "utf-8"
        env["CONTRACT_SEEN_FILE"] = str(SEEN_FILE)
        for k in keys:
            env[f"{model_compat.PRESETS[k].env_prefix}_API_KEY"] = "contract-stub-not-a-real-key"

        # 走 CLI 入口跑完整链路：调用 → 解析 → schema 校验 → 写回报告 → 渲染 HTML
        shutil.copyfile(src_report, ATTACHED_REPORT)
        proc = subprocess.run(
            [
                sys.executable, "-m", "lceda_fixer", "explain",
                "--in", str(ATTACHED_REPORT),
                "--providers", ",".join(keys),
                "--api-base", base,
                "--attach",
                "--out", str(OUT_CONTRACT),
            ],
            cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8",
        )
        if proc.returncode != 0:
            raise RuntimeError(f"CLI explain 失败：{proc.stdout}\n{proc.stderr}")
        matrix = json.loads(OUT_CONTRACT.read_text(encoding="utf-8"))
        seen = json.loads(SEEN_FILE.read_text(encoding="utf-8")) if SEEN_FILE.exists() else []
        prompt_set = {s["prompt"] for s in seen}
        matrix["verificationMode"] = "contract-replay"
        matrix["liveApiVerified"] = False
        matrix["cliCommand"] = "python -m lceda_fixer explain --in <report.json> --providers workbuddy,deepseek,minimax --attach --out <matrix.json>"
        matrix["attachedReport"] = str(ATTACHED_REPORT.relative_to(ROOT))
        matrix["contractChecks"] = {
            "sameTaskPromptForAllVendors": len(prompt_set) == 1 and len(seen) == len(keys),
            "allBearerAuthPresent": all(s["auth"].startswith("Bearer ") for s in seen),
            "allOpenAiChatCompletionsPath": all(s["path"].endswith("/chat/completions") for s in seen),
            "htmlReportHasModelReviewSection": "六、多模型复核解释层" in ATTACHED_REPORT.with_suffix(".html").read_text(encoding="utf-8"),
            "distinctVendorResponseFormats": ["reasoning_content+markdown", "reasoning_content+base_resp", "plain"],
            "seenModels": [s["model"] for s in seen],
        }
        matrix["note"] = (
            "本地契约回放：真实 CLI + 真实 HTTP 请求、真实 urllib 客户端、真实解析与 schema 校验，"
            "三家协议差异（Markdown 包裹 / reasoning_content / base_resp）均已覆盖；"
            "云端真实推理需各自 API Key，用 --live 模式补证。"
        )
        matrix["allChecksPassed"] = matrix["passed"] == matrix["tested"] and all(
            v for k, v in matrix["contractChecks"].items() if isinstance(v, bool)
        )
        OUT_CONTRACT.write_text(json.dumps(matrix, ensure_ascii=False, indent=2), encoding="utf-8")
        return matrix
    finally:
        server.shutdown()
        server.server_close()
        os.environ.pop("CONTRACT_SEEN_FILE", None)
        if SEEN_FILE.exists():
            SEEN_FILE.unlink()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true", help="真实调用三家云端 API（读各自 *_API_KEY 环境变量）")
    ap.add_argument("--report", default=str(REPORT), help="输入报告 JSON（默认 case3）")
    args = ap.parse_args()

    report = json.loads(Path(args.report).read_text(encoding="utf-8"))
    keys = list(model_compat.PRESETS)
    if args.live:
        matrix = model_compat.run_matrix(report, keys)
        matrix["verificationMode"] = "live-api"
        matrix["liveApiVerified"] = matrix["passed"] == matrix["tested"]
        out = OUT_LIVE
    else:
        matrix = contract_run(report, keys, Path(args.report))
        out = OUT_CONTRACT

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(matrix, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"模式={matrix['verificationMode']} 通过={matrix['passed']}/{matrix['tested']} → {out}")
    for r in matrix["results"]:
        if r["ok"]:
            v = r["result"]
            print(f"  [PASS] {v['vendor']} / {v['model']} · {v['elapsedSec']}s · confidence={v['review']['confidence']}")
        else:
            print(f"  [FAIL] {r['provider']} · {r['error']}")
    if "contractChecks" in matrix:
        print("  契约校验:", json.dumps(matrix["contractChecks"], ensure_ascii=False))
    return 0 if (matrix.get("allChecksPassed") if not args.live else matrix["passed"] == matrix["tested"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
