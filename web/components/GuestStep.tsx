"use client";

import { useState } from "react";
import { NONE, type Mapping } from "@/lib/guests";
import type { Studio } from "@/lib/useStudio";
import { Button, Field, inputCls, Note } from "./ui";

const FIELDS: { key: keyof Mapping; label: string; required?: boolean }[] = [
  { key: "name", label: "Guest name", required: true },
  { key: "family", label: "Family or group" },
  { key: "age", label: "Age or age group" },
  { key: "wheelchair", label: "Wheelchair" },
  { key: "notes", label: "Notes" },
];

export function GuestStep({ s }: { s: Studio }) {
  const [drag, setDrag] = useState(false);
  const counts = {
    families: s.fams.size,
    elders: s.guests.filter((g) => g.age_group === "elder").length,
    children: s.guests.filter((g) => g.age_group === "child").length,
    chairs: s.guests.filter((g) => g.wheelchair).length,
  };
  const seats = s.guests.reduce((n, g) => n + (g.wheelchair ? 2 : 1), 0);
  const capacity = s.tables.reduce((n, t) => n + t.capacity, 0);

  return (
    <div className="space-y-5">
      <div>
        <h2 className="font-display text-xl font-semibold">Add your guest list</h2>
        <p className="mt-1 text-sm text-muted">A CSV or Excel file. It is read in your browser and sent to the solver only when you press Seat the guests.</p>
      </div>

      <label onDragOver={(e) => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)}
        onDrop={(e) => { e.preventDefault(); setDrag(false); const f = e.dataTransfer.files[0]; if (f) s.loadSheet(f); }}
        className={`flex cursor-pointer flex-col items-center gap-1 rounded-lg border-2 border-dashed p-6 text-center text-sm ${drag ? "border-accent bg-accent-soft" : "border-line bg-card"}`}>
        <span className="font-medium">{s.fileName || "Drop a spreadsheet here, or choose a file"}</span>
        <span className="text-muted">.csv, .xlsx or .xls with a header row</span>
        <input type="file" accept=".csv,.xlsx,.xls" className="sr-only" onChange={(e) => e.target.files?.[0] && s.loadSheet(e.target.files[0])} />
      </label>
      {!s.sheet && (
        <p className="text-sm text-muted">
          No list yet? <button onClick={s.useSampleList} className="font-medium text-accent underline">Use the sample wedding (400 guests)</button>
        </p>
      )}

      {s.sheet && s.mapping && (
        <>
          <fieldset className="grid grid-cols-2 gap-3 rounded-lg border border-line bg-card p-4">
            <legend className="px-1 text-sm font-medium">Which column is which?</legend>
            {FIELDS.map((f) => (
              <Field key={f.key} label={f.label + (f.required ? "" : " (optional)")}>
                <select className={inputCls} value={s.mapping![f.key]} onChange={(e) => s.changeMapping({ ...s.mapping!, [f.key]: e.target.value })}>
                  {!f.required && <option value={NONE}>Not in my sheet</option>}
                  {f.required && !s.mapping![f.key] && <option value="">Choose a column</option>}
                  {s.sheet!.columns.map((c) => <option key={c}>{c}</option>)}
                </select>
              </Field>
            ))}
          </fieldset>

          {s.gaps.map((g) => <Note key={g} tone="warn">{g}</Note>)}

          {s.guests.length > 0 && (
            <>
              <Note tone={seats > capacity ? "bad" : "info"}>
                {s.guests.length} guests in {counts.families} families · {counts.elders} elders · {counts.children} children · {counts.chairs} wheelchair users.
                Needs {seats} seats; the room has {capacity}.
              </Note>
              <div className="max-h-72 overflow-auto rounded-lg border border-line bg-card">
                <table className="w-full text-sm">
                  <thead className="sticky top-0 bg-card text-left text-muted">
                    <tr><th className="px-3 py-2 font-medium">Guest</th><th className="px-2 font-medium">Family</th><th className="px-2 font-medium">Age group</th><th className="px-2 font-medium">Wheelchair</th></tr>
                  </thead>
                  <tbody>
                    {s.guests.map((g) => (
                      <tr key={g.id} className="border-t border-line">
                        <td className="px-3 py-1">{g.name}</td>
                        <td className="px-2 text-muted">{g.party_id}</td>
                        <td className="px-2">
                          <select aria-label={`Age group of ${g.name}`} className="rounded border border-line bg-white py-0.5 text-xs" value={g.age_group}
                            onChange={(e) => s.editGuest(g.id, { age_group: e.target.value as typeof g.age_group })}>
                            <option value="adult">Adult</option><option value="elder">Elder</option><option value="child">Child</option>
                          </select>
                        </td>
                        <td className="px-2"><input type="checkbox" aria-label={`${g.name} uses a wheelchair`} checked={g.wheelchair} onChange={(e) => s.editGuest(g.id, { wheelchair: e.target.checked })} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="flex justify-between">
                <Button variant="ghost" onClick={() => s.setStep(0)}>Back</Button>
                <Button onClick={() => s.setStep(2)}>Continue to rules</Button>
              </div>
            </>
          )}
        </>
      )}
    </div>
  );
}
