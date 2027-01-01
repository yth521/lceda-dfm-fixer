# 作品提交表单内容（oshwhub 活动页「提交作品」）

> 2027-01-01 已在活动页填写并保存草稿；浏览器草稿由页面 localStorage 保存，本文件作为仓库留档。
> 注意：**「项目演示视频」链接必填**，视频制作并发布后再补上并勾选话题确认，才能点「提交作品」。

## 表单字段与当前状态

| 字段 | 状态 | 值 |
|---|---|---|
| 赛道 | 已锁定 | 工具生态赛道（插件 / CLI / SDK / 脚本） |
| 项目名称 | 已填 | `lceda-dfm-fixer：版图违规自动修复与原生复验`（29 字符，≤30） |
| GitHub 公开仓库地址 | 已填 | `https://github.com/yth521/lceda-dfm-fixer` |
| 项目演示视频 | **待补（必填）** | 需发布到 B 站 / 小红书 / 抖音等平台后填链接 |
| 立项目标完成情况简述 | 已填 | 见下方（1154 字符，≤2000） |
| 已验证的全球模型厂商 | 页面沿用立项时的 3 家 | WorkBuddy / DeepSeek / MiniMax —— **⚠️ 当前代码尚未接入模型，需补多模型兼容性实测，或在提交前清空以免与实际不符** |
| 参赛话题确认勾选 | **未勾选** | 待视频发布信息中加上 `#嘉立创EDA AI生态热身赛` 后再勾 |

## 立项目标完成情况简述（粘贴用原文）

```
1. 场景与痛点：完成。以官方参考工程 prompt-badge-4layer（4 层、2475 条走线、380 个过孔、295 个器件）实测：先用原生 checkDetailed 取违规，改图元后再运行同一原生接口复验，形成「违规→修复→原生复验」证据链。

2. 核心功能：已实现 3 类确定性修复规则——R1 线宽不足补到工程规则下限（1oz 铜 0.127mm=5mil）；R2 过孔尺寸不足补到孔径≥0.3mm、外径≥0.5mm；R3 间距违规仅处理同一走线在≥2 条间距违规中肇事的情况，在 [最小线宽, 当前线宽] 二分收窄，每步复跑原生 DRC，收到最小线宽仍不过则回滚并标 MANUAL。阈值全部读自工程当前 DRC 配置，不写死。修不动的违规写入 plan.skipped 并写明原因；全程在隔离副本修改，原工程只读，修复前后目录树 SHA-256 一致；输出 JSON + 离线中文 HTML 报告。丝印类按实测负结果移出范围（公开版 DFM 不可用，NOT_PRIVATE），在 README 与验收表如实标注。

3. EDA 接入方案：已打通 lceda-pro open → invoke 载荷 → dmt_Project/dmt_EditorControl 打开 PCB → pcb_Drc.getCurrentRuleConfiguration / checkDetailed → pcb_PrimitiveLine / PCB_PrimitiveVia.modify → pcb_Document.save → 再次 checkDetailed 复验 → 关闭会话。含 16 条离线单元测试，无需客户端即可运行规则逻辑。

4. 预期交付与验证：已交付 Python 包（python -m lceda_fixer doctor/run/inject/report）、4 个可运行测试案例、一键复现脚本 scripts/reproduce_all.sh、离线中文 HTML 报告与 4 份 before/after 证据（evidence/reports/）。实测：case1 线宽 8→3mil 注入修复后 Track Error 清零（total 2→1）；case2 过孔孔径 12→6mil 注入修复后 Via Size 清零（2→1）；case3 走线加宽 40mil 触发 5 条 Safe Spacing，二分收敛到 8.29mil 后清零（6→1）；case4 干净基线零动作不误报（1→1）。4/4 通过，修复后仅剩基线自带 1 条网表不一致（人工项）。仓库含中文 README、目标验收表、连续 Commit 与 #嘉立创EDA AI生态热身赛 话题。
```

## 提交前必须补齐的三件事

1. **演示视频**：按 `docs/DEMO_SCRIPT.md` 录制，简介/发布话题中完整保留 `#嘉立创EDA AI生态热身赛`，发布后把链接填进表单。
2. **模型厂商一致性**：立项时填了 WorkBuddy / DeepSeek / MiniMax，作品表单默认沿用。若不做多模型实测，提交前删掉这 3 家（工具生态赛道非必填），避免"已验证"与实际代码不符；若要争取兼容性加分，则补一个可复现的多模型解释/报告模块并留运行记录。
3. **勾选话题确认 + 点「提交作品」**：以上都齐了再提交（提交为不可逆动作，需本人确认）。
