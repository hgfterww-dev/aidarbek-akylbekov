import { fireEvent, screen, waitFor } from "@testing-library/react";
import { expect, test } from "bun:test";
import NotificationsPage from "@/app/(app)/notifications/page";
import { calls, me, renderApp, serve } from "./helpers";

test("marking a notification as read refreshes the list from the server", async () => {
  let readAt: string | null = null;
  serve((c) => {
    if (c.path === "/auth/me") return { body: me("TECHNICIAN") };
    if (c.method === "POST" && c.path === "/notifications/n1/read") {
      readAt = "2026-11-14T08:00:00Z";
      return { body: { id: "n1", read_at: readAt } };
    }
    if (c.path.startsWith("/notifications?")) {
      return {
        body: {
          items: [
            { id: "n1", kind: "assignment.created", title: "New assignment: Leaking pipe", body: "", request_id: null, read_at: readAt, created_at: "2026-11-14T07:00:00Z" },
          ],
          total: 1,
          page: 1,
          page_size: 20,
          unread_count: readAt ? 0 : 1,
        },
      };
    }
  });
  renderApp(<NotificationsPage />);

  expect(await screen.findByRole("heading", { name: "Notifications (1 unread)" })).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Mark as read" }));

  expect(await screen.findByRole("heading", { name: "Notifications (0 unread)" })).toBeTruthy();
  await waitFor(() => expect(screen.queryByRole("button", { name: "Mark as read" })).toBeNull());
  expect(calls.filter((c) => c.method === "POST").map((c) => c.path)).toEqual(["/notifications/n1/read"]);
  expect(calls.filter((c) => c.path.startsWith("/notifications?")).length).toBeGreaterThanOrEqual(2);
});
