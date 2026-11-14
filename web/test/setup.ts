import { GlobalRegistrator } from "@happy-dom/global-registrator";
import { afterEach, beforeEach, mock } from "bun:test";
import { createElement, type ReactNode } from "react";

GlobalRegistrator.register({ url: "http://localhost:3000/" });

export const nav = {
  path: "/",
  search: new URLSearchParams(),
  params: {} as Record<string, string>,
  replace: mock((_url: string) => {}),
  push: mock((_url: string) => {}),
  back: mock(() => {}),
};

mock.module("next/navigation", () => ({
  useRouter: () => ({ replace: nav.replace, push: nav.push, back: nav.back, refresh: () => {}, prefetch: () => {} }),
  usePathname: () => nav.path,
  useSearchParams: () => nav.search,
  useParams: () => nav.params,
}));

mock.module("next/link", () => ({
  default: ({ href, children, ...rest }: { href: string; children: ReactNode }) => createElement("a", { href, ...rest }, children),
}));

class FakeEventSource {
  onerror: (() => void) | null = null;
  constructor(public url: string) {}
  addEventListener() {}
  close() {}
}
globalThis.EventSource = FakeEventSource as unknown as typeof EventSource;

export interface Call {
  method: string;
  path: string;
  body: unknown;
}

type Handler = (call: Call) => { status?: number; body?: unknown } | undefined;

export const calls: Call[] = [];
let handler: Handler = () => undefined;

/** Routes fetch calls to `fn`; unknown routes answer 404 so a missing stub fails loudly. */
export function serve(fn: Handler) {
  handler = fn;
}

beforeEach(async () => {
  await new Promise((r) => setTimeout(r, 50));
  calls.length = 0;
  nav.path = "/";
  nav.search = new URLSearchParams();
  nav.params = {};
  nav.replace.mockClear();
  nav.push.mockClear();
  globalThis.fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(String(input), "http://localhost:3000");
    const call: Call = {
      method: init?.method ?? "GET",
      path: url.pathname.replace(/^\/api\/v1/, "") + url.search,
      body: typeof init?.body === "string" ? JSON.parse(init.body) : init?.body ?? null,
    };
    calls.push(call);
    const res = handler(call) ?? { status: 404, body: { code: "not_found", message: `No stub for ${call.path}`, details: null } };
    return new Response(res.body === undefined ? null : JSON.stringify(res.body), {
      status: res.status ?? 200,
      headers: { "Content-Type": "application/json" },
    });
  }) as typeof fetch;
});

afterEach(async () => {
  (await import("@testing-library/react")).cleanup();
  await new Promise((r) => setTimeout(r, 50));
});

