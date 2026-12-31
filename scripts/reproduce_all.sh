#!/usr/bin/env bash
# 一键复现（最终形态）。当前只有「环境自检」可用，案例脚本在 Spike 通过后接入。
set -euo pipefail
cd "$(dirname "$0")/.."

echo "== [1/3] 环境自检 =="
python scripts/check_env.py

echo
echo "== [2/3] 单元测试 =="
if ls tests/test_*.py >/dev/null 2>&1; then
  python -m pytest -q tests
else
  echo "跳过：tests/test_*.py 尚未实现（Spike 通过后补）"
fi

echo
echo "== [3/3] 案例复现 =="
echo "跳过：scan / fix / verify 尚未实现（Spike 通过后补）"
