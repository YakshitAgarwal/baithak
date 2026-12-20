# Baithak (working title): wedding seating that survives late RSVPs

## Run it locally (no AWS needed)

    # terminal 1: the solver, standing in for Lambda
    cd solver && source .venv/bin/activate && python dev_server.py

    # terminal 2: the app (web/.env.local already has SOLVER_URL=http://127.0.0.1:8787)
    cd web && npm run dev          # http://localhost:3000

Click "Use the sample wedding" on the Guests step for a 400-guest demo list.

## Tests
    cd solver && source .venv/bin/activate && pytest        # ~90 s, 90 tests

## Layout
- `solver/`: CP-SAT model, verifier, rules, edits, robustness simulator, Lambda `handlers/`, `Dockerfile`
- `infra/`: the three Step Functions state machines (plan, late RSVP, robustness), their generator and a local runner. See `infra/README.md`.
- `web/`: Next.js app. `lib/backend.ts` is the only file that talks to the solver
  (local dev server when `SOLVER_URL` is set, otherwise Lambda functions named `${LAMBDA_PREFIX}<name>`).

## On AWS
Build `solver/Dockerfile`, push to ECR, create one Lambda per handler (image command override, see the Dockerfile
header), and set `LAMBDA_PREFIX` plus an IAM role allowing `lambda:InvokeFunction` on the Amplify compute role.
Set `BEDROCK_MODEL_ID` on `parse_rules` to read rules with Bedrock; without it a built-in keyword reader is used.
