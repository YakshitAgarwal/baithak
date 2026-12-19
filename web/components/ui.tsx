import type { ButtonHTMLAttributes, ReactNode } from "react";

export function Button({ variant = "solid", className = "", ...p }: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "solid" | "ghost" }) {
  const base = "inline-flex items-center justify-center gap-2 rounded-full px-5 py-2 text-sm font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-50";
  const look = variant === "solid" ? "bg-accent text-white shadow-sm hover:bg-ink" : "border border-line bg-card text-ink hover:border-accent hover:text-accent";
  return <button {...p} className={`${base} ${look} ${className}`} />;
}

export function Note({ tone = "info", children }: { tone?: "info" | "warn" | "bad" | "ok"; children: ReactNode }) {
  const tones = {
    info: "border-line bg-card text-muted",
    warn: "border-amber-300 bg-amber-50 text-amber-900",
    bad: "border-red-300 bg-red-50 text-red-900",
    ok: "border-emerald-300 bg-emerald-50 text-emerald-900",
  };
  return <div className={`rounded-xl border px-4 py-2.5 text-sm ${tones[tone]}`}>{children}</div>;
}

export function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="flex flex-col gap-1 text-sm">
      <span className="text-muted">{label}</span>
      {children}
    </label>
  );
}

export const inputCls = "rounded-lg border border-line bg-white px-3 py-1.5 text-sm text-ink";
