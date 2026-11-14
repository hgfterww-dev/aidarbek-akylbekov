import type { Metadata } from "next";
import { Suspense } from "react";
import { Providers } from "@/lib/auth";
import { LangProvider } from "@/lib/i18n";
import "./globals.css";

export const metadata: Metadata = {
  title: "FixFlow",
  description: "Field service operations",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="min-h-full bg-slate-50 text-slate-900">
        <Providers>
          <LangProvider>
            <Suspense fallback={<p className="p-6 text-sm text-slate-600">Loading…</p>}>{children}</Suspense>
          </LangProvider>
        </Providers>
      </body>
    </html>
  );
}
