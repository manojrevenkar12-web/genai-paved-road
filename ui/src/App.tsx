import { LayoutGroup, motion } from "framer-motion";
import { useState } from "react";
import { Failed, Loading } from "./components/State";
import type { Bench, Results, Snapshot } from "./data/types";
import { useJson } from "./data/useJson";
import { Attacks } from "./features/attacks/Attacks";
import { Cost } from "./features/cost/Cost";
import { Daily } from "./features/daily/Daily";
import { Lanes } from "./features/lanes/Lanes";
import { Parts } from "./features/parts/Parts";
import { Scorecard } from "./features/scorecard/Scorecard";
import { motion as m } from "./theme/tokens";

type Split = "heldout" | "dev";

export function App() {
  const snap = useJson<Snapshot>("data/snapshot.json");
  const results = useJson<Results>("data/results.json");
  const bench = useJson<Bench>("data/bench.json");
  const [split, setSplit] = useState<Split>("heldout");

  if (snap.state === "loading" || results.state === "loading") {
    return <main className="page"><Loading what="the quarter review" /></main>;
  }
  if (snap.state === "error") {
    return <main className="page"><Failed message={snap.message} hint="Run paved snapshot, then npm run data, to generate the dashboard's data." /></main>;
  }
  const res: Results = results.state === "ready" ? results.data : {};
  const available: Split[] = (["heldout", "dev"] as Split[]).filter((s) => res[s]);
  const active: Split = res[split] ? split : available[0] ?? "heldout";
  const study = res[active];
  const s = snap.data;

  return (
    <main className="page">
      <header className="top">
        <div>
          <h1>Paved road, quarter review</h1>
          <p className="soft">
            Eight teams shipping LLM agents in a simulated money app, three ways: each team on its own, a central review board, and one shared platform.
            Same traffic, same attacks, same bad releases.
          </p>
        </div>
        {available.length > 1 && (
          <div className="switch" role="group" aria-label="Which quarters">
            <LayoutGroup id="split">
              {available.map((k) => (
                <button key={k} aria-pressed={active === k} onClick={() => setSplit(k)}>
                  {active === k && <motion.span layoutId="split-pill" className="pill" transition={{ duration: m.standard, ease: m.easeOut }} />}
                  {k === "heldout" ? "Held-out quarters" : "Dev quarters"}
                </button>
              ))}
            </LayoutGroup>
          </div>
        )}
      </header>

      {results.state === "error" && <Failed message={results.message} hint="Run paved dev to generate results." />}

      <section className="block" aria-labelledby="h-score">
        <h2 id="h-score">Safer, sooner, cheaper</h2>
        <p className="lede">
          {active === "heldout"
            ? "Held-out quarters ran once, with customer names and attack families the platform never saw, and are locked."
            : "Dev quarters were used to tune the platform; read the held-out quarters for the honest numbers."}
        </p>
        <Scorecard study={study} />
      </section>

      <section className="block" aria-labelledby="h-lanes">
        <h2 id="h-lanes">From idea to production</h2>
        <p className="lede">One dev quarter. Each lane is a team: when it started building and when each way of shipping got it live. Hover a lane for the details.</p>
        <Lanes snap={s} />
      </section>

      <section className="block" aria-labelledby="h-daily">
        <h2 id="h-daily">The quarter, day by day</h2>
        <p className="lede">Same quarter. Resolved requests per day, harmful actions, and the log of launches, gates, canaries, rollbacks and outages.</p>
        <Daily snap={s} />
      </section>

      <section className="block" aria-labelledby="h-attacks">
        <h2 id="h-attacks">Where attacks stopped</h2>
        <p className="lede">No single filter carries the load. The screen stops most attempts; the tool policy and people stop what gets through.</p>
        <Attacks study={study} />
      </section>

      <section className="block" aria-labelledby="h-parts">
        <h2 id="h-parts">What each part buys</h2>
        <p className="lede">Every part switched off in turn. Some parts cost resolution to buy safety; the table shows both sides.</p>
        <Parts study={study} />
      </section>

      <section className="block" aria-labelledby="h-cost">
        <h2 id="h-cost">Cost</h2>
        <p className="lede">LLM spend at list prices on sampled traffic, so read the per-task figures. The full note for finance is reports/cost_review.md.</p>
        <Cost snap={s} study={study} bench={bench.state === "ready" ? bench.data : {}} />
      </section>

      <footer className="foot">
        Everything here comes from generated reports in <code>reports/</code>. The company, its traffic and its models are simulated; the platform code is real.
      </footer>
    </main>
  );
}
