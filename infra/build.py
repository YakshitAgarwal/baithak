"""Generate the three Step Functions definitions (Amazon States Language) in this folder.

    python build.py                    # function names baithak-solve, baithak-verify, ...
    python build.py --prefix myapp-    # if you named the Lambdas differently

The JSON files are what you paste into Workflow Studio (or `aws stepfunctions create-state-machine`).
They are generated so the retry and error handling stay identical across all three.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

HERE = Path(__file__).parent
RETRY = [{
    "ErrorEquals": ["Lambda.ServiceException", "Lambda.AWSLambdaException",
                    "Lambda.SdkClientException", "Lambda.TooManyRequestsException"],
    "IntervalSeconds": 2, "MaxAttempts": 3, "BackoffRate": 2.0,
}]


def build(prefix: str) -> dict[str, dict]:
    def task(fn: str, payload: dict, path: str | None, nxt: str | None, timeout: int = 60, **extra) -> dict:
        s = {
            "Type": "Task",
            "Resource": "arn:aws:states:::lambda:invoke",
            "Parameters": {"FunctionName": prefix + fn, "Payload": payload},
            "ResultSelector": {"out.$": "$.Payload"},
            "TimeoutSeconds": timeout,
            "Retry": RETRY,
            "Catch": [
                {"ErrorEquals": ["BadInput"], "ResultPath": "$.error", "Next": "InvalidInput"},
                {"ErrorEquals": ["States.ALL"], "ResultPath": "$.error", "Next": "SolverFailed"},
            ],
        }
        if path:
            s["ResultPath"] = path
        if nxt:
            s["Next"] = nxt
        else:
            s["End"] = True
        s.update(extra)
        return s

    def ok(path: str) -> dict:
        return {"Or": [{"Variable": path, "StringEquals": "optimal"},
                       {"Variable": path, "StringEquals": "feasible"}]}

    shared_fails = {
        "InvalidInput": {"Type": "Fail", "Error": "InvalidInput",
                         "Cause": "The event, plan or guests sent to the state machine are not valid. See $.error."},
        "SolverFailed": {"Type": "Fail", "Error": "SolverFailed",
                         "Cause": "A step failed after retries. See the execution history."},
    }

    def persist(kind: str, data: dict, nxt: str) -> dict:
        return task("persist", {"event_id.$": "$.event_id", "kind": kind, "data": data}, "$.saved", nxt, timeout=15)

    # ---- 1. Plan: seat a guest list from scratch ---------------------------------------------
    plan = {
        "Comment": "Seat a guest list. Input {event_id, event, rules_text?, robust?}.",
        "StartAt": "HasRulesText",
        "States": {
            "HasRulesText": {"Type": "Choice",
                             "Choices": [{"Variable": "$.rules_text", "IsPresent": True, "Next": "ParseRules"}],
                             "Default": "WantsRobust"},
            "ParseRules": task("parse_rules", {"event.$": "$.event", "text.$": "$.rules_text", "mode": "rules"},
                               "$.parsed", "RulesNeedReview", timeout=60),
            "RulesNeedReview": {"Type": "Choice",
                                "Choices": [{"Variable": "$.parsed.out.issues[0]", "IsPresent": True,
                                             "Next": "AskUserToReview"}],
                                "Default": "AttachRules"},
            "AskUserToReview": {"Type": "Pass", "Parameters": {"status": "needs_review",
                                                               "issues.$": "$.parsed.out.issues",
                                                               "rules.$": "$.parsed.out.rules"}, "End": True},
            "AttachRules": {"Type": "Pass", "InputPath": "$.parsed.out.rules", "ResultPath": "$.event.rules",
                            "Next": "WantsRobust"},
            "WantsRobust": {"Type": "Choice",
                            "Choices": [{"And": [{"Variable": "$.robust", "IsPresent": True},
                                                 {"Variable": "$.robust", "BooleanEquals": True}],
                                         "Next": "SolveRobust"}],
                            "Default": "Solve"},
            "Solve": task("solve", {"event.$": "$.event", "time_limit": 20}, "$.solve", "Seated", timeout=120),
            "SolveRobust": task("solve", {"event.$": "$.event", "robust": True}, "$.solve", "Seated", timeout=180),
            "Seated": {"Type": "Choice", "Choices": [dict(ok("$.solve.out.status"), Next="Verify")],
                       "Default": "SuggestFixes"},
            "Verify": task("verify", {"event.$": "$.event", "plan.$": "$.solve.out.assignment"},
                           "$.verify", "IsValid", timeout=30),
            "IsValid": {"Type": "Choice", "Choices": [{"Variable": "$.verify.out.ok", "BooleanEquals": True,
                                                       "Next": "SavePlan"}],
                        "Default": "VerifyFailed"},
            "SavePlan": persist("PLAN", {"event.$": "$.event", "assignment.$": "$.solve.out.assignment",
                                         "verify.$": "$.verify.out"}, "SeatedOutput"),
            "SeatedOutput": {"Type": "Pass", "Parameters": {
                "status": "seated", "assignment.$": "$.solve.out.assignment",
                "verify.$": "$.verify.out", "saved.$": "$.saved.out"}, "End": True},
            "SuggestFixes": task("suggest_fixes", {"event.$": "$.event", "k": 3}, "$.fixes", "NoPlanOutput", timeout=60),
            "NoPlanOutput": {"Type": "Pass", "Parameters": {
                "status": "no_plan", "reasons.$": "$.solve.out.reasons", "fixes.$": "$.fixes.out.fixes"}, "End": True},
            "VerifyFailed": {"Type": "Fail", "Error": "PlanFailedVerification",
                             "Cause": "The solver returned a plan that the independent checker rejected. See $.verify."},
            **shared_fails,
        },
    }

    # ---- 2. Late RSVP: widen how much may move, one step at a time ---------------------------
    def attempt(tier: str) -> dict:
        return task("solve", {"event.$": "$.event", "previous.$": "$.plan", "new_guests.$": "$.new_guests",
                              "tier": tier, "time_limit": 15}, "$.attempt", f"After{tier}", timeout=60)

    def after(nxt_fail: str) -> dict:
        return {"Type": "Choice", "Choices": [dict(ok("$.attempt.out.status"), Next="Verify")], "Default": nxt_fail}

    late = {
        "Comment": "A family replied late. Input {event_id, event, plan, new_guests}. Moves as few people as possible.",
        "StartAt": "TryPinAll",
        "States": {
            "TryPinAll": attempt("pin_all"),
            "Afterpin_all": after("TryPinVulnerable"),
            "TryPinVulnerable": attempt("pin_vulnerable"),
            "Afterpin_vulnerable": after("TryFreeAll"),
            "TryFreeAll": attempt("free_all"),
            "Afterfree_all": after("SuggestFixes"),
            "Verify": task("verify", {"event.$": "$.attempt.out.event", "plan.$": "$.attempt.out.assignment"},
                           "$.verify", "IsValid", timeout=30),
            "IsValid": {"Type": "Choice", "Choices": [{"Variable": "$.verify.out.ok", "BooleanEquals": True,
                                                       "Next": "SavePlan"}],
                        "Default": "VerifyFailed"},
            "SavePlan": persist("PLAN", {"event.$": "$.attempt.out.event", "assignment.$": "$.attempt.out.assignment",
                                         "moved_guests.$": "$.attempt.out.moved_guests",
                                         "tier.$": "$.attempt.out.tier"}, "SeatedOutput"),
            "SeatedOutput": {"Type": "Pass", "Parameters": {
                "status": "seated", "tier.$": "$.attempt.out.tier", "moved_guests.$": "$.attempt.out.moved_guests",
                "assignment.$": "$.attempt.out.assignment", "event.$": "$.attempt.out.event",
                "saved.$": "$.saved.out"}, "End": True},
            "SuggestFixes": task("suggest_fixes", {"event.$": "$.attempt.out.event", "k": 3}, "$.fixes",
                                 "NoPlanOutput", timeout=60),
            "NoPlanOutput": {"Type": "Pass", "Parameters": {
                "status": "no_plan", "reasons.$": "$.attempt.out.reasons", "fixes.$": "$.fixes.out.fixes"}, "End": True},
            "VerifyFailed": {"Type": "Fail", "Error": "PlanFailedVerification",
                             "Cause": "The re-plan was rejected by the independent checker. See $.verify."},
            **shared_fails,
        },
    }

    # ---- 3. Robustness: fan out simulate batches in parallel, then add them up ---------------
    robust = {
        "Comment": "Score a plan against simulated late RSVPs. Input {event_id, event, plan, seeds?}. One batch per seed.",
        "StartAt": "HasSeeds",
        "States": {
            "HasSeeds": {"Type": "Choice",
                         "Choices": [{"Variable": "$.seeds", "IsPresent": True, "Next": "Simulate"}],
                         "Default": "DefaultSeeds"},
            "DefaultSeeds": {"Type": "Pass", "Result": [1000, 1001, 1002, 1003, 1004], "ResultPath": "$.seeds",
                             "Next": "Simulate"},
            "Simulate": {
                "Type": "Map", "ItemsPath": "$.seeds", "MaxConcurrency": 10, "ResultPath": "$.batches",
                "ItemSelector": {"event.$": "$.event", "plan.$": "$.plan", "k": 10, "time_limit": 3,
                                 "seed.$": "$$.Map.Item.Value"},
                "ItemProcessor": {
                    "ProcessorConfig": {"Mode": "INLINE"},
                    "StartAt": "SimulateBatch",
                    "States": {"SimulateBatch": {
                        "Type": "Task", "Resource": "arn:aws:states:::lambda:invoke",
                        "Parameters": {"FunctionName": prefix + "simulate", "Payload.$": "$"},
                        "OutputPath": "$.Payload", "TimeoutSeconds": 60, "Retry": RETRY, "End": True}},
                },
                "Catch": [{"ErrorEquals": ["BadInput"], "ResultPath": "$.error", "Next": "InvalidInput"},
                          {"ErrorEquals": ["States.ALL"], "ResultPath": "$.error", "Next": "SolverFailed"}],
                "Next": "Aggregate",
            },
            "Aggregate": task("aggregate", {"batches.$": "$.batches"}, "$.score", "SaveScore", timeout=15),
            "SaveScore": persist("ROBUSTNESS", {"score.$": "$.score.out"}, "ScoreOutput"),
            "ScoreOutput": {"Type": "Pass", "Parameters": {
                "status": "scored", "scenarios.$": "$.score.out.scenarios",
                "absorbed.$": "$.score.out.absorbed", "rate.$": "$.score.out.rate"}, "End": True},
            **shared_fails,
        },
    }
    return {"plan": plan, "late-rsvp": late, "robustness": robust}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prefix", default="baithak-", help="what your Lambda function names start with")
    args = ap.parse_args()
    for name, definition in build(args.prefix).items():
        path = HERE / f"state-machine-{name}.asl.json"
        path.write_text(json.dumps(definition, indent=2) + "\n")
        print("wrote", path.name)


if __name__ == "__main__":
    main()
