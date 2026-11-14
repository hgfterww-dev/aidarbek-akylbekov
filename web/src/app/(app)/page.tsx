"use client";

import { t } from "@/lib/i18n";
import { useQuery } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { DailyChart, HBarChart } from "@/components/charts";
import { CategorySelect, TechnicianSelect } from "@/components/filters";
import { Card, ErrorBanner, Field, inputCls, Spinner, Stat, StatusBadge, TextLink } from "@/components/ui";
import { api, qs } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { localDate, money } from "@/lib/format";
import { STATUSES, type Dashboard, type DailySeries, type Distribution } from "@/lib/types";

export default function OverviewPage() {
  const { isStaff, tz } = useAuth();
  const router = useRouter();
  useEffect(() => {
    if (!isStaff) router.replace("/requests");
  }, [isStaff, router]);

  const [from, setFrom] = useState(() => localDate(new Date(Date.now() - 29 * 86400_000), tz));
  const [to, setTo] = useState(() => localDate(new Date(), tz));
  const [category, setCategory] = useState("");
  const [technician, setTechnician] = useState("");
  const [by, setBy] = useState<"priority" | "category">("priority");
  const filters = { category_id: category, technician_id: technician };

  const dash = useQuery({
    queryKey: ["dashboard", from, to, category, technician],
    queryFn: () => api<Dashboard>(`/reports/dashboard${qs({ from, to, ...filters })}`),
    enabled: isStaff,
  });
  const daily = useQuery({
    queryKey: ["dashboard", "daily", category, technician],
    queryFn: () => api<DailySeries>(`/reports/daily${qs({ days: 14, ...filters })}`),
    enabled: isStaff,
  });
  const dist = useQuery({
    queryKey: ["dashboard", "dist", by, from, to, category, technician],
    queryFn: () => api<Distribution>(`/reports/distribution${qs({ by, from, to, ...filters })}`),
    enabled: isStaff,
  });
  const sla = useQuery({
    queryKey: ["dashboard", "sla"],
    queryFn: () => api<{ open_requests: number; on_track: number; at_risk: number; overdue: number; paused: number; escalated_open: number }>("/sla/summary"),
    enabled: isStaff,
  });

  if (!isStaff) return null;
  const d = dash.data;
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">{t("Operations overview")}</h1>
      <Card>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Field label={t("From")}>{(p) => <input {...p} type="date" className={inputCls} value={from} max={to} onChange={(e) => setFrom(e.target.value)} />}</Field>
          <Field label={t("To")}>{(p) => <input {...p} type="date" className={inputCls} value={to} min={from} onChange={(e) => setTo(e.target.value)} />}</Field>
          <Field label={t("Category")}>{(p) => <CategorySelect id={p.id} value={category} onChange={setCategory} />}</Field>
          <Field label={t("Technician")}>{(p) => <TechnicianSelect id={p.id} value={technician} onChange={setTechnician} />}</Field>
        </div>
      </Card>
      <ErrorBanner error={dash.error} onRetry={() => dash.refetch()} />
      {!d ? (
        <Spinner />
      ) : (
        <>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Stat label={t("Open requests")} value={d.open_requests} />
            <Stat label={t("Overdue (open)")} value={<TextLink href="/requests?sla_state=OVERDUE">{d.overdue_requests}</TextLink>} hint={t("Click to open the overdue queue")} />
            <Stat label={t("Appointments next 7 days")} value={d.upcoming_appointments_7d} />
            <Stat label={t("Completed in range")} value={d.completed_in_range} hint={`${d.range.start} – ${d.range.end}`} />
            <Stat
              label={t("Technician utilization")}
              value={d.utilization.utilization_percent === null ? "—" : `${d.utilization.utilization_percent}%`}
              hint={`${d.utilization.planned_minutes} planned / ${d.utilization.available_minutes} available min`}
            />
            <Stat label={t("Approved estimates")} value={money(d.approved_estimates_total)} hint={t("Estimates, not collected revenue")} />
            <Stat label={t("Material cost")} value={money(d.material_cost_total)} hint={t("Consumed in range, price snapshots")} />
            <Stat label={t("Created in range")} value={d.created_in_range} />
          </div>
          {sla.data && (
            <Card title={t("SLA now (open requests)")}>
              <p className="text-sm">
                {t("✓ On track")} {sla.data.on_track} {t("· ⚠ At risk")} {sla.data.at_risk} {t("· ⛔ Overdue")} {sla.data.overdue} {t("· ⏸ Paused")} {sla.data.paused} {t("· Escalated")}{" "}
                {sla.data.escalated_open}
              </p>
            </Card>
          )}
          <div className="grid gap-4 lg:grid-cols-3">
            <Card title={t("Requests by status")} className="lg:col-span-1">
              <ul className="space-y-1">
                {STATUSES.map((s) => (
                  <li key={s} className="flex items-center justify-between text-sm">
                    <TextLink href={`/requests?status=${s}`}>
                      <StatusBadge status={s} />
                    </TextLink>
                    <span className="tabular-nums">{d.by_status[s]}</span>
                  </li>
                ))}
              </ul>
            </Card>
            <Card title={t("Last 14 days")} className="lg:col-span-2">
              {daily.data ? <DailyChart points={daily.data.points} unit={daily.data.unit} range={`${daily.data.range.start} – ${daily.data.range.end}`} /> : <Spinner />}
            </Card>
          </div>
          <div className="grid gap-4 lg:grid-cols-2">
            <Card
              title={t("Distribution")}
              actions={
                <select aria-label={t("Group by")} className={`${inputCls} w-auto`} value={by} onChange={(e) => setBy(e.target.value as "priority" | "category")}>
                  <option value="priority">{t("By priority")}</option>
                  <option value="category">{t("By category")}</option>
                </select>
              }
            >
              {dist.data ? (
                <HBarChart slices={dist.data.slices} title={`${dist.data.unit}, ${dist.data.range.start} – ${dist.data.range.end}`} />
              ) : (
                <Spinner />
              )}
            </Card>
            <Card title={t("Technician utilization")}>
              <table className="w-full text-left text-sm">
                <thead className="text-xs text-slate-500">
                  <tr>
                    <th className="py-1">{t("Technician")}</th>
                    <th>{t("Planned")}</th>
                    <th>{t("Available")}</th>
                    <th>%</th>
                  </tr>
                </thead>
                <tbody>
                  {d.utilization.technicians.map((tech) => (
                    <tr key={tech.technician_id} className="border-t border-slate-100">
                      <td className="py-1">{tech.name}</td>
                      <td>{tech.planned_minutes} {t("min")}</td>
                      <td>{tech.available_minutes} {t("min")}</td>
                      <td>{tech.utilization_percent}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="mt-2 text-xs text-slate-500">{d.utilization.definition}</p>
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
