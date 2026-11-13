"use client";

import { MutationCache, QueryCache, QueryClient, QueryClientProvider, useQuery, useQueryClient } from "@tanstack/react-query";
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { api, ApiError } from "./api";
import type { LoginResult, Me, Membership, Role } from "./types";

function makeClient(onUnauthorized: () => void): QueryClient {
  const handle = (e: unknown) => {
    if (e instanceof ApiError && e.status === 401) onUnauthorized();
  };
  return new QueryClient({
    queryCache: new QueryCache({ onError: handle }),
    mutationCache: new MutationCache({ onError: handle }),
    defaultOptions: {
      queries: {
        staleTime: 10_000,
        retry: (count, e) => !(e instanceof ApiError && e.status >= 400 && e.status < 500) && count < 2,
      },
    },
  });
}

export function Providers({ children }: { children: ReactNode }) {
  const [client] = useState(() => {
    const c: QueryClient = makeClient(() => {
      c.setQueryData(["me"], null);
    });
    return c;
  });
  return (
    <QueryClientProvider client={client}>
      <AuthProvider>{children}</AuthProvider>
    </QueryClientProvider>
  );
}

interface AuthValue {
  me: Me | null | undefined;
  membership: Membership | null;
  role: Role | null;
  tz: string;
  isStaff: boolean;
  login: (email: string, password: string) => Promise<Me>;
  logout: () => Promise<void>;
  selectOrg: (organizationId: string) => Promise<Me>;
}

const AuthContext = createContext<AuthValue | null>(null);

async function fetchMe(): Promise<Me | null> {
  try {
    return await api<Me>("/auth/me");
  } catch (e) {
    if (e instanceof ApiError && e.status === 401) return null;
    throw e;
  }
}

function AuthProvider({ children }: { children: ReactNode }) {
  const qc = useQueryClient();
  const { data: me } = useQuery({ queryKey: ["me"], queryFn: fetchMe, staleTime: 60_000, retry: false });
  const membership = me?.memberships.find((m) => m.organization_id === me.current_organization_id) ?? null;

  const reset = (next: Me | null) => {
    // Drop every cached server response of the previous user/organization (WEB-07), but keep the "me"
    // query object itself so mounted observers see the new session.
    const notMe = { predicate: (q: { queryKey: readonly unknown[] }) => q.queryKey[0] !== "me" };
    void qc.cancelQueries(notMe);
    qc.removeQueries(notMe);
    qc.setQueryData(["me"], next);
  };

  const value: AuthValue = {
    me,
    membership,
    role: membership?.role ?? null,
    tz: membership?.timezone ?? "Asia/Bishkek",
    isStaff: membership?.role === "ADMIN" || membership?.role === "DISPATCHER",
    async login(email, password) {
      const r = await api<LoginResult>("/auth/login", { body: { email, password, client: "web" } });
      const { token: _t, csrf_token: _c, ...next } = r;
      reset(next);
      return next;
    },
    async logout() {
      try {
        await api("/auth/logout", { method: "POST" });
      } finally {
        reset(null);
      }
    },
    async selectOrg(organizationId) {
      const next = await api<Me>("/auth/organization", { body: { organization_id: organizationId } });
      reset(next);
      return next;
    },
  };
  return <AuthContext value={value}>{children}</AuthContext>;
}

export function useAuth(): AuthValue {
  const v = useContext(AuthContext);
  if (!v) throw new Error("useAuth outside provider");
  return v;
}

export function useLiveUpdates(enabled: boolean): "live" | "connecting" | "offline" {
  const qc = useQueryClient();
  const [state, setState] = useState<"live" | "connecting" | "offline">("connecting");
  useEffect(() => {
    if (!enabled) return;
    let es: EventSource | null = null;
    let closed = false;
    let hadError = false;
    const names = [
      "request.created",
      "request.status_changed",
      "request.priority_changed",
      "request.category_changed",
      "request.sla_escalated",
      "request.duplicate_linked",
      "assignment.created",
      "estimate.submitted",
      "estimate.approved",
      "estimate.rejected",
      "estimate.withdrawn",
      "note.created",
      "material.consumed",
      "file.uploaded",
      "feedback.created",
    ];
    const open = () => {
      if (closed) return;
      setState("connecting");
      es = new EventSource("/api/v1/events?timeout=300");
      es.addEventListener("ready", () => {
        setState("live");
        if (hadError) qc.invalidateQueries();
        hadError = false;
      });
      const onRequest = (ev: MessageEvent<string>) => {
        const data = JSON.parse(ev.data) as { request_id?: string };
        qc.invalidateQueries({ queryKey: ["requests"] });
        qc.invalidateQueries({ queryKey: ["dashboard"] });
        qc.invalidateQueries({ queryKey: ["schedule"] });
        if (data.request_id) qc.invalidateQueries({ queryKey: ["request", data.request_id] });
      };
      names.forEach((n) => es?.addEventListener(n, onRequest as EventListener));
      es.addEventListener("notification", () => qc.invalidateQueries({ queryKey: ["notifications"] }));
      es.addEventListener("reconnect", () => {
        es?.close();
        hadError = true;
        open();
      });
      es.addEventListener("session_expired", () => {
        es?.close();
        closed = true;
        qc.setQueryData(["me"], null);
      });
      es.onerror = () => {
        hadError = true;
        setState("offline");
      };
    };
    open();
    return () => {
      closed = true;
      es?.close();
    };
  }, [enabled, qc]);
  return enabled ? state : "offline";
}
