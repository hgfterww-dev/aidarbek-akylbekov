import { screen } from "@testing-library/react";
import { expect, test } from "bun:test";
import AssetPage from "@/app/(app)/assets/[id]/page";
import { me, renderApp, serve } from "./helpers";
import { nav } from "./setup";

const sla = { budget_minutes: 480, due_at: "2026-11-16T09:00:00Z", remaining_minutes: 60, state: "AT_RISK", paused: false };
const open = {
  id: "r2",
  number: 12,
  title: "Pump is noisy again",
  status: "SCHEDULED",
  priority: "HIGH",
  category: { id: "c1", name: "Plumbing" },
  property: { id: "p1", name: "School No. 61" },
  address: "Toktonalieva 4",
  technician: { id: "t1", name: "Azamat Plumber" },
  created_at: "2026-11-13T10:00:00Z",
  sla,
};

test("asset page shows open work, last service, next maintenance and history details", async () => {
  serve((c) => {
    if (c.path === "/auth/me") return { body: me("DISPATCHER") };
    if (c.path === "/notifications/unread-count") return { body: { unread_count: 0 } };
    if (c.path === "/assets/a1/history")
      return {
        body: {
          asset: { id: "a1", property_id: "p1", category_id: null, code: "BFS-003", name: "Boiler room pump", asset_type: "Pump", serial_number: "SN-1", installed_on: "2020-05-01", status: "ACTIVE", notes: "" },
          property: { id: "p1", name: "School No. 61", address: "Toktonalieva 4" },
          open_requests: [open],
          requests: [open],
          last_completed: null,
          next_maintenance: { plan_id: "m1", title: "Pump inspection", occurrence_date: "2026-12-01" },
          history: [
            {
              request_id: "r1",
              number: 7,
              title: "Pump leak",
              status: "CLOSED",
              serviced_at: "2026-10-01T08:00:00Z",
              technician_name: "Kanat HVAC",
              outcome: "Replaced the pump seal",
              materials: [{ item_code: "GSK", item_name: "Gasket", unit: "pcs", quantity: 2, total: 5100 }],
              materials_total: 5100,
              attachments: [],
            },
          ],
          currency: "KGS",
        },
      };
  });
  nav.params = { id: "a1" };
  renderApp(<AssetPage />);

  expect(await screen.findByRole("heading", { name: "BFS-003 · Boiler room pump" })).toBeTruthy();
  expect(screen.getAllByRole("link", { name: "#12 Pump is noisy again" })).toHaveLength(2);
  expect(screen.getByText("2026-12-01")).toBeTruthy();
  expect(screen.getByText("Pump inspection")).toBeTruthy();
  expect(screen.getByText("Never")).toBeTruthy();
  expect(screen.getByText("Outcome: Replaced the pump seal")).toBeTruthy();
  expect(screen.getByText(/2 pcs Gasket/)).toBeTruthy();
});
