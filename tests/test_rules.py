"""离线单测：只测规则引擎（不需要客户端，也不连网）。

运行：
    python -m unittest discover -s tests -v
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from lceda_fixer import rules  # noqa: E402

DATA = ROOT / "tests" / "data"
REAL = json.loads((DATA / "analyze_case3.json").read_text(encoding="utf-8"))

LIMITS = REAL["limits"]  # 真实采集：minTrack 0.127mm / viaHole 0.2999994mm / viaOuter 0.499999mm


def track_violation(obj1="t_wide", rule="copperThickness1oz", etype="Safe Spacing", obj2=None, obj2type="Track"):
    # 间距类违规的 obj*Type 会写 'Track'；Track Error / Via Size 的 obj1Type 是空串（真实数据如此）
    return {"ruleName": rule, "errorType": etype, "obj1": obj1, "obj1Type": "Track", "obj2": obj2, "obj2Type": obj2type}


class TestTargets(unittest.TestCase):
    def test_ceil_01mil(self):
        self.assertEqual(rules.ceil_01mil(0.127), 5.0)
        self.assertEqual(rules.ceil_01mil(0.3), 11.9)  # 11.811 → 11.9
        self.assertEqual(rules.ceil_01mil(0.5), 19.7)  # 19.685 → 19.7

    def test_derive_targets_real_limits(self):
        t = rules.derive_targets(LIMITS)
        self.assertEqual(t["min_track_width_mil"], 5.0)
        self.assertEqual(t["via_min_hole_mil"], 11.9)
        self.assertEqual(t["via_min_outer_mil"], 19.7)

    def test_derive_targets_missing(self):
        with self.assertRaises(ValueError):
            rules.derive_targets({"minTrackWidthMm": 0.127})


class TestRule1TrackWidth(unittest.TestCase):
    def test_narrow_track_is_widened_to_min(self):
        violations = [track_violation(obj1="t1", etype="Track Error")]
        states = {"tracks": {"t1": {"id": "t1", "w": 3, "net": "N1", "layer": 1, "locked": False}}, "vias": {}}
        p = rules.plan(violations, states, LIMITS)
        self.assertEqual(len(p["ops"]), 1)
        op = p["ops"][0]
        self.assertEqual((op["rule"], op["kind"], op["id"]), (rules.RULE_TRACK_WIDTH, "track", "t1"))
        self.assertEqual(op["changes"], {"lineWidth": 5.0})
        self.assertEqual(p["loops"], [])

    def test_track_already_wide_enough_is_skipped(self):
        violations = [track_violation(obj1="t1", etype="Track Error")]
        states = {"tracks": {"t1": {"id": "t1", "w": 8, "locked": False}}, "vias": {}}
        p = rules.plan(violations, states, LIMITS)
        self.assertEqual(p["ops"], [])
        self.assertTrue(p["skipped"][0]["reason"].startswith("当前线宽 8mil 已不低于下限"))

    def test_locked_track_is_skipped(self):
        violations = [track_violation(obj1="t1", etype="Track Error")]
        states = {"tracks": {"t1": {"id": "t1", "w": 3, "locked": True}}, "vias": {}}
        p = rules.plan(violations, states, LIMITS)
        self.assertEqual(p["ops"], [])
        self.assertEqual(p["skipped"][0]["reason"], "图元已锁定")

    def test_missing_state_is_skipped_not_crashed(self):
        p = rules.plan([track_violation(obj1="", etype="Track Error")], {"tracks": {}, "vias": {}}, LIMITS)
        self.assertEqual(p["ops"], [])
        self.assertTrue(p["skipped"])


class TestRule2ViaSize(unittest.TestCase):
    def test_hole_only(self):
        v = {"ruleName": "viaSize", "errorType": "Via Size", "obj1": "v1"}
        states = {"tracks": {}, "vias": {"v1": {"id": "v1", "hole": 6, "dia": 20.6, "locked": False}}}
        p = rules.plan([v], states, LIMITS)
        self.assertEqual(len(p["ops"]), 1)
        self.assertEqual(p["ops"][0]["changes"], {"holeDiameter": 11.9})

    def test_outer_only(self):
        v = {"ruleName": "viaSize", "errorType": "Via Size", "obj1": "v1"}
        states = {"tracks": {}, "vias": {"v1": {"id": "v1", "hole": 12, "dia": 15, "locked": False}}}
        p = rules.plan([v], states, LIMITS)
        self.assertEqual(p["ops"][0]["changes"], {"diameter": 19.7})

    def test_both_below(self):
        v = {"ruleName": "viaSize", "errorType": "Via Size", "obj1": "v1"}
        states = {"tracks": {}, "vias": {"v1": {"id": "v1", "hole": 6, "dia": 15, "locked": False}}}
        p = rules.plan([v], states, LIMITS)
        self.assertEqual(p["ops"][0]["changes"], {"holeDiameter": 11.9, "diameter": 19.7})

    def test_ok_via_skipped(self):
        v = {"ruleName": "viaSize", "errorType": "Via Size", "obj1": "v1"}
        states = {"tracks": {}, "vias": {"v1": {"id": "v1", "hole": 12, "dia": 20.6, "locked": False}}}
        p = rules.plan([v], states, LIMITS)
        self.assertEqual(p["ops"], [])


class TestRule3Spacing(unittest.TestCase):
    def test_real_case3_produces_one_loop(self):
        p = rules.plan(REAL["violations"], REAL["states"], REAL["limits"])
        self.assertEqual(p["ops"], [])
        self.assertEqual(len(p["loops"]), 1)
        lp = p["loops"][0]
        self.assertEqual(lp["id"], "3fff0820fc7edd7a")
        self.assertEqual(lp["minW"], 5.0)
        self.assertEqual(lp["tol"], 0.5)
        # 其它被牵连的邻线只出现在 1~2 条里时，不能被当成肇事方
        others = {s["id"] for s in p["skipped"] if s["rule"] == rules.RULE_SPACING_NARROW}
        self.assertNotIn("3fff0820fc7edd7a", others)

    def test_single_pair_is_not_auto_fixed(self):
        violations = [track_violation(obj1="a", obj2="b", etype="Safe Spacing")]
        states = {
            "tracks": {
                "a": {"id": "a", "w": 8, "locked": False},
                "b": {"id": "b", "w": 8, "locked": False},
            },
            "vias": {},
        }
        p = rules.plan(violations, states, LIMITS)
        self.assertEqual(p["loops"], [])
        self.assertEqual(len([s for s in p["skipped"] if s["rule"] == rules.RULE_SPACING_NARROW]), 2)

    def test_r1_takes_precedence_over_r3(self):
        violations = [track_violation(obj1="a", obj2="b", etype="Safe Spacing"), track_violation(obj1="a", obj2="c", etype="Safe Spacing")]
        states = {
            "tracks": {
                "a": {"id": "a", "w": 3, "locked": False},  # 又细又挤：先按线宽不足处理
                "b": {"id": "b", "w": 8, "locked": False},
                "c": {"id": "c", "w": 8, "locked": False},
            },
            "vias": {},
        }
        p = rules.plan(violations + [track_violation(obj1="a", etype="Track Error")], states, LIMITS)
        self.assertEqual([op["rule"] for op in p["ops"]], [rules.RULE_TRACK_WIDTH])
        self.assertEqual(p["loops"], [])
        reasons = [s["reason"] for s in p["skipped"] if s["id"] == "a" and s["rule"] == rules.RULE_SPACING_NARROW]
        self.assertTrue(any("优先走 R1" in r for r in reasons))

    def test_at_min_width_cannot_narrow(self):
        violations = [track_violation(obj1="a", obj2="b"), track_violation(obj1="a", obj2="c")]
        states = {
            "tracks": {
                "a": {"id": "a", "w": 5, "locked": False},
                "b": {"id": "b", "w": 8, "locked": False},
                "c": {"id": "c", "w": 8, "locked": False},
            },
            "vias": {},
        }
        p = rules.plan(violations, states, LIMITS)
        self.assertEqual(p["loops"], [])


class TestSummary(unittest.TestCase):
    def test_before_after_tally(self):
        before = {
            "totalCount": 3,
            "violations": [
                {"ruleName": "copperThickness1oz", "errorType": "Track Error"},
                {"ruleName": "copperThickness1oz", "errorType": "Track Error"},
                {"ruleName": "Import Changes", "errorType": "Netlist Error"},
            ],
        }
        after = {
            "totalCount": 1,
            "violations": [{"ruleName": "Import Changes", "errorType": "Netlist Error"}],
        }
        s = rules.summarize_before_after(before, after)
        self.assertEqual(s["cleared"], {"copperThickness1oz | Track Error": 2})
        self.assertEqual(s["remaining"], {"Import Changes | Netlist Error": 1})
        self.assertEqual((s["beforeTotal"], s["afterTotal"]), (3, 1))


if __name__ == "__main__":
    unittest.main()
