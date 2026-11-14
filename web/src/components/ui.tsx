"use client";

import { t } from "@/lib/i18n";
import Link from "next/link";
import { useEffect, useId, useRef, type ButtonHTMLAttributes, type ReactNode } from "react";
import { errorText } from "@/lib/api";
import { duration, label } from "@/lib/format";
import type { Priority, RequestStatus, Sla } from "@/lib/types";

const cx = (...c: (string | false | null | undefined)[]) => c.filter(Boolean).join(" ");

type Variant = "primary" | "secondary" | "danger" | "ghost";
const VARIANTS: Record<Variant, string> = {
  primary: "bg-indigo-700 text-white hover:bg-indigo-800",
  secondary: "bg-white text-slate-800 border border-slate-300 hover:bg-slate-50",
  danger: "bg-red-700 text-white hover:bg-red-800",
  ghost: "text-slate-700 hover:bg-slate-100",
};

export function Button({
  variant = "primary",
  pending,
  children,
  className,
  ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; pending?: boolean }) {
  return (
    <button
      {...rest}
      disabled={rest.disabled || pending}
      aria-busy={pending || undefined}
      className={cx(
        "inline-flex items-center justify-center gap-2 rounded-md px-3 py-2 text-sm font-medium",
        "focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600",
        "disabled:cursor-not-allowed disabled:opacity-50",
        VARIANTS[variant],
        className,
      )}
    >
      {pending && <span className="h-3 w-3 animate-spin rounded-full border-2 border-current border-t-transparent" />}
      {children}
    </button>
  );
}

export function Field({
  label: text,
  error,
  hint,
  children,
}: {
  label: string;
  error?: string;
  hint?: string;
  children: (props: { id: string; "aria-invalid": boolean; "aria-describedby"?: string }) => ReactNode;
}) {
  const id = useId();
  const desc = error ? `${id}-err` : hint ? `${id}-hint` : undefined;
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="text-sm font-medium text-slate-800">
        {text}
      </label>
      {children({ id, "aria-invalid": !!error, "aria-describedby": desc })}
      {hint && !error && (
        <p id={`${id}-hint`} className="text-xs text-slate-500">
          {hint}
        </p>
      )}
      {error && (
        <p id={`${id}-err`} role="alert" className="text-xs text-red-700">
          {error}
        </p>
      )}
    </div>
  );
}

export const inputCls =
  "w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 " +
  "focus-visible:outline focus-visible:outline-2 focus-visible:outline-indigo-600 aria-[invalid=true]:border-red-600";

export function Card({ title, actions, children, className }: { title?: ReactNode; actions?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={cx("rounded-lg border border-slate-200 bg-white p-4 shadow-sm", className)}>
      {(title || actions) && (
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          {title && <h2 className="text-base font-semibold text-slate-900">{title}</h2>}
          {actions}
        </div>
      )}
      {children}
    </section>
  );
}

export function ErrorBanner({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  if (!error) return null;
  return (
    <div role="alert" className="flex flex-wrap items-center gap-3 rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-800">
      <span>⚠ {errorText(error)}</span>
      {onRetry && (
        <Button variant="secondary" onClick={onRetry}>
          {t("Retry")}
        </Button>
      )}
    </div>
  );
}

export function Spinner({ text = t("Loading…") }: { text?: string }) {
  return (
    <p role="status" className="flex items-center gap-2 p-4 text-sm text-slate-600">
      <span className="h-4 w-4 animate-spin rounded-full border-2 border-indigo-600 border-t-transparent" />
      {text}
    </p>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="rounded-md border border-dashed border-slate-300 p-6 text-center text-sm text-slate-500">{children}</p>;
}

const STATUS_STYLE: Record<RequestStatus, string> = {
  SUBMITTED: "bg-sky-100 text-sky-900",
  TRIAGED: "bg-violet-100 text-violet-900",
  SCHEDULED: "bg-indigo-100 text-indigo-900",
  ACCEPTED: "bg-blue-100 text-blue-900",
  IN_PROGRESS: "bg-amber-100 text-amber-900",
  BLOCKED: "bg-orange-200 text-orange-950",
  COMPLETED: "bg-emerald-100 text-emerald-900",
  REOPENED: "bg-rose-100 text-rose-900",
  CLOSED: "bg-slate-200 text-slate-800",
  CANCELED: "bg-slate-100 text-slate-600 line-through",
};

export function StatusBadge({ status }: { status: RequestStatus }) {
  return <span className={cx("rounded px-2 py-0.5 text-xs font-medium", STATUS_STYLE[status])}>{label(status)}</span>;
}

const PRIO: Record<Priority, string> = { HIGH: "▲ High", NORMAL: "● Normal", LOW: "▼ Low" };
export function PriorityBadge({ priority }: { priority: Priority }) {
  return (
    <span className={cx("text-xs font-medium", priority === "HIGH" ? "text-red-700" : priority === "LOW" ? "text-slate-500" : "text-slate-700")}>
      {PRIO[priority]}
    </span>
  );
}

export function SlaBadge({ sla, terminal }: { sla: Sla; terminal?: boolean }) {
  const style =
    sla.state === "OVERDUE" ? "bg-red-100 text-red-900" : sla.state === "AT_RISK" ? "bg-amber-100 text-amber-900" : "bg-emerald-50 text-emerald-900";
  const icon = sla.state === "OVERDUE" ? "⛔" : sla.state === "AT_RISK" ? "⚠" : "✓";
  const text = sla.paused
    ? `Paused · ${duration(sla.remaining_minutes)} left`
    : sla.state === "OVERDUE"
      ? `Overdue${terminal ? "" : ` by ${duration(-sla.remaining_minutes)}`}`
      : `${label(sla.state)} · ${duration(sla.remaining_minutes)} left`;
  return (
    <span className={cx("whitespace-nowrap rounded px-2 py-0.5 text-xs font-medium", sla.paused ? "bg-slate-100 text-slate-700" : style)}>
      <span aria-hidden>{sla.paused ? "⏸" : icon}</span> {text}
    </span>
  );
}

export function Pagination({ page, pageSize, total, onPage }: { page: number; pageSize: number; total: number; onPage: (p: number) => void }) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  return (
    <nav aria-label={t("Pagination")} className="flex items-center justify-between gap-2 pt-3 text-sm text-slate-600">
      <span>
        {total === 0 ? t("No results") : `${(page - 1) * pageSize + 1}–${Math.min(page * pageSize, total)} of ${total}`}
      </span>
      <div className="flex gap-2">
        <Button variant="secondary" disabled={page <= 1} onClick={() => onPage(page - 1)}>
          {t("← Previous")}
        </Button>
        <span className="self-center">
          {t("Page")} {page} / {pages}
        </span>
        <Button variant="secondary" disabled={page >= pages} onClick={() => onPage(page + 1)}>
          {t("Next →")}
        </Button>
      </div>
    </nav>
  );
}

export function Modal({ open, title, onClose, children }: { open: boolean; title: string; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open]);
  return (
    <dialog
      ref={ref}
      onClose={onClose}
      aria-label={title}
      className="m-auto w-[min(36rem,calc(100vw-2rem))] rounded-lg p-0 shadow-xl backdrop:bg-slate-900/40"
    >
      {open && (
        <div className="p-5">
          <div className="mb-4 flex items-start justify-between gap-4">
            <h2 className="text-lg font-semibold">{title}</h2>
            <button aria-label={t("Close")} onClick={onClose} className="rounded px-2 text-xl leading-none hover:bg-slate-100">
              ×
            </button>
          </div>
          {children}
        </div>
      )}
    </dialog>
  );
}

export function TextLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <Link href={href} className="font-medium text-indigo-700 underline-offset-2 hover:underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-indigo-600">
      {children}
    </Link>
  );
}

export function Stat({ label: text, value, hint }: { label: string; value: ReactNode; hint?: string }) {
  return (
    <div className="rounded-lg border border-slate-200 bg-white p-4">
      <p className="text-xs uppercase tracking-wide text-slate-500">{text}</p>
      <p className="mt-1 text-2xl font-semibold text-slate-900">{value}</p>
      {hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>}
    </div>
  );
}

export { cx };
