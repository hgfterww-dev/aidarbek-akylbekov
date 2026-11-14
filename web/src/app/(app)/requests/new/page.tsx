"use client";

import { t } from "@/lib/i18n";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { useCategories } from "@/components/filters";
import { Button, Card, ErrorBanner, Field, inputCls } from "@/components/ui";
import { api, ApiError, fieldErrors, newCommandId } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { zonedToIso } from "@/lib/format";
import type { Asset, Page, Priority, Property, RequestDetail } from "@/lib/types";

const MAX_IMAGES = 3;
const MAX_BYTES = 10 * 1024 * 1024;

export default function NewRequestPage() {
  const { tz } = useAuth();
  const router = useRouter();
  const qc = useQueryClient();
  const cats = useCategories();
  const props = useQuery({ queryKey: ["properties", "all"], queryFn: () => api<Page<Property>>("/properties?page_size=100") });
  const [f, setF] = useState({ title: "", description: "", category_id: "", property_id: "", asset_id: "", priority: "NORMAL" as Priority, from: "", to: "" });
  const assets = useQuery({
    queryKey: ["assets", f.property_id],
    queryFn: () => api<Page<Asset>>(`/assets?property_id=${f.property_id}&page_size=100`),
    enabled: !!f.property_id,
  });
  const [files, setFiles] = useState<File[]>([]);
  const [local, setLocal] = useState<Record<string, string>>({});
  const [uploadIssue, setUploadIssue] = useState<string | null>(null);

  const create = useMutation({
    mutationFn: async () => {
      const req = await api<RequestDetail>("/requests", {
        body: {
          title: f.title,
          description: f.description,
          category_id: f.category_id,
          property_id: f.property_id,
          asset_id: f.asset_id || null,
          priority: f.priority,
          preferred_start_at: f.from ? zonedToIso(f.from, tz) : null,
          preferred_end_at: f.to ? zonedToIso(f.to, tz) : null,
        },
      });
      const failed: string[] = [];
      for (const file of files) {
        const form = new FormData();
        form.set("file", file);
        form.set("kind", "INTAKE");
        form.set("client_command_id", newCommandId("intake"));
        try {
          await api(`/requests/${req.id}/files`, { form });
        } catch (e) {
          failed.push(`${file.name}: ${e instanceof ApiError ? e.message : "upload failed"}`);
        }
      }
      return { req, failed };
    },
    onSuccess: ({ req, failed }) => {
      qc.invalidateQueries({ queryKey: ["requests"] });
      if (failed.length) setUploadIssue(t("Request #{n} was created, but some images failed: {list}", { n: req.number, list: failed.join("; ") }));
      else router.push(`/requests/${req.id}`);
    },
  });

  function validate(): Record<string, string> {
    const e: Record<string, string> = {};
    const title = f.title.trim();
    const d = f.description.trim();
    if (title.length < 5 || title.length > 120) e.title = t("Title must be 5–120 characters");
    if (d.length < 20 || d.length > 3000) e.description = t("Description must be 20–3000 characters");
    if (!f.category_id) e.category_id = t("Choose a category");
    if (!f.property_id) e.property_id = t("Choose a property");
    if (!!f.from !== !!f.to) e.to = t("Give both start and end of the preferred window");
    if (f.from && f.to && f.to <= f.from) e.to = t("End must be after start");
    if (files.length > MAX_IMAGES) e.files = `At most ${MAX_IMAGES} images`;
    const bad = files.find((x) => x.size > MAX_BYTES || !["image/jpeg", "image/png", "image/webp"].includes(x.type));
    if (bad) e.files = `${bad.name}: only JPEG, PNG or WebP up to 10 MiB`;
    return e;
  }

  function submit(ev: FormEvent) {
    ev.preventDefault();
    const e = validate();
    setLocal(e);
    if (Object.keys(e).length === 0 && !create.isPending) create.mutate();
  }

  const server = fieldErrors(create.error);
  const err = (k: string) => local[k] ?? server[k];
  const upd = (k: keyof typeof f) => (v: string) => setF((x) => ({ ...x, [k]: v, ...(k === "property_id" ? { asset_id: "" } : {}) }));

  return (
    <div className="max-w-2xl space-y-4">
      <h1 className="text-2xl font-semibold">{t("New service request")}</h1>
      {uploadIssue && (
        <div role="alert" className="rounded-md border border-amber-300 bg-amber-50 p-3 text-sm">
          {uploadIssue}{" "}
          <Button variant="secondary" onClick={() => create.data && router.push(`/requests/${create.data.req.id}`)}>
            {t("Open request")}
          </Button>
        </div>
      )}
      <Card>
        <form onSubmit={submit} className="space-y-4" noValidate>
          <ErrorBanner error={create.error && Object.keys(server).length === 0 ? create.error : null} />
          <Field label={t("Title")} error={err("title")} hint={`${f.title.trim().length}/120`}>
            {(p) => <input {...p} className={inputCls} value={f.title} maxLength={120} onChange={(e) => upd("title")(e.target.value)} />}
          </Field>
          <Field label={t("Description")} error={err("description")} hint={`${f.description.trim().length}/3000, at least 20`}>
            {(p) => <textarea {...p} rows={5} className={inputCls} value={f.description} maxLength={3000} onChange={(e) => upd("description")(e.target.value)} />}
          </Field>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t("Category")} error={err("category_id")}>
              {(p) => (
                <select {...p} className={inputCls} value={f.category_id} onChange={(e) => upd("category_id")(e.target.value)}>
                  <option value="">{t("Select…")}</option>
                  {cats.data?.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </select>
              )}
            </Field>
            <Field label={t("Priority")}>
              {(p) => (
                <select {...p} className={inputCls} value={f.priority} onChange={(e) => upd("priority")(e.target.value)}>
                  <option value="LOW">{t("Low (48 business hours)")}</option>
                  <option value="NORMAL">{t("Normal (24 business hours)")}</option>
                  <option value="HIGH">{t("High (8 business hours)")}</option>
                </select>
              )}
            </Field>
            <Field
              label={t("Property")}
              error={err("property_id")}
              hint={props.data && props.data.items.length === 0 ? t("No properties are assigned to you yet. Ask your dispatcher for access.") : undefined}
            >
              {(p) => (
                <select {...p} className={inputCls} value={f.property_id} onChange={(e) => upd("property_id")(e.target.value)}>
                  <option value="">{t("Select…")}</option>
                  {props.data?.items.map((x) => (
                    <option key={x.id} value={x.id}>
                      {x.name} — {x.address}
                    </option>
                  ))}
                </select>
              )}
            </Field>
            <Field label={t("Asset (optional)")} error={err("asset_id")}>
              {(p) => (
                <select {...p} className={inputCls} value={f.asset_id} disabled={!f.property_id} onChange={(e) => upd("asset_id")(e.target.value)}>
                  <option value="">{t("No specific asset")}</option>
                  {assets.data?.items
                    .filter((a) => a.status !== "RETIRED")
                    .map((a) => (
                      <option key={a.id} value={a.id}>
                        {a.code} · {a.name}
                      </option>
                    ))}
                </select>
              )}
            </Field>
            <Field label={t("Preferred visit from ({tz})", { tz })}>
              {(p) => <input {...p} type="datetime-local" className={inputCls} value={f.from} onChange={(e) => upd("from")(e.target.value)} />}
            </Field>
            <Field label={t("Preferred visit to")} error={err("to")}>
              {(p) => <input {...p} type="datetime-local" className={inputCls} value={f.to} onChange={(e) => upd("to")(e.target.value)} />}
            </Field>
          </div>
          <Field label={t("Photos (optional, up to 3)")} error={err("files")} hint={t("JPEG, PNG or WebP, max 10 MiB each")}>
            {(p) => (
              <input
                {...p}
                type="file"
                accept="image/jpeg,image/png,image/webp"
                multiple
                className="text-sm"
                onChange={(e) => setFiles(Array.from(e.target.files ?? []))}
              />
            )}
          </Field>
          <div className="flex gap-2">
            <Button type="submit" pending={create.isPending} disabled={create.isSuccess && !uploadIssue}>
              {t("Submit request")}
            </Button>
            <Button type="button" variant="ghost" onClick={() => router.back()}>
              {t("Cancel")}
            </Button>
          </div>
        </form>
      </Card>
    </div>
  );
}
