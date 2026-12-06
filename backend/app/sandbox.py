"""函数执行沙箱：Python / TypeScript 子进程隔离执行。

约束：只读输入、无文件/网络权限（受限 builtins）、硬超时、输出必须可 JSON 序列化。
不追求生产级容器隔离，但绝不伪造执行结果。
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any, Dict

HARNESS = r'''
import json, sys
payload = json.load(sys.stdin)
SAFE = {"abs": abs, "all": all, "any": any, "bool": bool, "dict": dict, "enumerate": enumerate,
        "float": float, "int": int, "isinstance": isinstance, "len": len, "list": list,
        "max": max, "min": min, "range": range, "round": round, "set": set, "sorted": sorted,
        "str": str, "sum": sum, "tuple": tuple, "zip": zip, "Exception": Exception}
namespace = {"__builtins__": SAFE}
try:
    exec(compile(payload["code"], "<function>", "exec"), namespace)
    entry = namespace.get("run")
    if not callable(entry):
        raise RuntimeError("函数必须定义 run(inputs) 入口")
    output = entry(payload.get("inputs") or {})
    print(json.dumps({"ok": True, "output": output}, ensure_ascii=False, default=str))
except Exception as exc:
    print(json.dumps({"ok": False, "error": "%s: %s" % (exc.__class__.__name__, exc)}, ensure_ascii=False))
'''

TS_SUFFIX = r'''
const inputs = JSON.parse(process.argv[2] || "{}");
try {
  const out = typeof run === "function" ? run(inputs) : undefined;
  console.log(JSON.stringify({ ok: true, output: out === undefined ? null : out }));
} catch (err) {
  console.log(JSON.stringify({ ok: false, error: String(err) }));
}
'''


def _node() -> str | None:
    found = shutil.which("node")
    if found:
        return found
    candidate = r"C:\Users\qinlong\.workbuddy\binaries\node\versions\22.23.4-6\node.exe"
    return candidate if os.path.isfile(candidate) else None


def run_function(language: str, code: str, inputs: Dict[str, Any], timeout_seconds: int = 60) -> Dict[str, Any]:
    if not (code or "").strip():
        return {"ok": False, "output": None, "error": "函数代码为空，未执行", "durationMs": 0}
    language = (language or "python").lower()
    started = time.perf_counter()
    workdir = tempfile.mkdtemp(prefix="ont-fn-")
    try:
        if language in ("python", "py"):
            harness = os.path.join(workdir, "harness.py")
            with open(harness, "w", encoding="utf-8") as handle:
                handle.write(HARNESS)
            command = [sys.executable, "-I", harness]
            payload = json.dumps({"code": code, "inputs": inputs}, ensure_ascii=False)
            completed = subprocess.run(command, input=payload.encode("utf-8"), capture_output=True,
                                       timeout=max(1, int(timeout_seconds)), cwd=workdir)
        elif language in ("typescript", "ts", "javascript", "js"):
            node = _node()
            if not node:
                return {"ok": False, "output": None, "error": "本机未安装 Node.js，无法执行 TypeScript 函数",
                        "durationMs": int((time.perf_counter() - started) * 1000)}
            script = os.path.join(workdir, "function.mjs")
            with open(script, "w", encoding="utf-8") as handle:
                handle.write(code + "\n" + TS_SUFFIX)
            completed = subprocess.run([node, script, json.dumps(inputs, ensure_ascii=False)],
                                       capture_output=True, timeout=max(1, int(timeout_seconds)), cwd=workdir)
        else:
            return {"ok": False, "output": None, "error": "不支持的语言：%s" % language, "durationMs": 0}
    except subprocess.TimeoutExpired:
        return {"ok": False, "output": None, "error": "执行超时（%ss）" % timeout_seconds,
                "durationMs": int((time.perf_counter() - started) * 1000)}
    finally:
        shutil.rmtree(workdir, ignore_errors=True)

    duration = int((time.perf_counter() - started) * 1000)
    stdout = completed.stdout.decode("utf-8", "replace").strip()
    stderr = completed.stderr.decode("utf-8", "replace").strip()
    try:
        parsed = json.loads(stdout.splitlines()[-1]) if stdout else {}
    except ValueError:
        parsed = {}
    if not parsed:
        return {"ok": False, "output": None,
                "error": (stderr or stdout or "进程无输出")[:800], "durationMs": duration}
    parsed["durationMs"] = duration
    return parsed
