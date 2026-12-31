# 7 天可行性 Spike（D0–D6）与 Go/No-Go

> 截止：**2027-01-07**（D6 出结论）。目的只有一个：**确认能不能程序化改 PCB 图元，并用原生 DRC 复验出效果**。
> 每天做完在 [DEVLOG.md](DEVLOG.md) 记 4 行；API 细节同步进 [API_NOTES.md](API_NOTES.md)。

| 天 | 日期 | 目标 | 通过标准 | 失败信号 |
|---|---|---|---|---|
| D0 | 12-31–01-01 | 拿到一个**会触发违规的真实 `.eprj3` 工程**（官方示例/参考工程或自查）；打通 `open → checkDetailed → 落盘 JSON → 关会话` | 得到非空 `violations[]`，字段与 `IPCB_DrcViolation` 对得上 | `checkDetailed` 抛 `INCOMPLETE_RESULT` 或返回空却明知有违规 |
| D1 | 01-02 | 丝印文本：`PCB_PrimitiveString.modify` 改一个文本的 `x/y`，保存、重开确认持久化 | 修改落盘、重开后仍生效；原生 DRC 可继续跑 | 无可用文本图元 ID，或 modify 无效果/被拒 |
| D2 | 01-03 | 线宽：`PCB_PrimitiveLine.modify` 改 `lineWidth` | 某条走线的线宽在工程里确实变了 | modify 参数不生效或需要额外刷新 |
| D3 | 01-04 | 过孔：`PCB_PrimitiveVia.modify` 改 `holeDiameter` / `diameter` | 过孔孔径确实变了 | 同上 |
| D4 | 01-05 | **复验对齐**：改完后重跑原生 DRC，目标违规消失；建立 `violation.obj1/globalIndex → 图元 ID` 的映射 | 至少 1 类违规做到「改前有 → 改后无」，其它规则计数不增加 | 改完 DRC 不消失（说明改的对象/阈值理解错了） |
| D5 | 01-06 | **最小闭环**：脚本「取违规 → 修 1 条 → 复验 → 输出 before/after JSON」，原工程 SHA-256 不变 | 一条命令跑通，证据落 `evidence/` | 无法保证原工程只读 / 流程走不完 |
| D6 | 01-07 | 出结论，写进本文件 + DEVLOG | 二选一 | — |

## Go / No-Go 判据

**Go（按 A 方案立项并继续）**：同时满足
1. 至少 **2 类** 违规可程序化修复，且有**原生 DRC 复验**证据（改前有、改后无、其它不增加）；
2. 修改能持久化（保存后重开仍在）；
3. 原工程零写入（SHA-256 一致）。

**No-Go（转 B 方案「改版回归守护」，只读）**：
- 图元 modify 不生效 / 权限受阻 / 风险不可控。
- B 方案同样可交作品（两版工程对比 + CI 门禁），且零写入风险。

## 结论

- 状态：**进行中**
- 结论：（待 D6 填写）
- 依据：（待填：证据文件路径）
