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

## 尚未确认（Spike 要回答）

- [ ] `eda` 命名空间里实际调用名（`eda.pcb_Drc.check`？`eda.pcb_PrimitiveVia.modify`？）— 待用 `invoke` / 真实运行确认。
- [ ] `checkDetailed` 是否会真的返回展平明细与 `INCOMPLETE_RESULT` 的触发条件。
- [ ] `modify` 的返回值、是否需要先 `getAll` 拿 ID、是否需要保存/刷新。
- [ ] 修改后原生 DRC 是否立刻反映（是否需要重新布线/重铺铜）。
- [ ] 丝印文本压焊盘/出框属于哪一类 DRC/DFM 规则（ruleName 待实测）。
- [ ] 单位确认：`position` mil、`minDistance/clearance` ×10 mil，写入时是否也用 mil。
