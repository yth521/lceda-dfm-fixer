#!/usr/bin/env bash
# 一键复现：环境自检 → 离线单测 → 生成夹具 → 端到端跑全案例（4/4 通过才退出 0）
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONPATH="src${PYTHONPATH:+:$PYTHONPATH}"

echo "== [1/4] 环境自检（客户端 + 关键 API 是否在线）=="
python scripts/check_env.py

echo
echo "== [2/4] 离线单测（规则引擎，不需要客户端）=="
python -m unittest discover -s tests -v

echo
echo "== [3/4] 准备基线 + 缺陷夹具（已存在则复用）=="
python scripts/make_fixtures.py

echo
echo "== [4/4] 案例端到端：检测 → 修复 → 原生 DRC 复验 → 报告 =="
python scripts/run_cases.py

echo
echo "全部通过。报告在 out/reports/（*.json + *.html），归档在 evidence/reports/。"
