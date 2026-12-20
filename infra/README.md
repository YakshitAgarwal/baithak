# Step Functions

Three Standard state machines. They call the Lambdas in `solver/handlers/` and add the parts a Lambda can't do alone: retries, branching, parallel fan-out and a visible history of every run.

| File | What it does | Input |
|---|---|---|
| `state-machine-plan.asl.json` | Seat a guest list: (read rules) → solve → check → save. If no plan exists, return the cheapest fixes. | `{event_id, event, rules_text?, robust?}` |
| `state-machine-late-rsvp.asl.json` | A family replied late. Try to move nobody, then only non-vulnerable guests, then anyone. If nothing works, return fixes. | `{event_id, event, plan, new_guests}` |
| `state-machine-robustness.asl.json` | Score a plan against imagined late RSVPs. A **Map** state runs one `simulate` Lambda per seed in parallel, then `aggregate` adds them up. | `{event_id, event, plan, seeds?}` |

Every run ends in one of: `seated`, `no_plan` (with `fixes`), `needs_review` (rules the parser could not read, with `issues`), `scored`, or a failed execution (`InvalidInput`, `SolverFailed`, `PlanFailedVerification`).

## Files here
- `build.py` generates the three JSON files. Run `python build.py` after editing it, or `python build.py --prefix myapp-` if your Lambdas are not named `baithak-<name>`.
- `local_run.py` runs a definition against the real handlers on your machine, with no AWS. `solver/tests/test_infra.py` uses it, so `pytest tests/test_infra.py` proves the wiring before you deploy.

## Set it up (console)
1. **Lambdas.** One per handler, all from the same ECR image with a command override. The name is `baithak-` plus the first column:

   | Name | Command override | Memory | Timeout |
   |---|---|---|---|
   | `baithak-solve` | `handlers.solve.handler` | 3008 MB or more | 180 s |
   | `baithak-verify` | `handlers.verify.handler` | 1024 MB | 30 s |
   | `baithak-simulate` | `handlers.simulate.handler` | 2048 MB | 60 s |
   | `baithak-aggregate` | `handlers.simulate.aggregate` | 256 MB | 15 s |
   | `baithak-suggest_fixes` | `handlers.suggest_fixes.handler` | 2048 MB | 60 s |
   | `baithak-parse_rules` | `handlers.parse_rules.handler` | 512 MB | 60 s |
   | `baithak-persist` | `handlers.persist.handler` | 256 MB | 15 s |

   `persist` needs env `TABLE_NAME` and `dynamodb:PutItem`. `parse_rules` needs `BEDROCK_MODEL_ID` and `bedrock:InvokeModel`.
2. **DynamoDB table.** Partition key `event_id` (String), sort key `sk` (String).
3. **State machines.** Step Functions → Create state machine → Standard → *Write your workflow with code*, paste a file, name it `baithak-plan`, `baithak-late-rsvp`, `baithak-robustness`. Let the console create the execution role, then add `lambda:InvokeFunction` on `arn:aws:lambda:<region>:<account>:function:baithak-*`.
4. **Try it.** Open the machine → Start execution → paste an input. `python -c "import json,handlers.sample as s; print(json.dumps({'event_id':'demo','event':s.handler({})['event']}))"` run inside `solver/` prints a ready-made plan input.

   From the CLI:
   ```
   aws stepfunctions start-execution --state-machine-arn <arn> --input file://input.json
   aws stepfunctions describe-execution --execution-arn <execution arn>
   ```
   The **Graph view** of a finished run shows which tier of the late-RSVP ladder fitted the family, which is a good demo screen.
5. **Check the definition** before saving: `aws stepfunctions validate-state-machine-definition --definition file://state-machine-plan.asl.json --type STANDARD`.

## Limits worth knowing
- Step Functions passes at most 256 KB between states. A 400-guest event is about 43 KB, and the late-RSVP flow holds it twice, so it is fine to a few hundred more guests. For a much bigger list, store the event in S3 and pass its key.
- The Map state sends the event to every batch. Five batches of 10 scenarios is what the web app uses today.
- `Retry` covers Lambda throttling and service errors only. A bad input (`BadInput`) fails fast, on purpose.
