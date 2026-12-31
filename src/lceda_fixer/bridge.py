"""与 `lceda-pro` CLI 的全部交互都收在这个模块里。

约定：CLI 每次都在 stdout 打印一个 JSON 信封
    {"ok": true, "value": <返回值>, "logs": [...], "durationMs": ...}
    {"ok": false, "error": {...}}
本模块只负责调用、解析、把 ok:false 变成异常；不放任何业务判断。
"""

from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path
from typing import Any

# Windows 上 Electron CLI 偶尔在 stderr 打印 node 警告噪声，不影响 stdout 的 JSON 信封。
_NOISE_PREFIXES = ("(node:", "NODE_OPTION", "Warning:")


class LcedaError(RuntimeError):
    """CLI 返回 ok:false，或超时 / 无法解析输出。"""

    def __init__(self, message: str, detail: dict[str, Any] | None = None):
        super().__init__(message)
        self.detail = detail or {}


class Bridge:
    def __init__(self, exe: str | None = None, default_timeout_ms: int = 180_000):
        self.exe = exe or os.environ.get("LCEDA_PRO_CLI") or "lceda-pro"
        self.default_timeout_ms = default_timeout_ms
        self.payload_dir = Path(__file__).resolve().parent / "payloads"

    # ---------- 底层 ----------

    def _run(self, args: list[str], timeout_s: int = 120) -> Any:
        try:
            proc = subprocess.run(
                [self.exe, *args],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout_s,
            )
        except FileNotFoundError as exc:  # CLI 不在 PATH
            raise LcedaError(f"找不到 lceda-pro CLI（{self.exe}）：{exc}") from exc
        except subprocess.TimeoutExpired as exc:
            raise LcedaError(f"lceda-pro 调用超时（{timeout_s}s）：{' '.join(args[:3])}") from exc

        out = proc.stdout or ""
        start = out.find("{")
        if start < 0:
            raise LcedaError(
                f"CLI 没有返回 JSON 信封：rc={proc.returncode} stdout={out[:300]!r} stderr={proc.stderr[:300]!r}"
            )
        try:
            env = json.loads(out[start:])
        except json.JSONDecodeError as exc:
            raise LcedaError(f"无法解析 CLI 输出：{out[:300]!r}") from exc

        if not env.get("ok"):
            err = env.get("error") or {}
            code = err.get("code") if isinstance(err, dict) else None
            raise LcedaError(f"CLI 返回失败（{code}）：{json.dumps(env, ensure_ascii=False)[:600]}", env)
        return env.get("value")

    # ---------- 环境 ----------

    def doctor(self) -> dict[str, Any]:
        return self._run(["doctor"])

    def ensure_service(self, poll_s: int = 20, interval_s: float = 2.0) -> dict[str, Any]:
        """服务窗口没连上时自动 activate 并轮询 doctor。"""
        info = self.doctor()
        if info.get("connected"):
            return info
        self._run(["activate"], timeout_s=90)
        deadline = time.time() + poll_s
        while time.time() < deadline:
            time.sleep(interval_s)
            info = self.doctor()
            if info.get("connected"):
                return info
        raise LcedaError(f"服务窗口未就绪：{info}", info)

    # ---------- 会话 ----------

    def open_project(self, project_path: str | Path, timeout_s: int = 180) -> str:
        # 必须传绝对路径：客户端进程的 cwd 与调用方不同，相对路径会打开失败（会话看似建立但项目树永远不就绪）
        value = self._run(["open", "--path", str(Path(project_path).resolve())], timeout_s=timeout_s)
        sid = value.get("sessionId") if isinstance(value, dict) else None
        if not sid:
            raise LcedaError(f"open 未返回 sessionId：{value!r}")
        return sid

    def close_session(self, session_id: str) -> None:
        try:
            self._run(["session", "close", "--session", session_id, "--destroy", "true"], timeout_s=60)
        except LcedaError:
            pass  # 关闭失败不影响主流程结论

    def invoke_payload(self, session_id: str, payload_name: str, args: dict | None = None, timeout_ms: int | None = None) -> Any:
        payload = self.payload_dir / payload_name
        if not payload.exists():
            raise LcedaError(f"payload 不存在：{payload}")
        cmd = [
            "invoke",
            "--session",
            session_id,
            "--code-file",
            str(payload),
            "--timeout",
            str(timeout_ms or self.default_timeout_ms),
        ]
        if args is not None:
            cmd += ["--args", json.dumps(args, ensure_ascii=False)]
        timeout_s = int((timeout_ms or self.default_timeout_ms) / 1000) + 60
        return self._run(cmd, timeout_s=timeout_s)
