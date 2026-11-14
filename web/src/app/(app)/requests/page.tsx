"use client";

import { keepPreviousData, useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";
import { CategorySelect, TechnicianSelect } from "@/components/filters";
import { Button, Card, Empty, ErrorBanner, Field, inputCls, Pagination, PriorityBadge, SlaBadge, Spinner, StatusBadge } from "@/components/ui";
import { api, qs } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { dateTime, label, zonedToIso } from "@/lib/format";
import { PRIORITIES, STATUSES, type Page, type Property, type RequestItem } from "@/lib/types";

const TERMINAL = new Set(["COMPLETED", "CLOSED", "CANCELED"]);
const PAGE_SIZE = 20;

function nextDay(d: string): string {
  const [y, m, day] = d.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, day + 1)).toISOString().slice(0, 10);
}

export default function RequestsPage() {
  const { isStaff, role, tz } = useAuth();
  const sp = useSearchParams();
  const router = useRouter();
  const path = usePathname();
  const get = (k: string) => sp.get(k) ?? "";
  const page = Number(sp.get("page") ?? "1") || 1;
  const [q, setQ] = useState(get("q"));

  const set = (patch: Record<string, string>) => {
    const next = new URLSearchParams(sp.toString());
    for (const [k, v] of Object.entries(patch)) {
      if (v) next.set(k, v);
      else next.delete(k);
    }
    if (!("page" in patch)) next.delete("page");
    router.replace(`${path}?${next.toString()}`, { scroll: false });
  };

  useEffect(() => {
    const t = setTimeout(() => {
      if (q !== get("q")) set({ q });
    }, 350);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [q]);

  const params = {
    q: get("q"),
    status: get("status"),
    priority: get("priority"),
    category_id: get("category_id"),
    technician_id: get("technician_id"),
    sla_state: get("sla_state"),
    property_id: get("property_id"),
    created_from: get("from") ? zonedToIso(`${get("from")}T00:00`, tz) : "",
    created_to: get("to") ? zonedToIso(`${nextDay(get("to"))}T00:00`, tz) : "",
    sort: get("sort") || "newest",
    page,
    page_size: PAGE_SIZE,
  };
  const list = useQuery({
    queryKey: ["requests", params],
    queryFn: () => api<Page<RequestItem>>(`/requests${qs(params)}`),
    placeholderData: keepPreviousData,
  });
  const anyFilter = ["q", "status", "priority", "category_id", "technician_id", "sla_state", "property_id", "from", "to"].some((k) => get(k));
  const properties = useQuery({
    queryKey: ["properties", "all"],
    queryFn: () => api<Page<Property>>("/properties?page_size=100"),
    enabled: role !== "TECHNICIAN",
    staleTime: 60_000,
  });

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-2xl font-semibold">{role === "REQUESTER" ? "My requests" : role === "TECHNICIAN" ? "My jobs" : "Request queue"}</h1>
        {role !== "TECHNICIAN" && (
          <Link href="/requests/new" className="rounded-md bg-indigo-700 px-3 py-2 text-sm font-medium text-white hover:bg-indigo-800">
            + New request
          </Link>
        )}
      </div>
      <Card>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Field label="Search" hint="Request number, title or address">
            {(p) => <input {...p} type="search" className={inputCls} value={q} onChange={(e) => setQ(e.target.value)} placeholder="#12, leak, Chui…" />}
          </Field>
          <Field label="Status">
            {(p) => (
              <select {...p} className={inputCls} value={get("status")} onChange={(e) => set({ status: e.target.value })}>
                <option value="">All statuses</option>
                {STATUSES.map((s) => (
                  <option key={s} value={s}>
                    {label(s)}
                  </option>
                ))}
              </select>
            )}
          </Field>
          <Field label="Priority">
            {(p) => (
              <select {...p} className={inputCls} value={get("priority")} onChange={(e) => set({ priority: e.target.value })}>
                <option value="">All priorities</option>
                {PRIORITIES.map((s) => (
                  <option key={s} value={s}>
                    {label(s)}
                  </option>
                ))}
              </select>
            )}
          </Field>
          <Field label="SLA">
            {(p) => (
              <select {...p} className={inputCls} value={get("sla_state")} onChange={(e) => set({ sla_state: e.target.value })}>
                <option value="">Any SLA state</option>
                <option value="ON_TRACK">On track</option>
                <option value="AT_RISK">At risk</option>
                <option value="OVERDUE">Overdue</option>
              </select>
            )}
          </Field>
          <Field label="Category">{(p) => <CategorySelect id={p.id} value={get("category_id")} onChange={(v) => set({ category_id: v })} />}</Field>
          {isStaff && <Field label="Technician">{(p) => <TechnicianSelect id={p.id} value={get("technician_id")} onChange={(v) => set({ technician_id: v })} />}</Field>}
          {role !== "TECHNICIAN" && (
            <Field label="Property">
              {(p) => (
                <select {...p} className={inputCls} value={get("property_id")} onChange={(e) => set({ property_id: e.target.value })}>
                  <option value="">All properties</option>
                  {properties.data?.items.map((x) => (
                    <option key={x.id} value={x.id}>
                      {x.name}
                    </option>
                  ))}
                </select>
              )}
            </Field>
          )}
          <Field label={`Created from (${tz})`}>
            {(p) => <input {...p} type="date" className={inputCls} value={get("from")} onChange={(e) => set({ from: e.target.value })} />}
          </Field>
          <Field label="Created to (inclusive)">
            {(p) => <input {...p} type="date" className={inputCls} value={get("to")} onChange={(e) => set({ to: e.target.value })} />}
          </Field>
          <Field label="Sort by">
            {(p) => (
              <select {...p} className={inputCls} value={get("sort") || "newest"} onChange={(e) => set({ sort: e.target.value })}>
                <option value="newest">Newest first</option>
                <option value="oldest">Oldest first</option>
                <option value="priority">Priority</option>
                <option value="due">SLA due time</option>
              </select>
            )}
          </Field>
          {anyFilter && (
            <div className="flex items-end">
              <Button
                variant="ghost"
                onClick={() => {
                  setQ("");
                  router.replace(path);
                }}
              >
                Clear filters
              </Button>
            </div>
          )}
        </div>
      </Card>
      <ErrorBanner error={list.error} onRetry={() => list.refetch()} />
      {!list.data ? (
        list.isLoading && <Spinner />
      ) : list.data.items.length === 0 ? (
        <Empty>{anyFilter ? "No requests match these filters." : "No requests yet."}</Empty>
      ) : (
        <Card className={list.isFetching ? "opacity-70" : ""}>
          <ul className="divide-y divide-slate-100" aria-busy={list.isFetching}>
            {list.data.items.map((r) => (
              <li key={r.id}>
                <Link href={`/requests/${r.id}`} className="block rounded p-2 hover:bg-slate-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-indigo-600">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-xs text-slate-500">#{r.number}</span>
                    <span className="font-medium">{r.title}</span>
                    <StatusBadge status={r.status} />
                    <PriorityBadge priority={r.priority} />
                    <SlaBadge sla={r.sla} terminal={TERMINAL.has(r.status)} />
                  </div>
                  <div className="mt-1 flex flex-wrap gap-x-4 text-xs text-slate-600">
                    <span>{r.category.name}</span>
                    <span>
                      {r.property.name}, {r.address}
                    </span>
                    <span>Technician: {r.technician?.name ?? "—"}</span>
                    <span>Created {dateTime(r.created_at, tz)}</span>
                    {r.sla.due_at && <span>Due {dateTime(r.sla.due_at, tz)}</span>}
                  </div>
                </Link>
              </li>
            ))}
          </ul>
          <Pagination page={page} pageSize={PAGE_SIZE} total={list.data.total} onPage={(p) => set({ page: String(p) })} />
        </Card>
      )}
    </div>
  );
}
