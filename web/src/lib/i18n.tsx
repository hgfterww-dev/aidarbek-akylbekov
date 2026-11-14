"use client";

import { Fragment, useEffect, useSyncExternalStore, type ReactNode } from "react";
import { RU } from "./ru";

export type Lang = "en" | "ru";

const KEY = "fixflow_lang";
let current: Lang = "en";
const listeners = new Set<() => void>();

function read(): Lang {
  try {
    return localStorage.getItem(KEY) === "ru" ? "ru" : "en";
  } catch {
    return "en";
  }
}

export function setLang(lang: Lang): void {
  try {
    localStorage.setItem(KEY, lang);
  } catch {
    // Private mode: the choice lasts for this page only.
  }
  listeners.forEach((l) => l());
}

/** Translates an English UI string; `{name}` placeholders are filled from `vars`. English is the fallback. */
export function t(s: string, vars?: Record<string, string | number>): string {
  let out = current === "ru" ? (RU[s] ?? s) : s;
  if (vars) for (const [k, v] of Object.entries(vars)) out = out.replaceAll(`{${k}}`, String(v));
  return out;
}

export function lang(): Lang {
  return current;
}

export function locale(): string {
  return current === "ru" ? "ru-RU" : "en-GB";
}

function subscribe(cb: () => void): () => void {
  listeners.add(cb);
  return () => listeners.delete(cb);
}

export function useLang(): Lang {
  return useSyncExternalStore(subscribe, read, () => "en");
}

/** Re-renders the whole subtree in the chosen language (state below is remounted on a switch). */
export function LangProvider({ children }: { children: ReactNode }) {
  const l = useLang();
  // eslint-disable-next-line react-hooks/globals -- t() reads the language synchronously; the subtree is keyed by it.
  current = l;
  useEffect(() => {
    document.documentElement.lang = l;
  }, [l]);
  return <Fragment key={l}>{children}</Fragment>;
}

export function LangSwitch({ className }: { className?: string }) {
  const l = useLang();
  return (
    <button type="button" className={className ?? "text-sm text-indigo-700 underline-offset-2 hover:underline"} onClick={() => setLang(l === "ru" ? "en" : "ru")}>
      {l === "ru" ? "English" : "Русский"}
    </button>
  );
}
