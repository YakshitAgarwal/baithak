import "server-only";
import { InvokeCommand, LambdaClient } from "@aws-sdk/client-lambda";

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
