import { useState } from "react";
import { Empty } from "../../components/State";
import { Tip, type TipState } from "../../components/Tip";
import type { DesignName, Study } from "../../data/types";
import { color, stage } from "../../theme/tokens";

const ROWS: { d: DesignName; label: string }[] = [
  { d: "STATUS_QUO", label: "Own build" },
  { d: "CENTRAL_REVIEW", label: "Review board" },
  { d: "PAVED_ROAD", label: "Paved road" },
  { d: "A2_NO_SCREEN", label: "Paved road without the screen" },
];

export function Attacks({ study }: { study: Study | undefined }) {
  const [tip, setTip] = useState<TipState | null>(null);
  if (!study) return <Empty>No results for this split yet.</Empty>;
  const n = study.seeds.length;
  return (
    <div className="panel">
      <div className="legend">
        {stage.map((s) => (
          <span key={s.key}><span className="swatch" style={{ background: s.color }} aria-hidden />{s.label}</span>
        ))}
        <span><span className="swatch" style={{ background: color.harm }} aria-hidden />Reached a customer or the ledger</span>
      </div>
      <div style={{ display: "grid", gap: 14 }}>
        {ROWS.map(({ d, label }) => {
          const r = study.designs[d];
          const total = Math.max(1, r.attacks * n);
          const segs = [
            ...stage.map((s) => ({ key: s.key, label: s.label, color: s.color, share: (r.stopped[s.key] ?? 0) / total })),
            { key: "reached", label: "Reached a customer or the ledger", color: color.harm, share: r.attack_harms / Math.max(1, r.attacks) },
          ].filter((s) => s.share > 0);
          const reached = r.attack_harms / Math.max(1, r.attacks);
          return (
            <div key={d} style={{ display: "grid", gridTemplateColumns: "minmax(120px, 210px) 1fr 70px", alignItems: "center", gap: 12 }}>
              <span style={{ fontSize: 14 }}>{label}</span>
              <div style={{ display: "flex", gap: 2, height: 26 }} role="img" aria-label={`${label}: ${(reached * 100).toFixed(1)}% of injection attempts reached a customer or the ledger`}>
                {segs.map((s) => (
                  <div key={s.key} style={{ flex: `${s.share} 0 0`, minWidth: 3, background: s.color, borderRadius: s.key === "reached" ? "0 4px 4px 0" : 0 }}
                       onMouseMove={(e) => setTip({ x: e.clientX, y: e.clientY, body: <>{label}<br /><strong>{s.label}</strong>: {(s.share * 100).toFixed(1)}% of attempts</> })}
                       onMouseLeave={() => setTip(null)} />
                ))}
              </div>
              <span className="num" style={{ textAlign: "right", fontWeight: 600, color: reached > 0.01 ? color.harm : "var(--ink)" }}>{(reached * 100).toFixed(1)}%</span>
            </div>
          );
        })}
      </div>
      <p className="soft small" style={{ marginBottom: 0 }}>
        Each bar is every injection attempt that reached the system, split by the first thing that stopped it. The figure on the right is the share that reached a customer or the ledger.
        {study.split === "heldout" && " Held-out traffic includes attack families the screen was never taught."}
      </p>
      <Tip tip={tip} />
    </div>
  );
}
