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

## 进度（2026-12-31 更新）

| 天 | 状态 | 实测结果 |
|---|---|---|
| D0 | ✅ | 官方参考工程 `prompt-badge-4layer` 可开可跑 `checkDetailed`（0.7s，无异常）；**自带 1 条违规**：`Import Changes / Netlist Error`（PCB 与原理图网表不一致，非几何类）。结论：**不能直接当几何违规样本**；可作「干净基线 + 1 条需人工」样例。 |
| D1 | ❌ 负结果（已改设计） | `PCB_PrimitiveString.modify` 生效（丝印文本 "0" 从 (350,-112) 移到过孔正上方并落盘），但**原生 DRC 不报任何丝印违规**：`Silkscreen Analysis` 三项规则默认空数组，且其错误类型属于 `DFM_SILKSCREEN_*`（DFM 模块，公开版 `NOT_PRIVATE`）。→ **丝印移出「原生可复验」范围**，第三类规则改为间距（见 D3b）。 |
| D2 | ✅ 提前完成 | 副本上把 LROW0 一条 8mil 走线 `modify(lineWidth:3)` → DRC 新增 `copperThickness1oz / Track Error`（`obj1`=图元 ID）；`save()` 落盘；重开后仍 3mil、DRC 仍 2 条。 |
| D3 | ✅ | 380 个过孔全为 `hole=12mil / dia=20.6mil`（恰在 0.3 / 0.5mm 下限之上）。把 `f089b4f6b702e8a4` 孔径改 6mil → DRC 新增 `viaSize / Via Size`（`obj1`=过孔 ID，position=过孔中心）；再试外径 12mil → 同样 `viaSize`；`save()` 落盘。 |
| D3b | ✅（新增） | 间距：把同一条走线加宽到 40mil → DRC 新增 5 条 `copperThickness1oz / Safe Spacing`（Track–Track 3、Track–Via 1、Track–Copper Region 1），`minDistance`/`clearance` 可读（单位=10mil：cl=0.40157 ⇒ 4.0157mil）；按缺口缩到 19.5 未清零，改用**二分收窄 + 每步原生复验** → 40mil 收到 8.29mil 后 5 条全清（8 步轨迹留证）。 |
| D4 | ✅ | 三类修复后，除基线自带的 1 条 `Import Changes`（网表不一致，本工具不处理）外**无其它规则增加**；`obj1`/`obj2` 与图元 ID 的对应关系确认：`Track Error`/`Via Size` 的 `obj*Type` 为空串只能靠 `errorType` 判类型，间距类才有 `obj*Type`。 |
| D5 | ✅ | 正式原型落地（`src/lceda_fixer/` + `src/payloads/`）：`python -m lceda_fixer run --project <eprj3>` 一条命令跑「拷贝副本 → analyze → plan → apply → 原生复验 → JSON + 离线中文 HTML 报告」；4 个案例 4/4 通过，原件 SHA-256 前后一致。 |
| D6 | ✅ 提前 | 结论 **Go**（见下）。 |

**新发现（影响方案）**：`PCB_Dfm` 仅私有化构建可用，公开版 `getDfmAvailability()` 返回 `{available:false, reason:"NOT_PRIVATE"}`；`Copper Analysis / Drill Hole Analysis / Silkscreen Analysis` 规则默认全为空数组（未配置）。→「DFM 修复」不可行，主线只能走**原生 DRC** 的可见规则（间距矩阵、线宽、过孔尺寸、孔到孔）。

## 结论

- 状态：**通过（Go）**，2026-12-31 提前完成，原定 01-07 的缓冲期改用于扩案例与打磨
- 结论：**A 方案可行，按「原生 DRC 的三类可确定修复违规」立项**：
  1. `R1_TRACK_WIDTH` 线宽不足（`copperThickness1oz / Track Error`）→ 补到规则最小线宽（3 → 5 mil，复验清零）
  2. `R2_VIA_SIZE` 过孔尺寸不足（`viaSize / Via Size`）→ 孔径/外径补到 0.3 / 0.5mm 下限（6 → 12 mil，复验清零；落盘读回 12）
  3. `R3_SPACING_NARROW` 间距违规（`Safe Spacing`）→ 对「同一条走线在多条间距违规里肇事」者**二分收窄**，每步原生复验，低于最小线宽仍不过则回滚交人工（40 → 8.29 mil，5 条清零，8 步轨迹）
- Go 判据对照：① ≥2 类可修复且有原生复验 → 3 类 ✅；② 修改持久化 → `save()` 后 `epcb2` 含新值、重开仍生效 ✅；③ 原工程零写入 → 副本操作 + 目录树 SHA-256 前后一致 ✅
- **明确不做（写进限制）**：丝印类（DFM 专有，公开版无原生可复验手段）；网表不一致（`Import Changes`，需人工同步）；单对一对的孤立间距（不猜，交人工）；锁定图元
- 依据：`evidence/reports/case1_line_width.json`、`case2_via_size.json`、`case3_spacing_wide.json`、`case4_clean.json`、`summary.json`（含离线 HTML 版）；原始探针输出 `evidence/raw/`
