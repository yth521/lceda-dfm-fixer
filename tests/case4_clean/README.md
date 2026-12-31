# case4_clean（干净基线 → 零动作，不误报）

| 项 | 内容 |
|---|---|
| 输入 | 官方参考工程 `prompt-badge-4layer` 原样（`out/base/rev3-4layer`） |
| 基线违规 | 只有 `Import Changes \| Netlist Error` ×1（PCB 与原理图网表不一致，人工决策项，工具不动） |
| 工具动作 | **零动作**（`plan.ops=[]`、`plan.loops=[]`） |
| 修复后 | 与修复前一致，total 1 → 1 |
| 断言 | 干净基线不得产生任何修复动作；`cleared` 必须为 `{}` |
| 证据 | `evidence/reports/case4_clean.json` / `.html` |
| 状态 | 通过（2026-12-31，客户端 4.1.128） |

复现：`PYTHONPATH=src python scripts/run_cases.py --case case4_clean`
