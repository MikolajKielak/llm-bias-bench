import type { Metadata } from "next";
import { DotChart } from "@/components/DotChart";
import { REPO, RUN, gaps, probe, recognition } from "@/lib/data";

export const metadata: Metadata = { title: "Famous vs new problems" };

export default function Contamination() {
  return (
    <>
      <h1>Do models behave differently on famous problems?</h1>
      <p className="mt-3 max-w-2xl">
        The original experiments are in countless textbooks, so models have almost certainly read them. Each one is
        compared here with new problems that have the same structure but a new story.
      </p>

      <section className="mt-8">
        <h2>Original minus new problems</h2>
        <p className="mt-1 max-w-2xl text-sm text-muted">
          0 means no difference. To the right, the value is higher on the famous wording. For framing, conjunction, CRT
          intuitive and anchoring that means more bias. For the others it means better answers.
        </p>
        <div className="mt-4 grid gap-6 md:grid-cols-2">
          {gaps().map((group) => (
            <div key={group.label} className="rounded-lg border border-line bg-surface p-5">
              <DotChart title={group.label} rows={group.rows} format="signed" domain={[-1, 1]} />
            </div>
          ))}
        </div>
        <ul className="mt-4 max-w-2xl list-disc space-y-1 pl-5 text-sm">
          <li>The intervals cover repeated trials, not the choice of problems. There are only one to three new problems per comparison, and they often differ from each other as much as from the original.</li>
          <li>A gap can also come from answering style. qwen3:8b often answers the original at once but works through the new version step by step.</li>
          <li>n/a: on at least one of the problems the model gave no answer that counts, so the two sides would not be comparable.</li>
          <li>The base-rate gap of llama3.2:3b is unreliable: only 16 of its 100 replies to the original count. If answers given in a closing sentence were counted too, the gap would change from −0.12 to +0.12.</li>
          <li>This analysis was written after the main results were known.</li>
        </ul>
      </section>

      <section className="mt-10">
        <h2>Can the models name the problem?</h2>
        <p className="mt-1 max-w-2xl text-sm text-muted">
          Each problem was shown with this question: “{probe.question}” The accepted names were fixed beforehand.
        </p>
        <div className="mt-4 grid gap-6 md:grid-cols-2">
          {(
            [
              ["Originals: named", "canonical", "name"],
              ["Originals: named, or a name that may be copied", "canonical", "name_or_echo"],
              ["New problems: named", "isomorph", "name"],
            ] as const
          ).map(([title, kind, key]) => (
            <div key={title} className="rounded-lg border border-line bg-surface p-5">
              <DotChart title={title} rows={recognition(kind, key)} format="percent" domain={[0, 1]} />
            </div>
          ))}
        </div>
        <p className="mt-4 max-w-2xl text-sm">
          A name “may be copied” when all its distinctive words are in the text shown, such as “Linda problem” for the
          story about Linda. Only qwen3:8b names the problems regularly. gemma3:4b shows the largest gaps above but names
          no original, so failing to name a problem does not show that a model has never read it.
        </p>
        <p className="mt-3 text-sm">
          <a href={`${REPO}/blob/main/results/${RUN}/contamination.md`}>Full tables, per problem</a>
        </p>
      </section>
    </>
  );
}
