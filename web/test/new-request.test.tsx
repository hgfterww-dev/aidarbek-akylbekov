import { fireEvent, screen, waitFor } from "@testing-library/react";
import { expect, test } from "bun:test";
import NewRequestPage from "@/app/(app)/requests/new/page";
import { calls, me, page, renderApp, serve } from "./helpers";
import { nav } from "./setup";

function stubs(onCreate?: (body: unknown) => { status: number; body: unknown }) {
  serve((c) => {
    if (c.path === "/auth/me") return { body: me("REQUESTER") };
    if (c.path.startsWith("/categories")) return { body: [{ id: "cat-1", name: "Plumbing", is_enabled: true }] };
    if (c.path.startsWith("/properties")) return { body: page([{ id: "prop-1", name: "School No. 61", address: "Toktonalieva 4" }]) };
    if (c.path.startsWith("/assets")) return { body: page([]) };
    if (c.method === "POST" && c.path === "/requests") return onCreate?.(c.body);
  });
}

test("required fields are validated before anything is sent", async () => {
  stubs();
  renderApp(<NewRequestPage />);
  fireEvent.click(await screen.findByRole("button", { name: "Submit request" }));

  expect(await screen.findByText("Title must be 5–120 characters")).toBeTruthy();
  expect(screen.getByText("Description must be 20–3000 characters")).toBeTruthy();
  expect(screen.getByText("Choose a category")).toBeTruthy();
  expect(screen.getByText("Choose a property")).toBeTruthy();
  expect(screen.getByLabelText("Title").getAttribute("aria-invalid")).toBe("true");
  expect(calls.some((c) => c.method === "POST")).toBe(false);
});

test("a valid form is posted and server field errors are shown inline", async () => {
  let attempt = 0;
  stubs((body) => {
    attempt += 1;
    if (attempt === 1) {
      return {
        status: 422,
        body: { code: "validation_error", message: "Request validation failed", details: [{ loc: ["body", "title"], msg: "Title is a duplicate", type: "x" }] },
      };
    }
    return { status: 201, body: { id: "req-9", number: 9, ...(body as object) } };
  });
  renderApp(<NewRequestPage />);
  await screen.findByRole("option", { name: "Plumbing" });
  await screen.findByRole("option", { name: "School No. 61 — Toktonalieva 4" });

  fireEvent.change(screen.getByLabelText("Title"), { target: { value: "Leaking pipe" } });
  fireEvent.change(screen.getByLabelText("Description"), { target: { value: "Water drips from the main pipe in the basement." } });
  fireEvent.change(screen.getByLabelText("Category"), { target: { value: "cat-1" } });
  fireEvent.change(screen.getByLabelText("Property"), { target: { value: "prop-1" } });
  fireEvent.change(screen.getByLabelText("Priority"), { target: { value: "HIGH" } });
  fireEvent.click(screen.getByRole("button", { name: "Submit request" }));

  expect(await screen.findByText("Title is a duplicate")).toBeTruthy();
  expect(nav.push).not.toHaveBeenCalled();

  fireEvent.click(screen.getByRole("button", { name: "Submit request" }));
  await waitFor(() => expect(nav.push).toHaveBeenCalledWith("/requests/req-9"));
  const posts = calls.filter((c) => c.method === "POST" && c.path === "/requests");
  expect(posts).toHaveLength(2);
  expect(posts[1].body).toMatchObject({
    title: "Leaking pipe",
    category_id: "cat-1",
    property_id: "prop-1",
    asset_id: null,
    priority: "HIGH",
    preferred_start_at: null,
  });
});
