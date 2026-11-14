"use client";

import { LangSwitch, t } from "@/lib/i18n";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { Button, ErrorBanner, Field, inputCls } from "@/components/ui";
import { useAuth } from "@/lib/auth";

export default function LoginPage() {
  const { me, login } = useAuth();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [pending, setPending] = useState(false);

  useEffect(() => {
    if (me) router.replace(me.current_organization_id ? "/" : "/select-org");
  }, [me, router]);

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (pending) return;
    setPending(true);
    setError(null);
    try {
      const next = await login(email, password);
      router.replace(next.current_organization_id ? "/" : "/select-org");
    } catch (err) {
      setError(err);
    } finally {
      setPending(false);
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center p-4">
      <form onSubmit={submit} className="w-full max-w-sm space-y-4 rounded-lg border border-slate-200 bg-white p-6 shadow-sm" noValidate>
        <div>
          <h1 className="text-2xl font-semibold">{t("FixFlow")}</h1>
          <p className="text-sm text-slate-600">{t("Sign in to your organization")}</p>
        </div>
        <ErrorBanner error={error} />
        <Field label={t("Email")}>
          {(p) => (
            <input {...p} className={inputCls} type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} />
          )}
        </Field>
        <Field label={t("Password")}>
          {(p) => (
            <input
              {...p}
              className={inputCls}
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          )}
        </Field>
        <Button type="submit" className="w-full" pending={pending} disabled={!email || !password}>
          {t("Sign in")}
        </Button>
        <p className="text-xs text-slate-500">{t("Demo accounts: see README (password FixFlow-demo-2026, disposable).")}</p>
        <LangSwitch />
      </form>
    </main>
  );
}
