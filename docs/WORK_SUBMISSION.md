# 作品提交表单内容（oshwhub 活动页「提交作品」）

> 2027-01-01 已在活动页填写并保存草稿（含多模型兼容层实测段，页面计数 1458/2000；重开弹窗核对内容保留）；浏览器草稿由页面 localStorage 保存，本文件作为仓库留档。
> 2027-01-01 已用 Windows 自带 Xbox Game Bar 完成全程真实操作录屏（6 分 41.5 秒，405.5 MB），成片与发布文案见 `docs/SOCIAL_POST.md`。
> 注意：**「项目演示视频」链接必填**，视频发布到社媒后再把链接补进表单并勾选话题确认，才能点「提交作品」。

## 表单字段与当前状态

| 字段 | 状态 | 值 |
|---|---|---|
| 赛道 | 已锁定 | 工具生态赛道（插件 / CLI / SDK / 脚本） |
| 项目名称 | 已填 | `lceda-dfm-fixer：版图违规自动修复与原生复验`（29 字符，≤30） |
| GitHub 公开仓库地址 | 已填 | `https://github.com/yth521/lceda-dfm-fixer` |
| 项目演示视频 | **成片已录制，待发布回填链接（必填）** | 6 分 41.5 秒 Game Bar 真实操作录屏；发布文案与规则自查见 `docs/SOCIAL_POST.md` |
| 立项目标完成情况简述 | 已填并保存草稿 | 见下方（页面计数 1458/2000，重开弹窗核对保留） |
| 已验证的全球模型厂商 | 页面沿用立项时的 3 家 | WorkBuddy / DeepSeek / MiniMax —— **已搭多模型兼容解释层并跑通 3/3 协议契约回放**（证据：`evidence/raw/model_compat_matrix.json`）；云端真实推理需自备各家 API Key 用 `--live` 补证，表单如按「已实测」口径提交需知悉证据级别 |
| 参赛话题确认勾选 | **未勾选** | 待视频发布信息中加上 `#嘉立创EDA AI生态热身赛` 后再勾 |

## 立项目标完成情况简述（粘贴用原文）

```
1. 场景与痛点：完成。以官方参考工程 prompt-badge-4layer（4 层、2475 条走线、380 个过孔、295 个器件）实测：先用原生 checkDetailed 取违规，改图元后再运行同一原生接口复验，形成「违规→修复→原生复验」证据链。

2. 核心功能：已实现 3 类确定性修复规则——R1 线宽不足补到工程规则下限（1oz 铜 0.127mm=5mil）；R2 过孔尺寸不足补到孔径≥0.3mm、外径≥0.5mm；R3 间距违规仅处理同一走线在≥2 条间距违规中肇事的情况，在 [最小线宽, 当前线宽] 二分收窄，每步复跑原生 DRC，收到最小线宽仍不过则回滚并标 MANUAL。阈值全部读自工程当前 DRC 配置，不写死。修不动的违规写入 plan.skipped 并写明原因；全程在隔离副本修改，原工程只读，修复前后目录树 SHA-256 一致；输出 JSON + 离线中文 HTML 报告。丝印类按实测负结果移出范围（公开版 DFM 不可用，NOT_PRIVATE），在 README 与验收表如实标注。

3. EDA 接入方案：已打通 lceda-pro open → invoke 载荷 → dmt_Project/dmt_EditorControl 打开 PCB → pcb_Drc.getCurrentRuleConfiguration / checkDetailed → pcb_PrimitiveLine / PCB_PrimitiveVia.modify → pcb_Document.save → 再次 checkDetailed 复验 → 关闭会话。含 16 条离线单元测试，无需客户端即可运行规则逻辑。

4. 预期交付与验证：已交付 Python 包（python -m lceda_fixer doctor/run/inject/report/explain）、4 个可运行测试案例、一键复现脚本 scripts/reproduce_all.sh、离线中文 HTML 报告与 4 份 before/after 证据（evidence/reports/）。实测：case1 线宽 8→3mil 注入修复后 Track Error 清零（total 2→1）；case2 过孔孔径 12→6mil 注入修复后 Via Size 清零（2→1）；case3 走线加宽 40mil 触发 5 条 Safe Spacing，二分收敛到 8.29mil 后清零（6→1）；case4 干净基线零动作不误报（1→1）。4/4 通过，修复后仅剩基线自带 1 条网表不一致（人工项）。仓库含中文 README、目标验收表、连续 Commit 与 #嘉立创EDA AI生态热身赛 话题。

5. 多模型兼容性（2027-01-01 新增）：新增只读解释层 model_compat.py 与 CLI explain，统一 OpenAI Chat Completions 协议、prompt 与 JSON schema 适配 WorkBuddy（腾讯混元）、DeepSeek、MiniMax 三家；同一任务实测 3/3 通过协议契约回放（覆盖 Markdown 代码块、reasoning_content、base_resp 响应差异），30 条离线单测与一键复现 5/5 通过。模型只输出复核解释、绝不参与改图；云端真实推理需自备各家 API Key 执行 --live 补证。
```

## 提交前必须补齐的两件事

1. **发布演示视频**：成片已按 `docs/SOCIAL_POST.md` 备好（6 分 41.5 秒，真实操作录屏，含排障/二分修复/4 案例/多模型契约/HTML 报告），按该文案发布到 B 站等平台，标题+简介+标签原样带 `#嘉立创EDA AI生态热身赛`，保持公开。
2. **回填链接与账号信息**：把视频链接填进活动页「提交作品」表单的 `video_url`，同时在「全民传播有礼」入口提交作品链接 + 账号昵称 + 主页链接（截止 2027-01-15）。
3. **勾选话题确认 + 点「提交作品」**：以上都齐了再提交（提交为不可逆动作，需本人确认）。

> 模型厂商证据分级说明：当前归档的 `model_compat_matrix.json` 为**同一任务的三家协议契约回放**（真实 CLI + 真实 HTTP 客户端 + 真实解析与 schema 校验，非云端真实推理）。若评审按「云端已实测」口径核验，需自备 `WORKBUDDY_API_KEY`/`HUNYUAN_API_KEY`、`DEEPSEEK_API_KEY`、`MINIMAX_API_KEY` 运行 `scripts/model_compat_check.py --live` 留证；否则可将表单模型厂商清空（工具生态赛道非必填）。
