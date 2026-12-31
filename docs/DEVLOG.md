# DEVLOG

> 每天 4 行：日期 / 做了什么 / 证据 / 下一步。

## 2026-12-31（D0 + D2 实测）
- 做了什么：下载官方参考工程 `using-easyeda-cli-to-design-pcb-with-ai` → `board/rev3-4layer`；跑通 `open → openDocument(pcb) → checkDetailed`（2475 走线 / 380 过孔 / 295 器件 / 61 文本，DRC 0.7s）。基线带 1 条 `Import Changes / Netlist Error`（网表不一致）。在副本 `work/d1/inject_v1` 把 LROW0 一条 8mil 走线改 3mil → DRC 新增 `copperThickness1oz / Track Error`（`obj1=3fff0820fc7edd7a`）；`save()` 后重开仍是 3mil、DRC 2 条。
- 证据：`evidence/raw/d0_ref_project_drc.json`、`d1_width_modify.json`、`d1_width_drc_after.json`、`d1_reopen_verify.json`。
- 新发现：DFM 公开版不可用（`NOT_PRIVATE`）；`Silkscreen / Copper Analysis / Drill Hole` 规则默认未配置（空数组）。
- 下一步：D1 丝印（先看丝印规则怎么配 / `overwriteCurrentRuleConfiguration`）；D3 过孔 modify。

## 2026-12-31
- 做了什么：确认本机 JLCEDA Pro 4.1.128（CLI 可用，`doctor` connected=true）；查证 `PCB_Drc.check/checkDetailed` 与 Line/Via/String 的 `modify` 接口存在（均 beta）；搭好仓库骨架、验收表、API 记录与环境自检脚本。
- 证据：`evidence/raw/env_check.json`、`docs/API_NOTES.md`、`scripts/check_env.py` 输出全 PASS。
- 下一步：D0 —— 找一个会触发违规的 `.eprj3` 工程，跑通 `open → checkDetailed → 落盘 JSON`。

## 2026-12-29
- 做了什么：读活动页、灵感文章、CLI 教程与 CLI 官方文档，产出 45 天零基础参赛规划（交互式 HTML）。
- 证据：`AI硬件工具生态热身赛-零基础参赛规划.html`（工作区）。
- 下一步：深挖题目与官方 GitHub 开源，重校准选题。

## 2026-12-31（补记 · 选题深挖）
- 做了什么：盘点 easyeda 组织 114 个仓库与已公开参赛作品；发现原选题（DFM 体检）三处撞车，改为「确定性修复 + 原生复验」闭环并设 7 天 Spike 门。
- 证据：`AI硬件工具生态热身赛-题目深挖与选题重校准.html`（工作区）。
- 下一步：环境验证 + 建仓库 + 首次 commit（本日完成）。
