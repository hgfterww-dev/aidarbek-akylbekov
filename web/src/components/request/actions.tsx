"use client";

import { t } from "@/lib/i18n";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent, type ReactNode } from "react";
import { useCategories } from "@/components/filters";
import { Button, ErrorBanner, Field, inputCls, Modal } from "@/components/ui";
import { api, ApiError, newCommandId, qs } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { dateTime, isoToZonedInput, label, zonedToIso } from "@/lib/format";
import { PRIORITIES, type Candidate, type Page, type RequestDetail, type RequestItem } from "@/lib/types";

type Kind =
  | "triage"
  | "assign"
  | "reschedule"
  | "unassign"
  | "accept"
  | "decline"
  | "start"
  | "block"
  | "unblock"
  | "complete"
  | "close"
  | "reopen"
  | "cancel"
  | "change_priority"
  | "change_category"
  | "duplicate";

const META: Record<Kind, { text: string; variant?: "primary" | "secondary" | "danger"; confirm?: string }> = {
  triage: { text: "Triage" },
  assign: { text: "Assign technician" },
  reschedule: { text: "Reschedule", variant: "secondary" },
  unassign: { text: "Unassign", variant: "danger", confirm: "The technician loses this job. The assignment stays in history." },
  accept: { text: "Accept job" },
  decline: { text: "Decline", variant: "danger", confirm: "The request returns to triage and the slot is released." },
  start: { text: "Start work" },
  block: { text: "Mark blocked", variant: "secondary" },
  unblock: { text: "Resume work" },
  complete: { text: "Complete job" },
  close: { text: "Close request" },
  reopen: { text: "Request rework", variant: "secondary" },
  cancel: { text: "Cancel request", variant: "danger", confirm: "Canceled requests cannot be reopened." },
  change_priority: { text: "Change priority", variant: "secondary" },
  change_category: { text: "Change category", variant: "secondary" },
  duplicate: { text: "Link duplicate", variant: "secondary" },
};

const PATH: Partial<Record<Kind, string>> = { change_priority: "priority", change_category: "category" };

export function ActionsBar({ req }: { req: RequestDetail }) {
  const { isStaff } = useAuth();
  const [open, setOpen] = useState<Kind | null>(null);
  const actions = req.allowed_actions.filter((a): a is Kind => a in META);
  if (isStaff && !req.duplicate_of_id) actions.push("duplicate");
  if (!actions.length) return <p className="text-sm text-slate-500">{t("No actions are available to you in the current state.")}</p>;
  return (
    <>
      <div className="flex flex-wrap gap-2">
        {actions.map((a) => (
          <Button key={a} variant={META[a].variant ?? "primary"} onClick={() => setOpen(a)}>
            {t(META[a].text)}
          </Button>
        ))}
      </div>
      {open && (
        <Modal open title={t(META[open].text)} onClose={() => setOpen(null)}>
          <ActionForm kind={open} req={req} onDone={() => setOpen(null)} />
        </Modal>
      )}
    </>
  );
}

function ActionForm({ kind, req, onDone }: { kind: Kind; req: RequestDetail; onDone: () => void }) {
  const { isStaff } = useAuth();
  const qc = useQueryClient();
  const [reason, setReason] = useState("");
  const [note, setNote] = useState("");
  const [priority, setPriority] = useState(req.priority);
  const [category, setCategory] = useState(req.category.id);
  const [image, setImage] = useState<File | null>(null);
  const [dupOf, setDupOf] = useState("");
  const [key] = useState(() => newCommandId(kind));
  const cats = useCategories();

  const needsReason = ["unassign", "decline", "block", "unblock", "reopen", "change_priority", "change_category"].includes(kind) ||
    (isStaff && (kind === "close" || kind === "cancel"));
  const optionalReason = kind === "triage" || kind === "close" || kind === "cancel" || kind === "duplicate";
  const dupNumber = Number(dupOf.trim().replace(/^#/, ""));

  const run = useMutation({
    mutationFn: async () => {
      if (kind === "complete" && image) {
        const form = new FormData();
        form.set("file", image);
        form.set("kind", "COMPLETION");
        form.set("client_command_id", `${key}-img`);
        if (req.assignment) form.set("assignment_id", req.assignment.id);
        await api(`/requests/${req.id}/files`, { form });
      }
      if (kind === "duplicate") {
        const found = await api<Page<RequestItem>>(`/requests${qs({ q: String(dupNumber), page_size: 5 })}`);
        const target = found.items.find((x) => x.number === dupNumber);
        if (!target) throw new ApiError(422, "not_found", t("Request #{n} was not found in this organization", { n: dupNumber }));
        return api<RequestDetail>(`/requests/${req.id}/duplicate`, {
          body: { duplicate_of_id: target.id, ...(reason.trim() ? { reason } : {}) },
          headers: { "Idempotency-Key": key },
        });
      }
      const body: Record<string, unknown> | undefined =
        kind === "complete"
          ? { completion_note: note }
          : kind === "change_priority"
            ? { priority, reason }
            : kind === "change_category"
              ? { category_id: category, reason }
              : needsReason || (optionalReason && reason)
                ? { reason }
                : undefined;
      return api<RequestDetail>(`/requests/${req.id}/${PATH[kind] ?? kind}`, {
        method: "POST",
        body,
        headers: { "Idempotency-Key": key },
      });
    },
    onSuccess: (r) => {
      qc.setQueryData(["request", req.id], r);
      qc.invalidateQueries({ queryKey: ["request", req.id] });
      qc.invalidateQueries({ queryKey: ["requests"] });
      onDone();
    },
  });

  if (kind === "assign" || kind === "reschedule") return <AssignForm req={req} reschedule={kind === "reschedule"} onDone={onDone} />;

  const tooShort =
    (needsReason && reason.trim().length < 3) ||
    (kind === "complete" && note.trim().length < 20) ||
    (kind === "duplicate" && (!Number.isInteger(dupNumber) || dupNumber <= 0 || dupNumber === req.number)) ||
    (optionalReason && reason.trim().length > 0 && reason.trim().length < 3);
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!tooShort && !run.isPending) run.mutate();
  };
  return (
    <form onSubmit={submit} className="space-y-4">
      {META[kind].confirm && <p className="rounded bg-amber-50 p-3 text-sm text-amber-900">⚠ {t(META[kind].confirm)}</p>}
      <ErrorBanner error={run.error} />
      {kind === "change_priority" && (
        <Field label={t("New priority")} hint={t("SLA is recalculated from the new budget minus business time already used")}>
          {(p) => (
            <select {...p} className={inputCls} value={priority} onChange={(e) => setPriority(e.target.value as typeof priority)}>
              {PRIORITIES.map((x) => (
                <option key={x} value={x}>
                  {label(x)}
                </option>
              ))}
            </select>
          )}
        </Field>
      )}
      {kind === "duplicate" && (
        <Field label={t("Duplicate of request number")} hint={t("The original request this one repeats, e.g. 12. The link is kept in history.")}>
          {(p) => <input {...p} className={inputCls} inputMode="numeric" value={dupOf} placeholder="#12" onChange={(e) => setDupOf(e.target.value)} />}
        </Field>
      )}
      {kind === "change_category" && (
        <Field label={t("New category")}>
          {(p) => (
            <select {...p} className={inputCls} value={category} onChange={(e) => setCategory(e.target.value)}>
              {cats.data?.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          )}
        </Field>
      )}
      {kind === "complete" && (
        <>
          <Field label={t("Completion note")} hint={`${note.trim().length} / at least 20 characters`} error={note && note.trim().length < 20 ? t("At least 20 characters") : undefined}>
            {(p) => <textarea {...p} rows={4} className={inputCls} value={note} onChange={(e) => setNote(e.target.value)} />}
          </Field>
          <Field label={t("Completion photo")} hint={t("Required unless one was uploaded already. JPEG, PNG or WebP up to 10 MiB")}>
            {(p) => <input {...p} type="file" accept="image/jpeg,image/png,image/webp" onChange={(e) => setImage(e.target.files?.[0] ?? null)} />}
          </Field>
        </>
      )}
      {(needsReason || optionalReason) && kind !== "complete" && (
        <Field
          label={needsReason ? t("Reason (required)") : t("Note (optional)")}
          error={needsReason && reason && reason.trim().length < 3 ? t("At least 3 characters") : undefined}
        >
          {(p) => <textarea {...p} rows={3} className={inputCls} value={reason} onChange={(e) => setReason(e.target.value)} />}
        </Field>
      )}
      <div className="flex justify-end gap-2">
        <Button type="button" variant="ghost" onClick={onDone}>
          {t("Back")}
        </Button>
        <Button type="submit" variant={META[kind].variant === "danger" ? "danger" : "primary"} pending={run.isPending} disabled={tooShort}>
          {t("Confirm:")} {t(META[kind].text)}
        </Button>
      </div>
    </form>
  );
}

interface Suggestion {
  technician_id: string;
  technician_name: string;
  start_at: string;
  end_at: string;
  in_preferred_window: boolean;
}

function AssignForm({ req, reschedule, onDone }: { req: RequestDetail; reschedule: boolean; onDone: () => void }): ReactNode {
  const { tz } = useAuth();
  const qc = useQueryClient();
  const initial = req.assignment
    ? { from: isoToZonedInput(req.assignment.start_at, tz), to: isoToZonedInput(req.assignment.end_at, tz) }
    : req.preferred_start_at && req.preferred_end_at
      ? { from: isoToZonedInput(req.preferred_start_at, tz), to: isoToZonedInput(req.preferred_end_at, tz) }
      : { from: "", to: "" };
  const [from, setFrom] = useState(initial.from);
  const [to, setTo] = useState(initial.to);
  const [tech, setTech] = useState(req.assignment?.technician_id ?? "");
  const [reason, setReason] = useState("");
  const [key] = useState(() => newCommandId("assign"));
  const valid = !!from && !!to && to > from;
  const window = valid ? { start_at: zonedToIso(from, tz), end_at: zonedToIso(to, tz) } : null;

  const cands = useQuery({
    queryKey: ["candidates", req.id, window?.start_at, window?.end_at],
    queryFn: () => api<Candidate[]>(`/requests/${req.id}/candidates${qs(window ?? {})}`),
    enabled: !!window,
  });
  const suggest = useQuery({
    queryKey: ["suggestions", req.id],
    queryFn: () => api<Suggestion[]>(`/requests/${req.id}/suggestions`),
    enabled: false,
  });
  const save = useMutation({
    mutationFn: () =>
      api<RequestDetail>(`/requests/${req.id}/${reschedule ? "reschedule" : "assign"}`, {
        body: { technician_id: tech, ...window, ...(reason ? { reason } : {}) },
        headers: { "Idempotency-Key": key },
      }),
    onSuccess: (r) => {
      qc.setQueryData(["request", req.id], r);
      qc.invalidateQueries({ queryKey: ["requests"] });
      qc.invalidateQueries({ queryKey: ["schedule"] });
      onDone();
    },
  });
  const chosen = cands.data?.find((c) => c.technician_id === tech);

  return (
    <form
      className="space-y-4"
      onSubmit={(e) => {
        e.preventDefault();
        if (window && tech && !save.isPending) save.mutate();
      }}
    >
      <ErrorBanner error={save.error} />
      <div className="rounded-md border border-indigo-200 bg-indigo-50 p-3 text-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span>{t("Let FixFlow find the earliest slots where a skilled technician is free.")}</span>
          <Button type="button" variant="secondary" pending={suggest.isFetching} onClick={() => suggest.refetch()}>
            {t("✨ Suggest slots")}
          </Button>
        </div>
        <ErrorBanner error={suggest.error} />
        {suggest.data && suggest.data.length === 0 && <p className="mt-2">{t("No free slot found in the next 14 days.")}</p>}
        {suggest.data && suggest.data.length > 0 && (
          <ul className="mt-2 space-y-1">
            {suggest.data.map((s) => (
              <li key={`${s.technician_id}-${s.start_at}`}>
                <button
                  type="button"
                  className="w-full rounded border border-indigo-200 bg-white px-2 py-1 text-left hover:bg-indigo-100"
                  onClick={() => {
                    setTech(s.technician_id);
                    setFrom(isoToZonedInput(s.start_at, tz));
                    setTo(isoToZonedInput(s.end_at, tz));
                  }}
                >
                  {dateTime(s.start_at, tz)} – {dateTime(s.end_at, tz).slice(-5)} · {s.technician_name}
                  {s.in_preferred_window && " · ⭐ in requester's preferred window"}
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label={`Start (${tz})`}>{(p) => <input {...p} type="datetime-local" className={inputCls} value={from} onChange={(e) => setFrom(e.target.value)} />}</Field>
        <Field label={t("End")} error={from && to && to <= from ? t("End must be after start") : undefined}>
          {(p) => <input {...p} type="datetime-local" className={inputCls} value={to} onChange={(e) => setTo(e.target.value)} />}
        </Field>
      </div>
      <fieldset>
        <legend className="mb-1 text-sm font-medium">{t("Technician")}</legend>
        {!window && <p className="text-sm text-slate-500">{t("Pick a time window to see eligibility.")}</p>}
        <ErrorBanner error={cands.error} />
        <ul className="max-h-64 space-y-1 overflow-auto">
          {cands.data?.map((c) => (
            <li key={c.technician_id}>
              <label className="flex cursor-pointer items-start gap-2 rounded border border-slate-200 p-2 text-sm has-[:checked]:border-indigo-500 has-[:checked]:bg-indigo-50">
                <input type="radio" name="tech" value={c.technician_id} checked={tech === c.technician_id} onChange={() => setTech(c.technician_id)} />
                <span className="flex-1">
                  <span className="font-medium">{c.name}</span> {c.eligible ? <span className="text-emerald-700">{t("✓ eligible")}</span> : <span className="text-red-700">{t("✗ not eligible")}</span>}
                  <span className="block text-xs text-slate-600">
                    {t("Skills:")} {c.skills.join(", ") || "—"} · {c.active_assignments} {t("active jobs ·")} {c.booked_minutes_that_day} {t("min booked that day")}
                  </span>
                  {!c.eligible && <span className="block text-xs text-red-700">{c.reasons.map(label).join(", ")}{c.missing_skills.length ? ` (missing: ${c.missing_skills.join(", ")})` : ""}</span>}
                </span>
              </label>
            </li>
          ))}
        </ul>
      </fieldset>
      {reschedule && (
        <Field label={t("Reason (optional)")}>{(p) => <input {...p} className={inputCls} value={reason} onChange={(e) => setReason(e.target.value)} />}</Field>
      )}
      {chosen && !chosen.eligible && <p className="text-sm text-red-700">{t("The selected technician is not eligible; the server will reject this assignment.")}</p>}
      <div className="flex justify-end gap-2">
        <Button type="button" variant="ghost" onClick={onDone}>
          {t("Back")}
        </Button>
        <Button type="submit" pending={save.isPending} disabled={!window || !tech}>
          {reschedule ? t("Reschedule") : t("Assign")}
        </Button>
      </div>
    </form>
  );
}
