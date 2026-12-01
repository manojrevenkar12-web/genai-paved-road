import { motion, useReducedMotion } from "framer-motion";
import { useState } from "react";
import { Tip, type TipState } from "../../components/Tip";
import type { Shown, Snapshot } from "../../data/types";
import { design, motion as m } from "../../theme/tokens";

const W = 1100;
const LEFT = 250;
const ROW = 46;
const TRACKS: { d: Shown; dy: number; shape: "circle" | "diamond" | "square" }[] = [
  { d: "PAVED_ROAD", dy: -9, shape: "circle" },
  { d: "CENTRAL_REVIEW", dy: 0, shape: "diamond" },
  { d: "STATUS_QUO", dy: 9, shape: "square" },
];

function Mark({ shape, x, y, fill }: { shape: string; x: number; y: number; fill: string }) {
  if (shape === "circle") return <circle cx={x} cy={y} r={4.5} fill={fill} />;
  if (shape === "diamond") return <rect x={x - 3.8} y={y - 3.8} width={7.6} height={7.6} fill={fill} transform={`rotate(45 ${x} ${y})`} />;
  return <rect x={x - 4} y={y - 4} width={8} height={8} fill={fill} />;
}

const kindLabel = (k: string) => k.replace("_", " ");

export function Lanes({ snap }: { snap: Snapshot }) {
  const reduce = useReducedMotion();
  const [tip, setTip] = useState<TipState | null>(null);
  const x = (day: number) => LEFT + ((W - LEFT - 40) * day) / snap.days;
  const lanes = [...snap.usecases].sort((a, b) => a.start - b.start);
  const H = lanes.length * ROW + 40;
  const show = (e: { clientX: number; clientY: number }, i: number) => {
    const u = lanes[i];
    const days = (d: Shown) => (u.live[d] === null ? "not live this quarter" : `${u.live[d]! - u.start} days`);
    setTip({
      x: e.clientX, y: e.clientY,
      body: (
        <>
          <strong>{u.team}</strong>, {kindLabel(u.kind)} ({u.tier} risk)<br />
          Started day {u.start}. Paved road {days("PAVED_ROAD")}, review board {days("CENTRAL_REVIEW")}, own build {days("STATUS_QUO")}.
          {u.model && <><br />Router picked {u.model}.</>}
        </>
      ),
    });
  };
  return (
    <div className="panel lanes">
      <div className="legend" aria-hidden>
        {TRACKS.map((t) => (
          <span key={t.d}>
            <svg width="14" height="12" style={{ verticalAlign: "middle", marginRight: 6 }}><Mark shape={t.shape} x={7} y={6} fill={design[t.d].color} /></svg>
            {design[t.d].short}
          </span>
        ))}
        <span>
          <svg width="14" height="12" style={{ verticalAlign: "middle", marginRight: 6 }}><circle cx={7} cy={6} r={4} fill="none" stroke="var(--ink)" strokeWidth={1.5} /></svg>
          Team starts building
        </span>
      </div>
      <svg className="chart" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Days from a team starting a use case to production, by way of shipping" onMouseLeave={() => setTip(null)}>
        {[0, 15, 30, 45, 60, 75, 90].map((d) => (
          <g key={d}>
            <line x1={x(d)} x2={x(d)} y1={14} y2={H - 22} stroke="var(--rule)" strokeWidth={1} />
            <text x={x(d)} y={H - 6} textAnchor="middle" fontSize={12} fill="var(--muted)">day {d}</text>
          </g>
        ))}
        {lanes.map((u, i) => {
          const y = 30 + i * ROW;
          return (
            <g key={u.uid} tabIndex={0} role="listitem" aria-label={`${u.team}: paved road ${u.live.PAVED_ROAD === null ? "not live" : u.live.PAVED_ROAD - u.start + " days"}, own build ${u.live.STATUS_QUO === null ? "not live" : u.live.STATUS_QUO - u.start + " days"}`}
               onMouseMove={(e) => show(e, i)} onFocus={(e) => { const r = (e.target as SVGGElement).getBoundingClientRect(); show({ clientX: r.left + 200, clientY: r.top }, i); }} onBlur={() => setTip(null)}>
              <rect x={0} y={y - ROW / 2} width={W} height={ROW} fill="transparent" />
              <text x={0} y={y - 3} fontSize={14} fontWeight={560} fill="var(--ink)">{u.team}</text>
              <text x={0} y={y + 14} fontSize={12} fill="var(--ink-soft)">{kindLabel(u.kind)}, {u.tier} risk</text>
              {TRACKS.map((t, k) => {
                const live = u.live[t.d];
                const end = live === null ? snap.days : live;
                const col = design[t.d].color;
                return (
                  <g key={t.d}>
                    <motion.line
                      x1={x(u.start)} x2={x(end)} y1={y + t.dy} y2={y + t.dy} stroke={col} strokeWidth={t.d === "PAVED_ROAD" ? 2.5 : 1.5}
                      strokeDasharray={live === null ? "3 4" : undefined}
                      initial={reduce ? false : ({ pathLength: 0 } as never)} animate={{ pathLength: 1 } as never}
                      transition={{ duration: m.draw, ease: m.easeOut, delay: Math.min(i * 0.04 + k * 0.05, 0.4) }}
                    />
                    {live !== null && <Mark shape={t.shape} x={x(live)} y={y + t.dy} fill={col} />}
                    {t.d === "PAVED_ROAD" && live !== null && (
                      <text x={x(live) + 9} y={y + t.dy + 4} fontSize={12} fontWeight={600} fill={col}>{live - u.start} d</text>
                    )}
                    {t.d === "STATUS_QUO" && (
                      <text x={x(end) + 9} y={y + t.dy + 4} fontSize={12} fill="var(--ink-soft)">{live === null ? "not live" : `${live - u.start} d`}</text>
                    )}
                  </g>
                );
              })}
              <circle cx={x(u.start)} cy={y} r={4.5} fill="var(--surface)" stroke="var(--ink)" strokeWidth={1.5} />
            </g>
          );
        })}
      </svg>
      <Tip tip={tip} />
    </div>
  );
}
