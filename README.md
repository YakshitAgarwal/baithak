# Baithak

**Wedding seating that proves it is valid, and survives the family that RSVPs last.**

Baithak seats up to 400 guests at a winter wedding. Grandparents go away from the draught, wheelchair users get step-free tables with room for the chair, and the two feuding uncles never share a table. When a family RSVPs late, it finds them a seat by moving as few people as possible. And when no plan can work, it tells you the cheapest fix instead of just saying "infeasible".

---

## Why this exists

Seating a wedding is one of the most stressful jobs in the planning, and it is harder than it looks.

- **Everyone wants the same tables.** The warm ones, away from the doors, near the heaters, are scarce. Someone always ends up cold, and it should not be the grandparents.
- **The rules are not negotiable.** A wheelchair user at a table up a step, or two people who have not spoken in ten years at the same table, is a bad day for everybody.
- **The plan never stays still.** A family replies at midnight, and a spreadsheet and a lot of shuffling turn into a plan nobody trusts any more.

A spreadsheet cannot check any of that for you. A chatbot can write a plausible seating chart, but it cannot guarantee that the rules hold. Baithak does the opposite: a solver finds the plan, and a separate checker proves it.

## What it does

1. **Pick a room.** Choose from seven venue layouts (banquet, staggered banquet, hall with a stage, long family tables, U-shape, dance floor ring and more). Click any table to mark it draughty, warm or step-free.
2. **Add your guests.** Drop in a CSV or Excel file. Baithak finds the columns for you and asks only about what is missing. The file is read in your browser.
3. **Say what matters.** Write rules in plain words ("Nani can't climb stairs", "Uncle Raj and Uncle Vinod must be apart"). Each sentence becomes a rule you can read and remove before anything runs.
4. **Get a plan you can trust.** Every rule is shown as checked. The floor plan shows every table and chair, coloured by warmth and by who sits there.
5. **Change it by asking.** "Swap tables 3 and 7" or "Move Nani nearer the exit". Only the people who have to move do, you see exactly who, and one click undoes it.
6. **Handle the late reply.** A form fits the new family in, trying to move nobody first, then only guests who are not elders or wheelchair users, then anyone.
7. **Download the list.** The seating plan exports as a spreadsheet and always matches what is on screen.

### The three things that make it different

|                                  | What it does                                                                                                                                                                                                                  | Why it matters                                                                                                                                                                                                         |
| -------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **RSVP-proof seating**           | Tests your plan against simulated late RSVPs and reports how many would fit without moving anyone. One button re-solves so the free seats sit where late families fit best (warm tables, near step-free ones).                | A plan that survives change is more useful than one that is only optimal today. In our synthetic benchmark it fits about 15 percentage points more late families without a single move (`solver/bench_robustness.py`). |
| **Plain-English rules, checked** | Sentences become a small set of validated rules (six kinds: separate, together, avoid a tag, require a tag, pin to a table, prefer warm). Unknown names, ambiguous matches and unsafe rules are rejected or sent back to you. | The rules are yours, written your way, and nothing is seated until you have seen them. Even a rule that was written wrongly cannot make the plan unsafe.                                                               |
| **Closest fix**                  | When no valid plan exists, it finds the cheapest physical change that makes one, for example "make table 17 step-free" or "add 2 chairs to table 5".                                                                          | You get a way forward, not a dead end. Safety rules are never offered as something to drop.                                                                                                                            |

## How it works

The seating problem is solved exactly, not guessed.

- **The solver** is an [OR-Tools CP-SAT](https://developers.google.com/optimization) model that seats whole families. Hard constraints: table capacity (a wheelchair takes two seats), wheelchairs only at accessible tables, elders and wheelchair users never at a draughty table, separated pairs apart, together-groups together, and any hard rules you wrote. The objective weighs warmth by need (elders count most), keeps the coldest table in use as warm as possible so no one is left out, and penalises moving people who are already seated.
- **The verifier** is a second program that shares no code with the solver. It re-checks every rule on the finished plan from scratch. A plan is only shown as valid if the verifier agrees.
- **A late RSVP** re-solves with the current plan pinned in three steps (move nobody, move only non-vulnerable guests, move anyone) and stops at the first step that works.
- **RSVP-proofing** samples late-RSVP scenarios (how many families, how big, how often they include an elder or a wheelchair user) and shapes where the free seats sit. A parallel set of simulation runs then scores the plan.
- **Rules from text.** A built-in keyword reader handles the common phrasings with no network. An optional Amazon Bedrock model can read free-form sentences. Either way the output is validated, names are resolved locally, and a language model, if used, never decides who sits where.
- **Chat edits** are turned into the same kinds of operations (swap, move), re-solved from the current plan so as few people as possible move, and verified before they are applied.

## Architecture

```mermaid
flowchart LR
  U[Browser<br/>Next.js UI] --> A[Amplify Hosting<br/>Next.js route handlers]
  A -->|seat / late RSVP / robustness| SF[Step Functions<br/>3 state machines]
  A -->|layouts, rules, chat edits| L
  SF --> L[Lambda functions<br/>one container image]
  L --> S[OR-Tools CP-SAT solver<br/>+ independent verifier]
  SF --> D[(DynamoDB<br/>saved plans)]
  L -.optional.-> B[Amazon Bedrock<br/>free-form rules]
```

**Step Functions workflows** (generated in `infra/`):

- **Plan:** (read rules) → solve → verify → save. If no plan exists, it returns the three cheapest fixes. If a rule cannot be understood, it stops and asks.
- **Late RSVP:** solve moving nobody → solve moving only non-vulnerable guests → solve moving anyone → verify → save, or fixes if nothing works.
- **Robustness:** a **Map** state runs one simulation Lambda per seed in parallel, then an aggregate step adds them up and saves the score.

### Why these AWS services

| Service                          | Why it fits this project                                                                                                                                                                                                                                                                           |
| -------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **AWS Lambda** (container image) | The solver is bursty: idle most of the day, then several seconds of heavy compute when someone presses "seat". Lambda charges only for those seconds. OR-Tools is too large for a zip package, so it ships as a container image, with one image serving every function through a command override. |
| **AWS Step Functions**           | The flows are real multi-step processes with branching: a ladder of three solve attempts, a verify step that can fail, and a fan-out of simulations. Step Functions gives retries, error handling, parallel `Map` execution and a graph of every run, without any orchestration code of our own.   |
| **AWS Amplify Hosting**          | Hosts the Next.js app including its server-side route handlers, builds from GitHub on every push, and gives the app an IAM role to call Lambda and Step Functions without any stored keys.                                                                                                         |
| **Amazon DynamoDB**              | Plans are small JSON documents keyed by event, so one table with two keys (`event_id`, `sk`) is enough. No servers and no schema to manage.                                                                                                                                                        |
| **Amazon Bedrock** (optional)    | Reads free-form rule sentences. It is optional by design: the app works without it, and the checks on the output are identical.                                                                                                                                                                    |

## Tech stack

| Layer         | Used                                                                                                                   |
| ------------- | ---------------------------------------------------------------------------------------------------------------------- |
| Frontend      | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS 4, SheetJS for spreadsheets, Young Serif and Figtree fonts |
| Solver        | Python 3.12, Google OR-Tools CP-SAT                                                                                    |
| Compute       | AWS Lambda (Python 3.12 container image on Amazon ECR)                                                                 |
| Orchestration | AWS Step Functions (Standard), definitions generated from `infra/build.py`                                             |
| Data          | Amazon DynamoDB                                                                                                        |
| Hosting       | AWS Amplify Hosting                                                                                                    |
| AI (optional) | Amazon Bedrock Converse API                                                                                            |
| Tests         | pytest (90 tests)                                                                                                      |

## Run it locally (no AWS needed)

You need **Python 3.12+** and **Node 20.9+** (Next.js 16 requires it).

```bash
# 1. Solver (stands in for Lambda)
cd solver
python3 -m venv .venv && source .venv/bin/activate     # or: uv venv && source .venv/bin/activate
pip install -r requirements-dev.txt                    # or: uv pip install -r requirements-dev.txt
python dev_server.py                                   # http://127.0.0.1:8787

# 2. App, in a second terminal
cd web
npm install
echo "SOLVER_URL=http://127.0.0.1:8787" > .env.local
npm run dev                                            # http://localhost:3000
```

Open <http://localhost:3000>, choose **Open app**, pick a room, then use the sample wedding on the Guests step for a 400-guest demo list. The sample includes the two uncles and a Nani so the example rules work.

A quick check of the solver on its own: `python demo.py` seats a generated wedding and handles a late RSVP in the terminal.

### Tests

```bash
cd solver && source .venv/bin/activate && pytest        # about 90 seconds, 90 tests
```

They cover the solver, the independent verifier, the simulator, all seven layouts, the rules language, the closest-fix finder, every Lambda handler, and the Step Functions definitions. The state-machine tests run each flow end to end against the real handlers using a small local interpreter (`infra/local_run.py`), so wiring mistakes show up before deployment.

## Deploy on AWS

The short version. The full instructions for the state machines are in [`infra/README.md`](infra/README.md).

1. **Build and push the image.** `solver/Dockerfile` → Amazon ECR. Build with `docker buildx build --platform linux/amd64 --provenance=false --sbom=false ... --push .`. Lambda rejects images that carry the extra provenance metadata.
2. **Create the Lambdas** (`baithak-solve`, `-verify`, `-simulate`, `-aggregate`, `-suggest_fixes`, `-parse_rules`, `-persist`, `-layouts`, `-sample`, `-edit`) from that one image, each with a command override such as `handlers.solve.handler`. `solve` needs about 3 GB of memory and a 180 s timeout.
3. **Create the DynamoDB table** (`event_id` as partition key, `sk` as sort key) and set `TABLE_NAME` on `baithak-persist`.
4. **Create the three state machines** from the files in `infra/` (`python infra/build.py` regenerates them).
5. **Deploy `web/` on Amplify Hosting** with the root directory set to `web`, a compute role that can call the Lambdas and start the state machines, and the settings below.

### Settings the web app reads

| Variable             | Meaning                                                                                                                                                                         |
| -------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `SOLVER_URL`         | Set it to use the local Python dev server. Leave it out on AWS.                                                                                                                 |
| `LAMBDA_PREFIX`      | Prefix of the Lambda names, default `baithak-`.                                                                                                                                 |
| `SFN_ARN_PREFIX`     | State machine ARN up to the name, e.g. `arn:aws:states:<region>:<account>:stateMachine:baithak-`. When set, seating, late RSVPs and the robustness score run as state machines. |
| `USE_STEP_FUNCTIONS` | `0` makes the app call the Lambdas directly even on AWS.                                                                                                                        |
| `BEDROCK_MODEL_ID`   | Set on the `parse_rules` Lambda (not the app) to read rules with Bedrock. Without it the built-in reader is used.                                                               |

The compute role needs `lambda:InvokeFunction` on `baithak-*` and `states:StartExecution` plus `states:DescribeExecution` on the three machines.

## Project structure

```
solver/            Python: CP-SAT model, verifier, rules, edits, simulator, Lambda handlers, Dockerfile
  handlers/        one module per Lambda function
  tests/           pytest suite
infra/             Step Functions definitions, their generator, and a local runner
web/               Next.js app
  app/             landing page (/), the app (/app) and API routes
  components/      floor plan, venue, guest, rules and plan steps
  lib/             backend adapter, flows, spreadsheet reading, state hook
```

## Privacy

- Guest spreadsheets are read in the browser. Nothing is sent anywhere until you choose to seat everyone.
- The handlers do not log guest data.
- When Bedrock is used, only the rule wording and table tags are sent, never the guest list. Names are resolved locally.
- The demo list is generated fake data.

## Known limits

- Plans are saved to DynamoDB, but reloading a saved plan after a page refresh is not built yet.
- Chat edits can swap tables or move one guest. Swapping two families by name is not supported yet.
- The built-in rule reader understands common phrasings only. Free-form sentences need Bedrock, which is not enabled in the current deployment.
- Seating up to about 400 to 500 guests is the tested range. Step Functions passes at most 256 KB between states, so much larger lists would need the event stored in S3.
- The layout is built for desktop. Phone widths have not been checked.
- Spreadsheet reading uses the `xlsx` package, which has known advisories. It only parses the user's own file in their browser, but it should be replaced before a public launch.
- The robustness gain comes from synthetic late-RSVP scenarios, not real wedding data.
- The robustness step takes about 15 to 30 seconds, and the first request after an idle period is slower because the Lambdas start cold.

## What's next

Reloading saved plans, adding custom seat layouts and a mobile layout.
