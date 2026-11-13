"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Button, ErrorBanner, Spinner } from "@/components/ui";
import { useAuth } from "@/lib/auth";
import { label } from "@/lib/format";

export default function SelectOrgPage() {
  const { me, selectOrg, logout } = useAuth();
  const router = useRouter();
  const [pending, setPending] = useState<string | null>(null);
  const [error, setError] = useState<unknown>(null);

  useEffect(() => {
    if (me === null) router.replace("/login");
  }, [me, router]);
  if (!me) return <Spinner />;

  async function choose(id: string) {
    setPending(id);
    setError(null);
    try {
      await selectOrg(id);
      router.replace("/");
    } catch (e) {
      setError(e);
    } finally {
      setPending(null);
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center p-4">
      <div className="w-full max-w-md space-y-4 rounded-lg border border-slate-200 bg-white p-6 shadow-sm">
        <h1 className="text-xl font-semibold">Choose an organization</h1>
        <p className="text-sm text-slate-600">
          Signed in as {me.user.full_name}. Your role and data depend on the organization you choose.
        </p>
        <ErrorBanner error={error} />
        {me.memberships.length === 0 && <p className="text-sm">You have no active memberships.</p>}
        <ul className="space-y-2">
          {me.memberships.map((m) => (
            <li key={m.organization_id}>
              <Button
                variant={m.organization_id === me.current_organization_id ? "primary" : "secondary"}
                className="w-full justify-between"
                pending={pending === m.organization_id}
                disabled={!!pending}
                onClick={() => choose(m.organization_id)}
              >
                <span>{m.organization_name}</span>
                <span className="text-xs opacity-80">{label(m.role)}</span>
              </Button>
            </li>
          ))}
        </ul>
        <Button variant="ghost" onClick={() => logout().then(() => router.replace("/login"))}>
          Sign out
        </Button>
      </div>
    </main>
  );
}
