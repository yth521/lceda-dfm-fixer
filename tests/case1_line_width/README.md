# case1_line_width（线宽不足 → 补到最小线宽）

| 项 | 内容 |
|---|---|
| 注入方式 | 在官方参考工程 `prompt-badge-4layer` 干净副本上，把走线 `3fff0820fc7edd7a`（LROW0，8mil）改成 **3mil** |
| 修复前 | `copperThickness1oz \| Track Error` ×1 + 基线自带 `Import Changes \| Netlist Error` ×1 |
| 工具动作 | `R1_TRACK_WIDTH`：`lineWidth` 3 → 5mil（读自 `Physics.Track.copperThickness1oz.form.data.1.minValue=0.127mm`，向上取 0.1mil） |
| 修复后 | `Track Error` 0 条；只剩基线网表不一致 ×1 |
| 证据 | `evidence/reports/case1_line_width.json` / `.html` |
| 状态 | 通过（2026-12-31，客户端 4.1.128） |

复现：`PYTHONPATH=src python scripts/run_cases.py --case case1_line_width`
