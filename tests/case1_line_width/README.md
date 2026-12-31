# case1_line_width

**目标**：一个真实触发「走线线宽小于设计规则」违规的 `.eprj3` 工程。

| 项 | 内容 |
|---|---|
| 输入 | 本目录内工程（待放入；也可写作脚本生成方式） |
| `scan` 期望 | 原生 DRC 报出该 `ruleName` 至少 1 条，带 `obj1` / `position` |
| `fix` 期望 | 该 `ruleName` 计数归 0，**其它规则计数不增加** |
| 证据 | `evidence/case1_before.json` / `evidence/case1_after.json` |
| 状态 | 待做（D0/D2 补齐） |
