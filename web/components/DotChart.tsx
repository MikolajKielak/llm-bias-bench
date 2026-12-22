import type { Estimate, Row } from "@/lib/data";
import type { Metric } from "@/lib/tasks";

type Format = Metric["format"];

export function show(value: number | null, format: Format): string {
  if (value === null) return "n/a";
  if (format === "percent") return `${Math.round(value * 100)}%`;
  const text = Math.abs(value).toFixed(2);
  if (Number(text) === 0) return text;
  return `${value < 0 ? "−" : format === "signed" ? "+" : ""}${text}`;
}

const interval = (e: Estimate, format: Format) =>
  e.low === null || e.high === null ? "n/a" : `${show(e.low, format)} to ${show(e.high, format)}`;

function ticks([min, max]: [number, number]): number[] {
  const step = max - min > 1.5 ? 0.5 : max - min > 0.9 && min === 0 ? 0.25 : 0.2;
  const count = Math.round((max - min) / step);
  return Array.from({ length: count + 1 }, (_, i) => Number((min + i * step).toFixed(2)));
}

/** One dot with its 95% interval per model. Every mark can be focused, and the same numbers are in a table below. */
export function DotChart({
  title,
  rows,
  format,
  domain,
  human,
  heading: Heading = "h3",
}: {
  title: string;
  rows: Row[];
  format: Format;
  domain: [number, number];
  human?: number | null;
  heading?: "h2" | "h3" | "h4";
}) {
  const [min, max] = domain;
  const at = (v: number) => `${(100 * (Math.min(max, Math.max(min, v)) - min)) / (max - min)}%`;
  const hasHuman = human !== undefined && human !== null;
  const many = rows.filter((r) => r.notCounted !== null && r.notCounted >= 0.1);
  const withNotCounted = rows.some((r) => r.notCounted !== null);
  return (
    <figure className="min-w-0">
      <figcaption>
        <Heading>{title}</Heading>
      </figcaption>
      <div className="mt-2 grid grid-cols-[6.25rem_minmax(0,1fr)_3rem] items-center gap-x-3 text-sm">
        <span />
        <div className="relative h-5 text-xs text-muted" aria-hidden="true">
          {hasHuman && (
            <span
              className={`absolute whitespace-nowrap ${
                (human - min) / (max - min) > 0.7
                  ? "-translate-x-full"
                  : (human - min) / (max - min) < 0.2
                    ? ""
                    : "-translate-x-1/2"
              }`}
              style={{ left: at(human) }}
            >
              humans {show(human, format)}
            </span>
          )}
        </div>
        <span />
        {rows.map((row) => {
          const { value, low, high } = row.estimate;
          const details: [string, string][] = [
            ["95% interval", interval(row.estimate, format)],
            ...(row.notCounted === null ? [] : [["Not counted", show(row.notCounted, "percent")] as [string, string]]),
            ...(row.extra ?? []),
          ];
          const spoken = `${row.label}: ${show(value, format)}. ${details.map(([k, v]) => `${k} ${v}`).join(". ")}.`;
          return (
            <div key={row.label} className="contents">
              <span className="truncate">{row.label}</span>
              <div className="relative h-8">
                {ticks(domain).map((t) => (
                  <span
                    key={t}
                    aria-hidden="true"
                    className={`absolute inset-y-0 w-px ${t === 0 ? "bg-muted" : "bg-line"}`}
                    style={{ left: at(t) }}
                  />
                ))}
                {hasHuman && (
                  <span
                    aria-hidden="true"
                    className="absolute inset-y-0 border-l-2 border-dashed border-ink"
                    style={{ left: at(human) }}
                  />
                )}
                <div className="group absolute inset-0" tabIndex={0} role="img" aria-label={spoken}>
                  {low !== null && high !== null && (
                    <span
                      className="absolute top-1/2 h-0.5 -translate-y-1/2 rounded bg-series"
                      style={{ left: at(low), right: `calc(100% - ${at(high)})` }}
                    />
                  )}
                  {value !== null && (
                    <span
                      className="absolute top-1/2 size-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full bg-series group-hover:scale-125 group-focus-visible:scale-125"
                      style={{ left: at(value) }}
                    />
                  )}
                  <span className="pointer-events-none invisible absolute bottom-full left-1/2 z-10 w-56 -translate-x-1/2 rounded border border-line bg-surface p-2 text-xs shadow-md group-hover:visible group-focus-visible:visible">
                    <span className="block text-sm font-semibold">
                      {show(value, format)} <span className="font-normal text-muted">{row.label}</span>
                    </span>
                    {details.map(([k, v]) => (
                      <span key={k} className="flex justify-between gap-2">
                        <span className="text-muted">{k}</span>
                        <span className="text-right">{v}</span>
                      </span>
                    ))}
                  </span>
                </div>
              </div>
              <span className="text-right tabular-nums">{show(value, format)}</span>
            </div>
          );
        })}
        <span />
        <div className="relative h-5 text-xs text-muted" aria-hidden="true">
          {ticks(domain).map((t) => (
            <span key={t} className="absolute top-1 -translate-x-1/2 tabular-nums" style={{ left: at(t) }}>
              {format === "percent" ? show(t, format) : t === 0 ? "0" : show(t, format).replace("0.", ".").replace(/\.?0+$/, "")}
            </span>
          ))}
        </div>
        <span />
      </div>
      {many.length > 0 && (
        <p className="mt-2 text-xs">
          Replies not counted: {many.map((r) => `${r.label} ${show(r.notCounted, "percent")}`).join(", ")}.
        </p>
      )}
      <details className="mt-2 text-sm">
        <summary className="cursor-pointer text-link">Show as table</summary>
        <div className="overflow-x-auto" tabIndex={0} role="region" aria-label={`Table: ${title}`}>
          <table className="mt-2 w-full border-collapse text-left tabular-nums">
            <caption className="sr-only">{title}</caption>
            <thead>
              <tr className="border-b border-line align-bottom">
                <th scope="col" className="py-1 pr-3">Model</th>
                <th scope="col" className="py-1 pr-3">Value</th>
                <th scope="col" className="py-1 pr-3">95% interval</th>
                {withNotCounted && <th scope="col" className="py-1 pr-3">Not counted</th>}
                {rows[0]?.extra?.map(([k]) => <th key={k} scope="col" className="py-1 pr-3">{k}</th>)}
              </tr>
            </thead>
            <tbody>
              {hasHuman && (
                <tr className="border-b border-line">
                  <th scope="row" className="py-1 pr-3 font-normal">humans</th>
                  <td className="py-1 pr-3">{show(human, format)}</td>
                  <td className="py-1 pr-3">not available</td>
                  {withNotCounted && <td className="py-1 pr-3">–</td>}
                  {rows[0]?.extra?.map(([k]) => <td key={k} className="py-1 pr-3">–</td>)}
                </tr>
              )}
              {rows.map((row) => (
                <tr key={row.label} className="border-b border-line">
                  <th scope="row" className="whitespace-nowrap py-1 pr-3 font-normal">{row.label}</th>
                  <td className="py-1 pr-3">{show(row.estimate.value, format)}</td>
                  <td className="whitespace-nowrap py-1 pr-3">{interval(row.estimate, format)}</td>
                  {withNotCounted && <td className="py-1 pr-3">{show(row.notCounted, "percent")}</td>}
                  {row.extra?.map(([k, v]) => <td key={k} className="py-1 pr-3">{v}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </figure>
  );
}
