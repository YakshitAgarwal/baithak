import { BackendError, invoke } from "@/lib/backend";

export const maxDuration = 60;

/** Fan out simulate batches in parallel, then aggregate: what the Step Functions Map state will do. */
export async function POST(req: Request) {
  try {
    const { event, plan, batches = 5, k = 10 } = await req.json();
    const n = Math.min(Math.max(Number(batches), 1), 10);
    const results = await Promise.all(
      Array.from({ length: n }, (_, i) =>
        invoke("simulate", { event, plan, k: Number(k), seed: 1000 + i, time_limit: 3 }),
      ),
    );
    return Response.json(await invoke("aggregate", { batches: results }));
  } catch (e) {
    const err = e instanceof BackendError ? e : new BackendError("Error", "Something went wrong.", 500);
    return Response.json({ error: err.message, type: err.type }, { status: err.status });
  }
}
