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
- [x] 过孔 modify（D3）：孔径/外径均生效并落盘
- [x] 丝印文本 modify 生效，但**原生 DRC 不检查丝印**（DFM 专属，公开版不可用）→ 丝印移出范围
- [x] 改后其它规则计数不增加（除基线网表不一致）（D4）
- [x] `obj1Type`：`Track Error` / `Via Size` 为空串（靠 `errorType` 判类型）；间距类才有 `Track` / `Via` / `Copper Region(Filled)` / `SMD Pad`
- [x] 间隔类违规 `Safe Spacing` 可触发，且 `minDistance` / `clearance` 单位为 **10 mil**（0.40157 ⇒ 4.0157mil）
- [x] 校验单位与浮点：阈值来自规则配置（mm），换算 mil 要向上取 0.1mil（0.127→5.0、0.2999994→11.9、0.499999→19.7）


## 第二轮实测（2026-12-31 下午：D3 过孔 / 丝印 / 间距）

样本：官方参考工程干净副本（`out/base/rev3-4layer`）；客户端仍为 4.1.128。

### 过孔（D3）—— `viaSize / Via Size`

- 基线 380 个过孔全部 `hole=12mil, dia=20.6mil`（正卡在 0.3 / 0.5mm 下限上方 → 注释：JLC 常规 0.3/0.6 工艺）。
- 读取器（`PCB_PrimitiveVia` 返回对象上的 `getState_*`，文档未列但实测存在）：
  `getState_PrimitiveType / PrimitiveId / Net / X / Y / HoleDiameter / Diameter / ViaType / DesignRuleBlindViaName / SolderMaskExpansion / PrimitiveLock`。**单位 mil**。
- `modify(id, { holeDiameter: 6 })` → 读回 hole=6、dia=20.6；`checkDetailed` 新增 1 条：
  `{"ruleName":"viaSize","errorType":"Via Size","layerIds":[12],"position":{"x":2146.06,"y":-1215.824},"obj1":"f089b4f6b702e8a4","obj1Type":""}`（`position` = 过孔中心，`obj1Type` 为空串）
- 再 `modify(id, { holeDiameter: 12, diameter: 12 })` → 同样只报 1 条 `viaSize`（内/外径不足共用同一 `ruleName`，要靠读状态+阈值判断具体哪项不足）。
- `pcb_Document.save()` 后 `pcb/PCB1.epcb2` 中该过孔为 `"holeDiameter":12,"viaDiameter":12`。
- 修复目标值：孔径 `ceil_0.1(0.2999994mm)=11.9`、外径 `ceil_0.1(0.499999mm)=19.7`；实跑时把 hole 写 11.9 客户端读回 **12**（内部会取整），DRC 清零。

### 丝印（D1，负结果）

- `PCB_PrimitiveString` 读取器：`getState_PrimitiveType / PrimitiveId / Layer / X / Y / Text / FontFamily / FontSize / LineWidth / AlignMode / Rotation / Reverse / Expansion / Mirror / PrimitiveLock`（单位 mil）。
- 基线 61 个文本：图层 `L3` 50 个、`L4` 11 个（顶层/底层丝印）。
- 把 "0" 文本从 (350,-112) `modify` 到过孔中心 (2146.06,-1215.824) → 读回一致，`save()` 落盘（`epcb2` 中 `"layerId":3,"x":2146.06,...`）。**但 DRC 结果无任何丝印类违规**。
- 原因：客户端 `drcWorker.js` 中丝印三项对应 `DFM_SILKSCREEN_2_PAD / DFM_SILKSCREEN_2_HOLE / DFM_SILKSCREEN_LINE_WIDTH`，属 DFM 错误族；且 `PCB_Drc.getCurrentRuleConfiguration().config.Silkscreen` 三个数组默认为 `[]`（未配置）。公开版 DFM `available:false`（`NOT_PRIVATE`）。
- **结论：丝印与 DFM 类违规在公开版没有「原生可复验」通道，不做；第三类规则改为间距。**

### 间距（D3b）—— `Safe Spacing`

两种注入方式对比：

| 注入 | 结果 | 副作用 |
|---|---|---|
| 把一条短走线平移到邻线旁 2mil | 得到 `Safe Spacing`（obj1/obj2 都是 Track，`minDistance`=0.2、`clearance`=0.40157） | 同时产生多条 `Common / No Connection`（原焊盘失联）→ 不宜做夹具 |
| 把同一条走线加宽到 40mil | 得到 5 条 `Safe Spacing`：Track–Track ×3、Track–Via ×1、Track–Copper Region(Filled) ×1 | **无副作用**（不改连通性）→ 选它做夹具 |

- `errorType` = `Safe Spacing`，`ruleName` = `copperThickness1oz`；`obj1Type/obj2Type` 此时非空：`Track` / `Via` / `Copper Region(Filled)` / `SMD Pad`。
- 字段单位：`clearance 0.40157` ⇒ 4.0157mil（=0.102mm，间距矩阵 Track–Track）；铺铜间距 `1` ⇒ 10mil；过孔 `0.59843` ⇒ 5.9843mil。
- 缺口模型：缩窄走线只能把间隙按「非平行几何」放大一部分，**线性模型不成立**（40→19.5mil 只让 3 条 Track–Track 违规的 `minDistance` 从 0 升到 0.1998）。所以不做公式反解，改为**二分 + 每步原生 DRC**：
  - 先探底：收到最小线宽 5mil 必须能过（侦察是否「不是过宽问题」）；
  - 再在 `[5, 当前宽]` 二分（精度 0.5mil，最多 10 轮，实测 8 轮内收敛），保留「仍能通过」的最大宽度；
  - 40mil → 8.29mil；每步耗时 ≈ 0.7–1.3s（整轮约 6s）。

### 编排踩过的坑（写进 bridge/pipeline）

1. **`open --path` 必须传绝对路径**：传相对路径时 CLI 照样返回 `sessionId`，但客户端按自己的 cwd 解析，项目树永远不就绪（`getCurrentProjectInfo()` 拿不到 `data[0].pcb.uuid`，轮询 20s 后报「工程树未就绪」）。
2. **每个会话的第一个载荷要负责「把 PCB 文档打开到就绪」**：`analyze.js` 里 `waitForReady()` → 轮询 `getCurrentProjectInfo().data[0].pcb.uuid` → `openDocument` → `waitForDocumentReady`。没开 PCB 文档直接调 `PCB_Drc.checkDetailed` 会报 `扩展 API 不可用：指定的主题消息在对应的画布内没有相关订阅`。
3. `invoke` 的 `ok:true` 只代表代码跑了，不代表业务成立；载荷里出错要 `throw`，桥接层把 `ok:false` 变异常。
4. `--args` 是 JSON 对象，载荷里读 `__CLI__.args`；载荷文件用 `--code-file` 传（命令行长度上限约 32KB）。

### 多模型兼容协议（2027-01-01 核对官方 API 文档）

| 厂商 | OpenAI Chat Completions 端点 | 默认模型（2027-01 有效） | 响应差异 / 解析要点 |
|---|---|---|---|
| WorkBuddy（腾讯混元 / TokenHub） | `https://api.hunyuan.cloud.tencent.com/v1/chat/completions` | `hunyuan-turbos-latest` | 标准 `choices[0].message.content`；密钥兼容 `HUNYUAN_API_KEY` |
| DeepSeek | `https://api.deepseek.com/chat/completions` | `deepseek-v4-flash`（`deepseek-chat`/`deepseek-reasoner` 已公告 2026-07-24 弃用） | 可能带 `reasoning_content`；输出可能包 ```json``` 代码块 |
| MiniMax | `https://api.minimax.io/v1/chat/completions`（国内 `api.minimax.cn/v1`） | `MiniMax-M4` | 带 `reasoning_content` 与 `base_resp.status_code`（非 0 要判业务失败）；`response_format:json_object` 仅 M4 支持 |

- 三家统一用标准库 `urllib.request` 发 POST，零第三方 SDK；`Authorization: Bearer <key>`，密钥只从环境变量读、不落盘。
- 统一 schema：`root_cause`、`fix_summary`、`residual_risks`、`manual_actions`、`confidence`（0~1）；解析时从 Markdown 代码块或前后散文中提取 JSON 对象，只取白名单字段。
- **安全边界**：模型只吃 `report_facts()` 压缩后的报告事实，绝不参与 `rules.plan` / `apply.js`；调用失败仅记录 `ok:false`，不影响确定性修复闭环。
- 证据分级：归档 `model_compat_matrix.json` 为**本地协议契约回放**（真实 CLI + 真实 HTTP 客户端 + 三家真实响应格式差异），不冒充云端真实推理；自备 API Key 后运行 `scripts/model_compat_check.py --live` 可补云端实测。
