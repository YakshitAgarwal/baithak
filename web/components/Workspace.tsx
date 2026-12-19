"use client";

import { STEPS, useStudio } from "@/lib/useStudio";
import { FloorPlan, Legend } from "./FloorPlan";
import { GuestStep } from "./GuestStep";
import { PlanStep } from "./PlanStep";
import { RulesStep } from "./RulesStep";
import { VenueStep } from "./VenueStep";
import { Note } from "./ui";

export function Workspace() {
  const s = useStudio();
  const unlocked = [true, !!s.layout, !!s.layout && s.guests.length > 0, !!s.current || !!s.fixes];
  const showPlan = s.step === 3 && !!s.current;

  const planFigure = (
    <>
    <figure className="rounded-3xl border border-line bg-card p-3 shadow-[var(--shadow-soft)]">
      <div className="rounded-2xl border border-line p-2">
        {s.layout ? (
          <FloorPlan tables={s.tables} features={s.layout.features} roomW={s.layout.room_w} roomH={s.layout.room_h}
            guests={s.guests} plan={showPlan ? s.current!.plan : undefined} changed={showPlan ? s.changedTables : undefined}
            selected={s.step === 0 ? s.selectedTable : null} onSelect={s.step === 0 ? s.setSelectedTable : undefined} />
        ) : (
          <div className="grid aspect-[100/60] place-items-center rounded-xl bg-paper px-8 text-center">
            <p className="font-display text-xl text-ink">Your hall will appear here.<br /><span className="font-sans text-sm text-muted">Pick the room that looks most like yours.</span></p>
          </div>
        )}
      </div>
      <figcaption className="flex items-center justify-between gap-4 px-2 pb-1 pt-3">
        <Legend plan={showPlan} />
        {s.busy && <p role="status" className="shrink-0 text-sm font-medium text-accent">{s.busy}…</p>}
      </figcaption>
    </figure>
    {s.layout && <p className="mt-3 px-2 text-sm text-muted">{s.layout.name}{s.guests.length ? `, ${s.guests.length} guests` : ""}. Hover or tab to a table to see who is there.</p>}
    </>
  );

  return (
    <div className="mx-auto max-w-[1500px] px-4 pb-20 pt-6 sm:px-8">
      <header className="flex flex-wrap items-center justify-between gap-4 pb-5">
        <div className="flex items-center gap-3">
          <Diya />
          <div>
            <h1 className="text-3xl leading-none text-ink">Baithak</h1>
            <p className="mt-1 text-sm text-muted">Everyone in the right seat, even the family that RSVPs last.</p>
          </div>
        </div>
        <nav aria-label="Steps">
          <ol className="flex gap-1 rounded-full border border-line bg-card/80 p-1 shadow-sm">
            {STEPS.map((name, i) => (
              <li key={name}>
                <button onClick={() => s.setStep(i)} disabled={!unlocked[i]} aria-current={s.step === i ? "step" : undefined}
                  className={`rounded-full px-4 py-1.5 text-sm font-medium transition-colors disabled:opacity-40 ${s.step === i ? "bg-accent text-white" : "text-ink hover:bg-accent-soft"}`}>
                  <span className="mr-1.5 text-xs opacity-70">{i + 1}</span>{name}
                </button>
              </li>
            ))}
          </ol>
        </nav>
      </header>

      {s.error && (
        <div className="mb-4" role="alert">
          <Note tone="bad">
            {s.error}{" "}
            <button className="underline" onClick={() => s.setError(null)}>Dismiss</button>
          </Note>
        </div>
      )}

      {s.step === 0 ? (
        <div className="space-y-6">
          <section aria-label="Floor plan" className="mx-auto max-w-5xl">{planFigure}</section>
          <main className="rounded-3xl border border-line bg-card/70 p-6 shadow-[var(--shadow-soft)] sm:p-8">
            <VenueStep s={s} />
          </main>
        </div>
      ) : (
        <div className="grid gap-8 lg:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)]">
          <section aria-label="Floor plan" className="lg:sticky lg:top-6 lg:self-start">{planFigure}</section>
          <main className="rounded-3xl border border-line bg-card/70 p-6 shadow-[var(--shadow-soft)] sm:p-8">
            {s.step === 1 && <GuestStep s={s} />}
            {s.step === 2 && <RulesStep s={s} />}
            {s.step === 3 && <PlanStep s={s} />}
          </main>
        </div>
      )}
    </div>
  );
}

function Diya() {
  return (
    <svg viewBox="0 0 48 48" className="h-11 w-11" aria-hidden>
      <circle cx="24" cy="24" r="22" fill="#F6DDE3" />
      <path d="M24 8c4 5 6 8 6 12a6 6 0 0 1-12 0c0-2 1-4 3-6 0 2 1 3 2 3-1-4 0-6 1-9z" fill="#E8A33D" />
      <path d="M24 14c2 3 3 4.500 3 6.500a3 3 0 0 1-6 0c0-1.200.600-2.200 1.500-3 0 1 .500 1.500 1 1.500-.500-2 0-3.500.500-5z" fill="#F7D774" />
      <path d="M10 28h28c0 7-6 11-14 11s-14-4-14-11z" fill="#A12D52" />
      <path d="M13 31h22" stroke="#E8A33D" strokeWidth="1.500" strokeLinecap="round" />
    </svg>
  );
}
