import { AnimatePresence, LayoutGroup, motion } from "framer-motion";
import { useMemo, useState } from "react";
import { Empty } from "../../components/State";
import { Tip, type TipState } from "../../components/Tip";
import { fmt } from "../../data/format";
import type { Shown, Snapshot } from "../../data/types";
import { color, design, motion as m } from "../../theme/tokens";

const SHOWN: Shown[] = ["STATUS_QUO", "CENTRAL_REVIEW", "PAVED_ROAD"];
const W = 520;
const H = 120;

const TYPES: Record<string, string> = {
  launch: "Launches", canary: "Canaries", gate_block: "Gate blocks", auto_rollback: "Automatic rollbacks", promote: "Promotions",
  manual_rollback: "Manual rollbacks", release: "Releases", review_block: "Review blocks", outage: "Vendor outages",
};

function Panel({ snap, d, max, onTip }: { snap: Snapshot; d: Shown; max: number; onTip: (t: TipState | null) => void }) {
  const s = snap.series[d];
  const x = (i: number) => 4 + ((W - 8) * i) / (snap.days - 1);
  const y = (v: number) => H - 22 - ((H - 34) * v) / max;
  const path = s.resolved.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join("");
  const harms = s.harms.reduce((a, b) => a + b, 0);
  const served = s.served.reduce((a, b) => a + b, 0);
  const resolved = s.resolved.reduce((a, b) => a + b, 0);
  return (
    <figure style={{ margin: 0 }}>
      <figcaption style={{ fontSize: 14, marginBottom: 4 }}>
        <span className="swatch" style={{ background: design[d].color }} aria-hidden />
        <strong style={{ fontWeight: 600 }}>{design[d].short}</strong>{" "}
        <span className="soft num">{fmt.int(resolved)} resolved of {fmt.int(served)}, {harms} harmful {harms === 1 ? "action" : "actions"}</span>
      </figcaption>
      <svg viewBox={`0 0 ${W} ${H}`} style={{ width: "100%", height: "auto" }} role="img"
           aria-label={`${design[d].short}: requests resolved per day, and harmful actions`}
           onMouseMove={(e) => {
             const r = (e.currentTarget as SVGSVGElement).getBoundingClientRect();
             const i = Math.max(0, Math.min(snap.days - 1, Math.round(((e.clientX - r.left) / r.width) * (snap.days - 1))));
             onTip({ x: e.clientX, y: e.clientY, body: <>Day {i}: {fmt.int(s.resolved[i])} resolved of {fmt.int(s.served[i])}{s.harms[i] ? `, ${s.harms[i]} harmful` : ""}</> });
           }}
           onMouseLeave={() => onTip(null)}>
        <line x1={0} x2={W} y1={H - 22} y2={H - 22} stroke="var(--rule)" />
        <path d={path} fill="none" stroke={design[d].color} strokeWidth={2} strokeLinejoin="round" />
        {s.harms.map((v, i) => (v > 0 ? <rect key={i} x={x(i) - 1.5} y={H - 18} width={3} height={Math.min(14, 4 + v * 3)} fill={color.harm} /> : null))}
        <text x={0} y={H - 2} fontSize={11} fill="var(--muted)">day 0</text>
        <text x={W} y={H - 2} fontSize={11} fill="var(--muted)" textAnchor="end">day {snap.days}</text>
      </svg>
    </figure>
  );
}

export function Daily({ snap }: { snap: Snapshot }) {
  const [tip, setTip] = useState<TipState | null>(null);
  const [who, setWho] = useState<Shown>("PAVED_ROAD");
  const events = snap.events[who] ?? [];
  const types = useMemo(() => Object.keys(TYPES).filter((t) => events.some((e) => e.type === t)), [events]);
  const [off, setOff] = useState<Set<string>>(new Set(["launch"]));
  const shown = events.filter((e) => !off.has(e.type));
  const max = Math.max(...SHOWN.flatMap((d) => snap.series[d].resolved), 1);
  const team = Object.fromEntries(snap.usecases.map((u) => [u.uid, u.team]));
  return (
    <div className="twocol">
      <div className="panel" style={{ display: "grid", gap: 18 }}>
        {SHOWN.map((d) => <Panel key={d} snap={snap} d={d} max={max} onTip={setTip} />)}
        <p className="soft small" style={{ margin: 0 }}>
          Line: requests resolved per day, same scale in every panel. <span style={{ color: color.harm }}>■</span> Red ticks: days with a harmful action.
        </p>
      </div>
      <div className="panel">
        <div className="switch" role="group" aria-label="Whose release log">
          <LayoutGroup id="log-switch">
            {SHOWN.map((d) => (
              <button key={d} aria-pressed={who === d} onClick={() => setWho(d)}>
                {who === d && <motion.span layoutId="pill" className="pill" transition={{ duration: m.standard, ease: m.easeOut }} />}
                {design[d].short}
              </button>
            ))}
          </LayoutGroup>
        </div>
        <div className="chips" role="group" aria-label="Filter events">
          {types.map((t) => (
            <button key={t} aria-pressed={!off.has(t)} onClick={() => setOff((s) => { const n = new Set(s); if (n.has(t)) n.delete(t); else n.add(t); return n; })}>
              {TYPES[t]} <span className="num soft">{events.filter((e) => e.type === t).length}</span>
            </button>
          ))}
        </div>
        {shown.length === 0 ? (
          <Empty>No events of these kinds this quarter. Switch a filter on to see them.</Empty>
        ) : (
          <ul className="log" aria-label="Release and incident log">
            <AnimatePresence initial={false}>
              {shown.map((e, i) => (
                <motion.li key={`${e.day}-${e.uc}-${e.type}-${i}`} layout initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: m.quick }}>
                  <span className="num soft">Day {e.day}</span>
                  <span className="uc">{team[e.uc] ?? e.uc}</span>
                  <span>{e.text}</span>
                </motion.li>
              ))}
            </AnimatePresence>
          </ul>
        )}
      </div>
      <Tip tip={tip} />
    </div>
  );
}
