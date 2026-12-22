import type { Metadata } from "next";
import { DotChart } from "@/components/DotChart";
import { REPO, RUN, human, optionOrder, prompts, rows, variantName, variants } from "@/lib/data";
import { TASK_IDS, TASKS, fromSlug, slug, type TaskId } from "@/lib/tasks";

type Props = { params: Promise<{ task: string }> };

export const dynamicParams = false;
export const generateStaticParams = () => TASK_IDS.map((id) => ({ task: slug(id) }));

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: TASKS[fromSlug((await params).task)].title };
}

/** The human value that applies to one variant, if the paper reports one. */
function humanFor(id: TaskId, variant: string): number | null {
  if (id === "wason") return human(id).by_item[variant.includes("deontic") ? "deontic" : "abstract"].value;
  return id === "crt" || id === "base_rate" ? null : human(id).value;
}

export default async function TaskPage({ params }: Props) {
  const id = fromSlug((await params).task);
  const task = TASKS[id];
  const main = task.overview[0].metric;
  const source = human(id);
  return (
    <>
      <h1>{task.title}</h1>
      <p className="mt-2 text-lg">{task.question}</p>
      <p className="mt-3 max-w-2xl">{task.description}</p>

      <section className="mt-8">
        <h2>Results</h2>
        <p className="mt-1 max-w-2xl text-sm text-muted">{task.scopeNote}</p>
        <div className="mt-4 grid gap-6 md:grid-cols-2">
          {task.overview.map(({ metric, scope, title, human: which }) => (
            <div key={scope} className="rounded-lg border border-line bg-surface p-5">
              <DotChart
                title={title ? `${metric.name}: ${title.toLowerCase()}` : metric.name}
                rows={rows(id, metric, scope)}
                format={metric.format}
                domain={metric.domain}
                human={which === null ? null : which === "value" ? source.value : source.by_item[which].value}
              />
              <p className="mt-3 text-xs text-muted">{metric.meaning}</p>
            </div>
          ))}
          {task.extra.map((metric) => (
            <div key={metric.key} className="rounded-lg border border-line bg-surface p-5">
              <DotChart
                title={metric.name}
                rows={rows(id, metric, task.overview[0].scope)}
                format={metric.format}
                domain={metric.domain}
              />
              <p className="mt-3 text-xs text-muted">{metric.meaning}</p>
            </div>
          ))}
        </div>
        <ul className="mt-4 max-w-2xl list-disc space-y-1 pl-5 text-sm">
          {task.notes.map((note) => <li key={note}>{note}</li>)}
        </ul>
      </section>

      <section className="mt-10">
        <h2>Each problem: {main.name.toLowerCase()}</h2>
        <p className="mt-1 max-w-2xl text-sm text-muted">
          “Original” is the published wording. “New” problems have the same structure with a new story and were written
          for this project. Their text is in the <a href={`${REPO}/blob/main/tasks/${id}.yaml`}>task file</a>.
        </p>
        <div className="mt-4 grid gap-6 md:grid-cols-2">
          {variants(id).map((variant) => (
            <div key={variant} className="rounded-lg border border-line bg-surface p-5">
              <DotChart
                title={variantName(id, variant)}
                rows={rows(id, main, variant, "variant")}
                format={main.format}
                domain={main.domain}
                human={humanFor(id, variant)}
              />
            </div>
          ))}
        </div>
      </section>

      {id === "framing" && (
        <section className="mt-10">
          <h2>Does the order of the options matter?</h2>
          <p className="mt-1 max-w-2xl text-sm text-muted">
            Exploratory: this split was decided after the results were seen. The main result averages over both orders,
            which are balanced.
          </p>
          <div className="mt-4 grid gap-6 md:grid-cols-2">
            {(
              [
                ["New problems, certain plan listed first", "isomorphs", "certain_first"],
                ["New problems, risky plan listed first", "isomorphs", "risky_first"],
                ["Original, certain plan listed first", "canonical", "certain_first"],
                ["Original, risky plan listed first", "canonical", "risky_first"],
              ] as const
            ).map(([title, scope, first]) => (
              <div key={title} className="rounded-lg border border-line bg-surface p-5">
                <DotChart title={title} rows={optionOrder(scope, first)} format="signed" domain={[-1, 1]} />
              </div>
            ))}
          </div>
          <p className="mt-4 max-w-2xl text-sm">
            For llama3.1:8b and qwen3:8b the effect depends on the order, on new and original problems alike. For
            gemma3:4b it does so on the original only. An average near 0 can hide two opposite effects, as for
            llama3.1:8b on the new problems.
          </p>
        </section>
      )}

      <section className="mt-10">
        <h2>What the models read</h2>
        <p className="mt-1 max-w-2xl text-sm text-muted">
          The original wording, exactly as sent. The order of options or cards changes from trial to trial.
        </p>
        <div className="mt-4 grid gap-4 md:grid-cols-2">
          {prompts[id].map((p) => (
            <article key={[p.variant, p.condition, p.turn].join()} className="rounded-lg border border-line bg-surface p-5">
              <h3>
                {variantName(id, p.variant)}
                {p.condition !== "main" && `, ${p.condition} condition`}
                {id === "anchoring" && `, message ${p.turn}`}
              </h3>
              <p className="mt-2 whitespace-pre-wrap text-sm">{p.text}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="mt-10">
        <h2>Human result</h2>
        <p className="mt-1 max-w-2xl text-sm">{source.citation}</p>
        {source.note && <p className="mt-1 max-w-2xl text-sm text-muted">Note: {source.note}.</p>}
        <p className="mt-3 text-sm">
          <a href={`${REPO}/blob/main/results/${RUN}/sensitivity.md`}>Sensitivity checks for all tasks</a>
        </p>
      </section>
    </>
  );
}
