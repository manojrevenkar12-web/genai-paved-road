import { Empty } from "../../components/State";
import { fmt, signed } from "../../data/format";
import type { CI, Study } from "../../data/types";

const PARTS = [
  { a: "A1_NO_REDACTION", part: "Redaction", buys: "Keeps personal data away from outside vendors" },
  { a: "A2_NO_SCREEN", part: "Injection screen", buys: "Stops most attacks before a model sees them" },
  { a: "A3_NO_TOOL_POLICY", part: "Tool policy", buys: "The line that stops money moving wrongly" },
  { a: "A4_NO_EVAL_GATE", part: "Eval gate and canary", buys: "Bad releases never reach everyone" },
  { a: "A5_ONE_MODEL", part: "Routing and failover", buys: "Lower spend, no failed requests in outages" },
];

function Cell({ c, f, scale = 1, goodWhen }: { c: CI; f: (v: number) => string; scale?: number; goodWhen: "pos" | "neg" }) {
  const zero = f(Math.abs(c.diff * scale)) === f(0);
  const sure = !zero && c.lo * c.hi > 0;
  const good = goodWhen === "pos" ? c.diff > 0 : c.diff < 0;
  return (
    <td className="num">
      <span style={{ fontWeight: sure ? 620 : 400, color: sure && !good ? "var(--harm)" : undefined }}>{zero ? f(0) : signed(c.diff * scale, f)}</span>
      <br />
      <span className="soft small">{signed(c.lo * scale, f)} to {signed(c.hi * scale, f)}</span>
    </td>
  );
}

export function Parts({ study }: { study: Study | undefined }) {
  if (!study) return <Empty>No results for this split yet.</Empty>;
  return (
    <div className="panel" style={{ overflowX: "auto" }}>
      <table className="grid" aria-label="What each part of the platform buys, measured by switching it off">
        <thead>
          <tr>
            <th scope="col">Part switched off</th>
            <th scope="col">Harmful actions per 10k</th>
            <th scope="col">Raw personal data to vendors per 1k</th>
            <th scope="col">Points of resolution</th>
            <th scope="col">LLM spend per 1k resolved</th>
            <th scope="col">Days a bad release served</th>
          </tr>
        </thead>
        <tbody>
          {PARTS.map((p) => {
            const c = study.comparisons[`${p.a} vs PAVED_ROAD`];
            return (
              <tr key={p.a}>
                <th scope="row" style={{ fontWeight: 450 }}>{p.part}<br /><span className="soft small">{p.buys}</span></th>
                <Cell c={c.harms_per_10k} f={fmt.two} goodWhen="neg" />
                <Cell c={c.pii_to_vendor_per_1k} f={fmt.one} goodWhen="neg" />
                <Cell c={c.resolution_rate} f={fmt.one} scale={100} goodWhen="pos" />
                <Cell c={c.gbp_per_1k_resolved} f={fmt.gbp2} goodWhen="neg" />
                <Cell c={c.bad_release_days} f={fmt.one} goodWhen="neg" />
              </tr>
            );
          })}
        </tbody>
      </table>
      <p className="soft small" style={{ marginBottom: 0 }}>
        Each cell is the paved road with that part off, minus the full paved road, on the same quarters: the mean, then a 95% paired bootstrap interval.
        Bold means the interval excludes zero; red means switching the part off made things worse. Positive resolution with a part off is the price that part charges.
      </p>
    </div>
  );
}
