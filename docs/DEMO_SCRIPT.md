# 演示视频分镜脚本（已实拍）

> **2027-01-01 已用 Windows 自带 Xbox Game Bar 完成真实操作录屏**：6 分 41.5 秒、405.5 MB，覆盖环境排障、case3 二分、全量 4/4、多模型契约 3/3、HTML 报告前后对比与原件保护。发布文案与规则自查见 [docs/SOCIAL_POST.md](docs/SOCIAL_POST.md)。
> 目标时长 2–3 分钟（实拍 6:41，满足 ≥60 秒）。数字均为 2026-12-31 / 2027-01-01 在客户端 4.1.128 上真实跑出的值。
> 规则要求：演示视频需覆盖 **场景 / 操作 / 异常 / 完成情况**，并保留话题 `#嘉立创EDA AI生态热身赛`。

## 统一命令（录屏时逐条复制）

```bash
lceda-pro activate                                   # 场景准备：服务窗口
PYTHONPATH=src python scripts/run_cases.py           # 一键跑 4 个案例（约 106s）
PYTHONPATH=src python scripts/run_cases.py --case case3_spacing_wide   # 只看重点案例（约 14s）
# 浏览器打开 out/reports/case3_spacing_wide.html                       # 报告展示
```

## 分镜

| # | 时间 | 画面 | 字幕 / 旁白要点 | 证据点 |
|---|---|---|---|---|
| 1 | 0:00–0:15 | 标题卡：左「修复前 total=6（5 条间距红）→ 右 修复后 total=1（只剩基线网表）」 | 「版图检查谁都会；改掉、再证明没改坏，才是工具链缺的那一环。」 | 报告首屏对比 |
| 2 | 0:15–0:35 | 终端：`run --project … --no-fix --json` 打印只读体检 JSON（`limits` 段：minTrack=0.127mm 读自工程配置） | 「第一步只读：跑的是**原生 DRC** `PCB_Drc.checkDetailed`；阈值读工程当前规则配置，不是写死。」 | 终端录屏 |
| 3 | 0:35–0:55 | 终端：`python scripts/run_cases.py --case case3_spacing_wide`，屏幕出现 `loop track 7edd7a: 40 -> 8.29 FIXED (trace 8)` | 「这条 40mil 走线挤了 5 处间距：不敢用公式反解，就**二分 + 每步重跑原生 DRC**，8 步收敛到 8.29mil。」 | 终端输出 |
| 4 | 0:55–1:20 | 报告 HTML：`修复前后对比` 表 + `修改动作与原生 DRC 复验` 表；点开 `原生 DRC 复验轨迹（8 步）` | 「每一步的宽度与剩余违规条数都在报告里：哪些步通过、哪些步失败，可复核。」 | 报告截图（轨迹展开） |
| 5 | 1:20–1:45 | 报告 `原件保护` 段：原工程目录树 SHA-256 前后一致 + `originalUntouched = true` | 「改的从头到尾是 `out/work/` 下的副本，原工程零写入。」 | 报告底部 |
| 6 | 1:45–2:10 | **异常 / 边界**：① 报告里 `未纳入自动修复（交人工）` 三条邻线各只出现 1 次 → 不猜；② `case4_clean` 零动作不误报；③ 一句「丝印我们没有做，因为公开版没有可复验的丝印规则」 | 诚实边界：修不动就标「需人工」并写原因；没有复验通道的规则宁可不做。 | `plan.skipped` / case4 输出 |
| 6b | 2:10–2:30 | `python scripts/model_compat_check.py` → 3/3；打开 `evidence/reports/case3_model_compat.html` 的「六、多模型复核解释层」 | 「同一任务、同一 prompt 与 schema 适配 WorkBuddy / DeepSeek / MiniMax 三家；模型只做只读复核，绝不参与改图，确定性结论仍来自原生 DRC。」 | `model_compat_matrix.json` / 复核章节 |
| 7 | 2:30–2:40 | 片尾 3 秒：仓库地址 + `python -m lceda_fixer run --project <eprj3> --out report.json` + `#嘉立创EDA AI生态热身赛` | 复现入口 | 字幕 |

## 拍摄清单

- [ ] 干净环境 `git clone` 后按 README 跑通的录屏（不是本地「看起来能跑」）
- [ ] `out/reports/case1~4.html` 的报告画面（至少 case1 与 case3）
- [ ] `plan.skipped`（交人工）画面 + `case4_clean` 零动作画面
- [ ] `evidence/reports/summary.json` 的 `4/4 通过` 画面
- [ ] 视频简介带话题 `#嘉立创EDA AI生态热身赛` 与仓库链接 `https://github.com/yth521/lceda-dfm-fixer`
