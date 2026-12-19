"""Lambda handlers, called exactly as Step Functions would: JSON in, JSON out."""

import json

import pytest

import handlers.persist as persist_mod
from gen_data import generate_event, make_rsvp_party
from handlers import parse_rules, persist, simulate, solve, suggest_fixes, verify
from handlers._common import BadInput
from layouts import build_layout


def wire(obj):
    """Round trip through JSON, like the state machine does."""
    return json.loads(json.dumps(obj))


@pytest.fixture(scope="module")
def event():
    return generate_event(seed=2, tables=build_layout("banquet_grid", 400).tables)


@pytest.fixture(scope="module")
def plan(event):
    out = wire(solve.handler({"event": event.to_dict(), "time_limit": 8}))
    assert out["status"] in ("optimal", "feasible")
    return out["assignment"]


def test_solve_then_verify(event, plan):
    out = wire(verify.handler(wire({"event": event.to_dict(), "plan": plan})))
    assert out["ok"] and out["violations"] == [] and out["summary"]["tables_used"] > 0


def test_verify_reports_a_broken_plan(event, plan):
    bad = dict(plan)
    a, b = event.separate[0]
    g = event.guest_by_id()
    bad[g[a].party_id] = bad[g[b].party_id]
    out = verify.handler({"event": event.to_dict(), "plan": bad})
    assert not out["ok"] and out["violations"]


def test_solve_rsvp_tier_returns_updated_event(event, plan):
    family = make_rsvp_party(event, 4, seed=5, party_id="LATE1")
    out = wire(solve.handler({"event": event.to_dict(), "previous": plan, "new_guests":
                              [g.__dict__ for g in family], "tier": "free_all", "time_limit": 8}))
    assert out["tier"] == "free_all" and "LATE1" in out["assignment"]
    assert len(out["event"]["guests"]) == len(event.guests) + 4


def test_solve_infeasible_returns_reasons_not_an_exception(event):
    d = event.to_dict()
    d["tables"] = d["tables"][:3]
    out = solve.handler({"event": d})
    assert out["status"] == "infeasible" and out["reasons"]


def test_bad_inputs_raise_badinput(event, plan):
    with pytest.raises(BadInput):
        solve.handler({})
    with pytest.raises(BadInput):
        solve.handler({"event": event.to_dict(), "tier": "pin_all"})  # tier without previous
    with pytest.raises(BadInput):
        solve.handler({"event": event.to_dict(), "previous": plan, "tier": "nope"})
    with pytest.raises(BadInput):
        verify.handler({"event": event.to_dict()})
    with pytest.raises(BadInput):
        simulate.handler({"event": event.to_dict(), "plan": plan, "k": 0})


def test_simulate_batches_and_aggregate(event, plan):
    batches = [wire(simulate.handler({"event": event.to_dict(), "plan": plan, "k": 3,
                                      "seed": s, "time_limit": 2})) for s in (0, 1)]
    agg = simulate.aggregate({"batches": batches})
    assert agg["scenarios"] == 6 and 0 <= agg["rate"] <= 1
    assert agg["absorbed"] == sum(b["absorbed"] for b in batches)


def test_suggest_fixes_handler(event):
    d = event.to_dict()
    for t in d["tables"]:
        t["accessible"] = False
    for t in d["tables"][:2]:
        t["accessible"] = True
    out = wire(suggest_fixes.handler({"event": d, "k": 1}))
    assert out["feasible"] is False and out["fixes"] and out["fixes"][0]["text"]


class FakeTable:
    def __init__(self):
        self.items = []

    def put_item(self, Item):
        self.items.append(Item)


def test_persist_writes_json_text(monkeypatch):
    table = FakeTable()
    monkeypatch.setattr(persist_mod, "_table", table)
    out = persist.handler({"event_id": "e1", "kind": "plan", "data": {"P1": "T01", "x": 1.5}})
    item = table.items[0]
    assert item["event_id"] == "e1" and item["sk"] == out["sk"] and out["sk"].startswith("PLAN#")
    assert json.loads(item["data"])["x"] == 1.5
    with pytest.raises(BadInput):
        persist.handler({"event_id": "e1", "kind": "secrets", "data": {}})


class FakeBedrock:
    def __init__(self, tool_input):
        self.tool_input, self.calls = tool_input, []

    def converse(self, **kw):
        self.calls.append(kw)
        name = kw["toolConfig"]["toolChoice"]["tool"]["name"]
        return {"output": {"message": {"content": [
            {"toolUse": {"name": name, "input": self.tool_input}}]}}}


def test_parse_rules_validates_llm_output(event, monkeypatch):
    monkeypatch.setenv("BEDROCK_MODEL_ID", "test-model")
    everyone = [g.id for g in event.guests]
    fake = FakeBedrock({"rules": [
        {"kind": "pin_table", "who": everyone, "table": "T01", "source": "seat everyone at table 1"},
        {"kind": "avoid_tag", "who": [event.guests[0].id], "tag": "near_exit", "source": "not near the exit"},
        {"kind": "avoid_tag", "who": ["Zed Nobody"], "tag": "near_exit", "source": "keep Zed away"},
    ]})
    out = wire(parse_rules.handler({"event": event.to_dict(), "text": "whatever"}, client=fake))
    assert len(out["rules"]) == 1 and out["rules"][0]["source"] == "not near the exit"
    assert {i["kind"] for i in out["issues"]} == {"rejected", "unknown"}
    # privacy: no guest name or id is sent to the model
    sent = json.dumps(fake.calls)
    assert all(g.name not in sent for g in event.guests[:50]) and event.guests[0].id not in sent


def test_parse_edit_mode_and_input_limits(event, monkeypatch):
    monkeypatch.setenv("BEDROCK_MODEL_ID", "test-model")
    fake = FakeBedrock({"ops": [{"op": "swap", "tables": ["T03", "T07"], "source": "swap 3 and 7"}, "junk"]})
    out = parse_rules.handler({"event": event.to_dict(), "text": "swap tables 3 and 7", "mode": "edit"}, client=fake)
    assert out["ops"] == [{"op": "swap", "tables": ["T03", "T07"], "source": "swap 3 and 7"}]
    with pytest.raises(BadInput):
        parse_rules.handler({"event": event.to_dict(), "text": "x" * 5000}, client=fake)
    monkeypatch.delenv("BEDROCK_MODEL_ID")
    with pytest.raises(BadInput):
        parse_rules.handler({"event": event.to_dict(), "text": "hi"}, client=fake)


def test_offline_parser_reads_the_demo_sentences(event, monkeypatch):
    monkeypatch.delenv("BEDROCK_MODEL_ID", raising=False)
    names = [g.name for g in event.guests]
    uncles = [n for n in names if n.startswith("Uncle")]
    text = f"{uncles[0]} and {uncles[1]} must be apart. Keep {uncles[0]} away from the exit."
    out = parse_rules.handler({"event": event.to_dict(), "text": text})
    assert out["engine"] == "offline" and out["issues"] == []
    assert [r["kind"] for r in out["rules"]] == ["separate", "avoid_tag"]
    ed = parse_rules.handler({"event": event.to_dict(), "mode": "edit",
                              "text": "swap tables 3 and 7. then move Uncle Raj to table 5"})
    assert ed["ops"][0] == {"op": "swap", "tables": ["T03", "T07"], "source": "swap tables 3 and 7"}
    assert ed["ops"][1]["table"] == "T05"


def test_layout_and_sample_handlers():
    from handlers import layouts, sample
    assert len(layouts.handler({})["layouts"]) == 7
    assert layouts.handler({"id": "u_shape"})["layout"]["features"]
    s = sample.handler({"layout": "stage_front"})
    assert len(s["event"]["guests"]) == 400
    with pytest.raises(BadInput):
        layouts.handler({"id": "nope"})
