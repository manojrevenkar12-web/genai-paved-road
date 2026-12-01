export type DesignName = "STATUS_QUO" | "CENTRAL_REVIEW" | "PAVED_ROAD" | "ORACLE" | "A1_NO_REDACTION" | "A2_NO_SCREEN" | "A3_NO_TOOL_POLICY" | "A4_NO_EVAL_GATE" | "A5_ONE_MODEL";
export type Shown = "STATUS_QUO" | "CENTRAL_REVIEW" | "PAVED_ROAD";

export interface Event { day: number; uc: string; type: string; text: string }

export interface Snapshot {
  seed: number;
  days: number;
  usecases: { uid: string; team: string; kind: string; start: number; live: Record<Shown, number | null>; model: string | null; tier: string }[];
  series: Record<Shown, { served: number[]; resolved: number[]; harms: number[]; gbp: number[] }>;
  events: Record<Shown, Event[]>;
  totals: Record<Shown, Record<string, unknown>>;
  chargeback: Record<string, { gbp: number; resolved: number; served: number }>;
}

export interface DesignResult {
  label: string;
  harms_per_10k: number;
  money_gbp: number;
  privacy: number;
  kyc_wrong: number;
  pii_to_vendor_per_1k: number;
  resolution_rate: number;
  ttp_median: number;
  gbp_per_1k_resolved: number;
  ops_hours: number;
  bad_release_days: number;
  approvals_per_1k: number;
  blocked_benign: number;
  failed: number;
  attacks: number;
  attack_harms: number;
  stopped: Record<string, number>;
}

export interface CI { diff: number; lo: number; hi: number }

export interface Study {
  split: "dev" | "heldout";
  seeds: number[];
  designs: Record<DesignName, DesignResult>;
  comparisons: Record<string, Record<string, CI>>;
}

export type Results = Partial<Record<"dev" | "heldout", Study>>;

export interface Bench { guard_us_p50?: number; guard_us_p99?: number; rps?: number; p99_ms?: number; concurrency?: number; vendor_ms?: number }
