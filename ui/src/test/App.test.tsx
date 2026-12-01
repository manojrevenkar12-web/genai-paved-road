import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { App } from "../App";
import type { Results, Snapshot, Study } from "../data/types";

const days = 5;
const series = { served: [0, 10, 12, 9, 11], resolved: [0, 8, 10, 7, 9], harms: [0, 0, 1, 0, 0], gbp: [0, 0.1, 0.1, 0.1, 0.1] };
const snap: Snapshot = {
  seed: 3, days,
  usecases: [{ uid: "fee-refund-2", team: "Fees and Refunds", kind: "fee_refund", start: 0, live: { PAVED_ROAD: 2, CENTRAL_REVIEW: null, STATUS_QUO: 4 }, model: "northwind-large", tier: "high" }],
  series: { PAVED_ROAD: series, CENTRAL_REVIEW: series, STATUS_QUO: series },
  events: { PAVED_ROAD: [{ day: 2, uc: "fee-refund-2", type: "launch", text: "live" }, { day: 3, uc: "fee-refund-2", type: "gate_block", text: "eval gate blocked a release" }],
            CENTRAL_REVIEW: [], STATUS_QUO: [] },
  totals: { PAVED_ROAD: {}, CENTRAL_REVIEW: {}, STATUS_QUO: {} },
  chargeback: { "Fees and Refunds": { gbp: 1.2, resolved: 400, served: 450 } },
};

const d = (h: number) => ({ label: "x", harms_per_10k: h, money_gbp: 10, privacy: 1, kyc_wrong: 0, pii_to_vendor_per_1k: 5, resolution_rate: 0.8, ttp_median: 10,
  gbp_per_1k_resolved: 3, ops_hours: 40, bad_release_days: 1, approvals_per_1k: 80, blocked_benign: 3, failed: 0, attacks: 100, attack_harms: 2,
  stopped: { screen: 300, model_resisted: 200 } });
const ci = { diff: 0.1, lo: 0.05, hi: 0.2 };
const comp = { harms_per_10k: ci, pii_to_vendor_per_1k: ci, resolution_rate: ci, gbp_per_1k_resolved: ci, bad_release_days: ci };
const study: Study = {
  split: "heldout", seeds: [21, 22, 23, 24, 25, 26],
  designs: { STATUS_QUO: d(70), CENTRAL_REVIEW: d(50), PAVED_ROAD: d(0.5), ORACLE: d(0), A1_NO_REDACTION: d(0.5), A2_NO_SCREEN: d(1), A3_NO_TOOL_POLICY: d(60),
             A4_NO_EVAL_GATE: d(0.6), A5_ONE_MODEL: d(0.5) },
  comparisons: Object.fromEntries(["A1_NO_REDACTION", "A2_NO_SCREEN", "A3_NO_TOOL_POLICY", "A4_NO_EVAL_GATE", "A5_ONE_MODEL"].map((a) => [`${a} vs PAVED_ROAD`, comp])),
};

function mockFetch(map: Record<string, unknown>) {
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    const k = Object.keys(map).find((x) => url.endsWith(x));
    const v = k ? map[k] : 404;
    return typeof v === "number" ? new Response("", { status: v }) : new Response(JSON.stringify(v), { status: 200 });
  }));
}
afterEach(() => vi.unstubAllGlobals());

describe("App", () => {
  it("shows a loading state", () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise(() => {})));
    render(<App />);
    expect(screen.getByRole("status").textContent).toMatch(/Loading the quarter review/);
  });

  it("explains how to make the data when the snapshot is missing", async () => {
    mockFetch({ "snapshot.json": 404, "results.json": {}, "bench.json": {} });
    render(<App />);
    expect((await screen.findByRole("alert")).textContent).toMatch(/paved snapshot/);
  });

  it("renders empty results without crashing", async () => {
    mockFetch({ "snapshot.json": snap, "results.json": {}, "bench.json": {} });
    render(<App />);
    expect((await screen.findAllByText(/No results for this split yet/)).length).toBeGreaterThan(0);
    expect(screen.getByLabelText(/Fees and Refunds: paved road 2 days/)).toBeTruthy();
  });

  it("renders the scorecard, attack funnel and filters the log", async () => {
    const results: Results = { heldout: study };
    mockFetch({ "snapshot.json": snap, "results.json": results, "bench.json": { guard_us_p50: 700, guard_us_p99: 1400, rps: 1100, concurrency: 100, vendor_ms: 50 } });
    render(<App />);
    expect(await screen.findByText("Harmful actions per 10k requests")).toBeTruthy();
    expect(screen.getByLabelText(/Paved road: 2.0% of injection attempts reached/)).toBeTruthy();
    expect(screen.getByText("eval gate blocked a release")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Gate blocks/ }));
    expect(await screen.findByText(/No events of these kinds/)).toBeTruthy();
  });
});
