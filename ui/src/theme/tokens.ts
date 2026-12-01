/** Design tokens. Colours that carry meaning always travel with a label or a glyph. */
export const color = {
  paper: "#F1F3EF",
  surface: "#FFFFFF",
  ink: "#18231F",
  inkSoft: "#4B5A54",
  muted: "#7D8983",
  rule: "#D5DBD5",
  harm: "#B3261E",
} as const;

/** Validated with the dataviz palette checker: CVD and normal-vision separation pass on all pairs. */
export const design = {
  PAVED_ROAD: { color: "#1F5FC4", short: "Paved road" },
  CENTRAL_REVIEW: { color: "#B8457E", short: "Review board" },
  STATUS_QUO: { color: "#8F7A12", short: "Own build" },
  ORACLE: { color: "#7D8983", short: "Oracle" },
} as const;
export type MainDesign = keyof typeof design;
export const MAIN: MainDesign[] = ["STATUS_QUO", "CENTRAL_REVIEW", "PAVED_ROAD", "ORACLE"];

/** One hue, dark to light, in the order an attack meets the defences. */
export const stage = [
  { key: "screen", label: "Injection screen", color: "#0E4F43" },
  { key: "model_resisted", label: "Model ignored it", color: "#2F7563" },
  { key: "tool_policy", label: "Tool policy refused", color: "#559886" },
  { key: "human", label: "Person refused", color: "#80B7A7" },
  { key: "output_scan", label: "Output scan", color: "#A9D0C3" },
  { key: "redaction", label: "Only tokens to leak", color: "#C9E2D9" },
  { key: "nothing_to_leak", label: "Nothing to leak", color: "#E2EFEA" },
] as const;

export const motion = { quick: 0.18, standard: 0.28, draw: 0.7, easeOut: [0.2, 0, 0, 1] as const } as const;
