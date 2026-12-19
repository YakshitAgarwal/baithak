"use client";

export async function api<T>(fn: string, body: unknown = {}): Promise<T> {
  const res = await fetch(`/api/${fn}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({ error: "The server sent an unreadable answer." }));
  if (!res.ok) throw new Error(data.error ?? "Request failed");
  return data as T;
}
