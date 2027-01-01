"""多模型兼容性解释层：同一份「DRC 修复报告复核」任务，跑通多家主流模型厂商。

设计铁律（与赛事「确定性工具内核」定位一致）：
  1. 模型**只读报告、只输出解释**，绝不返回图元修改指令，也不参与任何修复动作。
  2. 所有厂商统一走 OpenAI Chat Completions 协议；只换 base_url / model / api_key，
     业务 prompt、响应解析与 JSON schema 校验完全共用一套代码。
  3. 零第三方依赖（标准库 urllib），调用失败只记录 failed，不影响 run_case 主闭环。

内置厂商预设（2027-01-01 官方文档核对，详见 docs/API_NOTES.md）：
  workbuddy → WorkBuddy（腾讯混元 / TokenHub）  https://api.hunyuan.cloud.tencent.com/v1
  deepseek  → DeepSeek                          https://api.deepseek.com
  minimax   → MiniMax                           https://api.minimax.io/v1
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any

SYSTEM_PROMPT = (
    "你是嘉立创EDA专业版版图工艺违规修复工具的复核解释员。"
    "你会收到一份由确定性内核生成的 before/after 报告（_actions 由原生 DRC 复验得出）。"
    "只根据给定事实做中文解释与人工建议，不得臆造图元 ID、不得要求自动改线。"
    "严格只输出一个 JSON 对象，不要 Markdown 代码块，不要多余文字。"
)

TASK_INSTRUCTION = (
    "任务：用中文复核下面这份 DRC 修复报告，输出固定结构的 JSON（字段全部必填）：\n"
    "{\n"
    '  "root_cause": "违规根因（1-3 句，引用报告里的 ruleName/errorType）",\n'
    '  "fix_summary": "工具做了什么（引用规则 ID 与 before/after 数值）",\n'
    '  "residual_risks": ["残留风险 1", "..."],\n'
    '  "manual_actions": ["需要人工确认的动作 1", "..."],\n'
    '  "confidence": 0.0 到 1.0 之间的数字\n'
    "}\n"
    "若报告显示无需修复或零动作，也要如实说明，不要编造修复动作。\n\n"
    "以下是同一任务的报告事实：\n"
)

REQUIRED_KEYS = ("root_cause", "fix_summary", "residual_risks", "manual_actions", "confidence")


@dataclass(frozen=True)
class ProviderSpec:
    key: str
    vendor: str          # 表单「已验证的全球模型厂商」里显示的名字
    base_url: str
    model: str
    env_prefix: str      # 读 <PREFIX>_API_KEY / <PREFIX>_API_BASE / <PREFIX>_MODEL
    protocol: str = "openai-chat-completions"
    extra_body: dict[str, Any] = field(default_factory=dict)


PRESETS: dict[str, ProviderSpec] = {
    "workbuddy": ProviderSpec(
        key="workbuddy",
        vendor="WorkBuddy (Tencent Hunyuan)",
        base_url="https://api.hunyuan.cloud.tencent.com/v1",
        model="hunyuan-turbos-latest",
        env_prefix="WORKBUDDY",  # 也兼容 HUNYUAN_API_KEY
    ),
    "deepseek": ProviderSpec(
        key="deepseek",
        vendor="DeepSeek",
        base_url="https://api.deepseek.com",
        model="deepseek-v4-flash",
        env_prefix="DEEPSEEK",
    ),
    "minimax": ProviderSpec(
        key="minimax",
        vendor="MiniMax",
        base_url="https://api.minimax.io/v1",
        model="MiniMax-M4",
        env_prefix="MINIMAX",
    ),
}


class ModelCompatError(RuntimeError):
    """模型调用、响应解析或 schema 校验失败。"""


def resolve_provider(
    key: str,
    *,
    api_base: str | None = None,
    api_key: str | None = None,
    model: str | None = None,
    env: dict[str, str] | None = None,
) -> tuple[ProviderSpec, str, str, str]:
    """解析厂商配置：显式参数 > 环境变量 > 内置预设。返回 (spec, base_url, model, api_key)。

    api_key 只在使用时读取，绝不写入任何报告/日志/证据文件。
    """
    env = os.environ if env is None else env
    if key in PRESETS:
        spec = PRESETS[key]
    else:
        # 允许任意 OpenAI 兼容厂商：custom:<vendor>:<base_url>:<model>（base_url 含冒号，从右侧切）
        if not key.startswith("custom:"):
            raise ModelCompatError(f"未知厂商 {key!r}；内置：{', '.join(PRESETS)}，或用 custom:<vendor>:<base_url>:<model>")
        rest = key[len("custom:"):]
        vendor, _, tail = rest.partition(":")
        base_url, _, mdl = tail.rpartition(":")
        if not all((vendor, base_url, mdl)):
            raise ModelCompatError(f"custom 厂商格式应为 custom:<vendor>:<base_url>:<model>，实际：{key!r}")
        spec = ProviderSpec(key="custom", vendor=vendor, base_url=base_url, model=mdl, env_prefix="CUSTOM")

    base = api_base or env.get(f"{spec.env_prefix}_API_BASE") or spec.base_url
    mdl = model or env.get(f"{spec.env_prefix}_MODEL") or spec.model
    key_val = api_key or env.get(f"{spec.env_prefix}_API_KEY") or ""
    if spec.key == "workbuddy" and not key_val:
        key_val = env.get("HUNYUAN_API_KEY") or ""
    return spec, base.rstrip("/"), mdl, key_val


def report_facts(report: dict[str, Any]) -> dict[str, Any]:
    """把一份 run_case 报告压成适合放进 prompt 的事实摘要（不丢关键数值）。"""
    s = report.get("summary") or {}
    plan = report.get("plan") or {}
    apply = report.get("apply") or {}
    trace = []
    for lp in apply.get("loops") or []:
        steps = lp.get("trace") or []
        trace.append(
            {
                "id": lp.get("id"),
                "startW": lp.get("startW"),
                "finalW": lp.get("finalW"),
                "verdict": lp.get("verdict"),
                "steps": len(steps),
                "first": steps[0] if steps else None,
                "last": steps[-1] if steps else None,
            }
        )
    return {
        "case": report.get("case"),
        "beforeTotal": s.get("beforeTotal"),
        "afterTotal": s.get("afterTotal"),
        "before": s.get("before"),
        "after": s.get("after"),
        "cleared": s.get("cleared"),
        "remaining": s.get("remaining"),
        "limits": report.get("limits"),
        "targets": plan.get("targets"),
        "ops": plan.get("ops"),
        "loops": plan.get("loops"),
        "skipped": plan.get("skipped"),
        "applied": apply.get("applied"),
        "bisect": trace,
        "originalUntouched": (report.get("source") or {}).get("originalUntouched"),
    }


def build_payload(report: dict[str, Any], spec: ProviderSpec, model: str) -> dict[str, Any]:
    """构造 OpenAI Chat Completions 请求体（三家共用同一 prompt）。"""
    facts = report_facts(report)
    body: dict[str, Any] = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": TASK_INSTRUCTION + json.dumps(facts, ensure_ascii=False, indent=2)},
        ],
        "stream": False,
        "temperature": 0.2,
    }
    # 各厂商私有扩展字段只放 extra_body，不影响统一协议主干
    body.update(spec.extra_body)
    return body


def _extract_text(response: dict[str, Any]) -> str:
    """从各家 chat.completion 响应里取正文，兼容 reasoning_content / list content / base_resp。"""
    br = response.get("base_resp")
    if isinstance(br, dict) and br.get("status_code") not in (None, 0):
        raise ModelCompatError(f"厂商业务错误 base_resp: {br}")
    choices = response.get("choices")
    if not isinstance(choices, list) or not choices:
        raise ModelCompatError(f"响应缺少 choices：{json.dumps(response, ensure_ascii=False)[:300]}")
    msg = (choices[0] or {}).get("message") or {}
    content = msg.get("content")
    if isinstance(content, list):
        content = "".join(
            p.get("text", "") if isinstance(p, dict) else str(p) for p in content
        )
    if not isinstance(content, str) or not content.strip():
        # 部分推理模型把结论放在 reasoning_content（如关闭文本输出时）
        content = msg.get("reasoning_content") or ""
    if not isinstance(content, str) or not content.strip():
        raise ModelCompatError("响应 content 为空")
    return content.strip()


def parse_review(content: str) -> dict[str, Any]:
    """从模型文本里提取并校验统一 schema；允许 ```json 包裹，绝不信任越界字段。"""
    txt = content.strip()
    m = re.search(r"```(?:json)?\s*([\s\S]*?)```", txt, re.IGNORECASE)
    if m:
        txt = m.group(1).strip()
    start, end = txt.find("{"), txt.rfind("}")
    if start < 0 or end <= start:
        raise ModelCompatError(f"响应中找不到 JSON 对象：{content[:200]!r}")
    try:
        obj = json.loads(txt[start : end + 1])
    except json.JSONDecodeError as exc:
        raise ModelCompatError(f"模型 JSON 无法解析：{exc}；原文={txt[:200]!r}") from exc
    if not isinstance(obj, dict):
        raise ModelCompatError("模型 JSON 顶层不是对象")
    missing = [k for k in REQUIRED_KEYS if k not in obj]
    if missing:
        raise ModelCompatError(f"模型 JSON 缺少字段：{missing}")
    out: dict[str, Any] = {
        "root_cause": str(obj["root_cause"]).strip(),
        "fix_summary": str(obj["fix_summary"]).strip(),
        "residual_risks": _as_str_list(obj["residual_risks"]),
        "manual_actions": _as_str_list(obj["manual_actions"]),
    }
    try:
        conf = float(obj["confidence"])
    except (TypeError, ValueError) as exc:
        raise ModelCompatError("confidence 不是数字") from exc
    if not 0.0 <= conf <= 1.0:
        raise ModelCompatError(f"confidence 超出 [0,1]：{conf}")
    out["confidence"] = round(conf, 3)
    return out


def _as_str_list(v: Any) -> list[str]:
    if isinstance(v, str):
        return [v.strip()] if v.strip() else []
    if isinstance(v, list):
        return [str(x).strip() for x in v if str(x).strip()]
    return [str(v).strip()] if v is not None and str(v).strip() else []


def call_provider(
    report: dict[str, Any],
    key: str,
    *,
    api_base: str | None = None,
    api_key: str | None = None,
    model: str | None = None,
    timeout_s: float = 60.0,
    env: dict[str, str] | None = None,
    transport: Any = None,
) -> dict[str, Any]:
    """对同一份报告调用一家厂商，返回统一结构的复核结果（不含 api_key）。"""
    spec, base, mdl, key_val = resolve_provider(key, api_base=api_base, api_key=api_key, model=model, env=env)
    url = base + "/chat/completions"
    body = build_payload(report, spec, mdl)
    req = urllib.request.Request(
        url,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {key_val}",
            "User-Agent": "lceda-dfm-fixer/model-compat",
        },
        method="POST",
    )
    t0 = time.time()
    try:
        if transport is not None:
            raw = transport(req, body)  # 契约回放/单测注入点，签名 (Request, dict) -> dict
        else:
            if not key_val:
                raise ModelCompatError(f"缺少 {spec.env_prefix}_API_KEY（真实调用必须自带密钥）")
            with urllib.request.urlopen(req, timeout=timeout_s) as resp:
                raw = json.loads(resp.read().decode("utf-8"))
        review = parse_review(_extract_text(raw))
    except urllib.error.HTTPError as exc:
        raise ModelCompatError(f"HTTP {exc.code}: {exc.read().decode('utf-8', 'replace')[:300]}") from exc
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ModelCompatError) as exc:
        raise ModelCompatError(f"{spec.vendor} 调用/解析失败：{exc}") from exc

    return {
        "vendor": spec.vendor,
        "provider": spec.key,
        "protocol": spec.protocol,
        "endpoint": url,
        "model": mdl,
        "elapsedSec": round(time.time() - t0, 3),
        "requestChars": len(body["messages"][1]["content"]),
        "responseModel": raw.get("model"),
        "usage": raw.get("usage"),
        "review": review,
    }


def run_matrix(
    report: dict[str, Any],
    keys: list[str],
    *,
    api_base: str | None = None,
    api_key: str | None = None,
    model: str | None = None,
    timeout_s: float = 60.0,
    env: dict[str, str] | None = None,
    transport: Any = None,
) -> dict[str, Any]:
    """对同一份报告、同一任务逐家跑通，返回矩阵结果（失败不中断其他厂商）。"""
    results = []
    for k in keys:
        try:
            results.append(
                {
                    "provider": k,
                    "ok": True,
                    "result": call_provider(
                        report, k, api_base=api_base, api_key=api_key, model=model,
                        timeout_s=timeout_s, env=env, transport=transport,
                    ),
                }
            )
        except ModelCompatError as exc:
            results.append({"provider": k, "ok": False, "error": str(exc)})
    ok = [r for r in results if r["ok"]]
    return {
        "case": report.get("case"),
        "task": "DRC 修复报告只读复核（统一 prompt / 统一 schema）",
        "generatedAt": time.strftime("%Y-%m-%d %H:%M:%S"),
        "protocol": "OpenAI Chat Completions",
        "tested": len(results),
        "passed": len(ok),
        "providers": [r["provider"] for r in results],
        "results": results,
    }
