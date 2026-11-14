"use client";

import { t } from "@/lib/i18n";
import { useQuery } from "@tanstack/react-query";
import { useParams } from "next/navigation";
import { ActionsBar } from "@/components/request/actions";
import { ActivityPanel, EstimatesPanel, FeedbackPanel, MaterialsPanel, NotesPanel } from "@/components/request/panels";
import { Card, ErrorBanner, PriorityBadge, SlaBadge, Spinner, StatusBadge, TextLink } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { dateTime, duration, label, money } from "@/lib/format";
import type { RequestDetail } from "@/lib/types";

const TERMINAL = new Set(["COMPLETED", "CLOSED", "CANCELED"]);

function Row({ k, children }: { k: string; children: React.ReactNode }) {
  return (
    <div className="grid grid-cols-3 gap-2 py-1 text-sm">
      <dt className="text-slate-500">{k}</dt>
      <dd className="col-span-2">{children}</dd>
    </div>
  );
}

export default function RequestDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { tz, membership, role } = useAuth();
  const q = useQuery({ queryKey: ["request", id], queryFn: () => api<RequestDetail>(`/requests/${id}`) });

  if (q.error instanceof ApiError && q.error.status === 404)
    return (
      <Card title={t("Request not found")}>
        <p className="text-sm">{t("It does not exist or you do not have access in this organization.")}</p>
        <TextLink href="/requests">{t("Back to requests")}</TextLink>
      </Card>
    );
  if (!q.data) return q.error ? <ErrorBanner error={q.error} onRetry={() => q.refetch()} /> : <Spinner />;
  const r = q.data;

  return (
    <div className="space-y-4">
      <TextLink href="/requests">{t("← All requests")}</TextLink>
      <div className="flex flex-wrap items-center gap-2">
        <h1 className="text-2xl font-semibold">
          <span className="text-slate-500">#{r.number}</span> {r.title}
        </h1>
        <StatusBadge status={r.status} />
        <PriorityBadge priority={r.priority} />
        <SlaBadge sla={r.sla} terminal={TERMINAL.has(r.status)} />
      </div>
      <Card title={t("Actions")}>
        <ActionsBar req={r} />
      </Card>
      <div className="grid gap-4 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <Card title={t("Details")}>
            <p className="mb-3 whitespace-pre-wrap text-sm">{r.description}</p>
            <dl>
              <Row k={t("Organization")}>{membership?.organization_name}</Row>
              <Row k={t("Requester")}>{r.requester.name}</Row>
              <Row k={t("Category")}>{r.category.name}</Row>
              <Row k={t("Property")}>
                {r.property.name}, {r.address}
              </Row>
              <Row k={t("Asset")}>{r.asset ? (role === "REQUESTER" ? r.asset.name : <TextLink href={`/assets/${r.asset.id}`}>{r.asset.name}</TextLink>) : "—"}</Row>
              <Row k={t("Created")}>{dateTime(r.created_at, tz)}</Row>
              {r.preferred_start_at && (
                <Row k={t("Preferred visit")}>
                  {dateTime(r.preferred_start_at, tz)} – {dateTime(r.preferred_end_at, tz)}
                </Row>
              )}
              {r.duplicate_of_id && (
                <Row k={t("Duplicate of")}>
                  <TextLink href={`/requests/${r.duplicate_of_id}`}>{t("linked request")}</TextLink>
                </Row>
              )}
              {r.occurrence_date && <Row k={t("Preventive maintenance")}>{t("Occurrence")} {r.occurrence_date}</Row>}
            </dl>
          </Card>
          <EstimatesPanel req={r} />
          <NotesPanel req={r} />
          <MaterialsPanel req={r} />
          <FeedbackPanel req={r} />
        </div>
        <div className="space-y-4">
          <Card title={t("SLA")}>
            <dl>
              <Row k={t("State")}>
                <SlaBadge sla={r.sla} terminal={TERMINAL.has(r.status)} />
              </Row>
              <Row k={t("Budget")}>{duration(r.sla.budget_minutes)} {t("business time")}</Row>
              <Row k={t("Due")}>{r.sla.paused ? t("Paused while the estimate awaits approval") : dateTime(r.sla.due_at, tz)}</Row>
              <Row k={t("Remaining")}>{duration(r.sla.remaining_minutes)}</Row>
            </dl>
          </Card>
          <Card title={t("Appointment")}>
            {r.assignment ? (
              <dl>
                <Row k={t("Technician")}>{r.assignment.technician_name}</Row>
                <Row k={t("Window")}>
                  {dateTime(r.assignment.start_at, tz)} – {dateTime(r.assignment.end_at, tz).slice(-5)}
                </Row>
                <Row k={t("Status")}>{label(r.assignment.status)}</Row>
              </dl>
            ) : (
              <p className="text-sm text-slate-500">{t("Not scheduled.")}</p>
            )}
          </Card>
          <Card title={t("Estimate")}>
            <p className="text-sm">
              {r.estimate_status ? `${label(r.estimate_status)} · ${money(r.estimate_total, r.currency)}` : t("No estimate")}
            </p>
          </Card>
          <ActivityPanel req={r} />
        </div>
      </div>
    </div>
  );
}
