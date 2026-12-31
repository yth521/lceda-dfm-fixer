# API_NOTES — 本机实测记录

> 原则：只写「查证到的」与「实测过的」，没测过的标「未实测」。

## 环境

| 项 | 值 |
|---|---|
| 日期 | 2026-12-31 |
| 系统 | Windows / Git Bash |
| CLI 路径 | `D:\stm32\lceda-pro\lceda-pro.exe`（已在 PATH） |
| 版本 | `JLCEDA Pro 4.1.128.eafc08c8` |
| doctor | `connected=true`, `versionMatch=true`, `resultChannel=true`, endpoint `JLCEDAProbbb77127` |
| 证据 | `evidence/raw/env_check.json` |

启动服务窗口：`lceda-pro activate`（返回 `{"ok":true,"value":{"status":"activated"}}`）。

## 查证方式

```bash
lceda-pro doc api --search drc
lceda-pro doc api --class-name PCB_Drc
lceda-pro doc api --class-name PCB_Drc --method-name check
lceda-pro doc api --class-name PCB_Drc --method-name checkDetailed
lceda-pro doc api --class-name IPCB_DrcViolation
lceda-pro doc api --class-name IPCB_DrcResult
```

## 原生 DRC

### `PCB_Drc.check(strict, userInterface, includeVerboseError)` — 可见性 beta

- `check(true, false, true)`：返回**分组树**（顶层数组长度是错误**类别数**，不是错误总数），元素可能是字符串或对象。
- `check(true, false, false)`：直接返回布尔值（门禁）。
- `strict` 当前 PCB 统一为严格检查模式。
- 备注原文：`includeVerboseError=true` 时返回分组树，顶层数组长度是错误类别数。

### `PCB_Drc.checkDetailed({ includeGroups? })` — 可见性 beta，ADD since v4.1.93

返回 `IPCB_DrcResult`（展平明细）。**注意**：存在检查失败的规则时以 `INCOMPLETE_RESULT` 错误抛出，不得视为通过。

### `PCB_Drc.getDrcResult()` — beta，不重跑检查，只读最近一次结果

### `IPCB_DrcResult`

| 字段 | 类型 | 说明 |
|---|---|---|
| `state` | `notChecked / checking / passed / failed / incomplete` | 状态 |
| `totalCount` | number | 违规总数 |
| `failedItems` | number | 检查失败的规则数，>0 表示结果不完整 |
| `violations` | `Array<IPCB_DrcViolation>` | 违规明细 |
| `checkedAt` | number? | 最近一次检查时间戳 |
| `groups` | `Array<{name, count}>?` | 仅 `checkDetailed({includeGroups:true})` |

### `IPCB_DrcViolation`

| 字段 | 类型 | 说明 |
|---|---|---|
| `ruleName` | string | 规则名称 |
| `errorType` | string | 错误类型 |
| `layerIds` | number[] | 关联图层 ID |
| `position` | `{x,y}` | 违规位置，单位 **mil** |
| `obj1` / `obj1Type` | string | 第一个关联对象 / 类型 |
| `obj2` / `obj2Type` | string? | 第二个关联对象 / 类型 |
| `explanation` | string | 违规说明 |
| `minDistance` | number? | 最小距离，单位 **10 mil**（换算 mil ×10） |
| `clearance` | number? | 间距要求，单位 **10 mil**（换算 mil ×10） |
| `globalIndex` | string | 图元 ID |

## PCB 图元修改（三类修复目标）

> 全部为 **beta** 可见性；调用参数细节以 `doc api --class-name <类>` 为准。

| 目标 | 类（`eda` 命名空间下的方法） | 关键修改参数 |
|---|---|---|
| 线宽 | `PCB_PrimitiveLine`：`create / delete / modify / get / getAllPrimitiveId / getAll` | `IPCB_PrimitiveLineModifyOptions`：`net`, `layer`, `startX/Y`, `endX/Y`, **`lineWidth`**, `primitiveLock` |
| 过孔 | `PCB_PrimitiveVia`：`modify` 等 | `IPCB_PrimitiveViaModifyOptions`：`net`, `x`, `y`, **`holeDiameter`**, **`diameter`**, `viaType`, `primitiveLock` … |
| 丝印/文本 | `PCB_PrimitiveString`：`modify` 等 | `IPCB_PrimitiveStringModifyOptions`：`layer`, **`x`**, **`y`**, `text`, `fontFamily`, `fontSize`, `lineWidth`, `alignMode`, `rotation`, `reverse`, `expansion`, `mirror`, `primitiveLock` |

通用图元接口 `IPCB_PrimitiveAPI`：`create / delete / modify / get / getPrimitiveId / getAll`（`get`/`getAllPrimitiveId`/`getAll` 签名未展开）。

## 实测结果（2026-12-31，D0/D1）

样本：官方参考工程 `easyeda/using-easyeda-cli-to-design-pcb-with-ai` → `board/rev3-4layer`（`prompt-badge-4layer.eprj3`，4 层）；副本在 `C:/eda-contest/work/d1/inject_v1`。原始输出见 `evidence/raw/d0_*.json`、`d1_*.json`。

### 打开流程（已实测）

```js
await eda.dmt_Project.waitForReady();                    // 重开后直接 getCurrentProjectInfo() 会 undefined
const info = await eda.dmt_Project.getCurrentProjectInfo();
const pcbUuid = info.data[0].pcb.uuid;                    // 66ca923537ac7ac5
const tabId = await eda.dmt_EditorControl.openDocument(pcbUuid); // 只 open 工程不会打开页面
await eda.dmt_EditorControl.waitForDocumentReady(tabId);
```

耗时实测：`open` 0.4–3.3s；打开 PCB 文档 ≈4.7s；`checkDetailed` ≈0.7–1.0s（板上 2475 走线 / 380 过孔 / 295 器件 / 61 文本）。关会话：`lceda-pro session close --session <id> --destroy true`。

### checkDetailed 实测

- `await eda.pcb_Drc.checkDetailed({ includeGroups: true })` 正常返回 `IPCB_DrcResult`；本次 `failedItems: 0`，**未触发 `INCOMPLETE_RESULT`**（该异常只在有检查项失败时抛）。
- 首次检查前 `getDrcResult()` 为 `state:"notChecked"`。
- `groups` 固定 8 组：Clearance Error / Clearance Error in the same footprint / Physical Error / Differential Pair Error / Connection Error / Netlist Error / Panel Interference / Creepage Error。

**基线违规（官方参考工程自带 1 条）：**

```json
{"ruleName":"Import Changes","errorType":"Netlist Error","layerIds":[],"position":{"x":0,"y":0},
 "obj1":"","obj1Type":"Schematic Netlist","obj2Type":"PCB Netlist",
 "explanation":"PCB and schematic netlist does not match. ...","globalIndex":"err0"}
```

**注入线宽违规（把 1 条走线 8mil→3mil）后新增：**

```json
{"ruleName":"copperThickness1oz","errorType":"Track Error","layerIds":[1],
 "position":{"x":258.2685,"y":-713.8565},"obj1":"3fff0820fc7edd7a","obj1Type":"",
 "explanation":"copperThickness1oz","globalIndex":"err0"}
```

- `ruleName` 是**规则键名**（`copperThickness1oz`），不是界面中文名；`errorType` 是类别（`Track Error`）。
- `obj1` = 图元 ID（等于 `getState_PrimitiveId()`）；`obj1Type` 本次为空串。
- `position` 是该线段中点（mil）；`layerIds:[1]` 顶层。

### modify / 保存 / 持久化 实测（线宽）

- `await eda.pcb_PrimitiveLine.modify(id, { lineWidth: 3 })` 生效（单位 **mil**）；modify 返回对象，**须再 `get(id)` 读最新值**。
- 改完必须 `await eda.pcb_Document.save()` 才落盘（`pcb/PCB1.epcb2` 中 `"width":3`）。
- 关会话重新 `open` 后：线宽仍为 3、DRC 仍 2 条 → 持久化 OK。

### DFM（公开版不可用）

- `await eda.pcb_Dfm.getDfmAvailability()` → `{available:false, reason:"NOT_PRIVATE", buildType:"unknown"}`
- `getDfmRules()` 抛 `DFM 仅在私有化构建可用`。
- 结论：**公开版 4.1.128 没有 DFM 检查**，不能用 `PCB_Dfm.checkDfm` 作为违规来源。

### DRC 规则配置实测

- `getCurrentRuleConfiguration()` → `{name, config}`；`config` 8 个分区：`Spacing / Physics / Plane / Expansion / Copper Analysis / Drill Hole Analysis / Silkscreen Analysis / Solder Mask Analysis`。
- 当前配置 `JLCPCB Capability(Two Layers Board)`；共 6 套（Two Layers / Single Layer / Multiple Layers / High Frequency / Aluminum Substrate / Copper Substrate）。
- 关键阈值（当前配置）：
  - `Physics.Track.copperThickness1oz.form.data[1].minValue = 0.127` mm（=5 mil）→ 线宽规则
  - `Physics["Via Size"].form`: `viaOuterdiameterMin = 0.5` mm、`viaInnerdiameterMin = 0.3` mm
  - `Spacing.Safe Spacing.copperThickness1oz.table` 为间距矩阵（Track–Track 0.102mm 等）
  - `Other Spacing.otherClearance.hole2hole = 0.3` mm
  - `Copper Analysis` / `Drill Hole Analysis` / `Silkscreen Analysis` 下各项均为空数组 `[]` → **默认未配置，不会触发丝印/铜宽/钻孔分析类违规**

## 尚未确认

- [x] `eda` 命名空间调用名（`pcb_Drc` / `pcb_PrimitiveLine` / `dmt_EditorControl` / `dmt_Project`）实测可用
- [x] `checkDetailed` 返回展平明细；`failedItems:0` 时不抛异常
- [x] 线宽 modify → get 读回 → save 落盘 → 重开仍在
- [ ] 过孔 modify（D3）；丝印文本 modify + 丝印规则如何配置（D1）
- [ ] 改后其它规则计数是否变化（D4）
- [ ] `obj1Type` 何时非空（走线为空串）
