import Link from "next/link";
import { Diya } from "@/components/Diya";

const open = "inline-flex items-center justify-center rounded-full bg-accent px-7 py-3 text-base font-semibold text-white shadow-[var(--shadow-soft)] transition-colors hover:bg-ink";
const quiet = "inline-flex items-center justify-center rounded-full border border-line bg-card px-6 py-3 text-base font-semibold text-ink transition-colors hover:border-accent hover:text-accent";

const slips = [
  { worry: "Mama-ji and Chacha-ji must never share a table", done: "Kept apart, and checked", tilt: "-rotate-1" },
  { worry: "Nani can't sit near the draught", done: "A warm table, away from the doors", tilt: "rotate-1" },
  { worry: "Two wheelchairs, and the stairs", done: "Step-free tables with room to move", tilt: "-rotate-[0.5deg]" },
  { worry: "The Guptas said yes at midnight", done: "Found them a seat. Nobody had to move", tilt: "rotate-[1.5deg]" },
];

export default function Landing() {
  return (
    <div className="mx-auto max-w-6xl px-5 sm:px-8">
      <header className="flex items-center justify-between py-6">
        <div className="flex items-center gap-3">
          <Diya className="h-10 w-10" />
          <span className="font-display text-2xl text-ink">Baithak</span>
        </div>
        <Link href="/app" className={open}>Open app</Link>
      </header>

      <main>
        <section className="grid items-center gap-12 pb-24 pt-10 lg:grid-cols-[1.1fr_1fr] lg:pt-16">
          <div>
            <h1 className="text-5xl leading-[1.08] text-ink sm:text-6xl">
              Put the seating chart down. We&rsquo;ll carry it from here.
            </h1>
            <p className="mt-6 max-w-xl text-lg text-muted">
              A wedding has a thousand decisions, and who sits where shouldn&rsquo;t keep you up at night. Tell us the room, the guest list and what matters to your family. We seat everyone, check every rule, and quietly make room when someone replies late.
            </p>
            <div className="mt-9 flex flex-wrap items-center gap-4">
              <Link href="/app" className={open}>Open app</Link>
              <a href="#how" className={quiet}>See how it works</a>
            </div>
            <p className="mt-5 text-sm text-muted">Nothing is final until you say so. Change anything, any time, and undo it.</p>
          </div>

          <ul aria-label="Worries, settled" className="space-y-4">
            {slips.map((s, i) => (
              <li key={s.worry} className={`${s.tilt} rounded-2xl border border-line bg-card px-5 py-4 shadow-[var(--shadow-soft)] ${i % 2 ? "ml-8" : "mr-8"}`}>
                <p className="strike w-fit text-sm text-muted" style={{ animationDelay: `${0.5 + i * 0.7}s` }}>{s.worry}</p>
                <p className="mt-1.5 flex items-center gap-2.5 font-semibold text-ink">
                  <span className="settle grid h-6 w-6 shrink-0 place-items-center rounded-full bg-ok text-white" style={{ animationDelay: `${0.9 + i * 0.7}s` }} aria-hidden>
                    <svg viewBox="0 0 16 16" className="h-3.5 w-3.5" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><path d="M3.500 8.500l3 3 6-6.500" /></svg>
                  </span>
                  {s.done}
                </p>
              </li>
            ))}
          </ul>
        </section>

        <section id="how" className="scroll-mt-8 rounded-[2.5rem] border border-line bg-card/80 px-7 py-14 shadow-[var(--shadow-soft)] sm:px-14">
          <h2 className="max-w-2xl text-4xl text-ink">Three things from you. Then you&rsquo;re done.</h2>
          <ol className="mt-10 grid gap-10 md:grid-cols-3">
            <li>
              <h3 className="text-2xl text-accent">Pick your room</h3>
              <p className="mt-2 text-muted">Choose the hall that looks most like yours. Tap a table to mark where it&rsquo;s draughty, warm or step-free. It doesn&rsquo;t need to be exact.</p>
            </li>
            <li>
              <h3 className="text-2xl text-accent">Add your guests</h3>
              <p className="mt-2 text-muted">Drop in the spreadsheet you already have. We spot the columns for you and ask only about what&rsquo;s missing, like who needs the step-free table.</p>
            </li>
            <li>
              <h3 className="text-2xl text-accent">Say what matters</h3>
              <p className="mt-2 text-muted">Write it the way you would tell a cousin. &ldquo;Keep the two uncles apart.&rdquo; &ldquo;Grandparents away from the draught.&rdquo; We turn it into rules and show you before anything runs.</p>
            </li>
          </ol>
        </section>

        <section className="grid items-center gap-12 py-24 lg:grid-cols-2">
          <div>
            <h2 className="text-4xl text-ink">Changed your mind? Just say so.</h2>
            <p className="mt-5 max-w-lg text-lg text-muted">Ask for a change in plain words. Only the people who have to move, move. You see exactly who, and one click puts it back.</p>
          </div>
          <div className="space-y-3" aria-label="Example requests">
            <p className="ml-auto w-fit max-w-[85%] rounded-2xl rounded-br-md bg-accent px-5 py-3 text-white">Swap tables 3 and 7</p>
            <p className="w-fit max-w-[85%] rounded-2xl rounded-bl-md border border-line bg-card px-5 py-3 text-ink">Done. 5 families moved, 20 guests. Every rule still holds.</p>
            <p className="ml-auto w-fit max-w-[85%] rounded-2xl rounded-br-md bg-accent px-5 py-3 text-white">Move Nani nearer the exit</p>
            <p className="w-fit max-w-[85%] rounded-2xl rounded-bl-md border border-line bg-card px-5 py-3 text-ink">Nani is now at a table by the exit. Nobody else moved.</p>
          </div>
        </section>

        <section className="rounded-[2.5rem] bg-ink px-7 py-16 text-white sm:px-14">
          <div className="grid gap-12 lg:grid-cols-[1.2fr_1fr]">
            <div>
              <h2 className="text-4xl">The late reply won&rsquo;t undo your week.</h2>
              <p className="mt-5 max-w-xl text-lg text-white/75">Someone always replies last. Before it happens, we test your plan against imagined late RSVPs and tell you how many would fit without moving a single guest. One button spreads the free seats where they&rsquo;ll help most, in the warm places, near the step-free tables.</p>
            </div>
            <div className="space-y-5 lg:pt-3">
              <p><span className="font-semibold text-[#F7D774]">Checked twice.</span> <span className="text-white/75">A separate program re-checks every rule on the finished plan. We never take the first answer on trust.</span></p>
              <p><span className="font-semibold text-[#F7D774]">No plan possible?</span> <span className="text-white/75">We say so, then offer the smallest fix, like making one more table step-free.</span></p>
              <p><span className="font-semibold text-[#F7D774]">Your words, your rules.</span> <span className="text-white/75">AI reads what you write. It never decides who sits where.</span></p>
            </div>
          </div>
        </section>

        <section className="py-24 text-center">
          <h2 className="mx-auto max-w-2xl text-4xl text-ink sm:text-5xl">Your guest list is waiting. So is the rest of your week.</h2>
          <div className="mt-9"><Link href="/app" className={open}>Open app</Link></div>
        </section>
      </main>

      <footer className="flex items-center gap-3 border-t border-line py-8 text-sm text-muted">
        <Diya className="h-7 w-7" />
        <p>Baithak. Your guest list stays in your browser until you choose to seat everyone.</p>
      </footer>
    </div>
  );
}
