# 目标验收表

> 立项目标的逐条可核验版本。**状态列只允许**：`待做` / `进行中` / `通过` / `不通过` / `放弃（写明原因）`。
> 「通过」必须有可检查的证据路径，不接受「口头完成」。

## 主线验收（A 方案：修-验闭环）

| ID | 目标 | 判定方式（机器/人工可核验） | 状态 | 证据 |
|---|---|---|---|---|
| A1 | 只读体检：一条命令对 `.eprj3` 工程跑**原生 DRC**，输出结构化违规 JSON（`ruleName`/`errorType`/`layerIds`/`position`/`obj1`/`obj1Type`/`obj2`/`obj2Type`/`minDistance`/`clearance`/`explanation`），并附当前规则阈值（最小线宽、最小孔径、最小外径，读自工程配置而非写死） | `python -m lceda_fixer run --no-fix` 退出码 0；JSON 字段齐套；工程目录 SHA-256 前后不变 | 通过 | [evidence/reports/case4_clean.json](../evidence/reports/case4_clean.json) |
| A2 | 自动修复「线宽不足」（`copperThickness1oz / Track Error`）：把走线 `lineWidth` 补到规则下限 | 修复后该 `(ruleName,errorType)` 计数为 0，总违规数下降 | 通过 | [case1_line_width.json](../evidence/reports/case1_line_width.json)：3mil → 5mil；total 2 → 1 |
| A3 | 自动修复「过孔尺寸不足」（`viaSize / Via Size`）：把 `holeDiameter` / `diameter` 补到 0.3 / 0.5mm 下限 | 同上 | 通过 | [case2_via_size.json](../evidence/reports/case2_via_size.json)：hole 6 → 12（客户端读回 12）；total 2 → 1 |
| A4 | 自动修复「间距违规」（`Safe Spacing`）：对在同组违规里反复肇事的过宽走线**二分收窄**，每步原生 DRC 复验，低于最小线宽仍不过则回滚 | 同上；复验轨迹落盘（每步宽度与剩余违规数） | 通过 | [case3_spacing_wide.json](../evidence/reports/case3_spacing_wide.json)：40mil → 8.29mil（8 步），5 条间距违规清零 |
| A4-原 | ~~丝印文本压焊盘/出框~~ | 公开版无原生可复验规则 | **放弃** | 实测：`PCB_PrimitiveString.modify` 生效，但把丝印文本移到过孔正上方后 DRC 无任何丝印类报告；`Silkscreen Analysis` 三项属 DFM 专属（公开版 `NOT_PRIVATE`）。见 [API_NOTES.md](API_NOTES.md) |
| A5 | 修不动的**显式标「需人工」**，不静默丢弃 | 报告 `plan.skipped` 逐条给原因；计数守恒：`before.totalCount == cleared 合计 + after.totalCount` | 通过 | 3 个案例的 `plan.skipped` 与 `summary` |
| A6 | 原工程只读，修改只发生在隔离副本；原工程目录树 SHA-256 前后一致 | 报告 `source.originalUntouched == true` | 通过 | 4 份报告的 `source` 段 |
| A7 | 不引入新违规：复验时目标规则归零，其它规则计数不增加 | `after.violations` 只剩基线自带的 1 条网表不一致 | 通过 | `summary.json` 的 `remaining` 全为 `{'Import Changes \| Netlist Error': 1}` |
| A8 | 生成离线单文件中文 HTML 报告：改前/改后对照 + 逐条证据链 | 文件存在、无外链资源 | 通过 | [evidence/reports/case3_spacing_wide.html](../evidence/reports/case3_spacing_wide.html) 等 4 份 |
| A9 | 案例一键复现（`scripts/reproduce_all.sh`） | 执行退出码 0，重新生成 reports | 通过 | 脚本末尾断言 `4/4 通过`；本次运行耗时约 106s |
| A10 | 失败安全：修复中途异常时回滚副本，不产出「半成品 after」 | 注入故障测试：副本恢复原样，命令非 0 退出并说明原因 | 待做 | 目前只有「单条走线二分失败回滚原线宽」这一级；整轮回滚未实现 |
| A11 | 多模型兼容性解释层：同一任务 / 同一 prompt / 同一 JSON schema 适配 WorkBuddy（腾讯混元）、DeepSeek、MiniMax；模型只读报告、不参与改图 | `scripts/model_compat_check.py` 退出码 0，三家均通过请求构造、响应解析（Markdown 代码块 / `reasoning_content` / `base_resp`）与 schema 校验；`sameTaskPromptForAllVendors=true` | 通过（协议契约回放） | [model_compat_matrix.json](../evidence/raw/model_compat_matrix.json)：3/3（含契约校验全 true）；[case3_model_compat.html](../evidence/reports/case3_model_compat.html)「六、多模型复核解释层」；云端真实推理需各自 API Key 后跑 `--live`，当前未虚报为云端实测 |

## 备选验收（B 方案：改版回归守护，仅在 Spike No-Go 时启用）

> 2026-12-31 结论为 Go，B 方案**不启用**，保留备查。

| ID | 目标 | 判定方式 | 状态 | 证据 |
|---|---|---|---|---|
| B1 | 两版工程对比：列出新增/消失/未变的 DRC 违规（只读） | 给两份 DRC JSON，输出新增违规清单 | 未启用 | — |
| B2 | CI 门禁：新增违规数 > 0 时非 0 退出 | 脚本断言 | 未启用 | — |

## 非目标（明确不做，写进 README 限制）

- 不做电路仿真、不做 AI 自动布线、不做铺铜优化。
- 不做「全自动修一切」：一轮只做 3 条规则（线宽、过孔、间距收窄），修不动就标「需人工」并写原因。
- 不碰原理图、不处理网表不一致（`Import Changes`）：那是「更新 PCB」的人工决策。
- 不碰锁定的图元。
- 不承诺替代 DFM：公开版没有 DFM 检查（`PCB_Dfm` 仅私有化构建可用）。

## 备注

- 官方评审按统一模板对照立项目标核验，**立项书里的每一条目标都要能在本表找到对应行**。
- 状态变更当天同步写 [DEVLOG.md](DEVLOG.md)。
