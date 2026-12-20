import { BackendError } from "@/lib/backend";
import { seat } from "@/lib/flows";

export const maxDuration = 60;

export async function POST(req: Request) {
  try {
    return Response.json(await seat(await req.json()));
  } catch (e) {
    const err = e instanceof BackendError ? e : new BackendError("Error", "Something went wrong.", 500);
    return Response.json({ error: err.message, type: err.type }, { status: err.status });
  }
}
