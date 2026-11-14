"use client";

import { t } from "@/lib/i18n";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";
import { Button, Card, cx, Empty, ErrorBanner, Pagination, Spinner } from "@/components/ui";
import { api, qs } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { dateTime } from "@/lib/format";
import type { NotificationPage } from "@/lib/types";

export default function NotificationsPage() {
  const { tz } = useAuth();
  const qc = useQueryClient();
  const [page, setPage] = useState(1);
  const [unreadOnly, setUnreadOnly] = useState(false);
  const q = useQuery({
    queryKey: ["notifications", page, unreadOnly],
    queryFn: () => api<NotificationPage>(`/notifications${qs({ page, page_size: 20, unread_only: unreadOnly || undefined })}`),
    placeholderData: keepPreviousData,
  });
  const done = () => qc.invalidateQueries({ queryKey: ["notifications"] });
  const read = useMutation({ mutationFn: (id: string) => api(`/notifications/${id}/read`, { method: "POST" }), onSuccess: done });
  const readAll = useMutation({ mutationFn: () => api("/notifications/read-all", { method: "POST" }), onSuccess: done });

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-2xl font-semibold">{t("Notifications")} {q.data ? `(${q.data.unread_count} unread)` : ""}</h1>
        <div className="flex gap-2">
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={unreadOnly} onChange={(e) => (setUnreadOnly(e.target.checked), setPage(1))} /> {t("Unread only")}
          </label>
          <Button variant="secondary" pending={readAll.isPending} disabled={!q.data?.unread_count} onClick={() => readAll.mutate()}>
            {t("Mark all as read")}
          </Button>
        </div>
      </div>
      <ErrorBanner error={q.error ?? read.error ?? readAll.error} />
      {!q.data ? (
        <Spinner />
      ) : q.data.items.length === 0 ? (
        <Empty>{t("You are all caught up.")}</Empty>
      ) : (
        <Card>
          <ul className="divide-y divide-slate-100">
            {q.data.items.map((n) => (
              <li key={n.id} className={cx("flex flex-wrap items-start justify-between gap-2 p-2", !n.read_at && "bg-indigo-50/50")}>
                <div>
                  <p className={cx("text-sm", !n.read_at && "font-semibold")}>
                    {!n.read_at && <span className="sr-only">{t("Unread:")} </span>}
                    {!n.read_at && <span aria-hidden>● </span>}
                    {n.request_id ? <Link className="underline-offset-2 hover:underline" href={`/requests/${n.request_id}`} onClick={() => !n.read_at && read.mutate(n.id)}>{n.title}</Link> : n.title}
                  </p>
                  {n.body && <p className="text-xs text-slate-600">{n.body}</p>}
                  <p className="text-xs text-slate-500">{dateTime(n.created_at, tz)}</p>
                </div>
                {!n.read_at && (
                  <Button variant="ghost" onClick={() => read.mutate(n.id)}>
                    {t("Mark as read")}
                  </Button>
                )}
              </li>
            ))}
          </ul>
          <Pagination page={page} pageSize={20} total={q.data.total} onPage={setPage} />
        </Card>
      )}
    </div>
  );
}
