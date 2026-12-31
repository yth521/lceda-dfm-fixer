# 与官方工具 / 竞品的差异说明

> 目的：说明「为什么不是重复造轮子」，也是防「高度雷同」的自我检查。
> 以下信息来自公开 README / 贴文（截至 2026-12-31），**未经主办方复核**，竞品数据为其自述。

## 官方开源（easyeda 组织）

| 项目 | 它做了什么 | 与本工具的关系 |
|---|---|---|
| `easyeda/eext-jlc-order-dfm-checker` | 18 项 PCB DFM + 7 项 SMT DFM 检查；按嘉立创官方工艺参数取阈值；可点击定位 | **只读**、GUI 内、只导出 `.txt`、阈值固定不可配 → 本工具补「改掉 + 复验」 |
| `easyeda/easyeda-schematic-review-skill` | 原理图 55 条规则（R001–R060）+ AI 审查 + 离线 HTML + 标注截屏 | 只读；不做 PCB / 布线 / SI / 仿真 → 不在同一层 |
| `easyeda/easyeda-eprj3-skill` | 从 `design.json` 生成工程：`build.js` + 五道检查门（validate/erc/lint-layout/drc/intent）+ `autofix.js`（只修 NC/去耦）+ `padcheck.js` | 面向「从零生成」，不是「修已有工程的原生 DRC 违规再复验」 |
| `easyeda/easyeda-cli-skill`、`eext-run-api-gateway` | 驾驶层（CLI / MCP） | **复用，不竞争**：本工具就是建在 CLI 之上 |

## 社区作品（公开贴文自述，未经复核）

| 项目 | 方向 | 与本工具的关系 |
|---|---|---|
| `pcb-doctor` | 投板前 5 阶段 60 项检查、11 个 MCP 工具 | 只读；README 明确「不做 PCB 自动改线/铺铜」 |
| `TraceTune` | 7 类 SI 约束、IPC-2141 阻抗、蛇形等长、原生 DRC FAIL→PASS、SARIF CI | 对象是「按约束生成的等长走线」，不是通用违规修复 |
| `OhmWatch` / `清平调` | 上电时序 / 仿真方向 | 不同赛道方向 |
| `PinBridge-EDA` / `BoardCraft` 等 | 原理图 / 板级生成方向 | 不同赛道方向 |

## 我们补的缺口（一句话）

**「确定性修复 + 原生 DRC 二次复验 + 可回滚」的闭环**——目前公开可见的工具都是「检查/报告」，没有把「改掉可确定性修复的工艺违规并证明没改坏」做成可复现命令。

## 边界声明（诚实）

- 只处理**能确定性修复**的违规类别（首发：线宽不足、过孔尺寸、过宽走线的间距收窄）；其它只报告并标原因。
- **丝印移出范围**：实测公开版 `PCB_Dfm` 为 `NOT_PRIVATE`，丝印三项属 `DFM_SILKSCREEN_*`，把丝印文本移到过孔正上方原生 DRC 也不报——没有「原生可复验」就宁可不做（原计划第三类已换成间距规则，见 `SPIKE_PLAN.md`）。
- 修复依赖 PCB 图元修改 API，当前文档标注为 `beta`；Spike（2026-12-31）已实测可行并判 Go，B 方案（只读回归守护）保留备查。
- 若官方后续发布同类能力（如 DFM 自动修复），本工具会调整定位并在 README 更新说明。

## 实测对照（2026-12-31 之后可复核）

| 维度 | 官方 DFM 插件 | `pcb-doctor` / `TraceTune` | 本工具 |
|---|---|---|---|
| 形态 | GUI 扩展 | MCP / CLI | CLI（`python -m lceda_fixer run`）+ 可被 CI 调 |
| 是否改版图 | 否 | 否（README 明说） | **是**（只在副本，原件 SHA-256 存证） |
| 复验方式 | 无 | 各自内部检查 | **同一套原生 `PCB_Drc.checkDetailed` 二次复验** |
| 复验不过 | — | — | **回滚**（R3 收到最小线宽仍不过 → 恢复原线宽，标 `MANUAL`） |
| 报告 | `.txt` | 各自格式 | JSON + **离线单文件中文 HTML**（三段证据链：违规→修改→复验轨迹） |
| 输出归属 | 只读提示 | 检查清单 | 可机器断言的 `before/after` 计数（案例有 `expectCleared` 硬断言） |
