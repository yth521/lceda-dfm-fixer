#!/usr/bin/env python3
"""环境自检：确认本机 lceda-pro CLI 可用、服务端已连接、版本匹配。

用法：
    python scripts/check_env.py

退出码：0 = 全部通过；1 = 有检查项失败。
报告会写到 evidence/raw/env_check.json。
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# 常见安装位置（找不到时作为兜底）
_CANDIDATES = [
    r"D:\stm32\lceda-pro\lceda-pro.exe",
    r"C:\Program Files\LCEDA-Pro\lceda-pro.exe",
    r"C:\Program Files\嘉立创EDA(专业版)\lceda-pro.exe",
]


def find_cli() -> str | None:
    """定位 lceda-pro 可执行文件：环境变量 > PATH > 常见安装路径。"""
    env_cli = os.environ.get("LCEDA_PRO_CLI")
    if env_cli and Path(env_cli).exists():
        return env_cli
    which = shutil.which("lceda-pro")
    if which:
        return which
    for c in _CANDIDATES:
        if Path(c).exists():
            return c
    return None


def run_cli(cli: str, *args: str, timeout: int = 90) -> tuple[int, str, str]:
    """执行 CLI，返回 (returncode, stdout, stderr)。Windows 下强制 UTF-8 读取。"""
    proc = subprocess.run(
        [cli, *args],
        capture_output=True,
        timeout=timeout,
    )
    out = proc.stdout.decode("utf-8", errors="replace")
    err = proc.stderr.decode("utf-8", errors="replace")
    return proc.returncode, out, err


def extract_json(text: str) -> dict | None:
    """从 CLI 输出里取出第一个合法的 JSON 对象（前面可能有空行/日志噪音）。"""
    decoder = json.JSONDecoder()
    for i, ch in enumerate(text):
        if ch == "{":
            try:
                obj, _ = decoder.raw_decode(text[i:])
                if isinstance(obj, dict):
                    return obj
            except json.JSONDecodeError:
                continue
    return None


def main() -> int:
    checks: list[dict] = []

    def add(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")

    cli = find_cli()
    if not cli:
        add("locate lceda-pro", False, "未找到 lceda-pro；请安装嘉立创EDA专业版或设置环境变量 LCEDA_PRO_CLI")
        _write_report(checks, None)
        return 1
    add("locate lceda-pro", True, cli)

    # 1) 版本（--help 的首行）
    rc, out, err = run_cli(cli, "--help")
    m = re.search(r"JLCEDA Pro\s+([0-9][\w.\-]*)", out + "\n" + err)
    version = m.group(1) if m else None
    add("cli responds", rc == 0 and bool(m), f"version={version or 'unknown'}")

    # 2) doctor：服务端连接状态
    rc, out, err = run_cli(cli, "doctor")
    doc = extract_json(out) or {}
    val = doc.get("value") or {}
    add("server connected", bool(val.get("connected")), f"endpoint={val.get('endpoint')}")
    add("version match", bool(val.get("versionMatch")),
        f"bridgeVersion={val.get('bridgeVersion')} clientVersion={version}")
    add("result channel", bool(val.get("resultChannel")), f"resultChannel={val.get('resultChannel')}")

    _write_report(checks, version, doctor=val)

    failed = [c["name"] for c in checks if not c["ok"]]
    if failed:
        print("\n未通过：" + ", ".join(failed))
        if "server connected" in failed:
            print("提示：先运行 `lceda-pro activate` 启动客户端服务窗口，再重跑本脚本。")
        return 1
    print("\n全部通过。")
    return 0


def _write_report(checks: list[dict], version: str | None, doctor: dict | None = None) -> None:
    out_dir = ROOT / "evidence" / "raw"
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "checkedAt": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "version": version,
        "doctor": doctor or {},
        "checks": checks,
    }
    (out_dir / "env_check.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    sys.exit(main())
