# lceda-dfm-fixer

`#嘉立创EDA AI生态热身赛`

把「版图违规 → 确定性修复 → **原生 DRC 复验**」做成一条可复现的命令行闭环。

输入一个嘉立创EDA专业版 `.eprj3` 工程，用**原生 DRC**（`PCB_Drc.checkDetailed`）找出可确定性修复的工艺违规，在**隔离副本**上按规则自动修改图元，再用**原生 DRC 二次复验**；复验不过就回滚、标「需人工」。输出「违规 → 修改 → 复验」三段证据链、before/after JSON 和离线中文 HTML 报告。**原工程只读，全程可审计。**

> **状态（2027-01-01）**：可行性 Spike（D0–D6）已提前完成并判定 **Go**；原型 `v0.1` 可跑，3 类规则 × 4 个案例 4/4 通过，30 条离线单测通过；新增**多模型兼容性解释层**（WorkBuddy / DeepSeek / MiniMax 同一任务协议契约回放 3/3 通过）。仍在持续迭代中，未实现的能力一律标「待做」。

## 现在就能跑

前置：嘉立创EDA专业版**桌面端**（实测 4.1.128，要求 ≥4.1.118）、`lceda-pro` 在 PATH、Python 3.10+。

```bash
# 0) 客户端服务没开时先拉起窗口（脚本也会自动 ensure）
lceda-pro activate

# 1) 离线单测（不需要客户端，30 条全过：规则引擎 16 + 多模型兼容层 14）
python -m unittest discover -s tests -v

# 2) 准备官方基线工程 + 生成 3 个「带已知缺陷」的夹具（首次会从官方仓库拉 zip）
PYTHONPATH=src python scripts/make_fixtures.py

# 3) 端到端跑全部 4 个案例，产出 out/reports/*.json + *.html，并按 expectCleared 硬断言
PYTHONPATH=src python scripts/run_cases.py

# 4) 多模型兼容性契约矩阵（同一任务 / 三家 OpenAI 兼容协议，无需密钥）
PYTHONPATH=src python scripts/model_compat_check.py

# 5) 或一条命令跑完全部 5 步
bash scripts/reproduce_all.sh
```

单工程用法：

```bash
# 只读体检（不改任何东西）
PYTHONPATH=src python -m lceda_fixer run --project <工程.eprj3> --no-fix --out out/report.json

# 修复 + 复验 + 报告（只在 out/work 的副本上改）
PYTHONPATH=src python -m lceda_fixer run --project <工程.eprj3> --out out/report.json
#  → 同时生成 out/report.json 与 out/report.html

# 把已有 JSON 重新渲染成 HTML
PYTHONPATH=src python -m lceda_fixer report --in out/report.json --out out/report.html

# 多模型只读复核解释层（真实云端调用需各自 *_API_KEY；--attach 把复核写回报告与 HTML）
PYTHONPATH=src python -m lceda_fixer explain --in out/report.json --providers workbuddy,deepseek,minimax --attach --out out/model_matrix.json
```

## 多模型兼容性解释层（可选，只读）

赛事「同一任务实测的厂商越多，兼容性加分越多」。本工具把模型放在**确定性内核之外的解释层**：模型只读取 `run_case` 的 before/after 报告、输出固定 JSON schema 的中文复核，**绝不返回图元修改指令**，因此模型出错也不会影响修复结论。

| 厂商预设 | 端点（OpenAI Chat Completions） | 默认模型 | 密钥环境变量 |
|---|---|---|---|
| WorkBuddy（腾讯混元 / TokenHub） | `https://api.hunyuan.cloud.tencent.com/v1` | `hunyuan-turbos-latest` | `WORKBUDDY_API_KEY` 或 `HUNYUAN_API_KEY` |
| DeepSeek | `https://api.deepseek.com` | `deepseek-v4-flash` | `DEEPSEEK_API_KEY` |
| MiniMax | `https://api.minimax.io/v1` | `MiniMax-M4` | `MINIMAX_API_KEY` |

同一 prompt、同一 schema 跑三家；解析器已兼容 Markdown 代码块、`reasoning_content`（DeepSeek / MiniMax）、`base_resp` 业务码（MiniMax）等差异，也支持 `custom:<厂商>:<base_url>:<model>` 接入任意 OpenAI 兼容厂商。**当前归档证据为本地协议契约回放 3/3 通过**（[model_compat_matrix.json](evidence/raw/model_compat_matrix.json)、[带复核章节的 HTML](evidence/reports/case3_model_compat.html)），真实云端推理需自备各家 API Key 后执行 `scripts/model_compat_check.py --live` 补证。

真跑一轮的输出（case3，机器生成的 HTML 见 [evidence/reports/case3_spacing_wide.html](evidence/reports/case3_spacing_wide.html)）：

```
案例            : case3_spacing_wide
修复前          : total=6  {'copperThickness1oz | Safe Spacing': 5, 'Import Changes | Netlist Error': 1}
修复后          : total=1  {'Import Changes | Netlist Error': 1}
已清零          : {'copperThickness1oz | Safe Spacing': 5}
计划 ops/loops  : 0 / 1
  loop  track 3fff0820fc7edd7a: 40 -> 8.29 FIXED (trace 8)
原件未被改动    : True
```

## 首发的三条规则（都是「原生 DRC 报出 → 改图元 → 原生 DRC 复验清零」）

| 规则 | 触发（原生 DRC 的 `ruleName / errorType`） | 动作 | 依据（读自工程当前规则配置） | 复验不过怎么办 |
|---|---|---|---|---|
| `R1_TRACK_WIDTH` | `copperThickness1oz / Track Error` | 走线 `lineWidth` 补到最小线宽 | `Physics.Track.*.minValue`（1oz 铜 0.127mm = 5mil） | 无（直接写入后再验） |
| `R2_VIA_SIZE` | `viaSize / Via Size` | 孔径补到 0.3mm、外径补到 0.5mm | `Physics.Via Size.viaInnerdiameterMin / viaOuterdiameterMin` | 无 |
| `R3_SPACING_NARROW` | `copperThickness1oz / Safe Spacing` | 对「同一条走线在 ≥2 条间距违规里肇事」者**二分收窄**，每步原生 DRC 复验，取仍能通过的最大线宽 | 同上最小线宽作为下限；收敛精度 0.5mil | 收到最小线宽仍不过 → **回滚原线宽**，交人工 |

## 实测结果（2026-12-31，客户端 4.1.128，官方参考工程 `prompt-badge-4layer` 4 层板）

| 案例 | 注入的缺陷 | 修复前违规 | 工具动作 | 修复后 | 结论 |
|---|---|---|---|---|---|
| [case1_line_width](evidence/reports/case1_line_width.json) | 一条 8mil 走线改 3mil | `Track Error` 1 + 网表 1 | `lineWidth` 3 → 5mil | 网表 1 | 通过 |
| [case2_via_size](evidence/reports/case2_via_size.json) | 过孔孔径 12 → 6mil | `Via Size` 1 + 网表 1 | `holeDiameter` 6 → 12（客户端读回 12） | 网表 1 | 通过 |
| [case3_spacing_wide](evidence/reports/case3_spacing_wide.json) | 同一条走线加宽到 40mil | `Safe Spacing` 5 + 网表 1 | 二分收窄 40 → 8.29mil（8 步，每步复跑 DRC） | 网表 1 | 通过 |
| [case4_clean](evidence/reports/case4_clean.json) | 无（基线原样） | 网表 1 | 零动作 | 网表 1 | 通过（未误报） |

四个案例：`originalUntouched = true`（原件目录树 SHA-256 前后一致）、除基线自带的 `Import Changes / Netlist Error` 外无其它违规增加；汇总在 [evidence/reports/summary.json](evidence/reports/summary.json)。

## 与已有工具的差别（详见 [docs/DIFF_FROM_EXISTING.md](docs/DIFF_FROM_EXISTING.md)）

| 工具 | 它做什么 | 它不做什么 |
|---|---|---|
| 官方 `eext-jlc-order-dfm-checker` | 18 项 PCB DFM + 7 项 SMT DFM 检查，GUI 内点击定位 | 只读；不修改版图；只导出 .txt |
| `pcb-doctor` | 投板前 5 阶段 60 项检查、11 个 MCP 工具 | README 明确「不做 PCB 自动改线/铺铜」 |
| `TraceTune` | 7 类 SI 约束、阻抗、蛇形等长、原生 DRC FAIL→PASS | 针对自己生成的等长走线，不是通用违规修复 |
| 官方 `easyeda-schematic-review-skill` | 原理图 55 条规则 + AI 审查 + 离线 HTML | 只读；不做 PCB / 布线 / 修复 |
| **本工具** | **版图工艺违规的确定性修改 + 原生 DRC 二次复验 + 复验不过自动回滚** | 不做仿真、不做 AI 布线、不承诺修所有违规（修不动就标「需人工」） |

## 诚实边界（别期待它做这些）

- **丝印类不行**：`Silkscreen Analysis` 三项属于 DFM 专属（`DFM_SILKSCREEN_*`），公开版 `PCB_Dfm` 返回 `available:false, reason:"NOT_PRIVATE"`；实测把丝印文本移到过孔正上方，原生 DRC 不报任何丝印违规。所以丝印移出范围（原计划里是第三类，Spike 负结果后换成间距规则，见 [docs/SPIKE_PLAN.md](docs/SPIKE_PLAN.md)）。
- **不处理网表不一致**（`Import Changes / Netlist Error`）：那是「从原理图更新 PCB」的人工决策，工具只如实保留在 after 里。
- **孤立的单对间距违规不动**：只有同一条走线在 ≥2 条间距违规里肇事，才认定「过宽」并尝试收窄；单对一的小间距交人工（不猜）。
- **不碰锁定的图元**；不做整板重布线、不重铺铜、不改原理图。
- **R3 是保守启发式**：收窄线宽会降低载流能力，所以只在「不低于规则最小线宽」的范围内做，且把每一步宽度与 DRC 结果写进报告供人复核。

## 工作原理（两段式，规则与 I/O 解耦）

```
Python 编排 (src/lceda_fixer)                     客户端内 JS 载荷 (payloads/*.js)
  bridge.py   ── lceda-pro open/invoke/close ──▶   analyze.js : 开 PCB → checkDetailed → 读阈值与图元状态
  rules.py    ── 纯函数计划 ops / loops ──        apply.js   : 改图元 → (间距类) 二分 + 每步复验 → save → 终检
  pipeline.py ── 副本拷贝 + SHA-256 存证 ──▶       （载荷只做动作与读回，不做业务判断）
  report.py   ── JSON + 离线中文 HTML
  model_compat.py ── 只读报告 → 统一 prompt / schema → WorkBuddy / DeepSeek / MiniMax（不参与改图）
```

完整目录说明见 [src/README.md](src/README.md)。

## 当前进度

- [x] 环境验证：JLCEDA Pro 4.1.128（CLI 可用，`doctor` connected=true），见 [evidence/raw/env_check.json](evidence/raw/env_check.json)
- [x] API 实测：`PCB_Drc.checkDetailed`、`PCB_PrimitiveLine/Via/String.modify`、`pcb_Document.save()` 持久化、规则配置阈值读取，见 [docs/API_NOTES.md](docs/API_NOTES.md)
- [x] Spike D0–D6：判定 **Go**，3 类规则可修可验，见 [docs/SPIKE_PLAN.md](docs/SPIKE_PLAN.md)
- [x] 原型 v0.1：CLI `run / inject / report / doctor` + 4 案例 + 16 条离线单测 + 离线中文 HTML 报告
- [x] 多模型兼容性解释层（2027-01-01）：CLI `explain` + 三家 OpenAI 兼容预设 + 统一 schema + 14 条单测 + 契约回放 3/3，见 [A11](docs/ACCEPTANCE.md)
- [x] 活动报名立项：已通过审核
- [ ] 待做：A10 整轮回滚（失败安全）、噪声过滤（`No Connection` 等非目标类显式归入 skipped）、Hole-to-Hole 间距规则、多规则冲突仲裁、演示视频、云端真实 API Key 补证
- [ ] 里程碑：提交作品（截止 2027-02-12）

## 目录

```
lceda-dfm-fixer/
├─ src/lceda_fixer/     # bridge / rules / pipeline / report / model_compat / cli + payloads（analyze.js, apply.js）
├─ scripts/             # check_env.py / make_fixtures.py / run_cases.py / model_compat_check.py / reproduce_all.sh
├─ fixtures/cases.json  # 案例定义：注入什么缺陷、期望清零几条（硬断言）
├─ tests/               # test_rules.py（离线单测）+ case1~4 说明 + data/analyze_case3.json（真实采样）
├─ evidence/            # reports/（JSON + HTML 报告）、raw/（原始探针输出）
├─ docs/                # 验收表 / 差异 / API 实测 / 开发日志 / Spike 计划 / 演示脚本
└─ out/                 # 运行时产物（已 gitignore）：base/ fixtures/ work/ reports/
```

## 许可

MIT
