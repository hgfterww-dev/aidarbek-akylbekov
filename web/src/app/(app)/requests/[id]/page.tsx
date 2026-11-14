"use client";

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
      <Card title="Request not found">
        <p className="text-sm">It does not exist or you do not have access in this organization.</p>
        <TextLink href="/requests">Back to requests</TextLink>
      </Card>
    );
  if (!q.data) return q.error ? <ErrorBanner error={q.error} onRetry={() => q.refetch()} /> : <Spinner />;
  const r = q.data;

  return (
    <div className="space-y-4">
      <TextLink href="/requests">← All requests</TextLink>
      <div className="flex flex-wrap items-center gap-2">
        <h1 className="text-2xl font-semibold">
          <span className="text-slate-500">#{r.number}</span> {r.title}
        </h1>
        <StatusBadge status={r.status} />
        <PriorityBadge priority={r.priority} />
        <SlaBadge sla={r.sla} terminal={TERMINAL.has(r.status)} />
      </div>
      <Card title="Actions">
        <ActionsBar req={r} />
      </Card>
      <div className="grid gap-4 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <Card title="Details">
            <p className="mb-3 whitespace-pre-wrap text-sm">{r.description}</p>
            <dl>
              <Row k="Organization">{membership?.organization_name}</Row>
              <Row k="Requester">{r.requester.name}</Row>
              <Row k="Category">{r.category.name}</Row>
              <Row k="Property">
                {r.property.name}, {r.address}
              </Row>
              <Row k="Asset">{r.asset ? (role === "REQUESTER" ? r.asset.name : <TextLink href={`/assets/${r.asset.id}`}>{r.asset.name}</TextLink>) : "—"}</Row>
              <Row k="Created">{dateTime(r.created_at, tz)}</Row>
              {r.preferred_start_at && (
                <Row k="Preferred visit">
                  {dateTime(r.preferred_start_at, tz)} – {dateTime(r.preferred_end_at, tz)}
                </Row>
              )}
              {r.duplicate_of_id && (
                <Row k="Duplicate of">
                  <TextLink href={`/requests/${r.duplicate_of_id}`}>linked request</TextLink>
                </Row>
              )}
              {r.occurrence_date && <Row k="Preventive maintenance">Occurrence {r.occurrence_date}</Row>}
            </dl>
          </Card>
          <EstimatesPanel req={r} />
          <NotesPanel req={r} />
          <MaterialsPanel req={r} />
          <FeedbackPanel req={r} />
        </div>
        <div className="space-y-4">
          <Card title="SLA">
            <dl>
              <Row k="State">
                <SlaBadge sla={r.sla} terminal={TERMINAL.has(r.status)} />
              </Row>
              <Row k="Budget">{duration(r.sla.budget_minutes)} business time</Row>
              <Row k="Due">{r.sla.paused ? "Paused while the estimate awaits approval" : dateTime(r.sla.due_at, tz)}</Row>
              <Row k="Remaining">{duration(r.sla.remaining_minutes)}</Row>
            </dl>
          </Card>
          <Card title="Appointment">
            {r.assignment ? (
              <dl>
                <Row k="Technician">{r.assignment.technician_name}</Row>
                <Row k="Window">
                  {dateTime(r.assignment.start_at, tz)} – {dateTime(r.assignment.end_at, tz).slice(-5)}
                </Row>
                <Row k="Status">{label(r.assignment.status)}</Row>
              </dl>
            ) : (
              <p className="text-sm text-slate-500">Not scheduled.</p>
            )}
          </Card>
          <Card title="Estimate">
            <p className="text-sm">
              {r.estimate_status ? `${label(r.estimate_status)} · ${money(r.estimate_total, r.currency)}` : "No estimate"}
            </p>
          </Card>
          <ActivityPanel req={r} />
        </div>
      </div>
    </div>
  );
}
