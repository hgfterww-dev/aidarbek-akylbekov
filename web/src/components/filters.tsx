"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { Category } from "@/lib/types";
import { inputCls } from "./ui";

export function useCategories(includeDisabled = false) {
  return useQuery({
    queryKey: ["categories", includeDisabled],
    queryFn: () => api<Category[]>(`/categories${includeDisabled ? "?include_disabled=true" : ""}`),
    staleTime: 60_000,
  });
}

export interface TechOption {
  technician_id: string;
  name: string;
  is_active: boolean;
  skills: string[];
  availability: { weekday: number; start_time: string; end_time: string }[];
}

export function useTechnicians(enabled = true) {
  return useQuery({
    queryKey: ["technicians"],
    queryFn: () => api<TechOption[]>("/technicians"),
    enabled,
    staleTime: 60_000,
  });
}

export function CategorySelect({ value, onChange, id, all = "All categories" }: { value: string; onChange: (v: string) => void; id?: string; all?: string }) {
  const cats = useCategories();
  return (
    <select id={id} className={inputCls} value={value} onChange={(e) => onChange(e.target.value)}>
      <option value="">{all}</option>
      {cats.data?.map((c) => (
        <option key={c.id} value={c.id}>
          {c.name}
        </option>
      ))}
    </select>
  );
}

export function TechnicianSelect({ value, onChange, id }: { value: string; onChange: (v: string) => void; id?: string }) {
  const techs = useTechnicians();
  return (
    <select id={id} className={inputCls} value={value} onChange={(e) => onChange(e.target.value)}>
      <option value="">All technicians</option>
      {techs.data?.map((t) => (
        <option key={t.technician_id} value={t.technician_id}>
          {t.name}
        </option>
      ))}
    </select>
  );
}

