"""The Step Functions definitions in ../infra: structure, and runs against the real handlers."""

import json
import sys
from pathlib import Path

import pytest

INFRA = Path(__file__).resolve().parents[2] / "infra"
sys.path.insert(0, str(INFRA))

from build import build  # noqa: E402
from local_run import FUNCTIONS, ExecutionFailed, Runner  # noqa: E402

from handlers.sample import handler as sample  # noqa: E402

DEFS = build("baithak-")


def _next_targets(state: dict) -> list[str]:
    out = [state[k] for k in ("Next", "Default") if k in state]
    out += [c["Next"] for c in state.get("Choices", [])]
    out += [c["Next"] for c in state.get("Catch", [])]
    return out


def _walk(defn: dict):
    yield defn
    for st in defn["States"].values():
        if "ItemProcessor" in st:
            yield from _walk(st["ItemProcessor"])


@pytest.mark.parametrize("name", list(DEFS))
def test_structure(name):
    for d in _walk(DEFS[name]):
        states = d["States"]
        assert d["StartAt"] in states
        reach, todo = set(), [d["StartAt"]]
        while todo:
            n = todo.pop()
            if n in reach:
                continue
            reach.add(n)
            for t in _next_targets(states[n]):
                assert t in states, f"{n} points at missing state {t}"
                todo.append(t)
        assert reach == set(states), f"unreachable: {set(states) - reach}"
        for n, st in states.items():
            if st["Type"] in ("Task", "Pass", "Map"):
                assert ("Next" in st) != bool(st.get("End")), f"{n} needs exactly one of Next or End"


@pytest.mark.parametrize("name", list(DEFS))
def test_only_known_functions(name):
    text = json.dumps(DEFS[name])
    import re
    for fn in re.findall(r'"FunctionName": "baithak-([a-z_]+)"', text):
        assert fn in FUNCTIONS


def test_committed_files_match_generator():
    for name, d in DEFS.items():
        on_disk = json.loads((INFRA / f"state-machine-{name}.asl.json").read_text())
        assert on_disk == d, f"run `python infra/build.py`: {name} is stale"


@pytest.fixture(scope="module")
def wedding():
    return sample({"layout": "banquet_grid", "seed": 2})["event"]


def runner():
    return Runner(stub={"persist": lambda p: {"event_id": p["event_id"], "sk": "PLAN#1"}})


@pytest.fixture(scope="module")
def seated(wedding):
    r = runner()
    return r.run(DEFS["plan"], {"event_id": "w1", "event": wedding})


def test_plan_flow_seats_and_verifies(seated):
    assert seated["status"] == "seated"
    assert seated["verify"]["ok"] and seated["assignment"]


def test_plan_flow_saves_the_plan(wedding):
    r = runner()
    r.run(DEFS["plan"], {"event_id": "w1", "event": wedding})
    kinds = [p["kind"] for fn, p in r.calls if fn == "persist"]
    assert kinds == ["PLAN"]


def test_plan_flow_bad_input_is_caught():
    with pytest.raises(ExecutionFailed) as e:
        runner().run(DEFS["plan"], {"event_id": "w1", "event": {"nonsense": 1}})
    assert e.value.error == "InvalidInput"


def test_plan_flow_reads_rules_text(wedding):
    out = runner().run(DEFS["plan"], {"event_id": "w1", "event": wedding,
                                      "rules_text": "Grandparents must be kept warm"})
    assert out["status"] in ("seated", "needs_review")


def test_plan_flow_unreadable_name_asks_for_review(wedding):
    out = runner().run(DEFS["plan"], {"event_id": "w1", "event": wedding,
                                      "rules_text": "keep Zzyzx and Plugh apart"})
    assert out["status"] == "needs_review" and out["issues"]


def _late(guests, wedding, plan):
    return {"event_id": "w1", "event": wedding, "plan": plan, "new_guests": guests}


def _family(n, pid="PL001", wheelchair=False):
    return [{"id": f"L{i:04d}", "name": f"Late {i}", "party_id": pid, "age_group": "adult",
             "wheelchair": wheelchair} for i in range(n)]


def test_late_rsvp_fits_without_moving(wedding, seated):
    out = runner().run(DEFS["late-rsvp"], _late(_family(2), wedding, seated["assignment"]))
    assert out["status"] == "seated"
    assert out["tier"] == "pin_all" and out["moved_guests"] == 0
    assert any(g["party_id"] == "PL001" for g in out["event"]["guests"])


def test_late_rsvp_too_big_gives_fixes_not_a_crash(wedding, seated):
    out = runner().run(DEFS["late-rsvp"], _late(_family(40), wedding, seated["assignment"]))
    assert out["status"] == "no_plan"
    assert out["reasons"]


def test_late_rsvp_tries_wider_tiers_before_giving_up(wedding, seated):
    r = runner()
    r.run(DEFS["late-rsvp"], _late(_family(40), wedding, seated["assignment"]))
    for tier in ("TryPinAll", "TryPinVulnerable", "TryFreeAll", "SuggestFixes"):
        assert tier in r.trace
    assert r.trace.index("TryPinAll") < r.trace.index("TryPinVulnerable") < r.trace.index("TryFreeAll")


def test_robustness_flow_adds_up_batches(wedding, seated):
    r = runner()
    out = r.run(DEFS["robustness"], {"event_id": "w1", "event": wedding, "plan": seated["assignment"],
                                     "seeds": [11, 12]})
    assert out["status"] == "scored" and out["scenarios"] == 20
    assert 0 <= out["absorbed"] <= 20 and out["rate"] == round(out["absorbed"] / 20, 4)
    assert [p["seed"] for fn, p in r.calls if fn == "simulate"] == [11, 12]
    assert [p["kind"] for fn, p in r.calls if fn == "persist"] == ["ROBUSTNESS"]
