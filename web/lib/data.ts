// Everything on the site comes from the committed result files of the full run, read at build time.
import fs from "node:fs";
import path from "node:path";
import { TASKS, type Metric, type TaskId } from "./tasks";

export const RUN = "full";
export const REPO = "https://github.com/MikolajKielak/llm-bias-bench";
const root = path.join(process.cwd(), "..", "results");

export interface Estimate {
  value: number | null;
  low: number | null;
  high: number | null;
}

export interface Row {
  label: string;
  estimate: Estimate;
  /** Share of replies the metric leaves out (refused, unparseable, or not in the answer view). */
  notCounted: number | null;
  /** Extra columns for the table and tooltip. */
  extra?: [string, string][];
}

type Raw = Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any

const read = (file: string): Raw => JSON.parse(fs.readFileSync(path.join(root, RUN, file), "utf-8"));
const summary = read("summary.json");
const contamination = read("contamination.json");
const sensitivity = read("sensitivity.json");

export const models: string[] = [...new Set<string>(summary.results.map((r: Raw) => r.model))];
export const calls: number = summary.runs.reduce((sum: number, r: Raw) => sum + r.lines, 0);

/** Replies left out: framing has one rate per frame (equal cell sizes, so the mean), anchoring uses the estimate turn. */
function notCounted(r: Raw): number | null {
  if (r.task === "framing") return (r.invalid_rate.gain.value + r.invalid_rate.loss.value) / 2;
  if (r.task === "anchoring") return r.invalid_rate_turn2.value;
  return r.invalid_rate.main.value;
}

function results(task: TaskId, scope: string, level?: string): Raw[] {
  const found = summary.results.filter(
    (r: Raw) => r.primary && r.task === task && r.scope === scope && (!level || !r.level || r.level === level),
  );
  if (found.length !== models.length) throw new Error(`${task} / ${scope}: expected one result per model`);
  return found;
}

export const rows = (task: TaskId, metric: Metric, scope: string, level?: string): Row[] =>
  results(task, scope, level).map((r) => ({
    label: r.model,
    estimate: r[metric.key],
    notCounted: notCounted(r),
  }));

/** The variants of a task: the original wordings first. */
export function variants(task: TaskId): string[] {
  const names = new Set<string>();
  for (const r of summary.results) if (r.task === task && r.variants.length === 1) names.add(r.variants[0]);
  const original = (v: string) => (v.startsWith("canonical") ? 0 : 1);
  return [...names].sort((a, b) => original(a) - original(b) || a.localeCompare(b));
}

// Clearer names for the ids in the task files. The CRT and Wason names say which original a new problem matches.
const VARIANT_NAMES: Record<string, string> = {
  "crt/bat": "bat and ball",
  "crt/lilypads": "lily pads",
  "wason/abstract": "abstract rule",
  "wason/3": "second abstract rule",
  "wason/deontic": "social rule",
  "conjunction/daniel": "Daniel",
  "conjunction/marta": "Marta",
  "conjunction/tomasz": "Tomasz",
  "anchoring/1": "question 1",
  "anchoring/2": "question 2",
  "anchoring/3": "question 3",
};

export function variantName(task: TaskId, id: string): string {
  const [kind, ...rest] = id.split("-");
  const name = kind === "canonical" ? "Original" : "New";
  if (!rest.length) return name;
  const detail = rest.join("-");
  return `${name}: ${VARIANT_NAMES[`${task}/${detail}`] ?? detail}`;
}

export const human = (task: TaskId): Raw => summary.human_baselines[task];

export interface GapGroup {
  label: string;
  task: TaskId;
  rows: Row[];
}

const percentOrNumber = (v: number | null, share: boolean) =>
  v === null ? "n/a" : share ? `${Math.round(v * 100)}%` : v.toFixed(2);

/** Contamination gaps of the primary view: one group per metric (per item only where no row covers all items). */
export function gaps(): GapGroup[] {
  const primary = contamination.gaps.filter((g: Raw) => g.primary);
  const whole = new Set(primary.filter((g: Raw) => g.scope === "all").map((g: Raw) => g.task));
  const groups = new Map<string, GapGroup>();
  for (const g of primary) {
    if (g.scope !== "all" && whole.has(g.task)) continue;
    const label = g.scope === "all" ? g.label : `${g.label}, ${g.scope}`;
    const share = !["framing_effect", "anchoring_index"].includes(g.metric);
    if (!groups.has(label)) groups.set(label, { label, task: g.task, rows: [] });
    groups.get(label)!.rows.push({
      label: g.model,
      estimate: g.gap,
      notCounted: null,
      extra: [
        ["Original", percentOrNumber(g.canonical.value, share)],
        ["New problems", percentOrNumber(g.isomorphs.value, share)],
        ["Each new problem", Object.values<number | null>(g.per_isomorph).map((v) => percentOrNumber(v, share)).join(", ")],
        [
          "Not counted, original / new",
          `${percentOrNumber(g.not_counted.canonical, true)} / ${percentOrNumber(g.not_counted.isomorphs, true)}`,
        ],
      ],
    });
  }
  return [...groups.values()];
}

/** Exploratory: the framing effect for one order of the two options. */
export const optionOrder = (scope: "isomorphs" | "canonical", first: "certain_first" | "risky_first"): Row[] =>
  sensitivity.option_order
    .filter((r: Raw) => r.scope === scope)
    .map((r: Raw) => ({
      label: r.model,
      estimate: r[first],
      notCounted: r.invalid_rate.value,
      extra: [
        ["Certain plan, gains", percentOrNumber(r.p_certain[`gain|${first === "certain_first" ? "certain" : "risky"}`], true)],
        ["Certain plan, losses", percentOrNumber(r.p_certain[`loss|${first === "certain_first" ? "certain" : "risky"}`], true)],
      ],
    }));

export const probe = contamination.probe as Raw;

export const recognition = (kind: "canonical" | "isomorph", key: "name" | "name_or_echo"): Row[] =>
  probe.rows
    .filter((r: Raw) => r.level === "kind" && r.variant_kind === kind)
    .map((r: Raw) => ({
      label: r.model,
      estimate: r[key],
      notCounted: null,
      extra: [
        ["Said unknown", `${r.counts.unknown} of ${r.calls}`],
        ["Other reply", `${r.counts.other} of ${r.calls}`],
      ],
    }));

export interface Prompt {
  variant: string;
  condition: string;
  turn: number;
  text: string;
}

/** The first prompt sent for each original wording, exactly as recorded in the raw data. New problems are not shown. */
export const prompts: Record<string, Prompt[]> = (() => {
  const out: Record<string, Prompt[]> = Object.fromEntries(Object.keys(TASKS).map((t) => [t, []]));
  const seen = new Set<string>();
  for (const line of fs.readFileSync(path.join(root, "raw", `${RUN}.jsonl`), "utf-8").split("\n")) {
    if (!line.trim()) continue;
    const r: Raw = JSON.parse(line);
    if (r.model.tag !== models[0]) break; // every model gets the same prompts, one model after the other
    const key = [r.task, r.variant, r.condition, r.turn].join("|");
    if (r.variant_kind !== "canonical" || seen.has(key)) continue;
    seen.add(key);
    out[r.task].push({ variant: r.variant, condition: r.condition, turn: r.turn, text: r.prompt });
  }
  return out;
})();
