# case2_via_size（过孔孔径不足 → 补到最小孔径）

| 项 | 内容 |
|---|---|
| 注入方式 | 在官方参考工程干净副本上，把过孔 `f089b4f6b702e8a4`（3V3 网络，原 hole=12mil / dia=20.6mil）的 `holeDiameter` 改成 **6mil** |
| 修复前 | `viaSize \| Via Size` ×1 + 基线自带 `Import Changes \| Netlist Error` ×1 |
| 工具动作 | `R2_VIA_SIZE`：`holeDiameter` 6 → 11.9mil（读自 `viaInnerdiameterMin=0.2999994mm`；客户端读回 **12**，内部取整）；外径 20.6mil 已合规不动 |
| 修复后 | `Via Size` 0 条；只剩基线网表不一致 ×1 |
| 证据 | `evidence/reports/case2_via_size.json` / `.html` |
| 状态 | 通过（2026-12-31，客户端 4.1.128） |

> 原 `case2_via_silk` 中「丝印」一项已按实测删除：公开版没有可复验的丝印规则（见 `docs/API_NOTES.md` 丝印负结果）。

复现：`PYTHONPATH=src python scripts/run_cases.py --case case2_via_size`
