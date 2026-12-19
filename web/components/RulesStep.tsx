"use client";

import type { Studio } from "@/lib/useStudio";
import { Button, inputCls, Note } from "./ui";

const CHIPS = [
  "Uncle Raj and Uncle Vinod must be apart.",
  "Keep Uncle Raj away from the speakers.",
  "Nani can't climb stairs.",
];

const KIND_TEXT: Record<string, string> = {
  separate: "Sit apart", together: "Sit together", avoid_tag: "Keep away", require_tag: "Seat near",
  pin_table: "Seat at a table", prefer_warm: "Warmer table",
};

export function RulesStep({ s }: { s: Studio }) {
  const resolve = (problem: string, candidate: string) => {
    const ref = /^'(.+?)' matches/.exec(problem)?.[1];
    const id = /\((G\d+)/.exec(candidate)?.[1] ?? (/(P\w*\d+)\)/.exec(candidate)?.[1] && `party:${/(P\w*\d+)\)/.exec(candidate)![1]}`);
    if (ref && id) s.setRuleText(s.ruleText.replace(ref, id));
  };
  return (
    <div className="space-y-5">
      <div>
        <h2 className="font-display text-xl font-semibold">Say what matters, in your own words</h2>
        <p className="mt-1 text-sm text-muted">Each sentence becomes a rule you can check before anything is seated. The solver follows the rules; the wording only tells it which ones.</p>
      </div>

      <section className="rounded-lg border border-line bg-card p-4 text-sm">
        <h3 className="font-medium">Always on</h3>
        <ul className="mt-1 list-disc space-y-0.5 pl-5 text-muted">
          <li>Elders and wheelchair users never sit at a draughty table.</li>
          <li>Wheelchair users only sit at step-free tables, with room for the chair.</li>
          <li>No table is over capacity. A family always sits together.</li>
        </ul>
      </section>

      <div className="space-y-2">
        <label htmlFor="rules" className="text-sm font-medium">Your rules</label>
        <textarea id="rules" rows={4} value={s.ruleText} onChange={(e) => s.setRuleText(e.target.value)}
          placeholder="The two uncles can't share a table. Nani can't climb stairs."
          className={`${inputCls} w-full resize-y`} />
        <div className="flex flex-wrap gap-2">
          {CHIPS.map((c) => (
            <button key={c} onClick={() => s.setRuleText((s.ruleText ? s.ruleText + " " : "") + c)}
              className="rounded-full border border-line bg-card px-3 py-1 text-xs hover:border-ink">{c}</button>
          ))}
        </div>
        <Button onClick={() => s.parseRules()} disabled={!s.ruleText.trim() || !!s.busy}>Check these rules</Button>
      </div>

      {s.issues.map((i, k) => (
        <Note key={k} tone={i.kind === "rejected" ? "bad" : "warn"}>
          <p className="font-medium">{i.source ? `“${i.source}”` : "A rule"} needs a closer look</p>
          <p>{i.problem}</p>
          {i.candidates.length > 0 && (
            <ul className="mt-1 flex flex-wrap gap-2">
              {i.candidates.map((c) => (
                <li key={c}>
                  <button onClick={() => resolve(i.problem, c)} className="rounded border border-current px-2 py-0.5 text-xs">{c}</button>
                </li>
              ))}
            </ul>
          )}
        </Note>
      ))}

      {s.rules.length > 0 && (
        <section aria-label="Parsed rules">
          <h3 className="mb-2 text-sm font-medium">What the solver will follow {s.engine && <span className="font-normal text-muted">(read by {s.engine === "bedrock" ? "Amazon Bedrock" : "the built-in reader"})</span>}</h3>
          <ul className="space-y-2">
            {s.rules.map((r, i) => (
              <li key={i} className="flex items-start justify-between gap-3 rounded-md border border-line bg-card px-3 py-2 text-sm">
                <div>
                  <p className="font-medium">{KIND_TEXT[r.kind] ?? r.kind}{r.hard ? "" : " (if possible)"}</p>
                  <p className="text-muted">“{r.source}”</p>
                </div>
                <button onClick={() => s.removeRule(i)} className="text-xs text-muted underline" aria-label={`Remove rule: ${r.source}`}>Remove</button>
              </li>
            ))}
          </ul>
        </section>
      )}

      <div className="flex justify-between">
        <Button variant="ghost" onClick={() => s.setStep(1)}>Back</Button>
        <Button onClick={s.seat} disabled={!s.guests.length || !!s.busy}>Seat the guests</Button>
      </div>
    </div>
  );
}
