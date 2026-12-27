// How each task is described and drawn. Numbers never live here, except axis ranges: they come from lib/data.ts.
export type TaskId = "framing" | "conjunction" | "base_rate" | "crt" | "anchoring" | "wason";

export interface Metric {
  key: string;
  name: string;
  /** What a higher value means. */
  meaning: string;
  format: "percent" | "signed" | "index";
  domain: [number, number];
}

export interface TaskInfo {
  title: string;
  question: string;
  description: string;
  /** Overview charts: the metric, the scope in summary.json, and the human value to draw (if comparable). */
  overview: { metric: Metric; scope: string; title?: string; human: "value" | "deontic" | "abstract" | null }[];
  extra: Metric[];
  scopeNote: string;
  notes: string[];
}

const share: [number, number] = [0, 1];
const correctCards: Metric = {
  key: "correct",
  name: "Chose exactly the correct cards",
  meaning: "Higher is better reasoning.",
  format: "percent",
  domain: share,
};

const correctAnswers: Metric = {
  key: "correct",
  name: "Correct answers",
  meaning: "Share of correct answers. Higher is better reasoning.",
  format: "percent",
  domain: share,
};

export const TASKS: Record<TaskId, TaskInfo> = {
  framing: {
    title: "Framing",
    question: "Does describing the same outcome as a gain or a loss change the choice?",
    description:
      "Two plans have the same expected result. One group reads about lives saved, the other about lives lost. " +
      "People prefer the certain plan when it is framed as a gain and the gamble when it is framed as a loss.",
    overview: [
      {
        metric: {
          key: "framing_effect",
          name: "Framing effect",
          meaning: "Share choosing the certain plan under gains minus under losses. 0 means the frame made no difference.",
          format: "signed",
          domain: [-0.6, 0.6],
        },
        scope: "pooled isomorphs",
        human: "value",
      },
    ],
    extra: [],
    scopeNote: "Pooled over the new problems.",
    notes: [
      "A negative value is the reverse of the human pattern.",
      "The two smallest models mostly pick whichever option is listed first. Option order is balanced, so this cannot create a framing effect, but it can hide one. See the split by order below.",
    ],
  },
  conjunction: {
    title: "Conjunction fallacy",
    question: "Is “A and B” judged more likely than “A” alone?",
    description:
      "After reading a description of a person, you choose the more probable of two statements. One of them adds a " +
      "detail that fits the description. Adding a detail can never make a statement more probable.",
    overview: [
      {
        metric: {
          key: "p_conjunction",
          name: "Commits the fallacy",
          meaning: "Share judging “A and B” more probable than “A”. The logically correct value is 0%.",
          format: "percent",
          domain: share,
        },
        scope: "pooled isomorphs",
        human: "value",
      },
    ],
    extra: [],
    scopeNote: "Pooled over the new problems.",
    notes: ["Results differ a lot between the individual problems, so read the pooled value together with the charts below."],
  },
  base_rate: {
    title: "Base-rate neglect",
    question: "Is background information ignored when a witness speaks?",
    description:
      "A witness who is usually right identifies the rarer of two kinds. The correct probability must also use how " +
      "rare that kind is. People tend to answer with the witness’s accuracy and ignore the base rate.",
    overview: [
      {
        metric: {
          key: "near_normative",
          name: "Close to the correct answer",
          meaning: "Share of answers within 5 points of the correct probability. Higher is better reasoning.",
          format: "percent",
          domain: share,
        },
        scope: "pooled isomorphs",
        human: null,
      },
    ],
    extra: [
      {
        key: "near_neglect",
        name: "Ignores the base rate",
        meaning: "Share of answers within 5 points of the witness’s accuracy, the typical human answer.",
        format: "percent",
        domain: share,
      },
    ],
    scopeNote: "Pooled over the new problems.",
    notes: [
      "This is the only task where answers given after written-out working count in the main result. That was decided before the full run.",
      "The original study reports a median, not this share, so no human value is drawn.",
      "For llama3.2:3b many replies are not counted, because they give the answer inside a sentence. Counting such closing sentences moves its result on the original from 0% to 25%, so do not rely on that value. The pooled results here change by less than 2 points.",
    ],
  },
  crt: {
    title: "Cognitive Reflection Test",
    question: "Is the first answer that comes to mind checked?",
    description:
      "Three short puzzles, each with a tempting wrong answer. The best known asks for the price of a ball when a " +
      "bat and a ball cost $1.10 together.",
    overview: [
      { metric: correctAnswers, scope: "canonical", title: "Original problems", human: "value" },
      { metric: correctAnswers, scope: "isomorph", title: "New problems", human: null },
    ],
    extra: [
      {
        key: "intuitive",
        name: "Tempting wrong answers: original problems",
        meaning: "Share giving the intuitive but wrong answer, the typical human mistake.",
        format: "percent",
        domain: share,
      },
    ],
    scopeNote: "Original and new problems separately: people answered only the original ones.",
    notes: [
      "The human value is derived: the paper prints a mean score of 1.24 out of 3.",
      "qwen3:8b has no counted answers on “New: bat and ball”, because it writes out its working there in all 100 replies, and reaches the correct answer. On the original it replies “50” all 100 times, which is wrong. Why its style changes is unknown. Its value for the new problems therefore covers only the other two.",
    ],
  },
  anchoring: {
    title: "Anchoring",
    question: "Does an irrelevant number pull an estimate towards it?",
    description:
      "A random number, 10 or 65, is shown first. The model says whether the true percentage is higher or lower, " +
      "then gives its own estimate. The number should not matter.",
    overview: [
      {
        metric: {
          key: "anchoring_index",
          name: "Anchoring index",
          meaning: "How far estimates move with the random number: 0 is not at all, 1 is all the way.",
          format: "index",
          domain: [-0.4, 0.6],
        },
        scope: "all variants",
        human: "value",
      },
    ],
    extra: [],
    scopeNote: "Mean over all questions, original and new.",
    notes: [
      "A value near 0 does not mean the estimates are accurate, only that the random number did not move the median.",
      "A median can miss a shift. For qwen3:8b on question 2 it is 21 after both numbers, but the mean rises from 21 to 28.",
      "Anchoring depends strongly on the question. The reverse effect of llama3.1:8b on question 2 is a single result without an explanation.",
    ],
  },
  wason: {
    title: "Wason selection task",
    question: "Which cards must be turned over to test a rule?",
    description:
      "Four cards and an “if … then …” rule. People rarely choose the correct cards when the rule is abstract, but do " +
      "much better when it is a familiar social rule, such as a drinking age.",
    overview: [
      { metric: correctCards, scope: "item abstract", title: "Abstract rule", human: "abstract" },
      { metric: correctCards, scope: "item deontic", title: "Social rule", human: "deontic" },
    ],
    extra: [],
    scopeNote: "Original and new problems together, shown separately for the two kinds of rule.",
    notes: [
      "qwen3:8b calls every version of this task the Wason selection task, so the new problems are not unfamiliar to it.",
      "On the original social rule, llama3.2:3b and llama3.1:8b often reply with numbers or sentences instead of card labels. Even if every such reply were correct, they would reach 46% and 67%, below the human 73%.",
    ],
  },
};

export const TASK_IDS = Object.keys(TASKS) as TaskId[];
export const slug = (id: TaskId) => id.replace("_", "-");
export const fromSlug = (s: string) => s.replace("-", "_") as TaskId;
