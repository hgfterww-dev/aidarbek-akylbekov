"use client";

import { t } from "@/lib/i18n";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useParams } from "next/navigation";
import { Thumb } from "@/components/request/panels";
import { Card, Empty, ErrorBanner, PriorityBadge, SlaBadge, Spinner, Stat, StatusBadge, TextLink } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { dateTime, label, money } from "@/lib/format";
import type { AssetHistory, RequestItem, ServiceEntry } from "@/lib/types";

const TERMINAL = new Set(["COMPLETED", "CLOSED", "CANCELED"]);

function RequestRow({ r }: { r: RequestItem }) {
  const { tz } = useAuth();
  return (
    <li className="flex flex-wrap items-center justify-between gap-2 py-2 text-sm">
      <Link className="font-medium text-indigo-700 underline-offset-2 hover:underline" href={`/requests/${r.id}`}>
        #{r.number} {r.title}
      </Link>
      <span className="flex flex-wrap items-center gap-2">
        <StatusBadge status={r.status} />
        <PriorityBadge priority={r.priority} />
        <SlaBadge sla={r.sla} terminal={TERMINAL.has(r.status)} />
        <span className="text-slate-500">{r.technician?.name ?? t("Unassigned")} · {dateTime(r.created_at, tz)}</span>
      </span>
    </li>
  );
}

function Entry({ e, currency }: { e: ServiceEntry; currency: string }) {
  const { tz } = useAuth();
  return (
    <li className="space-y-1 py-3 text-sm">
      <p>
        <strong>{dateTime(e.serviced_at, tz)}</strong> ·{" "}
        <Link className="text-indigo-700 underline-offset-2 hover:underline" href={`/requests/${e.request_id}`}>
          #{e.number} {e.title}
        </Link>{" "}
        · {e.technician_name ?? t("Unknown technician")} · {label(e.status)}
      </p>
      <p className="text-slate-700">{t("Outcome:")} {e.outcome}</p>
      {e.materials.length > 0 && (
        <p className="text-slate-600">
          {t("Materials:")} {e.materials.map((m) => `${m.quantity} ${m.unit} ${m.item_name} (${money(m.total, currency)})`).join(", ")} {t("— total")}{" "}
          {money(e.materials_total, currency)}
        </p>
      )}
      {e.attachments.length > 0 && (
        <div className="flex flex-wrap gap-2 pt-1">
          {e.attachments.map((f) => (
            <Thumb key={f.id} f={f} />
          ))}
        </div>
      )}
    </li>
  );
}

export default function AssetPage() {
  const { id } = useParams<{ id: string }>();
  const { tz } = useAuth();
  const q = useQuery({ queryKey: ["asset-history", id], queryFn: () => api<AssetHistory>(`/assets/${id}/history`) });

  if (q.error instanceof ApiError && (q.error.status === 404 || q.error.status === 403))
    return (
      <Card title={t("Asset not available")}>
        <p className="text-sm">{t("It does not exist or you do not have access to its history in this organization.")}</p>
        <TextLink href="/properties">{t("Back to properties")}</TextLink>
      </Card>
    );
  if (!q.data) return q.error ? <ErrorBanner error={q.error} onRetry={() => q.refetch()} /> : <Spinner />;
  const { asset, property, open_requests, requests, last_completed, next_maintenance, history, currency } = q.data;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-semibold">
          {asset.code} · {asset.name}
        </h1>
        <p className="text-sm text-slate-600">
          {property.name}, {property.address} · {label(asset.status)}
          {asset.asset_type && ` · ${asset.asset_type}`}
          {asset.serial_number && ` · S/N ${asset.serial_number}`}
          {asset.installed_on && ` · installed ${asset.installed_on}`}
        </p>
        {asset.notes && <p className="mt-1 text-sm">{asset.notes}</p>}
      </div>
      <div className="grid gap-3 sm:grid-cols-3">
        <Stat label={t("Open work")} value={open_requests.length} hint={t("Requests not yet completed")} />
        <Stat
          label={t("Last completed service")}
          value={last_completed ? dateTime(last_completed.serviced_at, tz) : t("Never")}
          hint={last_completed ? `#${last_completed.number} by ${last_completed.technician_name ?? "unknown"}` : undefined}
        />
        <Stat
          label={t("Next preventive maintenance")}
          value={next_maintenance ? next_maintenance.occurrence_date : t("None scheduled")}
          hint={next_maintenance?.title}
        />
      </div>
      <Card title={t("Current open work")}>
        {open_requests.length === 0 ? <Empty>{t("No open requests for this asset.")}</Empty> : <ul className="divide-y divide-slate-100">{open_requests.map((r) => <RequestRow key={r.id} r={r} />)}</ul>}
      </Card>
      <Card title={t("Service history")}>
        {history.length === 0 ? (
          <Empty>{t("No completed service yet.")}</Empty>
        ) : (
          <ul className="divide-y divide-slate-100">
            {history.map((e) => (
              <Entry key={e.request_id} e={e} currency={currency} />
            ))}
          </ul>
        )}
      </Card>
      <Card title={`All requests (${requests.length})`}>
        {requests.length === 0 ? <Empty>{t("No requests for this asset.")}</Empty> : <ul className="divide-y divide-slate-100">{requests.map((r) => <RequestRow key={r.id} r={r} />)}</ul>}
      </Card>
    </div>
  );
}
