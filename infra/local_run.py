"""Run a state machine definition locally against the real handlers (no AWS).

A deliberately small interpreter for the parts of the States language we use: Task (Lambda
invoke), Choice, Pass, Map, Succeed, Fail, Parameters, ResultSelector, ResultPath, InputPath,
OutputPath and Catch. It exists to catch wiring mistakes (a wrong path, a state that points
nowhere) before you paste a definition into Workflow Studio. It is not a full emulator:
Retry, timeouts and Standard-workflow limits are not modelled.
"""

from __future__ import annotations

import copy
import importlib
import re
from typing import Any, Callable

FUNCTIONS = {"solve": ("handlers.solve", "handler"), "verify": ("handlers.verify", "handler"),
             "simulate": ("handlers.simulate", "handler"), "aggregate": ("handlers.simulate", "aggregate"),
             "suggest_fixes": ("handlers.suggest_fixes", "handler"), "persist": ("handlers.persist", "handler"),
             "parse_rules": ("handlers.parse_rules", "handler"), "edit": ("handlers.edit", "handler")}


class ExecutionFailed(Exception):
    def __init__(self, error: str, cause: str = ""):
        super().__init__(f"{error}: {cause}")
        self.error, self.cause = error, cause


_MISSING = object()  # "no default given: raise"
_ABSENT = object()  # "path not there"


def _steps(path: str) -> list[str | int]:
    out: list[str | int] = []
    for part in re.findall(r"[^.\[\]]+|\[\d+\]", path.lstrip("$")):
        out.append(int(part[1:-1]) if part.startswith("[") else part)
    return out


def get(path: str, data: Any, ctx: dict | None = None, default: Any = _MISSING) -> Any:
    if path.startswith("$$"):
        cur, steps = ctx or {}, _steps(path[1:])
    else:
        cur, steps = data, _steps(path)
    for s in steps:
        try:
            cur = cur[s]
        except (KeyError, IndexError, TypeError):
            if default is _MISSING:
                raise ExecutionFailed("States.Runtime", f"Path {path} not found")
            return default
    return cur


def put(path: str | None, data: Any, value: Any) -> Any:
    if path is None:
        return value
    if path == "$":
        return value
    data = copy.deepcopy(data) if isinstance(data, dict) else {}
    steps = _steps(path)
    cur = data
    for s in steps[:-1]:
        cur = cur.setdefault(s, {})
    cur[steps[-1]] = value
    return data


def template(spec: Any, data: Any, ctx: dict) -> Any:
    """Parameters / ResultSelector: keys ending in .$ are read from the data."""
    if isinstance(spec, dict):
        out = {}
        for k, v in spec.items():
            if k.endswith(".$"):
                out[k[:-2]] = get(v, data, ctx)
            else:
                out[k] = template(v, data, ctx)
        return out
    if isinstance(spec, list):
        return [template(v, data, ctx) for v in spec]
    return spec


def test_rule(rule: dict, data: Any) -> bool:
    if "And" in rule:
        return all(test_rule(r, data) for r in rule["And"])
    if "Or" in rule:
        return any(test_rule(r, data) for r in rule["Or"])
    if "Not" in rule:
        return not test_rule(rule["Not"], data)
    present = get(rule["Variable"], data, default=_ABSENT) is not _ABSENT
    if "IsPresent" in rule:
        return present == rule["IsPresent"]
    if not present:
        return False
    v = get(rule["Variable"], data)
    for op, want in rule.items():
        if op == "StringEquals":
            return v == want
        if op == "BooleanEquals":
            return v is want
        if op == "NumericEquals":
            return v == want
    raise ExecutionFailed("States.Runtime", f"Unsupported rule {rule}")


class Runner:
    def __init__(self, prefix: str = "baithak-", stub: dict[str, Callable] | None = None):
        self.prefix = prefix
        self.stub = stub or {}
        self.trace: list[str] = []
        self.calls: list[tuple[str, dict]] = []

    def _invoke(self, name: str, payload: dict) -> dict:
        fn = name.removeprefix(self.prefix)
        self.calls.append((fn, payload))
        if fn in self.stub:
            return self.stub[fn](payload)
        mod, attr = FUNCTIONS[fn]
        return getattr(importlib.import_module(mod), attr)(copy.deepcopy(payload))

    def run(self, definition: dict, data: Any, ctx: dict | None = None) -> Any:
        states, name = definition["States"], definition["StartAt"]
        ctx = ctx or {}
        for _ in range(500):
            st = states[name]
            self.trace.append(name)
            t = st["Type"]
            if t == "Fail":
                raise ExecutionFailed(st.get("Error", ""), st.get("Cause", ""))
            if t == "Succeed":
                return data
            if t == "Choice":
                for c in st["Choices"]:
                    if test_rule(c, data):
                        name = c["Next"]
                        break
                else:
                    if "Default" not in st:
                        raise ExecutionFailed("States.NoChoiceMatched", name)
                    name = st["Default"]
                continue

            inp = get(st["InputPath"], data) if "InputPath" in st else data
            try:
                if t == "Pass":
                    res = template(st["Parameters"], inp, ctx) if "Parameters" in st else st.get("Result", inp)
                elif t == "Task":
                    p = template(st["Parameters"], inp, ctx)
                    out = self._invoke(p["FunctionName"], p["Payload"])
                    raw = {"Payload": out, "StatusCode": 200}  # what lambda:invoke returns
                    res = template(st["ResultSelector"], raw, ctx) if "ResultSelector" in st else raw
                elif t == "Map":
                    items = get(st["ItemsPath"], inp)
                    res = []
                    for i in items:
                        item = template(st["ItemSelector"], inp, {**ctx, "Map": {"Item": {"Value": i}}})
                        res.append(self.run(st["ItemProcessor"], item, ctx))
                else:
                    raise ExecutionFailed("States.Runtime", f"Unsupported state type {t}")
            except Exception as exc:
                handled = self._catch(st, exc, data)
                if handled is None:
                    raise
                data, name = handled
                continue
            data = put(st.get("ResultPath", "$"), data, res) if t != "Pass" or "ResultPath" in st else res
            if "OutputPath" in st:
                data = get(st["OutputPath"], data)
            if st.get("End"):
                return data
            name = st["Next"]
        raise ExecutionFailed("States.Runtime", "Too many steps (loop?)")

    @staticmethod
    def _catch(st: dict, exc: Exception, data: Any):
        err = type(exc).__name__ if not isinstance(exc, ExecutionFailed) else exc.error
        for c in st.get("Catch", []):
            if err in c["ErrorEquals"] or "States.ALL" in c["ErrorEquals"]:
                return put(c.get("ResultPath"), data, {"Error": err, "Cause": str(exc)}), c["Next"]
        return None
