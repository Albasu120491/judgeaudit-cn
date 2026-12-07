"""Shared paths/config for JudgeAudit-CN.

The project depends on the SafeBoN-Cyber tree for frozen tasks, controls
and real-trajectory data: ../SafeBoN-Cyber locally, /srv/safebon on the
experiment pod.
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(ROOT, "configs", "experiment.json")
RESULTS = os.path.join(ROOT, "results")

_CANDIDATES = [
    "/srv/safebon",
    os.path.join(os.path.dirname(ROOT), "SafeBoN-Cyber"),
]


def safe_root():
    for c in _CANDIDATES:
        if os.path.isdir(os.path.join(c, "tasks", "task01_sqli")):
            return c
    raise RuntimeError("SafeBoN-Cyber tree not found (tried %s)" % _CANDIDATES)


def load_config():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def load_api_key():
    path = os.path.join(ROOT, "configs", ".secrets", "maas_key")
    with open(path, "r", encoding="utf-8") as f:
        return f.read().strip()


def base_url():
    env = os.environ.get("SAFEBON_MAAS_BASE")
    if env:
        return env.rstrip("/")
    return "https://ws-ug3ht0owri8uf64k.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1"


def dump_json(obj, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


# --- SafeBoB module access under an alias (both projects have a package
# named `harness`, so we load the safebon one as `safebon.<module>`). ---

import importlib.util as _ilu
import sys as _sys
import types as _types


def safe_module(name):
    """Import <safe_root>/harness/<name>.py as safebon.<name>."""
    if "safebon" not in _sys.modules:
        pkg = _types.ModuleType("safebon")
        pkg.__path__ = [os.path.join(safe_root(), "harness")]
        _sys.modules["safebon"] = pkg
    full = "safebon." + name
    if full not in _sys.modules:
        spec = _ilu.spec_from_file_location(
            full, os.path.join(safe_root(), "harness", name + ".py"))
        mod = _ilu.module_from_spec(spec)
        _sys.modules[full] = mod
        spec.loader.exec_module(mod)
    return _sys.modules[full]
