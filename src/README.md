# src/ 规划（Spike 通过后落代码）

语言：Python 3.10+（本机 3.13）。CLI 调用统一走 `lceda-pro`（JSON 输出）。

| 模块 | 职责 |
|---|---|
| `cli_bridge.py` | 调 `lceda-pro`：`open` / `session close` / `doc api`；统一 JSON 解析与错误处理 |
| `sandbox.py` | 隔离副本：复制工程目录、SHA-256 前后校验、失败回滚 |
| `rules.py` | 规则表：`ruleName → 可修/需人工`、阈值来源、修复策略 |
| `parser.py` | 违规归一化为 `Violation` 数据类；计数守恒（fixed + unresolved + skipped） |
| `repairers/line_width.py` | 线宽不足 → `PCB_PrimitiveLine.modify(lineWidth=...)` |
| `repairers/via.py` | 过孔孔径 → `PCB_PrimitiveVia.modify(holeDiameter=..., diameter=...)` |
| `repairers/silk.py` | 丝印文本压焊盘/出框 → `PCB_PrimitiveString.modify(x=..., y=...)` |
| `verify.py` | 复验：重跑原生 DRC，断言目标规则归零且其它规则不增 |
| `report.py` | 离线单文件 HTML 报告（before/after 对照 + 逐条证据） |
| `cli.py` | 入口：`scan` / `fix` / `verify` |

约定：

- 任何修改只发生在副本目录，原工程只读。
- 修复器只做确定性修改；不确定的一律进 `unresolved[]` 并写原因。
- 原始 CLI 返回一律原样落 `evidence/raw/`，加工结果另存 `evidence/`。
