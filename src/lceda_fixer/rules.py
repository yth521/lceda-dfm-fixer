"""规则引擎：纯函数，不碰客户端、不碰网络，方便离线单测。

输入是 `analyze.js` 的返回（violations / states / limits），输出一份「修复计划」：
    {"ops": [...], "loops": [...], "skipped": [...]}

三条规则的定位（2026-12-31 实测依据见 docs/API_NOTES.md）：
  R1_TRACK_WIDTH    errorType='Track Error'（copperThickness1oz）→ 把线宽补到规则最小线宽
  R2_VIA_SIZE       errorType='Via Size'（viaSize）           → 把孔径/外径补到规则最小值
  R3_SPACING_NARROW errorType='Safe Spacing'（同一条走线反复肇事）→ 二分收窄，原生 DRC 复验通过才保留
"""

from __future__ import annotations

import math
from collections import Counter
from typing import Any

MM_PER_MIL = 0.0254

RULE_TRACK_WIDTH = "R1_TRACK_WIDTH"
RULE_VIA_SIZE = "R2_VIA_SIZE"
RULE_SPACING_NARROW = "R3_SPACING_NARROW"

# 一条走线至少在这么多条间距违规里充当当事方，才认为它是「过宽肇事」，值得二分收窄
SPACING_MIN_HITS = 2
# 二分收敛精度（mil）
SPACING_TOL_MIL = 0.5
# 单次最多处理的间距类走线数，避免异常板子跑爆时间
SPACING_MAX_LOOPS = 4


def ceil_01mil(mm: float) -> float:
    """mm → mil，向上取到 0.1mil，避免浮点卡在阈值边缘。"""
    return math.ceil(mm / MM_PER_MIL * 10 - 1e-9) / 10


def derive_targets(limits: dict[str, Any]) -> dict[str, float]:
    """从规则配置里抽出三个下限（mil）。缺项时抛出，明确失败。"""
    out: dict[str, float] = {}
    if limits.get("minTrackWidthMm") is not None:
        out["min_track_width_mil"] = ceil_01mil(limits["minTrackWidthMm"])
    if limits.get("viaHoleMinMm") is not None:
        out["via_min_hole_mil"] = ceil_01mil(limits["viaHoleMinMm"])
    if limits.get("viaOuterMinMm") is not None:
        out["via_min_outer_mil"] = ceil_01mil(limits["viaOuterMinMm"])
    missing = {"min_track_width_mil", "via_min_hole_mil", "via_min_outer_mil"} - set(out)
    if missing:
        raise ValueError(f"规则配置缺少阈值：{sorted(missing)}（limits={limits}）")
    return out


def plan(violations: list[dict[str, Any]], states: dict[str, Any], limits: dict[str, Any]) -> dict[str, Any]:
    targets = derive_targets(limits)
    min_w = targets["min_track_width_mil"]
    min_hole = targets["via_min_hole_mil"]
    min_outer = targets["via_min_outer_mil"]

    tracks: dict[str, dict] = {k: v for k, v in (states.get("tracks") or {}).items() if "w" in v}
    vias: dict[str, dict] = {k: v for k, v in (states.get("vias") or {}).items() if "hole" in v}

    ops: list[dict[str, Any]] = []
    loops: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    seen_op: set[tuple[str, str]] = set()
    fixed_tracks: set[str] = set()

    def skip(rule: str, vid: str, reason: str, **extra: Any) -> None:
        skipped.append({"rule": rule, "id": vid, "reason": reason, **extra})

    # ---- R1 线宽不足 ----
    for v in violations:
        etype = str(v.get("errorType") or "")
        if "track error" not in etype.lower():
            continue
        tid = v.get("obj1") or ""
        st = tracks.get(tid)
        if not st:
            skip(RULE_TRACK_WIDTH, tid, "找不到该走线（非走线对象或状态不可读）", ruleName=v.get("ruleName"))
            continue
        if st.get("locked"):
            skip(RULE_TRACK_WIDTH, tid, "图元已锁定", ruleName=v.get("ruleName"))
            continue
        w = float(st["w"])
        target = max(w, min_w)
        if target - w < 1e-9:
            skip(RULE_TRACK_WIDTH, tid, f"当前线宽 {w:g}mil 已不低于下限 {min_w:g}mil", ruleName=v.get("ruleName"))
            continue
        key = (RULE_TRACK_WIDTH, tid)
        if key in seen_op:
            continue
        seen_op.add(key)
        ops.append(
            {
                "rule": RULE_TRACK_WIDTH,
                "id": tid,
                "kind": "track",
                "changes": {"lineWidth": target},
                "reason": f"{v.get('ruleName')}：线宽 {w:g}mil < 下限 {min_w:g}mil",
            }
        )
        fixed_tracks.add(tid)

    # ---- R2 过孔尺寸不足 ----
    for v in violations:
        if str(v.get("errorType") or "").strip().lower() != "via size":
            continue
        vid = v.get("obj1") or ""
        st = vias.get(vid)
        if not st:
            skip(RULE_VIA_SIZE, vid, "找不到该过孔（状态不可读）", ruleName=v.get("ruleName"))
            continue
        if st.get("locked"):
            skip(RULE_VIA_SIZE, vid, "图元已锁定", ruleName=v.get("ruleName"))
            continue
        hole, dia = float(st["hole"]), float(st["dia"])
        new_hole = max(hole, min_hole)
        new_outer = max(dia, min_outer)
        changes: dict[str, float] = {}
        if new_hole - hole > 1e-9:
            changes["holeDiameter"] = new_hole
        if new_outer - dia > 1e-9:
            changes["diameter"] = new_outer
        if not changes:
            skip(RULE_VIA_SIZE, vid, f"孔径 {hole:g}mil / 外径 {dia:g}mil 已满足下限", ruleName=v.get("ruleName"))
            continue
        key = (RULE_VIA_SIZE, vid)
        if key in seen_op:
            continue
        seen_op.add(key)
        ops.append(
            {
                "rule": RULE_VIA_SIZE,
                "id": vid,
                "kind": "via",
                "changes": changes,
                "reason": f"{v.get('ruleName')}：孔径 {hole:g}mil（下限 {min_hole:g}）/ 外径 {dia:g}mil（下限 {min_outer:g}）",
            }
        )

    # ---- R3 间距：同一条走线反复肇事 → 二分收窄 ----
    hits: Counter[str] = Counter()
    for v in violations:
        if "spacing" not in str(v.get("errorType") or "").lower():
            continue
        for id_key, type_key in (("obj1", "obj1Type"), ("obj2", "obj2Type")):
            if v.get(type_key) == "Track":
                tid = v.get(id_key) or ""
                if tid in tracks:
                    hits[tid] += 1

    candidates = []
    for tid, n in hits.most_common():
        if tid in fixed_tracks:
            skip(RULE_SPACING_NARROW, tid, "同时被 R1 判为线宽不足，优先走 R1", spacingHits=n)
            continue
        st = tracks[tid]
        if n < SPACING_MIN_HITS:
            skip(RULE_SPACING_NARROW, tid, f"仅出现在 {n} 条间距违规里，不认定为过宽肇事，交人工", spacingHits=n)
            continue
        if st.get("locked"):
            skip(RULE_SPACING_NARROW, tid, "图元已锁定", spacingHits=n)
            continue
        if float(st["w"]) <= min_w + 1e-9:
            skip(RULE_SPACING_NARROW, tid, f"线宽 {st['w']:g}mil 已到下限，无法再收窄", spacingHits=n)
            continue
        candidates.append((tid, n, float(st["w"])))

    for tid, n, w in candidates[:SPACING_MAX_LOOPS]:
        loops.append(
            {
                "rule": RULE_SPACING_NARROW,
                "id": tid,
                "minW": min_w,
                "tol": SPACING_TOL_MIL,
                "reason": f"在 {n} 条间距违规中肇事；当前线宽 {w:g}mil，二分收窄至仍能通过原生 DRC 的最大线宽",
            }
        )

    return {"ops": ops, "loops": loops, "skipped": skipped, "targets": targets}


def summarize_before_after(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    """按 (ruleName, errorType) 归类计数，给出 before/after 对比。"""
    def tally(drc: dict[str, Any]) -> dict[str, int]:
        c: Counter[str] = Counter()
        for v in drc.get("violations") or []:
            c[f"{v.get('ruleName')} | {v.get('errorType')}"] += 1
        return dict(c)

    b, a = tally(before), tally(after)
    return {
        "beforeTotal": before.get("totalCount"),
        "afterTotal": after.get("totalCount"),
        "before": b,
        "after": a,
        "cleared": {k: b[k] - a.get(k, 0) for k in b if b[k] > a.get(k, 0)},
        "remaining": {k: v for k, v in a.items() if v > 0},
    }
