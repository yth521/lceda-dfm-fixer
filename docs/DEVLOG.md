# DEVLOG

> 每天 4 行：日期 / 做了什么 / 证据 / 下一步。

## 2027-01-01（自带录屏成片 + 社媒发布包）
- 做了什么：按「全民传播有礼」规则用 Windows 11 自带 Xbox Game Bar（`Win+Alt+R`）完成 6 分 41.5 秒真实操作录屏：环境自检失败 → `lceda-pro activate` 排障 → 5/5 PASS → case3 二分 40→8.29mil → 全量 4/4 → 多模型契约 3/3 → 浏览器展示 8 步轨迹、阈值来源、原件 SHA-256 与多模型复核章节。录制中暴露 `model_compat_check.py` 子进程在 Windows 控制台的 UTF-8 解码告警，给子进程加 `PYTHONIOENCODING=utf-8` 修复并复验无异常。
- 证据：`docs/SOCIAL_POST.md`（发布文案、账号信息模板、7 条规则逐条自查）、成片 `lceda-dfm-fixer-实操演示-嘉立创EDA AI生态热身赛.mp4`（405.5 MB，工作区，未提交进 git 仓库）、`docs/WORK_SUBMISSION.md` 更新。
- 下一步：用户发布视频到社媒（标题/简介/标签原样带 `#嘉立创EDA AI生态热身赛`），回填 `video_url` 与账号信息，勾选话题确认后再终提交。

## 2027-01-01（多模型兼容解释层 → 3/3 契约回放通过）
- 做了什么：新增 `src/lceda_fixer/model_compat.py`（三家 OpenAI 兼容预设 + 统一 prompt/schema + 零第三方依赖）、CLI `explain` 子命令、HTML 报告「六、多模型复核解释层」；`scripts/model_compat_check.py` 通过本地契约桩跑真实 CLI/HTTP/解析链路，覆盖 DeepSeek 的 Markdown 代码块 + reasoning_content、MiniMax 的 reasoning_content + base_resp、混元的纯 JSON；`reproduce_all.sh` 升级为 5 步并修正 Windows PYTHONPATH 分隔符。
- 证据：`evidence/raw/model_compat_matrix.json`（3/3，契约校验全 true）、`evidence/reports/case3_model_compat.json|.html`、`tests/test_model_compat.py`（14 条，全量 30 条单测通过）、`bash scripts/reproduce_all.sh` 端到端 5/5 通过（含 4/4 案例）。
- 诚实边界：本机无三家 API Key，归档证据为**协议契约回放**，未冒充云端真实推理；`--live` 模式已备好，用户给 Key 即可补证。
- 下一步：把实测结果补进作品表单；补演示视频与话题确认后终提交；A10 整轮回滚。

## 2026-12-31（Spike 收尾：D1/D3/D3b/D4/D5/D6 → Go）
- 做了什么：① 过孔 `modify(holeDiameter/diameter)` 生效并落盘，DRC 报 `viaSize / Via Size`（`obj1`=过孔 ID，`obj1Type` 空串）；② 丝印文本 `modify(x/y)` 生效但原生 DRC 不报任何丝印违规（丝印属 DFM 专属，公开版 `NOT_PRIVATE`）→ 丝印移出范围；③ 第三类规则改为「间距收窄」：加宽到 40mil 得 5 条 `Safe Spacing`，二分 + 每步原生复验 40→8.29mil 全清；④ 原型 v0.1 落地：`bridge/rules/pipeline/report/cli` + `payloads/analyze.js,apply.js`，4 案例 4/4 通过，16 条离线单测通过，生成离线中文 HTML 报告。
- 证据：`evidence/reports/*.json|*.html`、`evidence/reports/summary.json`、`docs/API_NOTES.md`（第二轮实测）、`docs/SPIKE_PLAN.md`（Go）。
- 新发现：`open --path` 必须绝对路径（相对路径会话建了但项目树永不就绪）；`Track Error`/`Via Size` 的 `obj*Type` 是空串要按 `errorType` 判类型；间距 `minDistance/clearance` 单位 10mil；写 hole 11.9 客户端读回 12。
- 下一步：A10 整轮回滚；噪声过滤归入 skipped；Hole-to-Hole；报名立项并补 `docs/DIFF_FROM_EXISTING.md` 的实测段；录演示视频。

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
