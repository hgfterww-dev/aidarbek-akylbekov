import { screen, waitFor } from "@testing-library/react";
import { expect, test } from "bun:test";
import AppLayout from "@/app/(app)/layout";
import { me, renderApp, serve } from "./helpers";
import { nav } from "./setup";

test("an unauthenticated visitor is sent to the login page and sees no content", async () => {
  serve((c) => {
    if (c.path === "/auth/me") return { status: 401, body: { code: "unauthorized", message: "Authentication required", details: null } };
  });
  renderApp(
    <AppLayout>
      <p>secret request data</p>
    </AppLayout>,
  );
  await waitFor(() => expect(nav.replace).toHaveBeenCalledWith("/login"));
  expect(screen.queryByText("secret request data")).toBeNull();
});

test("a requester gets only requester navigation", async () => {
  serve((c) => {
    if (c.path === "/auth/me") return { body: me("REQUESTER") };
    if (c.path === "/notifications/unread-count") return { body: { unread_count: 2 } };
  });
  renderApp(
    <AppLayout>
      <p>my requests</p>
    </AppLayout>,
  );
  expect(await screen.findByText("my requests")).toBeTruthy();
  expect(screen.getAllByRole("link", { name: "Requests" }).length).toBeGreaterThan(0);
  expect(screen.queryByRole("link", { name: "Administration" })).toBeNull();
  expect(screen.queryByRole("link", { name: "Inventory" })).toBeNull();
  expect(nav.replace.mock.calls).toEqual([]);
});
