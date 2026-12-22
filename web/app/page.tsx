import Link from "next/link";
import { DotChart } from "@/components/DotChart";
import { calls, human, models, rows } from "@/lib/data";
import { TASK_IDS, TASKS, slug, type TaskId } from "@/lib/tasks";

function humanValue(task: TaskId, which: "value" | "deontic" | "abstract" | null): number | null {
  if (which === null) return null;
  return which === "value" ? human(task).value : human(task).by_item[which].value;
}

export default function Overview() {
  return (
    <>
      <h1>Do LLMs think like humans?</h1>
      <p className="mt-3 max-w-2xl">
        Six classic experiments on human reasoning, given to {models.length} small open language models running on a
        home PC. Some human patterns appear in some of the models, but no model shows them all.
      </p>
      <p className="mt-3 max-w-2xl text-sm text-muted">
        {calls.toLocaleString("en-US")} replies, 100 trials per model, problem and condition. Dots are results,
        lines are 95% intervals over repeated trials, and the dashed line is the original human result. The intervals do
        not cover the choice of problems, and human studies differ in procedure, so compare patterns rather than decimals.
      </p>
      <div className="mt-8 grid items-start gap-6 md:grid-cols-2">
        {TASK_IDS.map((id) => {
          const task = TASKS[id];
          return (
            <section key={id} className="rounded-lg border border-line bg-surface p-5">
              <h2>
                <Link href={`/tasks/${slug(id)}/`}>{task.title}</Link>
              </h2>
              <p className="mt-1 text-sm">{task.question}</p>
              <div className="mt-4 space-y-5">
                {task.overview.map(({ metric, scope, title, human: which }) => (
                  <DotChart
                    key={scope}
                    title={title ? `${metric.name}: ${title.toLowerCase()}` : metric.name}
                    rows={rows(id, metric, scope)}
                    format={metric.format}
                    domain={metric.domain}
                    human={humanValue(id, which)}
                  />
                ))}
              </div>
              <p className="mt-3 text-xs text-muted">
                {task.overview[0].metric.meaning} {task.scopeNote}
              </p>
            </section>
          );
        })}
      </div>
    </>
  );
}
