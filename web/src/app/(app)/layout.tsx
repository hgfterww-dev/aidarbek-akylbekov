"use client";

import { LangSwitch, t } from "@/lib/i18n";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { cx, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth, useLiveUpdates } from "@/lib/auth";
import { label } from "@/lib/format";
import type { Role } from "@/lib/types";

const NAV: { href: string; text: string; roles: Role[] }[] = [
  { href: "/", text: "Overview & reports", roles: ["ADMIN", "DISPATCHER"] },
  { href: "/requests", text: "Requests", roles: ["ADMIN", "DISPATCHER", "REQUESTER", "TECHNICIAN"] },
  { href: "/requests/new", text: "New request", roles: ["REQUESTER", "ADMIN", "DISPATCHER"] },
  { href: "/schedule", text: "Schedule", roles: ["ADMIN", "DISPATCHER", "TECHNICIAN"] },
  { href: "/properties", text: "Properties & assets", roles: ["ADMIN", "DISPATCHER"] },
  { href: "/inventory", text: "Inventory", roles: ["ADMIN", "DISPATCHER", "TECHNICIAN"] },
  { href: "/maintenance", text: "Maintenance plans", roles: ["ADMIN", "DISPATCHER"] },
  { href: "/admin", text: "Administration", roles: ["ADMIN"] },
  { href: "/notifications", text: "Notifications", roles: ["ADMIN", "DISPATCHER", "REQUESTER", "TECHNICIAN"] },
];

export default function AppLayout({ children }: { children: ReactNode }) {
  const { me, membership, role, logout } = useAuth();
  const router = useRouter();
  const path = usePathname();
  const [menuPath, setMenuPath] = useState<string | null>(null);
  const menuOpen = menuPath === path;
  const live = useLiveUpdates(!!membership);
  const unread = useQuery({
    queryKey: ["notifications", "count"],
    queryFn: () => api<{ unread_count: number }>("/notifications/unread-count"),
    enabled: !!membership,
    refetchInterval: 60_000,
  });

  useEffect(() => {
    if (me === null) router.replace("/login");
    else if (me && !me.current_organization_id) router.replace("/select-org");
  }, [me, router]);

  if (!me || !membership || !role) return <Spinner text={t("Checking your session…")} />;

  const items = NAV.filter((n) => n.roles.includes(role));
  const active = (href: string) => (href === "/" ? path === "/" : path === href || path.startsWith(`${href}/`)) && !(href === "/requests" && path === "/requests/new");

  return (
    <div className="min-h-screen md:flex">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded focus:bg-white focus:p-2">
        {t("Skip to content")}
      </a>
      <header className="flex items-center justify-between border-b border-slate-200 bg-white p-3 md:hidden">
        <span className="font-semibold">{t("FixFlow")}</span>
        <button
          className="rounded border border-slate-300 px-3 py-1 text-sm"
          aria-expanded={menuOpen}
          aria-controls="sidebar"
          onClick={() => setMenuPath(menuOpen ? null : path)}
        >
          {t("Menu")}
        </button>
      </header>
      <aside
        id="sidebar"
        className={cx("w-full shrink-0 border-r border-slate-200 bg-white md:block md:w-60", menuOpen ? "block" : "hidden")}
      >
        <div className="hidden p-4 md:block">
          <p className="text-lg font-semibold">{t("FixFlow")}</p>
        </div>
        <div className="border-b border-slate-200 px-4 pb-3 text-sm">
          <p className="font-medium">{membership.organization_name}</p>
          <p className="text-slate-600">
            {me.user.full_name} · {label(role)}
          </p>
          <p className="mt-1 text-xs text-slate-500" aria-live="polite">
            <span aria-hidden>{live === "live" ? "🟢" : live === "connecting" ? "🟡" : "🔴"}</span> {t("Live updates:")} {live}
          </p>
        </div>
        <nav aria-label={t("Main")} className="flex flex-col p-2">
          {items.map((n) => (
            <Link
              key={n.href}
              href={n.href}
              aria-current={active(n.href) ? "page" : undefined}
              className={cx(
                "flex items-center justify-between rounded px-3 py-2 text-sm",
                active(n.href) ? "bg-indigo-50 font-semibold text-indigo-800" : "text-slate-700 hover:bg-slate-100",
              )}
            >
              {t(n.text)}
              {n.href === "/notifications" && !!unread.data?.unread_count && (
                <span className="rounded-full bg-red-600 px-2 text-xs text-white" aria-label={`${unread.data.unread_count} unread`}>
                  {unread.data.unread_count}
                </span>
              )}
            </Link>
          ))}
        </nav>
        <div className="flex flex-col gap-1 border-t border-slate-200 p-2 text-sm">
          {me.memberships.length > 1 && (
            <Link href="/select-org" className="rounded px-3 py-2 text-slate-700 hover:bg-slate-100">
              {t("Switch organization")}
            </Link>
          )}
          <button className="rounded px-3 py-2 text-left text-slate-700 hover:bg-slate-100" onClick={() => logout().then(() => router.replace("/login"))}>
            {t("Sign out")}
          </button>
          <LangSwitch className="rounded px-3 py-2 text-left text-slate-700 hover:bg-slate-100" />
        </div>
      </aside>
      <main id="main" className="min-w-0 flex-1 p-4 md:p-6">
        {children}
      </main>
    </div>
  );
}
