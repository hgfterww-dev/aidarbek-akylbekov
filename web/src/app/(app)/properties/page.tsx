"use client";

import { t } from "@/lib/i18n";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";
import { useCategories } from "@/components/filters";
import { Button, Card, cx, Empty, ErrorBanner, Field, inputCls, Modal, Pagination, Spinner } from "@/components/ui";
import { api, fieldErrors, qs } from "@/lib/api";
import { label } from "@/lib/format";
import type { Asset, AssetStatus, Page, Property } from "@/lib/types";

interface RequesterAccess {
  user_id: string;
  full_name: string;
  email: string;
  granted: boolean;
}

function RequesterAccessForm({ property, onDone }: { property: Property; onDone: () => void }) {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["property-access", property.id], queryFn: () => api<RequesterAccess[]>(`/properties/${property.id}/requesters`) });
  const [picked, setPicked] = useState<Set<string> | null>(null);
  const chosen = picked ?? new Set(q.data?.filter((r) => r.granted).map((r) => r.user_id) ?? []);
  const save = useMutation({
    mutationFn: () => api<RequesterAccess[]>(`/properties/${property.id}/requesters`, { method: "PUT", body: { user_ids: [...chosen] } }),
    onSuccess: (r) => {
      qc.setQueryData(["property-access", property.id], r);
      onDone();
    },
  });
  const toggle = (id: string) => {
    const next = new Set(chosen);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    setPicked(next);
  };
  return (
    <div className="space-y-3">
      <p className="text-sm text-slate-600">{t("Only checked requesters can file new requests for")} {property.name}{t(". Existing requests are not affected.")}</p>
      <ErrorBanner error={q.error ?? save.error} />
      {!q.data ? (
        <Spinner />
      ) : q.data.length === 0 ? (
        <Empty>{t("This organization has no active requesters.")}</Empty>
      ) : (
        <ul className="max-h-72 space-y-1 overflow-auto">
          {q.data.map((r) => (
            <li key={r.user_id}>
              <label className="flex items-center gap-2 rounded border border-slate-200 p-2 text-sm">
                <input type="checkbox" checked={chosen.has(r.user_id)} onChange={() => toggle(r.user_id)} />
                <span>
                  {r.full_name} <span className="text-slate-500">{r.email}</span>
                </span>
              </label>
            </li>
          ))}
        </ul>
      )}
      <div className="flex justify-end gap-2">
        <Button variant="ghost" onClick={onDone}>
          {t("Cancel")}
        </Button>
        <Button pending={save.isPending} disabled={!q.data} onClick={() => save.mutate()}>
          {t("Save access")}
        </Button>
      </div>
    </div>
  );
}

function PropertyForm({ initial, onDone }: { initial: Property | null; onDone: () => void }) {
  const qc = useQueryClient();
  const [f, setF] = useState({ name: initial?.name ?? "", address: initial?.address ?? "", contact_instructions: initial?.contact_instructions ?? "" });
  const save = useMutation({
    mutationFn: () => (initial ? api(`/properties/${initial.id}`, { method: "PATCH", body: f }) : api("/properties", { body: f })),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["properties"] });
      onDone();
    },
  });
  const errs = fieldErrors(save.error);
  return (
    <form
      className="space-y-3"
      onSubmit={(e) => {
        e.preventDefault();
        if (!save.isPending) save.mutate();
      }}
    >
      <ErrorBanner error={Object.keys(errs).length ? null : save.error} />
      <Field label={t("Name")} error={errs.name}>{(p) => <input {...p} required className={inputCls} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} />}</Field>
      <Field label={t("Address")} error={errs.address}>{(p) => <input {...p} required className={inputCls} value={f.address} onChange={(e) => setF({ ...f, address: e.target.value })} />}</Field>
      <Field label={t("Contact instructions (optional)")}>
        {(p) => <textarea {...p} rows={2} className={inputCls} value={f.contact_instructions} onChange={(e) => setF({ ...f, contact_instructions: e.target.value })} />}
      </Field>
      <Button type="submit" pending={save.isPending} disabled={!f.name.trim() || f.address.trim().length < 3}>
        {t("Save")}
      </Button>
    </form>
  );
}

function AssetForm({ property, initial, onDone }: { property: Property; initial: Asset | null; onDone: () => void }) {
  const qc = useQueryClient();
  const cats = useCategories();
  const [f, setF] = useState({
    code: initial?.code ?? "",
    name: initial?.name ?? "",
    category_id: initial?.category_id ?? "",
    asset_type: initial?.asset_type ?? "",
    serial_number: initial?.serial_number ?? "",
    installed_on: initial?.installed_on ?? "",
    status: initial?.status ?? ("ACTIVE" as AssetStatus),
    notes: initial?.notes ?? "",
  });
  const [confirmRetire, setConfirmRetire] = useState(false);
  const save = useMutation({
    mutationFn: () => {
      const body = { ...f, category_id: f.category_id || null, installed_on: f.installed_on || null, asset_type: f.asset_type || null, serial_number: f.serial_number || null };
      if (initial) {
        const { code: _c, ...patch } = body;
        return api(`/assets/${initial.id}`, { method: "PATCH", body: patch });
      }
      return api("/assets", { body: { ...body, property_id: property.id } });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["assets"] });
      onDone();
    },
  });
  const errs = fieldErrors(save.error);
  const retiring = initial && initial.status !== "RETIRED" && f.status === "RETIRED";
  return (
    <form
      className="grid gap-3 sm:grid-cols-2"
      onSubmit={(e) => {
        e.preventDefault();
        if (retiring && !confirmRetire) return setConfirmRetire(true);
        if (!save.isPending) save.mutate();
      }}
    >
      <div className="sm:col-span-2">
        <ErrorBanner error={Object.keys(errs).length ? null : save.error} />
      </div>
      <Field label={t("Code")} error={errs.code} hint={t("Unique in the organization; letters, digits, . _ -")}>
        {(p) => <input {...p} disabled={!!initial} className={inputCls} value={f.code} onChange={(e) => setF({ ...f, code: e.target.value })} />}
      </Field>
      <Field label={t("Name")} error={errs.name}>{(p) => <input {...p} className={inputCls} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} />}</Field>
      <Field label={t("Category")}>
        {(p) => (
          <select {...p} className={inputCls} value={f.category_id} onChange={(e) => setF({ ...f, category_id: e.target.value })}>
            <option value="">—</option>
            {cats.data?.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        )}
      </Field>
      <Field label={t("Type")}>{(p) => <input {...p} className={inputCls} value={f.asset_type} onChange={(e) => setF({ ...f, asset_type: e.target.value })} />}</Field>
      <Field label={t("Serial number")}>{(p) => <input {...p} className={inputCls} value={f.serial_number} onChange={(e) => setF({ ...f, serial_number: e.target.value })} />}</Field>
      <Field label={t("Installed on")}>{(p) => <input {...p} type="date" className={inputCls} value={f.installed_on} onChange={(e) => setF({ ...f, installed_on: e.target.value })} />}</Field>
      <Field label={t("Status")} hint={t("Retiring is permanent and stops maintenance plans")}>
        {(p) => (
          <select {...p} className={inputCls} value={f.status} disabled={initial?.status === "RETIRED"} onChange={(e) => setF({ ...f, status: e.target.value as AssetStatus })}>
            {(["ACTIVE", "OUT_OF_SERVICE", "RETIRED"] as AssetStatus[]).map((s) => (
              <option key={s} value={s}>
                {label(s)}
              </option>
            ))}
          </select>
        )}
      </Field>
      <Field label={t("Notes")}>{(p) => <input {...p} className={inputCls} value={f.notes} onChange={(e) => setF({ ...f, notes: e.target.value })} />}</Field>
      {confirmRetire && <p className="rounded bg-amber-50 p-2 text-sm text-amber-900 sm:col-span-2">{t("⚠ Retiring cannot be undone. Press Save again to confirm.")}</p>}
      <div className="sm:col-span-2">
        <Button type="submit" variant={confirmRetire ? "danger" : "primary"} pending={save.isPending} disabled={!f.code || !f.name}>
          {confirmRetire ? t("Confirm retire & save") : t("Save")}
        </Button>
      </div>
    </form>
  );
}

function Assets({ property }: { property: Property }) {
  const q = useQuery({ queryKey: ["assets", property.id], queryFn: () => api<Page<Asset>>(`/assets?property_id=${property.id}&page_size=100`) });
  const [edit, setEdit] = useState<Asset | "new" | null>(null);
  return (
    <div className="mt-2">
      <ErrorBanner error={q.error} />
      {q.data && q.data.items.length === 0 && <p className="text-sm text-slate-500">{t("No assets.")}</p>}
      <ul className="space-y-1">
        {q.data?.items.map((a) => (
          <li key={a.id} className={cx("flex flex-wrap items-center justify-between gap-2 rounded border border-slate-200 p-2 text-sm", a.status === "RETIRED" && "opacity-60")}>
            <span>
              <strong>{a.code}</strong> · {a.name} {a.asset_type && `(${a.asset_type})`} · {label(a.status)}
            </span>
            <span className="flex gap-2">
              <Link className="text-indigo-700 underline-offset-2 hover:underline" href={`/assets/${a.id}`}>
                {t("History")}
              </Link>
              <Button variant="ghost" onClick={() => setEdit(a)}>
                {t("Edit")}
              </Button>
            </span>
          </li>
        ))}
      </ul>
      <Button variant="secondary" className="mt-2" onClick={() => setEdit("new")}>
        {t("+ Add asset")}
      </Button>
      {edit && (
        <Modal open title={edit === "new" ? t("New asset at {name}", { name: property.name }) : t("Edit {name}", { name: edit.code })} onClose={() => setEdit(null)}>
          <AssetForm property={property} initial={edit === "new" ? null : edit} onDone={() => setEdit(null)} />
        </Modal>
      )}
    </div>
  );
}

export default function PropertiesPage() {
  const [page, setPage] = useState(1);
  const [q, setQ] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  const [edit, setEdit] = useState<Property | "new" | null>(null);
  const [access, setAccess] = useState<Property | null>(null);
  const list = useQuery({
    queryKey: ["properties", page, q],
    queryFn: () => api<Page<Property>>(`/properties${qs({ page, page_size: 20, q })}`),
    placeholderData: keepPreviousData,
  });
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-2xl font-semibold">{t("Properties & assets")}</h1>
        <Button onClick={() => setEdit("new")}>{t("+ New property")}</Button>
      </div>
      <Field label={t("Search properties")}>{(p) => <input {...p} type="search" className={cx(inputCls, "max-w-sm")} value={q} onChange={(e) => (setQ(e.target.value), setPage(1))} />}</Field>
      <ErrorBanner error={list.error} />
      {!list.data ? (
        <Spinner />
      ) : list.data.items.length === 0 ? (
        <Empty>{t("No properties found.")}</Empty>
      ) : (
        <Card>
          <ul className="divide-y divide-slate-100">
            {list.data.items.map((p) => (
              <li key={p.id} className="py-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <button className="text-left" aria-expanded={open === p.id} onClick={() => setOpen(open === p.id ? null : p.id)}>
                    <span className="font-medium">{open === p.id ? "▾" : "▸"} {p.name}</span>
                    <span className="block text-xs text-slate-600">
                      {p.address} {p.contact_instructions && `· ${p.contact_instructions}`}
                    </span>
                  </button>
                  <span className="flex gap-2">
                    <Button variant="ghost" onClick={() => setAccess(p)}>
                      {t("Requester access")}
                    </Button>
                    <Button variant="ghost" onClick={() => setEdit(p)}>
                      {t("Edit")}
                    </Button>
                  </span>
                </div>
                {open === p.id && <Assets property={p} />}
              </li>
            ))}
          </ul>
          <Pagination page={page} pageSize={20} total={list.data.total} onPage={setPage} />
        </Card>
      )}
      {access && (
        <Modal open title={t("Requester access: {name}", { name: access.name })} onClose={() => setAccess(null)}>
          <RequesterAccessForm property={access} onDone={() => setAccess(null)} />
        </Modal>
      )}
      {edit && (
        <Modal open title={edit === "new" ? t("New property") : t("Edit {name}", { name: edit.name })} onClose={() => setEdit(null)}>
          <PropertyForm initial={edit === "new" ? null : edit} onDone={() => setEdit(null)} />
        </Modal>
      )}
    </div>
  );
}
