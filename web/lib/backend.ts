import "server-only";
import { InvokeCommand, LambdaClient } from "@aws-sdk/client-lambda";
import { DescribeExecutionCommand, SFNClient, StartExecutionCommand } from "@aws-sdk/client-sfn";

/**
 * The one place the app talks to the solver.
 *  - SOLVER_URL set  -> the local Python dev server (`python dev_server.py`), no AWS needed.
 *  - otherwise       -> AWS Lambda, one function per name: `${LAMBDA_PREFIX}<name>`.
 * Swap in Step Functions here later without touching the routes.
 */
export const FUNCTIONS = [
  "layouts", "sample", "solve", "verify", "simulate", "aggregate",
  "suggest_fixes", "parse_rules", "edit",
] as const;
export type FnName = (typeof FUNCTIONS)[number];

export class BackendError extends Error {
  constructor(public type: string, message: string, public status = 400) {
    super(message);
  }
}

let lambda: LambdaClient | null = null;

export async function invoke<T = unknown>(fn: FnName, payload: unknown): Promise<T> {
  const url = process.env.SOLVER_URL;
  if (url) {
    let res: Response;
    try {
      res = await fetch(`${url}/invoke/${fn}`, {
        method: "POST",
        body: JSON.stringify(payload),
        headers: { "Content-Type": "application/json" },
        cache: "no-store",
      });
    } catch {
      throw new BackendError("Unreachable", `Cannot reach the solver at ${url}. Is dev_server.py running?`, 502);
    }
    const body = await res.json();
    if (!res.ok) throw new BackendError(body.errorType ?? "Error", body.errorMessage ?? "Solver error");
    return body as T;
  }

  lambda ??= new LambdaClient({});
  const name = `${process.env.LAMBDA_PREFIX ?? "baithak-"}${fn}`;
  const out = await lambda.send(new InvokeCommand({ FunctionName: name, Payload: JSON.stringify(payload) }));
  const text = new TextDecoder().decode(out.Payload);
  const body = text ? JSON.parse(text) : {};
  if (out.FunctionError) throw new BackendError(body.errorType ?? "Error", body.errorMessage ?? "Lambda error");
  return body as T;
}

/* ---- Step Functions ---------------------------------------------------------------------
 * In AWS mode the big flows (seat, late RSVP, robustness) run as state machines named
 * `${SFN_NAME_PREFIX}plan|late-rsvp|robustness`, so each run is visible in the Step Functions
 * console. Locally (SOLVER_URL set) lib/flows.ts runs the same steps by calling the functions
 * directly. SFN_ARN_PREFIX is everything in the ARN before the machine name, e.g.
 * arn:aws:states:ap-southeast-2:123456789012:stateMachine:baithak-
 */
export type Machine = "plan" | "late-rsvp" | "robustness";

export const machinesOn = () => !process.env.SOLVER_URL && process.env.USE_STEP_FUNCTIONS !== "0";

let sfn: SFNClient | null = null;

export async function runMachine<T = unknown>(machine: Machine, input: unknown, maxMs = 55_000): Promise<T> {
  const prefix = process.env.SFN_ARN_PREFIX;
  if (!prefix) {
    throw new BackendError("NotConfigured", "SFN_ARN_PREFIX is not set. It is the state machine ARN up to the name, ending in baithak-.", 500);
  }
  sfn ??= new SFNClient({});
  const started = await sfn.send(new StartExecutionCommand({ stateMachineArn: prefix + machine, input: JSON.stringify(input) }));
  const deadline = Date.now() + maxMs;
  for (let wait = 400; Date.now() < deadline; wait = Math.min(wait * 1.3, 1500)) {
    await new Promise((r) => setTimeout(r, wait));
    const d = await sfn.send(new DescribeExecutionCommand({ executionArn: started.executionArn }));
    if (d.status === "RUNNING") continue;
    if (d.status === "SUCCEEDED") return JSON.parse(d.output ?? "{}") as T;
    if (d.error === "InvalidInput") throw new BackendError("BadInput", "The guest list or rules were not valid.");
    throw new BackendError(d.error ?? d.status ?? "Failed", "The seating service could not finish. Try again, and check the execution in the Step Functions console.", 502);
  }
  throw new BackendError("Timeout", "That took too long. Try again in a moment.", 504);
}
