import { fmt } from "../../data/format";
import type { Bench, Snapshot, Study } from "../../data/types";
import { design } from "../../theme/tokens";

export function Cost({ snap, study, bench }: { snap: Snapshot; study: Study | undefined; bench: Bench }) {
  const teams = Object.entries(snap.chargeback).map(([team, v]) => ({ team, ...v, per: v.resolved ? (1000 * v.gbp) / v.resolved : 0 }));
  const total = teams.reduce((a, t) => a + t.gbp, 0) || 1;
  const maxPer = Math.max(...teams.map((t) => t.per), 1e-9);
  teams.sort((a, b) => b.gbp - a.gbp);
  return (
    <div className="twocol">
      <div className="panel">
        <h3 style={{ margin: "0 0 4px", fontSize: 16, fontWeight: 600 }}>Chargeback by team, one quarter on the paved road</h3>
        <p className="soft small" style={{ marginTop: 0 }}>Bar: LLM spend per 1k resolved tasks. Share: of the quarter's LLM spend.</p>
        <table className="grid num" aria-label="LLM spend by team">
          <thead><tr><th scope="col">Team</th><th scope="col">Share</th><th scope="col">Per 1k resolved</th></tr></thead>
          <tbody>
            {teams.map((t) => (
              <tr key={t.team}>
                <th scope="row" style={{ fontWeight: 450 }}>{t.team}</th>
                <td>{((100 * t.gbp) / total).toFixed(0)}%</td>
                <td>{fmt.gbp2(t.per)}<span className="cell-bar" style={{ width: `${(100 * t.per) / maxPer}%`, background: design.PAVED_ROAD.color }} aria-hidden /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="panel">
        <h3 style={{ margin: "0 0 4px", fontSize: 16, fontWeight: 600 }}>What finance will ask</h3>
        {study ? (
          <ul style={{ paddingLeft: 18, margin: "8px 0" }}>
            <li>LLM spend per 1k resolved tasks: <strong className="num">{fmt.gbp2(study.designs.PAVED_ROAD.gbp_per_1k_resolved)}</strong> on the paved road,{" "}
              <span className="num">{fmt.gbp2(study.designs.STATUS_QUO.gbp_per_1k_resolved)}</span> when each team picks its own vendor.</li>
            <li>Routing gives up <span className="num">{fmt.one(100 * study.comparisons["A5_ONE_MODEL vs PAVED_ROAD"].resolution_rate.diff)}</span> points of resolution
              against one large model and saves <span className="num">{fmt.gbp2(study.comparisons["A5_ONE_MODEL vs PAVED_ROAD"].gbp_per_1k_resolved.diff)}</span> per 1k resolved.</li>
            <li>People are the larger cost: <span className="num">{fmt.one(study.designs.PAVED_ROAD.approvals_per_1k)}</span> approvals per 1k requests, mostly identity checks and payout changes that need a person anyway.</li>
          </ul>
        ) : <p className="soft">No results yet.</p>}
        {bench.guard_us_p50 !== undefined && (
          <>
            <h3 style={{ margin: "16px 0 4px", fontSize: 16, fontWeight: 600 }}>Gateway overhead, measured</h3>
            <p className="small" style={{ margin: 0 }}>
              Redaction and screening take <strong className="num">{fmt.one(bench.guard_us_p50! / 1000)} ms</strong> per request at the median, {fmt.one(bench.guard_us_p99! / 1000)} ms at p99.
              One process served <span className="num">{fmt.int(bench.rps!)}</span> requests a second with {bench.concurrency} in flight against a {bench.vendor_ms} ms vendor.
            </p>
          </>
        )}
      </div>
    </div>
  );
}
