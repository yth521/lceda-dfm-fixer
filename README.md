# lceda-dfm-fixer

`#嘉立创EDA AI生态热身赛`

把「版图违规 → 确定性修复 → 原生复验」做成一条可复现的命令行闭环。

> **状态（2026-12-31）**：起步阶段。本机环境已验证通过，正在做 7 天可行性 Spike（截止 2027-01-07）。命令与范围仍可能调整，本文档会随进度更新，未实现的能力一律标「计划中」。

## 一句话

输入一个嘉立创EDA专业版 `.eprj3` 工程，用**原生 DRC** 找出可确定性修复的工艺违规（首发目标：线宽不足、过孔孔径、丝印文本压焊盘/出框），在**隔离副本**上按规则自动修复，再用**原生 DRC 二次复验**，输出「违规 → 修复 → 复验」三段证据链和 before/after 报告。**原工程只读，全程可回滚、可审计。**

## 与已有工具的差别（详见 [docs/DIFF_FROM_EXISTING.md](docs/DIFF_FROM_EXISTING.md)）

| 工具 | 它做什么 | 它不做什么 |
|---|---|---|
| 官方 `eext-jlc-order-dfm-checker` | 18 项 PCB DFM + 7 项 SMT DFM 检查，GUI 内点击定位 | 只读；不修改版图；只导出 .txt |
| `pcb-doctor` | 投板前 5 阶段 60 项检查、11 个 MCP 工具 | README 明确「不做 PCB 自动改线/铺铜」 |
| `TraceTune` | 7 类 SI 约束、阻抗、蛇形等长、原生 DRC FAIL→PASS | 针对自己生成的等长走线，不是通用违规修复 |
| 官方 `easyeda-schematic-review-skill` | 原理图 55 条规则 + AI 审查 + 离线 HTML | 只读；不做 PCB / 布线 / 修复 |
| **本工具** | **版图工艺违规的确定性自动修复 + 原生 DRC 二次复验 + 可回滚** | 不做仿真、不做 AI 布线、不承诺修所有违规（修不动就标「需人工」） |

## 计划中的三条命令（Spike 通过后实现）

```bash
# 1) 只读体检：跑原生 DRC，输出结构化违规 JSON + 可读报告
python -m src.cli scan   <project.eprj3>

# 2) 在隔离副本上修复，再用原生 DRC 复验，出 before/after 报告
python -m src.cli fix    <project.eprj3> --out out/

# 3) 对修复前后的结果做对比核验（可单独重放）
python -m src.cli verify evidence/before.json evidence/after.json
```

> 以上为接口草图，**尚未可用**。当前唯一能跑的是环境自检：

```bash
python scripts/check_env.py
```

## 当前进度

- [x] 2026-12-31 环境验证：JLCEDA Pro 4.1.128（CLI 可用，`doctor` connected=true），见 [evidence/raw/env_check.json](evidence/raw/env_check.json)
- [x] 2026-12-31 API 查证：原生 DRC 与 Line/Via/String 的 `modify` 接口存在（均为 beta，待实测），见 [docs/API_NOTES.md](docs/API_NOTES.md)
- [x] 2026-12-31 D0：官方参考工程可开可跑 `checkDetailed`（基线自带 1 条网表不一致）；D2 提前验证：改 1 条走线线宽 → 原生 DRC 报 `Track Error` → 保存重开仍在
- [ ] 2027-01-07 前 7 天 Spike 收尾（D1 丝印 / D3 过孔 / D4 对齐 / D5 最小闭环 / D6 结论）→ Go / No-Go（见 [docs/SPIKE_PLAN.md](docs/SPIKE_PLAN.md)）
- [ ] 失败则转 B 方案「改版回归守护」（只读，零风险）

## 目录

```
lceda-dfm-fixer/
├─ README.md
├─ LICENSE
├─ docs/          # 验收表 / 差异 / API 实测 / 开发日志 / Spike 计划 / 视频分镜
├─ src/           # CLI / 桥接 / 解析 / 规则 / 修复 / 报告（待实现）
├─ tests/         # case1_line_width / case2_via_silk / case3_clean
├─ evidence/      # 原始证据与 before/after JSON
├─ out/           # 生成的 HTML 报告样例
└─ scripts/       # check_env.py / reproduce_all.sh
```

## 许可

MIT
