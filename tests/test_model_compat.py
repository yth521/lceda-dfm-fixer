"""多模型兼容性解释层离线单测（不需要网络、不需要 API Key）。"""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from lceda_fixer import model_compat, report as report_mod

ROOT = Path(__file__).resolve().parents[1]
SAMPLE_REPORT = json.loads((ROOT / "evidence" / "reports" / "case3_spacing_wide.json").read_text(encoding="utf-8"))

REVIEW = {
    "root_cause": "同组 Safe Spacing 由过宽走线引发",
    "fix_summary": "二分收窄 40 → 8.29mil，违规 6 → 1",
    "residual_risks": ["载流能力需复核"],
    "manual_actions": ["人工处理网表不一致"],
    "confidence": 0.93,
}


def _resp(content: str, model: str, **extra) -> dict:
    return {
        "id": "unit", "object": "chat.completion", "model": model,
        "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": content}}],
        **extra,
    }


class TestPresets(unittest.TestCase):
    def test_three_vendors_preconfigured(self):
        self.assertEqual(set(model_compat.PRESETS), {"workbuddy", "deepseek", "minimax"})
        self.assertTrue(model_compat.PRESETS["workbuddy"].base_url.startswith("https://api.hunyuan.cloud.tencent.com"))
        self.assertTrue(model_compat.PRESETS["deepseek"].base_url.startswith("https://api.deepseek.com"))
        self.assertTrue(model_compat.PRESETS["minimax"].base_url.startswith("https://api.minimax.io/v1"))

    def test_env_override(self):
        env = {"DEEPSEEK_API_KEY": "k", "DEEPSEEK_API_BASE": "https://gw.local/v1", "DEEPSEEK_MODEL": "m1"}
        spec, base, mdl, key = model_compat.resolve_provider("deepseek", env=env)
        self.assertEqual(base, "https://gw.local/v1")
        self.assertEqual(mdl, "m1")
        self.assertEqual(key, "k")
        self.assertEqual(spec.vendor, "DeepSeek")

    def test_workbuddy_accepts_hunyuan_key(self):
        _, _, _, key = model_compat.resolve_provider("workbuddy", env={"HUNYUAN_API_KEY": "hk"})
        self.assertEqual(key, "hk")

    def test_custom_provider(self):
        spec, base, mdl, _ = model_compat.resolve_provider(
            "custom:MyVendor:https://my.local/v1:my-model", env={}
        )
        self.assertEqual(spec.vendor, "MyVendor")
        self.assertEqual(base, "https://my.local/v1")
        self.assertEqual(mdl, "my-model")


class TestPayloadAndParsing(unittest.TestCase):
    def test_same_payload_for_all_vendors(self):
        bodies = [model_compat.build_payload(SAMPLE_REPORT, model_compat.PRESETS[k], "m") for k in model_compat.PRESETS]
        self.assertEqual(bodies[0]["messages"], bodies[1]["messages"])
        self.assertEqual(bodies[1]["messages"], bodies[2]["messages"])
        self.assertIn("以下是同一任务的报告事实：", bodies[0]["messages"][1]["content"])
        self.assertIn("case3_spacing_wide", bodies[0]["messages"][1]["content"])

    def test_parse_fenced_json(self):
        txt = "```json\n" + json.dumps(REVIEW, ensure_ascii=False) + "\n```"
        self.assertEqual(model_compat.parse_review(txt), REVIEW)

    def test_parse_surrounding_prose(self):
        txt = "复核如下：\n" + json.dumps(REVIEW, ensure_ascii=False) + "\n以上。"
        self.assertEqual(model_compat.parse_review(txt), REVIEW)

    def test_parse_rejects_missing_keys(self):
        with self.assertRaises(model_compat.ModelCompatError):
            model_compat.parse_review('{"root_cause":"x"}')

    def test_parse_rejects_bad_confidence(self):
        bad = dict(REVIEW, confidence=1.5)
        with self.assertRaises(model_compat.ModelCompatError):
            model_compat.parse_review(json.dumps(bad, ensure_ascii=False))

    def test_extract_text_falls_back_to_reasoning(self):
        r = {"choices": [{"message": {"reasoning_content": json.dumps(REVIEW, ensure_ascii=False)}}]}
        self.assertEqual(model_compat.parse_review(model_compat._extract_text(r)), REVIEW)

    def test_extract_text_rejects_minimax_business_error(self):
        r = {"base_resp": {"status_code": 2013, "status_msg": "bad param"}, "choices": [{"message": {"content": "x"}}]}
        with self.assertRaises(model_compat.ModelCompatError):
            model_compat._extract_text(r)


class TestMatrixAndHtml(unittest.TestCase):
    def test_call_provider_all_three_formats(self):
        def transport(req, body):
            m = body["model"]
            text = json.dumps(REVIEW, ensure_ascii=False)
            if m == "deepseek-v4-flash":
                text = "```json\n" + text + "\n```"
                return _resp(text, m, choices=[{"message": {"content": text, "reasoning_content": "think"}}])
            if m == "MiniMax-M4":
                return _resp(text, m, base_resp={"status_code": 0, "status_msg": ""})
            return _resp(text, m)

        env = {f"{model_compat.PRESETS[k].env_prefix}_API_KEY": "stub" for k in model_compat.PRESETS}
        matrix = model_compat.run_matrix(SAMPLE_REPORT, list(model_compat.PRESETS), env=env, transport=transport)
        self.assertEqual(matrix["passed"], 3)
        self.assertEqual(matrix["tested"], 3)
        for r in matrix["results"]:
            self.assertEqual(r["result"]["review"], REVIEW)
            self.assertNotIn("stub", json.dumps(r, ensure_ascii=False))

    def test_matrix_isolates_failure(self):
        def transport(req, body):
            if body["model"] == "MiniMax-M4":
                raise model_compat.ModelCompatError("模拟某家超时")
            return _resp(json.dumps(REVIEW, ensure_ascii=False), body["model"])

        env = {f"{model_compat.PRESETS[k].env_prefix}_API_KEY": "stub" for k in model_compat.PRESETS}
        matrix = model_compat.run_matrix(SAMPLE_REPORT, list(model_compat.PRESETS), env=env, transport=transport)
        self.assertEqual(matrix["passed"], 2)
        self.assertEqual(matrix["tested"], 3)

    def test_html_renders_model_review_section(self):
        r = dict(SAMPLE_REPORT)
        r["modelCompat"] = {
            "task": "DRC 修复报告只读复核", "passed": 1, "tested": 1,
            "results": [{"provider": "deepseek", "ok": True, "result": {
                "vendor": "DeepSeek", "model": "deepseek-v4-flash", "protocol": "openai-chat-completions",
                "elapsedSec": 0.1, "review": REVIEW,
            }}],
        }
        h = report_mod.render_html(r)
        self.assertIn("六、多模型复核解释层", h)
        self.assertIn("DeepSeek", h)
        self.assertNotIn("http://", h)
        self.assertNotIn("https://", h)


if __name__ == "__main__":
    unittest.main()
