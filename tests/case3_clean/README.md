# case3_clean

**目标**：一个**没有违规**的 `.eprj3` 工程（正面/空对照）。

| 项 | 内容 |
|---|---|
| 输入 | 本目录内工程（待放入） |
| `scan` 期望 | `violations` 为空（或 `totalCount == 0`） |
| `fix` 期望 | 不做任何修改，仍正常生成报告（「零违规」也应有 before/after 输出） |
| 证据 | `evidence/case3_before.json` / `evidence/case3_after.json` |
| 状态 | 待做（D0 后补） |
