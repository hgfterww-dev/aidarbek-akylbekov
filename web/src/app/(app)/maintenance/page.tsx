"use client";

import { t } from "@/lib/i18n";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";
import { useCategories } from "@/components/filters";
import { Button, Card, Empty, ErrorBanner, Field, inputCls, Modal, Spinner, StatusBadge } from "@/components/ui";
import { api, fieldErrors, newCommandId } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { label, localDate } from "@/lib/format";
import type { Asset, Page, Plan, Priority } from "@/lib/types";

function PlanForm({ onDone }: { onDone: () => void }) {
  const qc = useQueryClient();
  const cats = useCategories();
  const assets = useQuery({ queryKey: ["assets", "active"], queryFn: () => api<Page<Asset>>("/assets?status=ACTIVE&page_size=100") });
  const [f, setF] = useState({ asset_id: "", category_id: "", title: "", description: "", priority: "NORMAL" as Priority, first_date: "", recurrence: "MONTHLY" });
  const save = useMutation({
    mutationFn: () => api("/maintenance-plans", { body: f }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["plans"] });
      onDone();
    },
  });
  const errs = fieldErrors(save.error);
  const set = (k: keyof typeof f) => (v: string) => setF({ ...f, [k]: v });
  return (
    <form
      className="grid gap-3 sm:grid-cols-2"
      onSubmit={(e) => {
        e.preventDefault();
        if (!save.isPending) save.mutate();
      }}
    >
      <div className="sm:col-span-2">
        <ErrorBanner error={Object.keys(errs).length ? null : save.error} />
      </div>
      <Field label={t("Asset (active only)")}>
        {(p) => (
          <select {...p} className={inputCls} value={f.asset_id} onChange={(e) => set("asset_id")(e.target.value)}>
            <option value="">{t("Select…")}</option>
            {assets.data?.items.map((a) => (
              <option key={a.id} value={a.id}>
                {a.code} · {a.name}
              </option>
            ))}
          </select>
        )}
      </Field>
      <Field label={t("Category")}>
        {(p) => (
          <select {...p} className={inputCls} value={f.category_id} onChange={(e) => set("category_id")(e.target.value)}>
            <option value="">{t("Select…")}</option>
            {cats.data?.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        )}
      </Field>
      <Field label={t("Title")} error={errs.title}>{(p) => <input {...p} className={inputCls} value={f.title} onChange={(e) => set("title")(e.target.value)} />}</Field>
      <Field label={t("Priority")}>
        {(p) => (
          <select {...p} className={inputCls} value={f.priority} onChange={(e) => set("priority")(e.target.value)}>
            {["LOW", "NORMAL", "HIGH"].map((x) => (
              <option key={x} value={x}>
                {label(x)}
              </option>
            ))}
          </select>
        )}
      </Field>
      <div className="sm:col-span-2">
        <Field label={t("Description")} error={errs.description} hint={t("At least 20 characters")}>
          {(p) => <textarea {...p} rows={3} className={inputCls} value={f.description} onChange={(e) => set("description")(e.target.value)} />}
        </Field>
      </div>
      <Field label={t("First date")}>{(p) => <input {...p} type="date" className={inputCls} value={f.first_date} onChange={(e) => set("first_date")(e.target.value)} />}</Field>
      <Field label={t("Recurrence")}>
        {(p) => (
          <select {...p} className={inputCls} value={f.recurrence} onChange={(e) => set("recurrence")(e.target.value)}>
            <option value="WEEKLY">{t("Weekly")}</option>
            <option value="MONTHLY">{t("Monthly")}</option>
          </select>
        )}
      </Field>
      <div className="sm:col-span-2">
        <Button type="submit" pending={save.isPending} disabled={!f.asset_id || !f.category_id || !f.first_date}>
          {t("Create plan")}
        </Button>
      </div>
    </form>
  );
}

export default function MaintenancePage() {
  const { tz } = useAuth();
  const qc = useQueryClient();
  const plans = useQuery({ queryKey: ["plans"], queryFn: () => api<Plan[]>("/maintenance-plans") });
  const [creating, setCreating] = useState(false);
  const [asOf, setAsOf] = useState(localDate(new Date(), tz));
  const generate = useMutation({
    mutationFn: () =>
      api<{ created_request_ids: string[]; already_existing: number; skipped_plans: Record<string, string> }>("/maintenance-plans/generate", {
        body: { as_of: asOf },
        headers: { "Idempotency-Key": newCommandId("pm") },
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["plans"] });
      qc.invalidateQueries({ queryKey: ["requests"] });
    },
  });
  const toggle = useMutation({
    mutationFn: (p: Plan) => api(`/maintenance-plans/${p.id}`, { method: "PATCH", body: { is_enabled: !p.is_enabled } }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["plans"] }),
  });
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-2xl font-semibold">{t("Preventive maintenance")}</h1>
        <Button onClick={() => setCreating(true)}>{t("+ New plan")}</Button>
      </div>
      <Card title={t("Generate due requests")}>
        <form
          className="flex flex-wrap items-end gap-3"
          onSubmit={(e) => {
            e.preventDefault();
            if (!generate.isPending) generate.mutate();
          }}
        >
          <Field label={t("Generate occurrences due on or before")}>{(p) => <input {...p} type="date" className={inputCls} value={asOf} onChange={(e) => setAsOf(e.target.value)} />}</Field>
          <Button type="submit" pending={generate.isPending}>
            {t("Generate")}
          </Button>
        </form>
        <ErrorBanner error={generate.error} />
        {generate.data && (
          <p role="status" className="mt-2 text-sm">
            {t("Created")} {generate.data.created_request_ids.length} {t("request(s);")} {generate.data.already_existing} {t("already existed")}
            {Object.keys(generate.data.skipped_plans).length > 0 && `; skipped: ${Object.values(generate.data.skipped_plans).map(label).join(", ")}`}{t(". Safe to run again.")}
          </p>
        )}
      </Card>
      <ErrorBanner error={plans.error ?? toggle.error} />
      {!plans.data ? (
        <Spinner />
      ) : plans.data.length === 0 ? (
        <Empty>{t("No plans yet.")}</Empty>
      ) : (
        plans.data.map((p) => (
          <Card
            key={p.id}
            title={`${p.title} · ${label(p.recurrence)}`}
            actions={
              <Button variant={p.is_enabled ? "secondary" : "primary"} pending={toggle.isPending && toggle.variables?.id === p.id} onClick={() => toggle.mutate(p)}>
                {p.is_enabled ? t("Disable") : t("Enable")}
              </Button>
            }
          >
            <p className="text-sm text-slate-600">
              {p.is_enabled ? t("Enabled") : t("Disabled")} {t("· first")} {p.first_date} {t("· priority")} {label(p.priority)} {t("· next occurrence")}{" "}
              <strong>{p.next_occurrence ?? "none (disabled or asset retired)"}</strong>
            </p>
            {p.generated.length > 0 && (
              <ul className="mt-2 flex flex-wrap gap-2 text-xs">
                {p.generated.map((g) => (
                  <li key={g.request_id}>
                    <Link href={`/requests/${g.request_id}`} className="flex items-center gap-1 rounded border border-slate-200 px-2 py-1 hover:bg-slate-50">
                      {g.occurrence_date} #{g.number} <StatusBadge status={g.status} />
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        ))
      )}
      {creating && (
        <Modal open title={t("New maintenance plan")} onClose={() => setCreating(false)}>
          <PlanForm onDone={() => setCreating(false)} />
        </Modal>
      )}
    </div>
  );
}
