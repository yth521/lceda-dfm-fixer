# src/lceda_fixer —— 原型 v0.1 模块图

语言：Python 3.10+（本机 3.13）。对外只通过 `lceda-pro` CLI（JSON 信封）与客户端内的 JS 载荷交互。

```
src/lceda_fixer/
├─ bridge.py     # 唯一碰 subprocess 的地方：doctor / ensure_service / open_project / invoke_payload / close_session
├─ rules.py      # 纯函数规则引擎：plan(violations, states, limits) → {ops, loops, skipped}；可离线单测
├─ pipeline.py   # 编排：拷贝副本 → analyze → plan → apply → 复验 → 报告；inject_case 生成夹具；tree_sha256 存证
├─ report.py     # 离线单文件中文 HTML 报告（before/after 表、动作与轨迹、剩余违规、阈值来源、原件保护、多模型复核）
├─ model_compat.py # 多模型解释层：统一 OpenAI 兼容协议适配 WorkBuddy/DeepSeek/MiniMax，只读报告、不改图
├─ cli.py        # 入口：python -m lceda_fixer doctor|run|inject|report|explain
└─ payloads/     # 在客户端内执行的 JS（__CLI__.args 传参；出错必须 throw，否则 ok:true 会骗人）
   ├─ analyze.js # 等工程树就绪 → 开 PCB → checkDetailed → 读规则阈值 + 被判违规图元的状态
   └─ apply.js   # 按 ops 写图元；按 loops 做「探底 + 二分 + 每步原生 DRC」；save；终检
```

## 数据流

```
analyze.js 返回  { limits, violations[], states{tracks,vias} }
        │
        ▼
rules.plan(...)  纯函数：R1 线宽 / R2 过孔 / R3 间距收窄 → { ops[], loops[], skipped[], targets }
        │
        ▼
apply.js(args={ops,loops,save,verify})
        │   ops   : modify + 读回（before/after 都是客户端读回值，不是我们以为写进去的值）
        │   loops : 先收到最小线宽探底 → 二分 → 每步 checkDetailed → 不过则回滚原线宽（MANUAL）
        ▼
after = verify（终检 checkDetailed 全量结果）→ report.json / report.html
```

## 约定

- **只在副本上动手**：`pipeline._prepare_copy` 先 `copytree` 到 `out/work/<工程目录名>_work`，再 `open` 副本；原目录前后各算一次 `tree_sha256`，进报告 `source.originalUntouched`。
- **规则不碰 I/O**：`rules.py` 只吃字典、吐字典，所以 16 条规则单测不需要客户端；`model_compat.py` 另有 14 条离线单测（契约回放，不需要 API Key）。
- **阈值不写死**：最小线宽 / 孔径 / 外径来自 `PCB_Drc.getCurrentRuleConfiguration()`，换规则配置（1oz/2oz、单层/多层）自动跟着变。
- **失败要显式**：修不动的进 `plan.skipped` 并写原因；载荷内部异常 `throw`，`bridge` 把 `ok:false` 变 `LcedaError`。
- **原始输出留证**：`evidence/raw/` 存手工探针的原始 JSON；`evidence/reports/` 存案例报告（JSON + HTML）。
