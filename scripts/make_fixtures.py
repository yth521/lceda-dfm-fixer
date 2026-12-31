#!/usr/bin/env python
"""准备基线工程 + 用缺陷注入生成 3 个测试夹具。

用法（仓库根目录）：
    PYTHONPATH=src python scripts/make_fixtures.py            # 基线已存在则复用
    PYTHONPATH=src python scripts/make_fixtures.py --fetch    # 强制重新下载官方基线

产物：
    out/base/rev3-4layer/...                官方参考工程（只读素材）
    out/fixtures/<case_id>/rev3-4layer/...  带已知缺陷的夹具（由 inject 生成）
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from lceda_fixer.bridge import Bridge  # noqa: E402
from lceda_fixer.pipeline import inject_case, write_report  # noqa: E402

SPEC = json.loads((ROOT / "fixtures" / "cases.json").read_text(encoding="utf-8"))


def ensure_base(base_dir: Path, fetch: bool) -> Path:
    """返回 .eprj3 路径；缺失时从官方仓库下载 zip 解出 board/rev3-4layer。"""
    base = SPEC["base"]
    proj_dir = base_dir / Path(base["subdir"]).name
    project = proj_dir / base["project"]
    if project.exists() and not fetch:
        return project

    cache = base_dir / "_download"
    cache.mkdir(parents=True, exist_ok=True)
    zpath = cache / "base.zip"
    if fetch or not zpath.exists():
        print(f"[fetch] {base['zip']}")
        urllib.request.urlretrieve(base["zip"], zpath)
    with zipfile.ZipFile(zpath) as zf:
        names = zf.namelist()
        root = names[0].split("/")[0]
        prefix = f"{root}/{base['subdir']}/"
        members = [n for n in names if n.startswith(prefix)]
        if not members:
            raise SystemExit(f"zip 里找不到 {prefix}")
        if proj_dir.exists():
            shutil.rmtree(proj_dir)
        for n in members:
            rel = n[len(prefix):]
            if not rel:
                continue
            dst = proj_dir / rel
            if n.endswith("/"):
                dst.mkdir(parents=True, exist_ok=True)
            else:
                dst.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(n) as src, open(dst, "wb") as out:
                    shutil.copyfileobj(src, out)
    print(f"[base] {project}")
    return project


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-dir", default=str(ROOT / "out" / "base"))
    ap.add_argument("--fixtures-dir", default=str(ROOT / "out" / "fixtures"))
    ap.add_argument("--fetch", action="store_true", help="强制重新下载官方基线")
    args = ap.parse_args()

    base_project = ensure_base(Path(args.base_dir), args.fetch)

    bridge = Bridge()
    bridge.ensure_service()
    made = []
    for case in SPEC["cases"]:
        if not case["ops"]:
            print(f"[skip] {case['id']}: 无注入（干净基线直接用 out/base）")
            continue
        out_dir = Path(args.fixtures_dir) / case["id"]
        report = inject_case(bridge, base_project, case["ops"], out_dir)
        write_report(report, out_dir / "inject_report.json")
        verify = (report.get("apply") or {}).get("verify") or {}
        print(f"[inject] {case['id']}: ops={len(case['ops'])} 注入后 DRC total={verify.get('totalCount')} -> {report['injectedProject']}")
        made.append(case["id"])
    print(f"完成：{len(made)} 个夹具")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
