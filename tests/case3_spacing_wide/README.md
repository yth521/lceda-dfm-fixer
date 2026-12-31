# case3_spacing_wide（过宽走线挤间距 → 二分收窄 + 每步原生复验）

| 项 | 内容 |
|---|---|
| 注入方式 | 在官方参考工程干净副本上，把走线 `3fff0820fc7edd7a`（LROW0，8mil）加宽到 **40mil**（不改连通性，无 No Connection 副作用） |
| 修复前 | `copperThickness1oz \| Safe Spacing` ×5（Track–Track 3、Track–Via 1、Track–Copper Region(Filled) 1）+ 基线网表 ×1 |
| 工具动作 | `R3_SPACING_NARROW`：同一走线在 ≥2 条间距违规里肇事 → 二分 `[5, 40]`mil，每步复跑原生 DRC，取仍能通过的最大宽度 **8.29mil**（共 8 步：min=5 通过 → 22.5 失败 → 13.75 失败 → 9.38 失败 → 7.19 通过 → 8.29 通过 → 8.84 失败 → 8.57 失败） |
| 修复后 | `Safe Spacing` 0 条；只剩基线网表不一致 ×1 |
| 没被自动处理的 | 同一批违规里的 3 条邻线只各出现 1 次 → 不认定为「过宽肇事」，写进 `plan.skipped` 交人工（不猜） |
| 证据 | `evidence/reports/case3_spacing_wide.json` / `.html` |
| 状态 | 通过（2026-12-31，客户端 4.1.128） |

复现：`PYTHONPATH=src python scripts/run_cases.py --case case3_spacing_wide`
