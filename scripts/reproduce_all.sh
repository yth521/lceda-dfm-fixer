#!/usr/bin/env bash
# 一键复现：环境自检 → 离线单测 → 生成夹具 → 端到端跑全案例 → 多模型兼容矩阵（4/4 + 3/3 通过才退出 0）
set -euo pipefail
cd "$(dirname "$0")/.."
# Windows Python 的 PYTHONPATH 分隔符是 ';'，且需要 Windows 绝对路径
ROOT_WIN="$(python -c 'import os;print(os.getcwd())')"
export PYTHONPATH="${ROOT_WIN}\\src${PYTHONPATH:+;$PYTHONPATH}"

echo "== [1/5] 环境自检（客户端 + 关键 API 是否在线）=="
python scripts/check_env.py

echo
echo "== [2/5] 离线单测（规则引擎 + 多模型兼容层，不需要客户端）=="
python -m unittest discover -s tests -v

echo
echo "== [3/5] 准备基线 + 缺陷夹具（已存在则复用）=="
python scripts/make_fixtures.py

echo
echo "== [4/5] 案例端到端：检测 → 修复 → 原生 DRC 复验 → 报告 =="
python scripts/run_cases.py

echo
echo "== [5/5] 多模型兼容性契约矩阵（同一任务 / 三家 OpenAI 兼容协议）=="
python scripts/model_compat_check.py

echo
echo "全部通过。报告在 out/reports/（*.json + *.html），归档在 evidence/reports/。"
