"use client";

import { t } from "@/lib/i18n";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useCategories, useTechnicians, type TechOption } from "@/components/filters";
import { Button, Card, cx, Empty, ErrorBanner, Field, inputCls, Modal, Pagination, Spinner } from "@/components/ui";
import { api, fieldErrors, qs } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { dateTime, label, zonedToIso } from "@/lib/format";
import type { Activity, Category, Page, Role, Staff } from "@/lib/types";

const TABS = ["Settings", "Staff", "Categories", "Technicians", "Business hours", "Audit log"] as const;
type Tab = (typeof TABS)[number];
const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const ROLES: Role[] = ["REQUESTER", "DISPATCHER", "ADMIN", "TECHNICIAN"];

export default function AdminPage() {
  const { role } = useAuth();
  const [tab, setTab] = useState<Tab>("Settings");
  if (role !== "ADMIN") return <Empty>{t("Administration is available to organization admins only.")}</Empty>;
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">{t("Administration")}</h1>
      <div role="tablist" aria-label={t("Administration sections")} className="flex flex-wrap gap-1 border-b border-slate-200">
        {TABS.map((tb) => (
          <button
            key={tb}
            role="tab"
            aria-selected={tab === tb}
            className={cx("rounded-t px-3 py-2 text-sm", tab === tb ? "border border-b-white border-slate-200 bg-white font-semibold" : "text-slate-600 hover:bg-slate-100")}
            onClick={() => setTab(tb)}
          >
            {t(tb)}
          </button>
        ))}
      </div>
      <div role="tabpanel" aria-label={tab}>
        {tab === "Settings" && <SettingsTab />}
        {tab === "Staff" && <StaffTab />}
        {tab === "Categories" && <CategoriesTab />}
        {tab === "Technicians" && <TechniciansTab />}
        {tab === "Business hours" && <HoursTab />}
        {tab === "Audit log" && <AuditTab />}
      </div>
    </div>
  );
}

function SettingsTab() {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["org-settings"], queryFn: () => api<{ name: string; timezone: string; currency: string; slug: string }>("/organizations/current/settings") });
  const [f, setF] = useState<{ name: string; timezone: string } | null>(null);
  const save = useMutation({
    mutationFn: () => api("/organizations/current/settings", { method: "PATCH", body: f }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["org-settings"] });
      qc.invalidateQueries({ queryKey: ["me"] });
    },
  });
  if (!q.data) return <Spinner />;
  const v = f ?? { name: q.data.name, timezone: q.data.timezone };
  return (
    <Card title={t("Organization settings")}>
      <form
        className="grid max-w-xl gap-3"
        onSubmit={(e) => {
          e.preventDefault();
          if (f && !save.isPending) save.mutate();
        }}
      >
        <ErrorBanner error={save.error} />
        <Field label={t("Name")}>{(p) => <input {...p} className={inputCls} value={v.name} onChange={(e) => setF({ ...v, name: e.target.value })} />}</Field>
        <Field label={t("Timezone (IANA)")} hint={t("Used to display times and compute business hours, e.g. Asia/Bishkek")}>
          {(p) => <input {...p} className={inputCls} value={v.timezone} onChange={(e) => setF({ ...v, timezone: e.target.value })} />}
        </Field>
        <p className="text-sm text-slate-600">{t("Currency:")} {q.data.currency} {t("(fixed) · Slug:")} {q.data.slug}</p>
        <Button type="submit" pending={save.isPending} disabled={!f}>
          {t("Save settings")}
        </Button>
        {save.isSuccess && <p role="status" className="text-sm text-emerald-700">{t("Saved.")}</p>}
      </form>
    </Card>
  );
}

function StaffTab() {
  const { me } = useAuth();
  const qc = useQueryClient();
  const staff = useQuery({ queryKey: ["staff"], queryFn: () => api<Staff[]>("/staff") });
  const [adding, setAdding] = useState(false);
  const [confirm, setConfirm] = useState<Staff | null>(null);
  const [f, setF] = useState({ email: "", full_name: "", role: "REQUESTER" as Role, password: "" });
  const done = () => {
    qc.invalidateQueries({ queryKey: ["staff"] });
    qc.invalidateQueries({ queryKey: ["technicians"] });
  };
  const add = useMutation({
    mutationFn: () => api("/staff", { body: { ...f, password: f.password || null } }),
    onSuccess: () => {
      done();
      setAdding(false);
      setF({ email: "", full_name: "", role: "REQUESTER", password: "" });
    },
  });
  const patch = useMutation({
    mutationFn: ({ id, body }: { id: string; body: object }) => api(`/staff/${id}`, { method: "PATCH", body }),
    onSuccess: () => {
      done();
      setConfirm(null);
    },
  });
  const errs = fieldErrors(add.error);
  return (
    <Card title={t("Staff & roles")} actions={<Button onClick={() => setAdding(true)}>{t("+ Add member")}</Button>}>
      <ErrorBanner error={staff.error ?? patch.error} />
      {!staff.data ? (
        <Spinner />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[560px] text-left text-sm">
            <thead className="text-xs text-slate-500">
              <tr>
                <th className="py-1">{t("Name")}</th>
                <th>{t("Email")}</th>
                <th>{t("Role")}</th>
                <th>{t("Status")}</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {staff.data.map((s) => {
                const self = s.user_id === me?.user.id;
                return (
                  <tr key={s.user_id} className={cx("border-t border-slate-100", !s.is_active && "opacity-60")}>
                    <td className="py-1">{s.full_name}</td>
                    <td>{s.email}</td>
                    <td>
                      <select
                        aria-label={t("Role of {name}", { name: s.full_name })}
                        className={cx(inputCls, "w-auto py-1")}
                        value={s.role}
                        disabled={self || patch.isPending}
                        onChange={(e) => patch.mutate({ id: s.user_id, body: { role: e.target.value } })}
                      >
                        {ROLES.map((r) => (
                          <option key={r} value={r}>
                            {label(r)}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td>{s.is_active ? t("Active") : t("Deactivated")}</td>
                    <td className="text-right">
                      {!self &&
                        (s.is_active ? (
                          <Button variant="ghost" onClick={() => setConfirm(s)}>
                            {t("Deactivate")}
                          </Button>
                        ) : (
                          <Button variant="ghost" onClick={() => patch.mutate({ id: s.user_id, body: { is_active: true } })}>
                            {t("Reactivate")}
                          </Button>
                        ))}
                      {self && <span className="text-xs text-slate-500">{t("You")}</span>}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      {confirm && (
        <Modal open title={`Deactivate ${confirm.full_name}?`} onClose={() => setConfirm(null)}>
          <p className="mb-4 text-sm">{t("They lose access to this organization immediately and their sessions here are revoked. History and attribution are kept.")}</p>
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setConfirm(null)}>
              {t("Cancel")}
            </Button>
            <Button variant="danger" pending={patch.isPending} onClick={() => patch.mutate({ id: confirm.user_id, body: { is_active: false } })}>
              {t("Deactivate")}
            </Button>
          </div>
        </Modal>
      )}
      {adding && (
        <Modal open title={t("Add member")} onClose={() => setAdding(false)}>
          <form
            className="space-y-3"
            onSubmit={(e) => {
              e.preventDefault();
              if (!add.isPending) add.mutate();
            }}
          >
            <ErrorBanner error={Object.keys(errs).length ? null : add.error} />
            <Field label={t("Email")} error={errs.email}>{(p) => <input {...p} type="email" className={inputCls} value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} />}</Field>
            <Field label={t("Full name")} error={errs.full_name}>{(p) => <input {...p} className={inputCls} value={f.full_name} onChange={(e) => setF({ ...f, full_name: e.target.value })} />}</Field>
            <Field label={t("Role")}>
              {(p) => (
                <select {...p} className={inputCls} value={f.role} onChange={(e) => setF({ ...f, role: e.target.value as Role })}>
                  {ROLES.map((r) => (
                    <option key={r} value={r}>
                      {label(r)}
                    </option>
                  ))}
                </select>
              )}
            </Field>
            <Field label={t("Initial password")} hint={t("Needed only for new accounts; at least 10 characters")} error={errs.password}>
              {(p) => <input {...p} type="password" autoComplete="new-password" className={inputCls} value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} />}
            </Field>
            <Button type="submit" pending={add.isPending} disabled={!f.email || !f.full_name}>
              {t("Add")}
            </Button>
          </form>
        </Modal>
      )}
    </Card>
  );
}

function CategoriesTab() {
  const qc = useQueryClient();
  const cats = useCategories(true);
  const [edit, setEdit] = useState<Category | "new" | null>(null);
  const toggle = useMutation({
    mutationFn: (c: Category) => api(`/categories/${c.id}`, { method: "PATCH", body: { is_enabled: !c.is_enabled } }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["categories"] }),
  });
  return (
    <Card title={t("Service categories")} actions={<Button onClick={() => setEdit("new")}>{t("+ New category")}</Button>}>
      <ErrorBanner error={cats.error ?? toggle.error} />
      <ul className="divide-y divide-slate-100">
        {cats.data?.map((c) => (
          <li key={c.id} className={cx("flex flex-wrap items-center justify-between gap-2 py-2 text-sm", !c.is_enabled && "opacity-60")}>
            <span>
              <strong>{c.name}</strong> {t("· skills:")} {c.required_skills.join(", ") || "none"} · {c.default_duration_minutes} {t("min")} {!c.is_enabled && "· Disabled"}
            </span>
            <span className="flex gap-1">
              <Button variant="ghost" onClick={() => setEdit(c)}>
                {t("Edit")}
              </Button>
              <Button variant="ghost" pending={toggle.isPending && toggle.variables?.id === c.id} onClick={() => toggle.mutate(c)}>
                {c.is_enabled ? t("Disable") : t("Enable")}
              </Button>
            </span>
          </li>
        ))}
      </ul>
      {edit && (
        <Modal open title={edit === "new" ? t("New category") : t("Edit {name}", { name: edit.name })} onClose={() => setEdit(null)}>
          <CategoryForm initial={edit === "new" ? null : edit} onDone={() => setEdit(null)} />
        </Modal>
      )}
    </Card>
  );
}

function CategoryForm({ initial, onDone }: { initial: Category | null; onDone: () => void }) {
  const qc = useQueryClient();
  const [f, setF] = useState({
    name: initial?.name ?? "",
    description: initial?.description ?? "",
    skills: initial?.required_skills.join(", ") ?? "",
    minutes: String(initial?.default_duration_minutes ?? 60),
  });
  const save = useMutation({
    mutationFn: () => {
      const body = {
        name: f.name,
        description: f.description,
        required_skills: f.skills.split(",").map((s) => s.trim().toLowerCase()).filter(Boolean),
        default_duration_minutes: Number(f.minutes),
      };
      return initial ? api(`/categories/${initial.id}`, { method: "PATCH", body }) : api("/categories", { body });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["categories"] });
      onDone();
    },
  });
  return (
    <form
      className="space-y-3"
      onSubmit={(e) => {
        e.preventDefault();
        if (!save.isPending) save.mutate();
      }}
    >
      <ErrorBanner error={save.error} />
      <Field label={t("Name")}>{(p) => <input {...p} className={inputCls} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} />}</Field>
      <Field label={t("Description")}>{(p) => <textarea {...p} rows={2} className={inputCls} value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} />}</Field>
      <Field label={t("Required skills")} hint={t("Comma separated, e.g. plumbing, hvac")}>
        {(p) => <input {...p} className={inputCls} value={f.skills} onChange={(e) => setF({ ...f, skills: e.target.value })} />}
      </Field>
      <Field label={t("Default duration (minutes, ≥ 30)")}>
        {(p) => <input {...p} type="number" min={30} className={inputCls} value={f.minutes} onChange={(e) => setF({ ...f, minutes: e.target.value })} />}
      </Field>
      <Button type="submit" pending={save.isPending} disabled={!f.name || Number(f.minutes) < 30}>
        {t("Save")}
      </Button>
    </form>
  );
}

type TechFull = TechOption;

function TechniciansTab() {
  const techs = useTechnicians();
  const [edit, setEdit] = useState<TechFull | null>(null);
  const list = techs.data ?? [];
  return (
    <Card title={t("Technicians")}>
      <ErrorBanner error={techs.error} />
      <ul className="divide-y divide-slate-100">
        {list.map((tech) => (
          <li key={tech.technician_id} className={cx("flex flex-wrap items-center justify-between gap-2 py-2 text-sm", !tech.is_active && "opacity-60")}>
            <span>
              <strong>{tech.name}</strong> {t("· skills:")} {tech.skills.join(", ") || "none"} ·{" "}
              {tech.availability.map((a) => `${t(DAYS[a.weekday])} ${a.start_time.slice(0, 5)}–${a.end_time.slice(0, 5)}`).join(", ") || t("no availability")}
            </span>
            <Button variant="ghost" onClick={() => setEdit(tech)}>
              {t("Edit")}
            </Button>
          </li>
        ))}
      </ul>
      {edit && (
        <Modal open title={`Technician: ${edit.name}`} onClose={() => setEdit(null)}>
          <TechForm tech={edit} onDone={() => setEdit(null)} />
        </Modal>
      )}
    </Card>
  );
}

function TechForm({ tech, onDone }: { tech: TechFull; onDone: () => void }) {
  const { tz } = useAuth();
  const qc = useQueryClient();
  const [skills, setSkills] = useState(tech.skills.join(", "));
  const [avail, setAvail] = useState(tech.availability.map((a) => ({ ...a, start_time: a.start_time.slice(0, 5), end_time: a.end_time.slice(0, 5) })));
  const [off, setOff] = useState({ from: "", to: "", reason: "" });
  const save = useMutation({
    mutationFn: () =>
      api(`/technicians/${tech.technician_id}`, {
        method: "PATCH",
        body: { skills: skills.split(",").map((s) => s.trim()).filter(Boolean), availability: avail },
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["technicians"] });
      onDone();
    },
  });
  const addOff = useMutation({
    mutationFn: () =>
      api(`/technicians/${tech.technician_id}/time-off`, { body: { start_at: zonedToIso(off.from, tz), end_at: zonedToIso(off.to, tz), reason: off.reason } }),
    onSuccess: () => setOff({ from: "", to: "", reason: "" }),
  });
  return (
    <div className="space-y-4">
      <ErrorBanner error={save.error ?? addOff.error} />
      <Field label={t("Skills")} hint={t("Comma separated")}>{(p) => <input {...p} className={inputCls} value={skills} onChange={(e) => setSkills(e.target.value)} />}</Field>
      <fieldset className="space-y-2">
        <legend className="text-sm font-medium">{t("Weekly availability (")}{tz})</legend>
        {avail.map((a, i) => (
          <div key={i} className="flex flex-wrap items-center gap-2">
            <select aria-label={t("Weekday")} className={cx(inputCls, "w-24")} value={a.weekday} onChange={(e) => setAvail(avail.map((x, j) => (i === j ? { ...x, weekday: Number(e.target.value) } : x)))}>
              {DAYS.map((d, n) => (
                <option key={d} value={n}>
                  {t(d)}
                </option>
              ))}
            </select>
            <input aria-label={t("From")} type="time" className={cx(inputCls, "w-28")} value={a.start_time} onChange={(e) => setAvail(avail.map((x, j) => (i === j ? { ...x, start_time: e.target.value } : x)))} />
            <input aria-label={t("To")} type="time" className={cx(inputCls, "w-28")} value={a.end_time} onChange={(e) => setAvail(avail.map((x, j) => (i === j ? { ...x, end_time: e.target.value } : x)))} />
            <Button variant="ghost" aria-label={t("Remove interval")} onClick={() => setAvail(avail.filter((_, j) => j !== i))}>
              ×
            </Button>
          </div>
        ))}
        <Button variant="secondary" onClick={() => setAvail([...avail, { weekday: 0, start_time: "09:00", end_time: "18:00" }])}>
          {t("+ Interval")}
        </Button>
      </fieldset>
      <Button pending={save.isPending} onClick={() => save.mutate()}>
        {t("Save skills & availability")}
      </Button>
      <fieldset className="space-y-2 border-t border-slate-200 pt-3">
        <legend className="text-sm font-medium">{t("Add time off")}</legend>
        <div className="grid gap-2 sm:grid-cols-2">
          <input aria-label={t("Time off from")} type="datetime-local" className={inputCls} value={off.from} onChange={(e) => setOff({ ...off, from: e.target.value })} />
          <input aria-label={t("Time off to")} type="datetime-local" className={inputCls} value={off.to} onChange={(e) => setOff({ ...off, to: e.target.value })} />
        </div>
        <input aria-label={t("Reason")} placeholder={t("Reason")} className={inputCls} value={off.reason} onChange={(e) => setOff({ ...off, reason: e.target.value })} />
        <Button variant="secondary" pending={addOff.isPending} disabled={!off.from || !off.to || off.to <= off.from} onClick={() => addOff.mutate()}>
          {t("Add time off")}
        </Button>
        {addOff.isSuccess && <p role="status" className="text-sm text-emerald-700">{t("Time off added.")}</p>}
      </fieldset>
    </div>
  );
}

function HoursTab() {
  const qc = useQueryClient();
  const hours = useQuery({ queryKey: ["hours"], queryFn: () => api<{ weekday: number; opens_at: string; closes_at: string }[]>("/business-hours") });
  const holidays = useQuery({ queryKey: ["holidays"], queryFn: () => api<{ id: string; day: string; name: string }[]>("/holidays") });
  const [draft, setDraft] = useState<{ weekday: number; opens_at: string; closes_at: string }[] | null>(null);
  const [hol, setHol] = useState({ day: "", name: "" });
  const [removing, setRemoving] = useState<{ id: string; day: string; name: string } | null>(null);
  const rows = draft ?? hours.data?.map((h) => ({ ...h, opens_at: h.opens_at.slice(0, 5), closes_at: h.closes_at.slice(0, 5) })) ?? [];
  const save = useMutation({
    mutationFn: () => api("/business-hours", { method: "PUT", body: { intervals: rows } }),
    onSuccess: () => {
      setDraft(null);
      qc.invalidateQueries({ queryKey: ["hours"] });
    },
  });
  const addHol = useMutation({
    mutationFn: () => api("/holidays", { body: hol }),
    onSuccess: () => {
      setHol({ day: "", name: "" });
      qc.invalidateQueries({ queryKey: ["holidays"] });
    },
  });
  const delHol = useMutation({
    mutationFn: (id: string) => api(`/holidays/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      setRemoving(null);
      qc.invalidateQueries({ queryKey: ["holidays"] });
    },
  });
  const upd = (i: number, patch: object) => setDraft(rows.map((r, j) => (i === j ? { ...r, ...patch } : r)));
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Card title={t("Business hours (SLA calendar)")}>
        <ErrorBanner error={hours.error ?? save.error} />
        <p className="mb-2 text-xs text-slate-500">{t("Days without intervals are closed. Several intervals per day are allowed (e.g. a lunch break).")}</p>
        <div className="space-y-2">
          {rows.map((r, i) => (
            <div key={i} className="flex flex-wrap items-center gap-2">
              <select aria-label={t("Weekday")} className={cx(inputCls, "w-24")} value={r.weekday} onChange={(e) => upd(i, { weekday: Number(e.target.value) })}>
                {DAYS.map((d, n) => (
                  <option key={d} value={n}>
                    {t(d)}
                  </option>
                ))}
              </select>
              <input aria-label={t("Opens")} type="time" className={cx(inputCls, "w-28")} value={r.opens_at} onChange={(e) => upd(i, { opens_at: e.target.value })} />
              <input aria-label={t("Closes")} type="time" className={cx(inputCls, "w-28")} value={r.closes_at} onChange={(e) => upd(i, { closes_at: e.target.value })} />
              <Button variant="ghost" aria-label={t("Remove interval")} onClick={() => setDraft(rows.filter((_, j) => j !== i))}>
                ×
              </Button>
            </div>
          ))}
        </div>
        <div className="mt-3 flex gap-2">
          <Button variant="secondary" onClick={() => setDraft([...rows, { weekday: 0, opens_at: "09:00", closes_at: "18:00" }])}>
            {t("+ Interval")}
          </Button>
          <Button pending={save.isPending} disabled={!draft} onClick={() => save.mutate()}>
            {t("Save hours")}
          </Button>
        </div>
      </Card>
      <Card title={t("Holidays (SLA time does not advance)")}>
        <ErrorBanner error={holidays.error ?? addHol.error ?? delHol.error} />
        {holidays.data?.length === 0 && <p className="text-sm text-slate-500">{t("No holidays.")}</p>}
        <ul className="space-y-1 text-sm">
          {holidays.data?.map((h) => (
            <li key={h.id} className="flex items-center justify-between">
              <span>
                {h.day} · {h.name}
              </span>
              <Button variant="ghost" onClick={() => setRemoving(h)}>
                {t("Remove")}
              </Button>
            </li>
          ))}
        </ul>
        <form
          className="mt-3 flex flex-wrap items-end gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            if (!addHol.isPending) addHol.mutate();
          }}
        >
          <Field label={t("Date")}>{(p) => <input {...p} type="date" className={inputCls} value={hol.day} onChange={(e) => setHol({ ...hol, day: e.target.value })} />}</Field>
          <Field label={t("Name")}>{(p) => <input {...p} className={inputCls} value={hol.name} onChange={(e) => setHol({ ...hol, name: e.target.value })} />}</Field>
          <Button type="submit" pending={addHol.isPending} disabled={!hol.day || !hol.name}>
            {t("Add")}
          </Button>
        </form>
      </Card>
      {removing && (
        <Modal open title={t("Remove holiday?")} onClose={() => setRemoving(null)}>
          <p className="mb-4 text-sm">
            {removing.day} · {removing.name} {t("will count as a normal day for SLA calculations of new deadlines.")}
          </p>
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setRemoving(null)}>
              {t("Cancel")}
            </Button>
            <Button variant="danger" pending={delHol.isPending} onClick={() => delHol.mutate(removing.id)}>
              {t("Remove")}
            </Button>
          </div>
        </Modal>
      )}
    </div>
  );
}

function AuditTab() {
  const { tz } = useAuth();
  const [page, setPage] = useState(1);
  const [action, setAction] = useState("");
  const q = useQuery({
    queryKey: ["audit", page, action],
    queryFn: () => api<Page<Activity>>(`/audit-events${qs({ page, page_size: 25, action })}`),
    placeholderData: keepPreviousData,
  });
  return (
    <Card title={t("Audit history")}>
      <Field label={t("Filter by action prefix")} hint={t("e.g. membership., request.status, auth.")}>
        {(p) => <input {...p} className={cx(inputCls, "max-w-sm")} value={action} onChange={(e) => (setAction(e.target.value), setPage(1))} />}
      </Field>
      <ErrorBanner error={q.error} />
      {!q.data ? (
        <Spinner />
      ) : q.data.items.length === 0 ? (
        <Empty>{t("No events.")}</Empty>
      ) : (
        <>
          <div className="mt-3 overflow-x-auto">
            <table className="w-full min-w-[640px] text-left text-xs">
              <thead className="text-slate-500">
                <tr>
                  <th className="py-1">{t("When")}</th>
                  <th>{t("Actor")}</th>
                  <th>{t("Action")}</th>
                  <th>{t("Target")}</th>
                  <th>{t("Change")}</th>
                </tr>
              </thead>
              <tbody>
                {q.data.items.map((e) => (
                  <tr key={e.id} className="border-t border-slate-100 align-top">
                    <td className="whitespace-nowrap py-1">{dateTime(e.at, tz)}</td>
                    <td>{e.actor_name ?? t("System")}</td>
                    <td className="font-medium">{e.action}</td>
                    <td>
                      {e.entity_type} {e.entity_id?.slice(0, 8)}
                    </td>
                    <td className="max-w-md break-words font-mono">
                      {e.before && <span className="text-red-700">− {JSON.stringify(e.before)} </span>}
                      {e.after && <span className="text-emerald-700">+ {JSON.stringify(e.after)}</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination page={page} pageSize={25} total={q.data.total} onPage={setPage} />
        </>
      )}
    </Card>
  );
}
