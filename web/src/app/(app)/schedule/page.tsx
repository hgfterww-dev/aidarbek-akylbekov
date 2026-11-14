"use client";

import { t } from "@/lib/i18n";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";
import { TechnicianSelect, useTechnicians } from "@/components/filters";
import { Button, Card, cx, Empty, ErrorBanner, Field, inputCls, Spinner, StatusBadge } from "@/components/ui";
import { api, qs } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { localDate, timeOnly, zonedToIso } from "@/lib/format";
import type { ScheduleItem } from "@/lib/types";

function addDays(d: string, n: number): string {
  const x = new Date(`${d}T12:00:00Z`);
  x.setUTCDate(x.getUTCDate() + n);
  return x.toISOString().slice(0, 10);
}

export default function SchedulePage() {
  const { tz, isStaff } = useAuth();
  const [day, setDay] = useState(localDate(new Date(), tz));
  const [view, setView] = useState<"day" | "week">("week");
  const [tech, setTech] = useState("");
  const techs = useTechnicians(isStaff);
  const days = view === "day" ? [day] : Array.from({ length: 7 }, (_, i) => addDays(day, i));
  const from = zonedToIso(`${days[0]}T00:00`, tz);
  const to = zonedToIso(`${addDays(days[days.length - 1], 1)}T00:00`, tz);
  const q = useQuery({
    queryKey: ["schedule", from, to, tech],
    queryFn: () => api<ScheduleItem[]>(`/schedule${qs({ from, to, technician_id: tech })}`),
  });
  const people = isStaff
    ? (techs.data ?? []).filter((x) => !tech || x.technician_id === tech).map((x) => ({ id: x.technician_id, name: x.name }))
    : Array.from(new Map((q.data ?? []).map((i) => [i.technician_id, { id: i.technician_id, name: i.technician_name }])).values());

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">{t("Schedule")}</h1>
      <Card>
        <div className="flex flex-wrap items-end gap-3">
          <Field label={t("Start date")}>{(p) => <input {...p} type="date" className={inputCls} value={day} onChange={(e) => e.target.value && setDay(e.target.value)} />}</Field>
          <div className="flex gap-1" role="group" aria-label={t("View")}>
            <Button variant={view === "day" ? "primary" : "secondary"} aria-pressed={view === "day"} onClick={() => setView("day")}>
              {t("Day")}
            </Button>
            <Button variant={view === "week" ? "primary" : "secondary"} aria-pressed={view === "week"} onClick={() => setView("week")}>
              {t("Week")}
            </Button>
          </div>
          <Button variant="secondary" onClick={() => setDay(addDays(day, view === "day" ? -1 : -7))}>
            {t("← Earlier")}
          </Button>
          <Button variant="secondary" onClick={() => setDay(addDays(day, view === "day" ? 1 : 7))}>
            {t("Later →")}
          </Button>
          {isStaff && <Field label={t("Technician")}>{(p) => <TechnicianSelect id={p.id} value={tech} onChange={setTech} />}</Field>}
        </div>
      </Card>
      <ErrorBanner error={q.error} onRetry={() => q.refetch()} />
      {!q.data ? (
        <Spinner />
      ) : people.length === 0 ? (
        <Empty>{t("No assignments in this period.")}</Empty>
      ) : (
        <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
          <table className="w-full min-w-[720px] border-collapse text-sm">
            <caption className="sr-only">{t("Assignments per technician and day (")}{tz})</caption>
            <thead>
              <tr>
                <th scope="col" className="w-40 border-b border-slate-200 p-2 text-left">
                  {t("Technician")}
                </th>
                {days.map((d) => (
                  <th key={d} scope="col" className="border-b border-l border-slate-200 p-2 text-left">
                    {new Intl.DateTimeFormat("en-GB", { weekday: "short", day: "2-digit", month: "short", timeZone: "UTC" }).format(new Date(`${d}T12:00:00Z`))}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {people.map((p) => (
                <tr key={p.id} className="align-top">
                  <th scope="row" className="border-b border-slate-100 p-2 text-left font-medium">
                    {p.name}
                  </th>
                  {days.map((d) => {
                    const items = (q.data ?? []).filter((i) => i.technician_id === p.id && localDate(new Date(i.start_at), tz) === d);
                    return (
                      <td key={d} className="border-b border-l border-slate-100 p-1">
                        <ul className="space-y-1">
                          {items.map((i) => (
                            <li key={i.assignment_id}>
                              <Link
                                href={`/requests/${i.request_id}`}
                                className={cx(
                                  "block rounded border p-1 text-xs hover:bg-slate-50",
                                  i.conflict ? "border-red-500 bg-red-50" : i.status === "COMPLETED" ? "border-slate-200 opacity-70" : "border-indigo-200 bg-indigo-50",
                                )}
                              >
                                <span className="font-medium">
                                  {timeOnly(i.start_at, tz)}–{timeOnly(i.end_at, tz)}
                                </span>{" "}
                                #{i.request_number} {i.title}
                                <span className="mt-0.5 block">
                                  <StatusBadge status={i.request_status} /> {i.conflict && <strong className="text-red-700">{t("⚠ Conflict")}</strong>}
                                </span>
                              </Link>
                            </li>
                          ))}
                        </ul>
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
