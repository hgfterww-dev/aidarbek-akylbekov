"use client";

import { t } from "@/lib/i18n";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Button, Card, cx, Empty, ErrorBanner, Field, inputCls, Modal, Spinner } from "@/components/ui";
import { api, newCommandId } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { dateTime, label, money } from "@/lib/format";
import type { Activity, Estimate, Feedback, FileInfo, InventoryItem, Note, Page, RequestDetail, Usage } from "@/lib/types";

function useInvalidate(id: string) {
  const qc = useQueryClient();
  return () => {
    qc.invalidateQueries({ queryKey: ["request", id] });
    qc.invalidateQueries({ queryKey: ["requests"] });
  };
}

// Estimates

interface LineDraft {
  inventory_item_id: string;
  description: string;
  quantity: string;
  unit_price: string;
}

function EstimateEditor({ req, draft, onDone }: { req: RequestDetail; draft: Estimate | null; onDone: () => void }) {
  const invalidate = useInvalidate(req.id);
  const items = useQuery({ queryKey: ["inventory", "all"], queryFn: () => api<Page<InventoryItem>>("/inventory?page_size=100") });
  const [minutes, setMinutes] = useState(String(draft?.labor_minutes ?? 60));
  const [rate, setRate] = useState(String((draft?.labor_rate ?? 120000) / 100));
  const [lines, setLines] = useState<LineDraft[]>(
    draft?.lines.map((l) => ({
      inventory_item_id: l.inventory_item_id ?? "",
      description: l.description,
      quantity: String(l.quantity),
      unit_price: String(l.unit_price / 100),
    })) ?? [],
  );
  const toTyiyn = (s: string) => Math.round(Number(s) * 100);
  const total =
    Math.round((Number(minutes) * toTyiyn(rate) + 30) / 60) +
    lines.reduce((a, l) => a + (Number(l.quantity) || 0) * (l.unit_price ? toTyiyn(l.unit_price) : (items.data?.items.find((i) => i.id === l.inventory_item_id)?.unit_price ?? 0)), 0);
  const save = useMutation({
    mutationFn: () => {
      const body = {
        labor_minutes: Number(minutes),
        labor_rate: toTyiyn(rate),
        lines: lines.map((l) => ({
          inventory_item_id: l.inventory_item_id || null,
          description: l.description,
          quantity: Number(l.quantity),
          unit_price: l.unit_price === "" ? null : toTyiyn(l.unit_price),
        })),
      };
      return draft ? api(`/estimates/${draft.id}`, { method: "PUT", body }) : api(`/requests/${req.id}/estimates`, { body });
    },
    onSuccess: () => {
      invalidate();
      onDone();
    },
  });
  const bad = !(Number(minutes) >= 0) || !(Number(rate) >= 0) || lines.some((l) => !(Number(l.quantity) > 0) || (!l.inventory_item_id && (!l.description || l.unit_price === "")));
  const set = (i: number, patch: Partial<LineDraft>) => setLines((ls) => ls.map((l, j) => (i === j ? { ...l, ...patch } : l)));
  return (
    <form
      className="space-y-3"
      onSubmit={(e) => {
        e.preventDefault();
        if (!bad && !save.isPending) save.mutate();
      }}
    >
      <ErrorBanner error={save.error} />
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label={t("Labor minutes")}>{(p) => <input {...p} type="number" min={0} className={inputCls} value={minutes} onChange={(e) => setMinutes(e.target.value)} />}</Field>
        <Field label={t("Labor rate (KGS per hour)")}>{(p) => <input {...p} type="number" min={0} step="0.01" className={inputCls} value={rate} onChange={(e) => setRate(e.target.value)} />}</Field>
      </div>
      <fieldset className="space-y-2">
        <legend className="text-sm font-medium">{t("Material lines")}</legend>
        {lines.map((l, i) => (
          <div key={i} className="grid grid-cols-2 gap-2 rounded border border-slate-200 p-2 sm:grid-cols-5">
            <select aria-label={t("Inventory item")} className={cx(inputCls, "col-span-2")} value={l.inventory_item_id} onChange={(e) => set(i, { inventory_item_id: e.target.value })}>
              <option value="">{t("Custom line")}</option>
              {items.data?.items.map((it) => (
                <option key={it.id} value={it.id}>
                  {it.code} · {it.name} ({money(it.unit_price)})
                </option>
              ))}
            </select>
            <input aria-label={t("Description")} className={inputCls} placeholder={t("Description")} value={l.description} onChange={(e) => set(i, { description: e.target.value })} />
            <input aria-label={t("Quantity")} type="number" min={1} className={inputCls} value={l.quantity} onChange={(e) => set(i, { quantity: e.target.value })} />
            <div className="flex gap-1">
              <input
                aria-label={t("Unit price KGS")}
                type="number"
                min={0}
                step="0.01"
                className={inputCls}
                placeholder={l.inventory_item_id ? "stock price" : "price"}
                value={l.unit_price}
                onChange={(e) => set(i, { unit_price: e.target.value })}
              />
              <Button type="button" variant="ghost" aria-label={t("Remove line")} onClick={() => setLines((ls) => ls.filter((_, j) => j !== i))}>
                ×
              </Button>
            </div>
          </div>
        ))}
        <Button type="button" variant="secondary" onClick={() => setLines((ls) => [...ls, { inventory_item_id: "", description: "", quantity: "1", unit_price: "" }])}>
          {t("+ Add line")}
        </Button>
      </fieldset>
      <p className="text-sm">
        {t("Estimated total:")} <strong>{money(total)}</strong> <span className="text-slate-500">{t("(final total is calculated by the server)")}</span>
      </p>
      <div className="flex justify-end gap-2">
        <Button type="button" variant="ghost" onClick={onDone}>
          {t("Cancel")}
        </Button>
        <Button type="submit" pending={save.isPending} disabled={bad}>
          {t("Save draft")}
        </Button>
      </div>
    </form>
  );
}

export function EstimatesPanel({ req }: { req: RequestDetail }) {
  const { isStaff, role } = useAuth();
  const invalidate = useInvalidate(req.id);
  const list = useQuery({ queryKey: ["request", req.id, "estimates"], queryFn: () => api<Estimate[]>(`/requests/${req.id}/estimates`) });
  const [editing, setEditing] = useState<Estimate | "new" | null>(null);
  const [rejecting, setRejecting] = useState<Estimate | null>(null);
  const [reason, setReason] = useState("");
  const act = useMutation({
    mutationFn: ({ e, action, body }: { e: Estimate; action: string; body?: unknown }) =>
      api<Estimate>(`/estimates/${e.id}/${action}`, { method: "POST", body, headers: { "Idempotency-Key": newCommandId(action) } }),
    onSuccess: () => {
      invalidate();
      setRejecting(null);
      setReason("");
    },
  });
  const open = !["COMPLETED", "CLOSED", "CANCELED"].includes(req.status);
  const hasDraft = list.data?.some((e) => e.status === "DRAFT");
  return (
    <Card
      title={t("Estimates")}
      actions={
        isStaff && open && !hasDraft && list.data ? (
          <Button variant="secondary" onClick={() => setEditing("new")}>
            {t("+ New version")}
          </Button>
        ) : null
      }
    >
      <ErrorBanner error={list.error ?? act.error} />
      {!list.data ? (
        <Spinner />
      ) : list.data.length === 0 ? (
        <Empty>{t("No estimates. Work may start without approval.")}</Empty>
      ) : (
        <ol className="space-y-3">
          {[...list.data].reverse().map((e) => (
            <li key={e.id} className={cx("rounded border p-3", e.status === "SUPERSEDED" ? "border-slate-200 opacity-70" : "border-slate-300")}>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="font-medium">
                  {t("Version")} {e.version} · {label(e.status)}
                </p>
                <p className="font-semibold">{money(e.total, e.currency)}</p>
              </div>
              <table className="mt-2 w-full text-left text-xs">
                <tbody>
                  <tr>
                    <td>{t("Labor:")} {e.labor_minutes} {t("min ×")} {money(e.labor_rate)}{t("/h")}</td>
                    <td className="text-right">{money(e.labor_total)}</td>
                  </tr>
                  {e.lines.map((l) => (
                    <tr key={l.id}>
                      <td>
                        {l.description} · {l.quantity} × {money(l.unit_price)}
                      </td>
                      <td className="text-right">{money(l.line_total)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {e.decided_by_name && (
                <p className="mt-1 text-xs text-slate-600">
                  {label(e.status === "SUPERSEDED" && e.rejection_reason ? "REJECTED" : e.status)} {t("by")} {e.decided_by_name}
                  {e.rejection_reason && ` — “${e.rejection_reason}”`}
                </p>
              )}
              <div className="mt-2 flex flex-wrap gap-2">
                {isStaff && e.status === "DRAFT" && (
                  <>
                    <Button variant="secondary" onClick={() => setEditing(e)}>
                      {t("Edit draft")}
                    </Button>
                    <Button pending={act.isPending} onClick={() => act.mutate({ e, action: "submit" })}>
                      {t("Submit to requester")}
                    </Button>
                  </>
                )}
                {isStaff && (e.status === "AWAITING_APPROVAL" || e.status === "REJECTED") && (
                  <Button variant="secondary" pending={act.isPending} onClick={() => act.mutate({ e, action: "withdraw" })}>
                    {t("Withdraw")}
                  </Button>
                )}
                {role === "REQUESTER" && e.status === "AWAITING_APPROVAL" && (
                  <>
                    <Button pending={act.isPending} onClick={() => act.mutate({ e, action: "approve", body: { version: e.version } })}>
                      {t("Approve v")}{e.version} ({money(e.total)})
                    </Button>
                    <Button variant="danger" onClick={() => setRejecting(e)}>
                      {t("Reject")}
                    </Button>
                  </>
                )}
              </div>
            </li>
          ))}
        </ol>
      )}
      {editing && (
        <Modal open title={editing === "new" ? t("New estimate") : t("Edit draft v{n}", { n: editing.version })} onClose={() => setEditing(null)}>
          <EstimateEditor req={req} draft={editing === "new" ? null : editing} onDone={() => setEditing(null)} />
        </Modal>
      )}
      {rejecting && (
        <Modal open title={t("Reject estimate v{n}", { n: rejecting.version })} onClose={() => setRejecting(null)}>
          <form
            className="space-y-3"
            onSubmit={(ev) => {
              ev.preventDefault();
              if (reason.trim().length >= 3) act.mutate({ e: rejecting, action: "reject", body: { version: rejecting.version, reason } });
            }}
          >
            <ErrorBanner error={act.error} />
            <Field label={t("Reason (required)")}>{(p) => <textarea {...p} rows={3} className={inputCls} value={reason} onChange={(e) => setReason(e.target.value)} />}</Field>
            <div className="flex justify-end gap-2">
              <Button type="button" variant="ghost" onClick={() => setRejecting(null)}>
                {t("Back")}
              </Button>
              <Button type="submit" variant="danger" pending={act.isPending} disabled={reason.trim().length < 3}>
                {t("Reject")}
              </Button>
            </div>
          </form>
        </Modal>
      )}
    </Card>
  );
}

// Notes and files

export function Thumb({ f }: { f: FileInfo }) {
  return (
    <a href={f.url} target="_blank" rel="noreferrer" className="block">
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src={f.url} alt={`${label(f.kind)} photo: ${f.original_name}`} className="h-24 w-24 rounded border border-slate-200 object-cover" loading="lazy" />
    </a>
  );
}

export function NotesPanel({ req }: { req: RequestDetail }) {
  const { isStaff, role, tz } = useAuth();
  const qc = useQueryClient();
  const notes = useQuery({ queryKey: ["request", req.id, "notes"], queryFn: () => api<Note[]>(`/requests/${req.id}/notes`) });
  const files = useQuery({ queryKey: ["request", req.id, "files"], queryFn: () => api<FileInfo[]>(`/requests/${req.id}/files`) });
  const [body, setBody] = useState("");
  const [visibility, setVisibility] = useState<"PUBLIC" | "INTERNAL">("PUBLIC");
  const [image, setImage] = useState<File | null>(null);
  const [cmd, setCmd] = useState(() => newCommandId("note"));
  const canWrite = !["CLOSED", "CANCELED"].includes(req.status) && (isStaff || role === "REQUESTER" || req.allowed_actions.length > 0);
  const add = useMutation({
    mutationFn: async () => {
      const attachment_ids: string[] = [];
      if (image) {
        const form = new FormData();
        form.set("file", image);
        form.set("kind", "NOTE");
        form.set("client_command_id", `${cmd}-img`);
        attachment_ids.push((await api<FileInfo>(`/requests/${req.id}/files`, { form })).id);
      }
      return api<Note>(`/requests/${req.id}/notes`, { body: { client_command_id: cmd, body, visibility, attachment_ids } });
    },
    onSuccess: () => {
      setBody("");
      setImage(null);
      setCmd(newCommandId("note"));
      qc.invalidateQueries({ queryKey: ["request", req.id] });
    },
  });
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (body.trim() && !add.isPending) add.mutate();
  };
  const loose = files.data?.filter((f) => !f.note_id) ?? [];
  return (
    <Card title={t("Messages & evidence")}>
      {loose.length > 0 && (
        <div className="mb-3">
          <p className="mb-1 text-xs font-medium text-slate-600">{t("Photos")}</p>
          <div className="flex flex-wrap gap-2">
            {loose.map((f) => (
              <figure key={f.id} className="text-center text-xs">
                <Thumb f={f} />
                <figcaption>{label(f.kind)}</figcaption>
              </figure>
            ))}
          </div>
        </div>
      )}
      <ErrorBanner error={notes.error} />
      {notes.data?.length === 0 && <Empty>{t("No messages yet.")}</Empty>}
      <ol className="space-y-3">
        {notes.data?.map((n) => (
          <li key={n.id} className={cx("rounded border p-3 text-sm", n.visibility === "INTERNAL" ? "border-amber-300 bg-amber-50" : "border-slate-200")}>
            <p className="text-xs text-slate-600">
              <strong>{n.author_name}</strong> · {dateTime(n.created_at, tz)} {n.visibility === "INTERNAL" && "· 🔒 Internal (hidden from requester)"}
            </p>
            <p className="mt-1 whitespace-pre-wrap">{n.body}</p>
            {n.attachments.length > 0 && (
              <div className="mt-2 flex gap-2">
                {n.attachments.map((f) => (
                  <Thumb key={f.id} f={f} />
                ))}
              </div>
            )}
          </li>
        ))}
      </ol>
      {canWrite && (
        <form onSubmit={submit} className="mt-4 space-y-2">
          <ErrorBanner error={add.error} />
          <Field label={t("New message")}>{(p) => <textarea {...p} rows={3} className={inputCls} value={body} maxLength={5000} onChange={(e) => setBody(e.target.value)} />}</Field>
          <div className="flex flex-wrap items-center gap-3">
            {role !== "REQUESTER" && (
              <select aria-label={t("Visibility")} className={cx(inputCls, "w-auto")} value={visibility} onChange={(e) => setVisibility(e.target.value as "PUBLIC" | "INTERNAL")}>
                <option value="PUBLIC">{t("Visible to requester")}</option>
                <option value="INTERNAL">{t("Internal only")}</option>
              </select>
            )}
            <input aria-label={t("Attach photo")} type="file" accept="image/jpeg,image/png,image/webp" className="text-sm" onChange={(e) => setImage(e.target.files?.[0] ?? null)} />
            <Button type="submit" pending={add.isPending} disabled={!body.trim()}>
              {t("Send")}
            </Button>
          </div>
        </form>
      )}
    </Card>
  );
}

// Materials

export function MaterialsPanel({ req }: { req: RequestDetail }) {
  const { role, tz } = useAuth();
  const qc = useQueryClient();
  const usage = useQuery({ queryKey: ["request", req.id, "materials"], queryFn: () => api<Usage[]>(`/requests/${req.id}/materials`) });
  const isTech = role === "TECHNICIAN" && req.status === "IN_PROGRESS" && req.allowed_actions.includes("complete");
  const items = useQuery({ queryKey: ["inventory", "all"], queryFn: () => api<Page<InventoryItem>>("/inventory?page_size=100"), enabled: isTech });
  const [item, setItem] = useState("");
  const [qty, setQty] = useState("1");
  const [cmd, setCmd] = useState(() => newCommandId("usage"));
  const add = useMutation({
    mutationFn: () => api(`/requests/${req.id}/materials`, { body: { client_command_id: cmd, item_id: item, quantity: Number(qty) } }),
    onSuccess: () => {
      setCmd(newCommandId("usage"));
      setQty("1");
      qc.invalidateQueries({ queryKey: ["request", req.id] });
      qc.invalidateQueries({ queryKey: ["inventory"] });
    },
  });
  const total = usage.data?.reduce((a, u) => a + u.total, 0) ?? 0;
  return (
    <Card title={t("Materials used")}>
      <ErrorBanner error={usage.error} />
      {usage.data?.length === 0 ? (
        <Empty>{t("No materials recorded.")}</Empty>
      ) : (
        <table className="w-full text-left text-sm">
          <tbody>
            {usage.data?.map((u) => (
              <tr key={u.id} className="border-b border-slate-100">
                <td className="py-1">
                  {u.item_code} · {u.item_name}
                </td>
                <td>
                  {u.quantity} {u.unit} × {money(u.unit_price_snapshot)}
                </td>
                <td className="text-right">{money(u.total)}</td>
                <td className="text-right text-xs text-slate-500">{dateTime(u.created_at, tz)}</td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr>
              <td colSpan={2} className="pt-1 font-medium">
                {t("Total")}
              </td>
              <td className="text-right font-medium">{money(total)}</td>
            </tr>
          </tfoot>
        </table>
      )}
      {isTech && (
        <form
          className="mt-3 flex flex-wrap items-end gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            if (item && Number(qty) > 0 && !add.isPending) add.mutate();
          }}
        >
          <ErrorBanner error={add.error} />
          <Field label={t("Item")}>
            {(p) => (
              <select {...p} className={inputCls} value={item} onChange={(e) => setItem(e.target.value)}>
                <option value="">{t("Select…")}</option>
                {items.data?.items
                  .filter((i) => i.is_active)
                  .map((i) => (
                    <option key={i.id} value={i.id} disabled={i.quantity === 0}>
                      {i.code} · {i.name} — {i.quantity} {i.unit} {t("in stock")}
                    </option>
                  ))}
              </select>
            )}
          </Field>
          <Field label={t("Quantity")}>{(p) => <input {...p} type="number" min={1} className={cx(inputCls, "w-24")} value={qty} onChange={(e) => setQty(e.target.value)} />}</Field>
          <Button type="submit" pending={add.isPending} disabled={!item || !(Number(qty) > 0)}>
            {t("Record usage")}
          </Button>
        </form>
      )}
    </Card>
  );
}

// Activity and feedback

const ACTION_TEXT: Record<string, string> = {
  "request.created": "Request created",
  "request.status_changed": "Status changed",
  "request.priority_changed": "Priority changed",
  "request.category_changed": "Category changed",
  "request.sla_escalated": "SLA escalated",
  "request.duplicate_linked": "Linked as duplicate",
  "assignment.created": "Technician assigned",
  "estimate.created": "Estimate drafted",
  "estimate.updated": "Estimate draft edited",
  "estimate.submitted": "Estimate submitted",
  "estimate.approved": "Estimate approved",
  "estimate.rejected": "Estimate rejected",
  "estimate.withdrawn": "Estimate withdrawn",
  "note.created": "Message added",
  "file.uploaded": "Photo uploaded",
  "material.consumed": "Material used",
  "feedback.created": "Feedback left",
};

function describe(a: Activity): string {
  const after = a.after ?? {};
  const before = a.before ?? {};
  const parts: string[] = [];
  if (before.status && after.status) parts.push(`${label(String(before.status))} → ${label(String(after.status))}`);
  if (a.action === "request.priority_changed") parts.push(`${before.priority} → ${after.priority}`);
  if (after.version) parts.push(`v${after.version}`);
  if (after.total !== undefined && a.action.startsWith("estimate")) parts.push(money(Number(after.total)));
  if (after.quantity !== undefined) parts.push(`${t("qty")} ${after.quantity}`);
  if (after.rating) parts.push(`${after.rating}/5`);
  if (after.reason) parts.push(`“${after.reason}”`);
  return parts.join(" · ");
}

export function ActivityPanel({ req }: { req: RequestDetail }) {
  const { tz } = useAuth();
  const q = useQuery({ queryKey: ["request", req.id, "activity"], queryFn: () => api<Activity[]>(`/requests/${req.id}/activity`) });
  return (
    <Card title={t("Activity")}>
      <ErrorBanner error={q.error} />
      <ol className="relative space-y-2 border-l border-slate-200 pl-4">
        {q.data?.map((a) => (
          <li key={a.id} className="text-sm">
            <span className="absolute -left-1.5 mt-1.5 h-3 w-3 rounded-full border border-white bg-indigo-500" aria-hidden />
            <p>
              <strong>{t(ACTION_TEXT[a.action] ?? a.action)}</strong> {describe(a)}
            </p>
            <p className="text-xs text-slate-500">
              {dateTime(a.at, tz)} · {a.actor_name ?? t("System")}
            </p>
          </li>
        ))}
      </ol>
    </Card>
  );
}

export function FeedbackPanel({ req }: { req: RequestDetail }) {
  const { role } = useAuth();
  const qc = useQueryClient();
  const q = useQuery({
    queryKey: ["request", req.id, "feedback"],
    queryFn: () => api<Feedback>(`/requests/${req.id}/feedback`).catch(() => null),
  });
  const [rating, setRating] = useState(5);
  const [comment, setComment] = useState("");
  const send = useMutation({
    mutationFn: () => api(`/requests/${req.id}/feedback`, { body: { rating, comment } }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["request", req.id] }),
  });
  if (!["COMPLETED", "CLOSED"].includes(req.status)) return null;
  if (q.data)
    return (
      <Card title={t("Feedback")}>
        <p className="text-sm">
          <span aria-label={`${q.data.rating} out of 5`}>{"★".repeat(q.data.rating) + "☆".repeat(5 - q.data.rating)}</span> {q.data.comment}
        </p>
      </Card>
    );
  if (role !== "REQUESTER" || q.isLoading) return null;
  return (
    <Card title={t("How did we do?")}>
      <form
        className="space-y-2"
        onSubmit={(e) => {
          e.preventDefault();
          if (!send.isPending) send.mutate();
        }}
      >
        <ErrorBanner error={send.error} />
        <fieldset className="flex gap-1">
          <legend className="sr-only">{t("Rating")}</legend>
          {[1, 2, 3, 4, 5].map((n) => (
            <label key={n} className="cursor-pointer text-2xl">
              <input type="radio" name="rating" value={n} checked={rating === n} onChange={() => setRating(n)} className="sr-only" />
              <span aria-label={`${n} star${n > 1 ? "s" : ""}`} className={n <= rating ? "text-amber-500" : "text-slate-300"}>
                ★
              </span>
            </label>
          ))}
        </fieldset>
        <Field label={t("Comment (optional)")}>{(p) => <textarea {...p} rows={2} className={inputCls} value={comment} onChange={(e) => setComment(e.target.value)} />}</Field>
        <Button type="submit" pending={send.isPending}>
          {t("Send feedback")}
        </Button>
      </form>
    </Card>
  );
}
