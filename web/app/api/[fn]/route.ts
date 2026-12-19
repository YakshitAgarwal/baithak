import { BackendError, FUNCTIONS, FnName, invoke } from "@/lib/backend";

export const maxDuration = 60;

export async function POST(req: Request, ctx: RouteContext<"/api/[fn]">) {
  const { fn } = await ctx.params;
  if (!(FUNCTIONS as readonly string[]).includes(fn)) {
    return Response.json({ error: "Unknown function" }, { status: 404 });
  }
  try {
    const body = await req.json().catch(() => ({}));
    return Response.json(await invoke(fn as FnName, body));
  } catch (e) {
    const err = e instanceof BackendError ? e : new BackendError("Error", "Something went wrong.", 500);
    return Response.json({ error: err.message, type: err.type }, { status: err.status });
  }
}
