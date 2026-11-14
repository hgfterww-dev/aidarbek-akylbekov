import { render } from "@testing-library/react";
import type { ReactNode } from "react";
import { Providers } from "@/lib/auth";
import type { Role } from "@/lib/types";
export { calls, serve } from "./setup";

export function me(role: Role) {
  return {
    user: { id: "u1", email: "user@demo.fixflow.test", full_name: "Demo User" },
    memberships: [{ organization_id: "org-a", organization_name: "Org A", timezone: "Asia/Bishkek", role }],
    current_organization_id: "org-a",
    current_role: role,
    session_expires_at: "2030-01-01T00:00:00Z",
  };
}

export function page<T>(items: T[], extra: Record<string, unknown> = {}) {
  return { items, total: items.length, page: 1, page_size: 20, ...extra };
}

export function renderApp(ui: ReactNode) {
  return render(<Providers>{ui}</Providers>);
}
