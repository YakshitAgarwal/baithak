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

  return (
    <div className="mx-auto max-w-[1500px] px-4 pb-16 pt-6 sm:px-8">
      <header className="flex flex-wrap items-end justify-between gap-4 border-b border-line pb-4">
        <div>
          <h1 className="font-display text-3xl font-semibold tracking-tight">Baithak</h1>
          <p className="text-sm text-muted">Seat a wedding by the rules, then keep it valid when a family RSVPs late.</p>
        </div>
        <nav aria-label="Steps">
          <ol className="flex gap-1">
            {STEPS.map((name, i) => (
              <li key={name}>
                <button onClick={() => s.setStep(i)} disabled={!unlocked[i]} aria-current={s.step === i ? "step" : undefined}
                  className={`rounded-md px-3 py-1.5 text-sm transition-colors disabled:opacity-40 ${s.step === i ? "bg-ink text-white" : "hover:bg-accent-soft"}`}>
                  <span className="mr-1.5 text-xs opacity-70">{i + 1}</span>{name}
                </button>
              </li>
            ))}
          </ol>
        </nav>
      </header>

      {s.error && (
        <div className="mt-4" role="alert">
          <Note tone="bad">
            {s.error}{" "}
            <button className="underline" onClick={() => s.setError(null)}>Dismiss</button>
          </Note>
        </div>
      )}

      <div className="mt-6 grid gap-8 lg:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)]">
        <section aria-label="Floor plan" className="lg:sticky lg:top-6 lg:self-start">
          <div className="rounded-xl border border-line bg-white p-3 shadow-sm">
            {s.layout ? (
              <FloorPlan tables={s.tables} features={s.layout.features} roomW={s.layout.room_w} roomH={s.layout.room_h}
                guests={s.guests} plan={showPlan ? s.current!.plan : undefined} changed={showPlan ? s.changedTables : undefined}
                selected={s.step === 0 ? s.selectedTable : null} onSelect={s.step === 0 ? s.setSelectedTable : undefined} />
            ) : (
              <div className="grid aspect-[100/60] place-items-center text-sm text-muted">Choose a venue to see its floor plan.</div>
            )}
          </div>
          <div className="mt-3 flex items-center justify-between gap-4">
            <Legend />
            {s.busy && <p role="status" className="text-sm font-medium text-accent">{s.busy}…</p>}
          </div>
        </section>

        <main>
          {s.step === 0 && <VenueStep s={s} />}
          {s.step === 1 && <GuestStep s={s} />}
          {s.step === 2 && <RulesStep s={s} />}
          {s.step === 3 && <PlanStep s={s} />}
        </main>
      </div>
    </div>
  );
}
