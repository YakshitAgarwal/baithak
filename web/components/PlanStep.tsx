"use client";

import { useState } from "react";
import type { Studio } from "@/lib/useStudio";
import { downloadCsv, seatingCsv } from "@/lib/export";
import { Button, Field, inputCls, Note } from "./ui";

const pct = (r?: { rate: number }) => (r ? `${Math.round(r.rate * 100)}%` : "–");

export function PlanStep({ s }: { s: Studio }) {
  const v = s.verify;
  return (
    <div className="space-y-6">
      {s.fixes && <Fixes s={s} />}

      {s.current && (
        <>
          <section aria-label="Checks" className="space-y-2">
            <h2 className="text-2xl">{v?.ok ? "Everyone is seated, and every rule holds" : "A rule is broken"}</h2>
            {v?.ok ? (
              <>
                <p className="text-sm text-muted">Nothing here is final. Change anything below and the plan will be checked again. The check is done by a separate program that does not share code with the seating solver.</p>
                <ul className="space-y-1 text-sm">
                  <Check ok>Elders and wheelchair users are away from every draughty table</Check>
                  <Check ok>Wheelchair users are at step-free tables with room for the chair</Check>
                  <Check ok>No table is over capacity, every family is together</Check>
                  {v.rules?.map((r) => (
                    <Check key={r.index} ok={r.satisfied} soft={!r.hard}>“{r.source}”{!r.hard && !r.satisfied ? " (not possible without a worse plan)" : ""}</Check>
                  ))}
                </ul>
              </>
            ) : (
              v?.violations.map((x) => <Note key={x} tone="bad">{x}</Note>)
            )}
            {v?.summary && (
              <dl className="grid grid-cols-3 gap-3 pt-2 text-sm">
                <Stat label="Elders' average warmth" value={`${v.summary.avg_warmth.elder?.toFixed(1) ?? "–"}`} note={`room average ${v.summary.avg_warmth.all.toFixed(1)}`} />
                <Stat label="Coldest table in use" value={`${v.summary.coldest_table_used}/10`} note={`${v.summary.tables_used} tables used`} />
                <Stat label="People moved last change" value={`${s.current.moved}`} note={s.versions.length > 1 ? s.current.label : "first plan"} />
              </dl>
            )}
          </section>

          <section aria-label="Download" className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-line bg-card p-4">
            <p className="text-sm text-muted">Get the seating list as a spreadsheet. It always matches the plan you see now, including your changes.</p>
            <Button onClick={() => downloadCsv("seating-plan.csv", seatingCsv(s.current!.event.tables, s.current!.event.guests, s.current!.plan))}>Download seating plan</Button>
          </section>

          <Robustness s={s} />
          <LateRsvp s={s} />
          <Chat s={s} />
          <History s={s} />
        </>
      )}
      {!s.current && !s.fixes && <Note>Nothing is seated yet. Add your guests and your rules, then choose Seat my guests.</Note>}
    </div>
  );
}

function Check({ ok, soft, children }: { ok: boolean; soft?: boolean; children: React.ReactNode }) {
  return (
    <li className="flex gap-2">
      <span aria-hidden className={ok ? "text-ok" : soft ? "text-amber-600" : "text-ember"}>{ok ? "✓" : "✗"}</span>
      <span className="sr-only">{ok ? "Holds:" : "Not met:"}</span>
      <span>{children}</span>
    </li>
  );
}

function Stat({ label, value, note }: { label: string; value: string; note: string }) {
  return (
    <div className="rounded-2xl border border-line bg-card p-3">
      <dt className="text-xs text-muted">{label}</dt>
      <dd className="text-2xl font-bold">{value}</dd>
      <dd className="text-xs text-muted">{note}</dd>
    </div>
  );
}

function Fixes({ s }: { s: Studio }) {
  const f = s.fixes!;
  return (
    <section aria-label="No valid plan" className="space-y-3 rounded-2xl border border-red-300 bg-red-50 p-4">
      <h2 className="text-2xl text-red-900">These rules leave no way to seat everyone</h2>
      <ul className="list-disc pl-5 text-sm text-red-900">
        {(f.reasons.length ? f.reasons : s.solveInfo?.reasons ?? []).map((r) => <li key={r}>{r}</li>)}
      </ul>
      {f.fixes.length > 0 ? (
        <>
          <p className="text-sm font-medium text-red-900">Here are the smallest changes that would make it work:</p>
          <ul className="space-y-2">
            {f.fixes.map((fx, i) => (
              <li key={i} className="flex items-center justify-between gap-3 rounded-md border border-red-200 bg-white p-3 text-sm">
                <span>{fx.text}</span>
                <Button onClick={() => s.acceptFix(fx)} disabled={!!s.busy}>Apply and seat</Button>
              </li>
            ))}
          </ul>
        </>
      ) : (
        <p className="text-sm text-red-900">No small change fixes this. Check the guest list and the rules above.</p>
      )}
    </section>
  );
}

function Robustness({ s }: { s: Studio }) {
  const { before, after, current } = s.robust;
  return (
    <section aria-label="Late RSVP resilience" className="space-y-3">
      <h3 className="text-xl">What if a family RSVPs late?</h3>
      <p className="text-sm text-muted">We try 50 made-up late arrivals and count how many would fit without asking a single seated guest to move.</p>
      {current ? (
        <div className="flex items-end gap-6">
          <div>
            <p className="text-5xl font-bold text-accent">{pct(current)}</p>
            <p className="text-xs text-muted">of {current.scenarios} simulated late RSVPs fit with nobody moved</p>
          </div>
          {before && after && before !== after && (
            <p className="pb-1 text-sm text-ok">Up from {pct(before)} before the plan was made RSVP-proof.</p>
          )}
        </div>
      ) : null}
      <div className="flex flex-wrap gap-2">
        <Button variant="ghost" onClick={s.checkRobustness} disabled={!!s.busy}>Test this plan</Button>
        <Button onClick={s.makeProof} disabled={!!s.busy}>Make it RSVP-proof</Button>
      </div>
    </section>
  );
}

function LateRsvp({ s }: { s: Studio }) {
  const [family, setFamily] = useState("Kapoor");
  const [adults, setAdults] = useState(3);
  const [elders, setElders] = useState(0);
  const [chairs, setChairs] = useState(0);
  const [msg, setMsg] = useState<string | null>(null);
  const num = (set: (n: number) => void) => (e: React.ChangeEvent<HTMLInputElement>) => set(Math.max(0, Math.min(12, Number(e.target.value))));
  return (
    <section aria-label="Late RSVP" className="space-y-3">
      <h3 className="text-xl">A family just RSVPed</h3>
      <div className="grid grid-cols-4 gap-3">
        <Field label="Family name"><input className={inputCls} value={family} onChange={(e) => setFamily(e.target.value)} /></Field>
        <Field label="Adults"><input type="number" min={0} className={inputCls} value={adults} onChange={num(setAdults)} /></Field>
        <Field label="Elders"><input type="number" min={0} className={inputCls} value={elders} onChange={num(setElders)} /></Field>
        <Field label="Wheelchair users"><input type="number" min={0} className={inputCls} value={chairs} onChange={num(setChairs)} /></Field>
      </div>
      <Button onClick={async () => {
        const r = await s.lateRsvp(family, adults, elders, chairs);
        if (r) setMsg(r.tier === "none" ? "There is no seat for them under the current rules. See the options above." : r.moved === 0 ? `They fit without moving anyone.` : `They fit by moving ${r.moved} guests (${r.tier === "pin_vulnerable" ? "elders and wheelchair users stayed put" : "everyone was open to moving, but only the fewest moved"}).`);
      }} disabled={!!s.busy}>Find them a seat</Button>
      {msg && <p role="status" className="text-sm">{msg}</p>}
    </section>
  );
}

function Chat({ s }: { s: Studio }) {
  const [text, setText] = useState("");
  const [log, setLog] = useState<{ you: string; reply: string; tone: "info" | "bad" | "ok" }[]>([]);
  const send = async () => {
    const t = text.trim();
    if (!t) return;
    setText("");
    const out = await s.chat(t);
    if (!out) return;
    const reply = out.refused
      ? `I did not change anything for “${out.refused.source}”. ${out.refused.reasons.join(" ")} ${out.refused.issues.map((i) => i.problem).join(" ")}`
      : out.message ?? out.applied.map((a) => `Done: ${a.source}. ${a.moved_families} families moved.`).join(" ");
    setLog((l) => [...l, { you: t, reply, tone: out.refused || out.message ? "bad" : "ok" }]);
  };
  return (
    <section aria-label="Change the plan" className="space-y-3">
      <h3 className="text-xl">Want something different? Just ask.</h3>
      <ul className="space-y-2" aria-live="polite">
        {log.map((m, i) => (
          <li key={i} className="text-sm">
            <p className="text-muted">You: {m.you}</p>
            <Note tone={m.tone}>{m.reply}</Note>
          </li>
        ))}
      </ul>
      <form onSubmit={(e) => { e.preventDefault(); send(); }} className="flex gap-2">
        <input className={`${inputCls} flex-1`} value={text} onChange={(e) => setText(e.target.value)} aria-label="What should change?"
          placeholder="Swap tables 3 and 7, or move Nani nearer the exit" />
        <Button type="submit" disabled={!!s.busy || !text.trim()}>Change</Button>
      </form>
    </section>
  );
}

function History({ s }: { s: Studio }) {
  return (
    <section aria-label="History" className="space-y-2">
      <div className="flex items-center justify-between">
        <h3 className="text-xl">What changed</h3>
        <Button variant="ghost" onClick={s.undo} disabled={s.versions.length < 2 || !!s.busy}>Undo last change</Button>
      </div>
      <ol className="space-y-1 text-sm text-muted">
        {[...s.versions].reverse().map((ver, i) => (
          <li key={i} className={i === 0 ? "font-medium text-ink" : ""}>{ver.label}{ver.moved ? `, ${ver.moved} guests moved` : ""}</li>
        ))}
      </ol>
    </section>
  );
}
