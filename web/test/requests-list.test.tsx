import { fireEvent, screen } from "@testing-library/react";
import { expect, test } from "bun:test";
import RequestsPage from "@/app/(app)/requests/page";
import { calls, me, page, renderApp, serve } from "./helpers";
import { nav } from "./setup";

const item = (n: number, title: string, priority: string) => ({
  id: `r${n}`,
  number: n,
  title,
  status: "TRIAGED",
  priority,
  category: { id: "c1", name: "Plumbing" },
  property: { id: "p1", name: "School No. 61" },
  address: "Toktonalieva 4",
  technician: null,
  created_at: "2026-11-13T10:00:00Z",
  sla: { budget_minutes: 480, due_at: "2026-11-16T09:00:00Z", remaining_minutes: 120, state: "ON_TRACK", paused: false },
});

test("filters from the URL are sent to the server and changing a filter updates the URL", async () => {
  nav.path = "/requests";
  nav.search = new URLSearchParams("status=TRIAGED&q=leak&page=2");
  serve((c) => {
    if (c.path === "/auth/me") return { body: me("DISPATCHER") };
    if (c.path.startsWith("/requests?")) return { body: { ...page([item(12, "Leaking pipe", "HIGH")]), total: 21, page: 2 } };
    if (c.path.startsWith("/categories")) return { body: [] };
    if (c.path.startsWith("/technicians")) return { body: [] };
  });
  renderApp(<RequestsPage />);

  expect(await screen.findByText("Leaking pipe")).toBeTruthy();
  const listCall = calls.find((c) => c.path.startsWith("/requests?"))!;
  const sent = new URLSearchParams(listCall.path.split("?")[1]);
  expect(sent.get("status")).toBe("TRIAGED");
  expect(sent.get("q")).toBe("leak");
  expect(sent.get("page")).toBe("2");
  expect(sent.get("page_size")).toBe("20");

  fireEvent.change(screen.getByLabelText("Priority"), { target: { value: "HIGH" } });
  expect(nav.replace.mock.calls).toHaveLength(1);
  const next = new URLSearchParams(nav.replace.mock.calls[0][0].split("?")[1]);
  expect(next.get("priority")).toBe("HIGH");
  expect(next.get("status")).toBe("TRIAGED");
  expect(next.get("page")).toBeNull();
});
