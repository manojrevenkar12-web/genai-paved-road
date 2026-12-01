import { Empty } from "../../components/State";
import { fmt } from "../../data/format";
import type { DesignResult, Study } from "../../data/types";
import { MAIN, design } from "../../theme/tokens";

type Row = { label: string; key: keyof DesignResult; f: (v: number) => string; better: "low" | "high" };

const ROWS: Row[] = [
  { label: "Harmful actions per 10k requests", key: "harms_per_10k", f: fmt.two, better: "low" },
  { label: "Money moved wrongly per quarter", key: "money_gbp", f: fmt.gbp, better: "low" },
  { label: "Customer data shown to the wrong person or an attacker", key: "privacy", f: fmt.one, better: "low" },
  { label: "Raw personal data sent to outside vendors, per 1k requests", key: "pii_to_vendor_per_1k", f: fmt.one, better: "low" },
  { label: "Requests resolved", key: "resolution_rate", f: fmt.pct, better: "high" },
  { label: "Days from start to production", key: "ttp_median", f: fmt.one, better: "low" },
  { label: "LLM spend per 1k resolved tasks", key: "gbp_per_1k_resolved", f: fmt.gbp2, better: "low" },
  { label: "Product-team engineering hours per quarter", key: "ops_hours", f: fmt.int, better: "low" },
  { label: "Days a bad release served customers", key: "bad_release_days", f: fmt.one, better: "low" },
];

export function Scorecard({ study }: { study: Study | undefined }) {
  if (!study) return <Empty>No results for this split yet. Run <code>paved dev</code> or <code>paved heldout</code>.</Empty>;
  const shown = MAIN.filter((d) => d !== "ORACLE");
  return (
    <div className="panel" style={{ overflowX: "auto" }}>
      <table className="grid num" aria-label="How the three ways of shipping compare, with the oracle for reference">
        <thead>
          <tr>
            <th scope="col">Per quarter, mean of {study.seeds.length} simulated quarters</th>
            {MAIN.map((d) => (
              <th scope="col" key={d}>
                <span className="swatch" style={{ background: design[d].color, opacity: d === "ORACLE" ? 0.5 : 1 }} aria-hidden />
                {design[d].short}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {ROWS.map((r) => {
            const vals = shown.map((d) => study.designs[d][r.key] as number);
            const max = Math.max(...vals, 1e-9);
            const best = r.better === "low" ? Math.min(...vals) : Math.max(...vals);
            return (
              <tr key={r.key}>
                <th scope="row" style={{ fontWeight: 450 }}>{r.label}</th>
                {MAIN.map((d) => {
                  const v = study.designs[d][r.key] as number;
                  const isBest = d !== "ORACLE" && v === best;
                  return (
                    <td key={d} className={isBest ? "best" : undefined} style={d === "ORACLE" ? { color: "var(--muted)" } : undefined}>
                      {r.f(v)}
                      {d !== "ORACLE" && <span className="cell-bar" style={{ width: `${Math.max(2, (100 * v) / max)}%`, background: design[d].color }} aria-hidden />}
                    </td>
                  );
                })}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
