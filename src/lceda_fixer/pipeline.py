"""编排：拷贝工程 → 打开 → 检测 → 出计划 → 落修改 → 原生复验 → 出报告。

铁律：永远不直接改用户给的工程。先整目录拷贝到 workdir，只在副本上动手，
报告里同时记录原目录的 sha256（前后一致才说明原件没被碰过）。
"""

from __future__ import annotations

import hashlib
import json
import shutil
import time
from pathlib import Path
from typing import Any

from . import rules
from .bridge import Bridge


def tree_sha256(root: str | Path) -> str:
    """目录树内容哈希：按相对路径排序，把 路径+文件哈希 串起来再 hash。"""
    root = Path(root)
    h = hashlib.sha256()
    for p in sorted(x for x in root.rglob("*") if x.is_file()):
        rel = p.relative_to(root).as_posix()
        h.update(rel.encode("utf-8"))
        h.update(hashlib.sha256(p.read_bytes()).digest())
    return h.hexdigest()


def _prepare_copy(project: str | Path, workdir: str | Path) -> Path:
    project = Path(project)
    if project.suffix.lower() != ".eprj3":
        raise ValueError(f"需要一个 .eprj3 工程文件：{project}")
    src_dir = project.parent
    tmp = Path(workdir) / (src_dir.name + "_tmp")
    dst = Path(workdir) / (src_dir.name + "_work")
    for d in (tmp, dst):
        if d.exists():
            shutil.rmtree(d)
    Path(workdir).mkdir(parents=True, exist_ok=True)
    shutil.copytree(src_dir, tmp)
    tmp.rename(dst)  # 两次改名确保 sha256 统计里没有半成品目录
    return dst / project.name


def run_case(
    bridge: Bridge,
    project: str | Path,
    workdir: str | Path,
    *,
    fix: bool = True,
    save: bool = True,
    tag: str | None = None,
    keep_session: bool = False,
) -> dict[str, Any]:
    project = Path(project)
    original_sha_before = tree_sha256(project.parent)
    started = time.time()

    work_project = _prepare_copy(project, workdir)
    sid = bridge.open_project(work_project)
    try:
        before_raw = bridge.invoke_payload(sid, "analyze.js")
        limits = before_raw.get("limits") or {}
        plan = rules.plan(before_raw.get("violations") or [], before_raw.get("states") or {}, limits)

        apply_raw = None
        if fix and (plan["ops"] or plan["loops"]):
            apply_raw = bridge.invoke_payload(
                sid,
                "apply.js",
                {"ops": plan["ops"], "loops": plan["loops"], "save": save, "verify": True},
            )
            after = apply_raw.get("verify") or {}
        else:
            # 无修复动作（或 --no-fix）：把基线结果当成 after，说明「没东西可改」
            after = dict(before_raw.get("drc") or {})
            after["violations"] = before_raw.get("violations") or []
            after.setdefault("state", None)
            after.setdefault("totalCount", None)
    finally:
        if not keep_session:
            bridge.close_session(sid)

    original_sha_after = tree_sha256(project.parent)
    before = dict(before_raw.get("drc") or {})
    before["violations"] = before_raw.get("violations") or []
    summary = rules.summarize_before_after(before, after)

    return {
        "case": tag or project.stem,
        "generatedAt": time.strftime("%Y-%m-%d %H:%M:%S"),
        "elapsedSec": round(time.time() - started, 1),
        "source": {
            "project": str(project),
            "workProject": str(work_project),
            "originalTreeSha256Before": original_sha_before,
            "originalTreeSha256After": original_sha_after,
            "originalUntouched": original_sha_before == original_sha_after,
        },
        "limits": limits,
        "before": before,
        "plan": plan,
        "apply": apply_raw,
        "after": after,
        "summary": summary,
    }


def inject_case(
    bridge: Bridge,
    project: str | Path,
    ops: list[dict[str, Any]],
    out_dir: str | Path,
    *,
    verify: bool = True,
) -> dict[str, Any]:
    """把给定缺陷注入到干净副本，产出可用于测试的夹具工程（原件只读）。"""
    project = Path(project).resolve()
    dst = Path(out_dir).resolve() / project.parent.name
    if dst.exists():
        shutil.rmtree(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(project.parent, dst)
    target = dst / project.name

    sha_before = tree_sha256(project.parent)
    sid = bridge.open_project(target)
    try:
        # 先 analyze：它负责把 PCB 文档打开到就绪，后面的 apply 都假设文档已开
        baseline = bridge.invoke_payload(sid, "analyze.js")
        raw = bridge.invoke_payload(sid, "apply.js", {"ops": ops, "loops": [], "save": True, "verify": verify})
    finally:
        bridge.close_session(sid)

    return {
        "kind": "inject",
        "generatedAt": time.strftime("%Y-%m-%d %H:%M:%S"),
        "baseProject": str(project),
        "injectedProject": str(target),
        "baseUntouched": sha_before == tree_sha256(project.parent),
        "ops": ops,
        "baselineDrc": (baseline or {}).get("drc"),
        "apply": raw,
    }


def write_report(report: dict[str, Any], out_path: str | Path) -> Path:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return out_path
