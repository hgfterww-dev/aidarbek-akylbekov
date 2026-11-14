"use client";

import { t } from "@/lib/i18n";
import { useState } from "react";

const C1 = "#4338ca";
const C2 = "#059669";

export function DailyChart({
  points,
  unit,
  range,
}: {
  points: { date: string; created: number; completed: number }[];
  unit: string;
  range: string;
}) {
  const [hover, setHover] = useState<number | null>(null);
  const max = Math.max(1, ...points.flatMap((p) => [p.created, p.completed]));
  const w = 640;
  const h = 200;
  const pad = 28;
  const step = (w - pad) / points.length;
  const bw = Math.max(3, step / 2 - 3);
  const y = (v: number) => h - pad - (v / max) * (h - pad * 1.5);
  const hp = hover !== null ? points[hover] : null;
  return (
    <figure>
      <figcaption className="mb-2 flex flex-wrap items-center gap-4 text-xs text-slate-600">
        <span>
          {t("Daily new and completed requests,")} {range} ({unit})
        </span>
        <span className="flex items-center gap-1">
          <span className="inline-block h-3 w-3" style={{ background: C1 }} /> {t("New")}
        </span>
        <span className="flex items-center gap-1">
          <span className="inline-block h-3 w-3 bg-[repeating-linear-gradient(45deg,#059669_0,#059669_2px,#a7f3d0_2px,#a7f3d0_4px)]" /> {t("Completed")}
        </span>
      </figcaption>
      <div className="relative overflow-x-auto">
        <svg viewBox={`0 0 ${w} ${h}`} className="h-52 w-full min-w-[480px]" role="img" aria-label={t("Bar chart: daily new and completed requests, {range}", { range })}>
          <defs>
            <pattern id="hatch" width="4" height="4" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
              <rect width="4" height="4" fill="#a7f3d0" />
              <rect width="2" height="4" fill={C2} />
            </pattern>
          </defs>
          {[0, 0.5, 1].map((f) => (
            <g key={f}>
              <line x1={pad} x2={w} y1={y(max * f)} y2={y(max * f)} stroke="#e2e8f0" />
              <text x={0} y={y(max * f) + 4} fontSize="10" fill="#64748b">
                {Math.round(max * f)}
              </text>
            </g>
          ))}
          {points.map((p, i) => {
            const x = pad + i * step + 2;
            return (
              <g
                key={p.date}
                onMouseEnter={() => setHover(i)}
                onMouseLeave={() => setHover(null)}
                onFocus={() => setHover(i)}
                onBlur={() => setHover(null)}
                tabIndex={0}
                aria-label={`${p.date}: ${p.created} new, ${p.completed} completed requests`}
              >
                <rect x={x} y={pad / 2} width={step - 2} height={h - pad * 1.5} fill={hover === i ? "#f1f5f9" : "transparent"} />
                <rect x={x} y={y(p.created)} width={bw} height={h - pad - y(p.created)} fill={C1} />
                <rect x={x + bw + 2} y={y(p.completed)} width={bw} height={h - pad - y(p.completed)} fill="url(#hatch)" />
                {i % 2 === 0 && (
                  <text x={x} y={h - 8} fontSize="9" fill="#64748b">
                    {p.date.slice(5)}
                  </text>
                )}
              </g>
            );
          })}
        </svg>
        {hp && (
          <div role="tooltip" className="pointer-events-none absolute right-2 top-2 rounded border border-slate-200 bg-white p-2 text-xs shadow">
            <p className="font-semibold">{hp.date}</p>
            <p>{t("New:")} {hp.created} {t("requests")}</p>
            <p>{t("Completed:")} {hp.completed} {t("requests")}</p>
          </div>
        )}
      </div>
      <details className="mt-2 text-xs">
        <summary className="cursor-pointer text-slate-600">{t("Show data table")}</summary>
        <table className="mt-2 w-full text-left">
          <thead>
            <tr>
              <th>{t("Date")}</th>
              <th>{t("New")}</th>
              <th>{t("Completed")}</th>
            </tr>
          </thead>
          <tbody>
            {points.map((p) => (
              <tr key={p.date}>
                <td>{p.date}</td>
                <td>{p.created}</td>
                <td>{p.completed}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </figure>
  );
}

export function HBarChart({ slices, title }: { slices: { key: string; label: string; count: number }[]; title: string }) {
  const max = Math.max(1, ...slices.map((s) => s.count));
  const total = slices.reduce((a, s) => a + s.count, 0);
  return (
    <figure>
      <figcaption className="mb-2 text-xs text-slate-600">{title}</figcaption>
      <ul className="space-y-2">
        {slices.map((s) => (
          <li key={s.key} className="text-sm" title={`${s.label}: ${s.count} requests (${total ? Math.round((s.count / total) * 100) : 0}% of ${total})`}>
            <div className="flex justify-between">
              <span>{s.label}</span>
              <span className="tabular-nums text-slate-600">
                {s.count} {t("req ·")} {total ? Math.round((s.count / total) * 100) : 0}%
              </span>
            </div>
            <div className="h-3 rounded bg-slate-100" aria-hidden>
              <div className="h-3 rounded" style={{ width: `${(s.count / max) * 100}%`, background: C1 }} />
            </div>
          </li>
        ))}
      </ul>
    </figure>
  );
}
