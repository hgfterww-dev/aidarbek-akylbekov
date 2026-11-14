"use client";

import { t } from "@/lib/i18n";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Button, Card, cx, Empty, ErrorBanner, Field, inputCls, Modal, Pagination, Spinner } from "@/components/ui";
import { api, fieldErrors, qs } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { money } from "@/lib/format";
import type { InventoryItem, Page } from "@/lib/types";

function ItemForm({ initial, onDone }: { initial: InventoryItem | null; onDone: () => void }) {
  const qc = useQueryClient();
  const [f, setF] = useState({
    code: initial?.code ?? "",
    name: initial?.name ?? "",
    unit: initial?.unit ?? "pcs",
    reorder_threshold: String(initial?.reorder_threshold ?? 0),
    price: String((initial?.unit_price ?? 0) / 100),
  });
  const save = useMutation({
    mutationFn: () => {
      const body = { name: f.name, unit: f.unit, reorder_threshold: Number(f.reorder_threshold), unit_price: Math.round(Number(f.price) * 100) };
      return initial ? api(`/inventory/${initial.id}`, { method: "PATCH", body }) : api("/inventory", { body: { ...body, code: f.code } });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["inventory"] });
      onDone();
    },
  });
  const errs = fieldErrors(save.error);
  return (
    <form
      className="grid gap-3 sm:grid-cols-2"
      onSubmit={(e) => {
        e.preventDefault();
        if (!save.isPending) save.mutate();
      }}
    >
      <div className="sm:col-span-2">
        <ErrorBanner error={Object.keys(errs).length ? null : save.error} />
      </div>
      <Field label={t("Code")} error={errs.code}>{(p) => <input {...p} disabled={!!initial} className={inputCls} value={f.code} onChange={(e) => setF({ ...f, code: e.target.value })} />}</Field>
      <Field label={t("Name")} error={errs.name}>{(p) => <input {...p} className={inputCls} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} />}</Field>
      <Field label={t("Unit")}>{(p) => <input {...p} className={inputCls} value={f.unit} onChange={(e) => setF({ ...f, unit: e.target.value })} />}</Field>
      <Field label={t("Reorder threshold")}>{(p) => <input {...p} type="number" min={0} className={inputCls} value={f.reorder_threshold} onChange={(e) => setF({ ...f, reorder_threshold: e.target.value })} />}</Field>
      <Field label={t("Unit price (KGS)")} error={errs.unit_price}>
        {(p) => <input {...p} type="number" min={0} step="0.01" className={inputCls} value={f.price} onChange={(e) => setF({ ...f, price: e.target.value })} />}
      </Field>
      <div className="sm:col-span-2">
        <Button type="submit" pending={save.isPending} disabled={!f.code || !f.name || !(Number(f.price) >= 0)}>
          {t("Save")}
        </Button>
      </div>
    </form>
  );
}

function StockForm({ item, onDone }: { item: InventoryItem; onDone: () => void }) {
  const qc = useQueryClient();
  const [qty, setQty] = useState("1");
  const [reason, setReason] = useState(t("Delivery"));
  const add = useMutation({
    mutationFn: () => api(`/inventory/${item.id}/stock-additions`, { body: { quantity: Number(qty), reason } }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["inventory"] });
      onDone();
    },
  });
  return (
    <form
      className="space-y-3"
      onSubmit={(e) => {
        e.preventDefault();
        if (!add.isPending) add.mutate();
      }}
    >
      <ErrorBanner error={add.error} />
      <p className="text-sm">
        {t("Current stock:")} {item.quantity} {item.unit}
      </p>
      <Field label={t("Quantity to add")}>{(p) => <input {...p} type="number" min={1} className={inputCls} value={qty} onChange={(e) => setQty(e.target.value)} />}</Field>
      <Field label={t("Reason")}>{(p) => <input {...p} className={inputCls} value={reason} onChange={(e) => setReason(e.target.value)} />}</Field>
      <Button type="submit" pending={add.isPending} disabled={!(Number(qty) > 0) || reason.trim().length < 3}>
        {t("Add stock")}
      </Button>
    </form>
  );
}

export default function InventoryPage() {
  const { role } = useAuth();
  const admin = role === "ADMIN";
  const [page, setPage] = useState(1);
  const [low, setLow] = useState(false);
  const [q, setQ] = useState("");
  const [edit, setEdit] = useState<InventoryItem | "new" | null>(null);
  const [stock, setStock] = useState<InventoryItem | null>(null);
  const list = useQuery({
    queryKey: ["inventory", page, low, q],
    queryFn: () => api<Page<InventoryItem>>(`/inventory${qs({ page, page_size: 20, low_stock: low || undefined, q })}`),
    placeholderData: keepPreviousData,
  });
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-2xl font-semibold">{t("Inventory")}</h1>
        {admin && <Button onClick={() => setEdit("new")}>{t("+ New item")}</Button>}
      </div>
      <div className="flex flex-wrap items-end gap-3">
        <Field label={t("Search")}>{(p) => <input {...p} type="search" className={inputCls} value={q} onChange={(e) => (setQ(e.target.value), setPage(1))} />}</Field>
        <label className="flex items-center gap-2 pb-2 text-sm">
          <input type="checkbox" checked={low} onChange={(e) => (setLow(e.target.checked), setPage(1))} /> {t("Low stock only")}
        </label>
      </div>
      <ErrorBanner error={list.error} />
      {!list.data ? (
        <Spinner />
      ) : list.data.items.length === 0 ? (
        <Empty>{low ? t("No items at or below the reorder threshold.") : t("No items.")}</Empty>
      ) : (
        <Card>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[560px] text-left text-sm">
              <thead className="text-xs text-slate-500">
                <tr>
                  <th className="py-1">{t("Code")}</th>
                  <th>{t("Name")}</th>
                  <th>{t("Stock")}</th>
                  <th>{t("Reorder at")}</th>
                  <th>{t("Unit price")}</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {list.data.items.map((i) => (
                  <tr key={i.id} className={cx("border-t border-slate-100", i.low_stock && "bg-amber-50")}>
                    <td className="py-1 font-medium">{i.code}</td>
                    <td>{i.name}</td>
                    <td>
                      {i.quantity} {i.unit} {i.low_stock && <span className="ml-1 rounded bg-amber-200 px-1 text-xs font-medium text-amber-950">{t("⚠ Low stock")}</span>}
                    </td>
                    <td>{i.reorder_threshold}</td>
                    <td>{money(i.unit_price)}</td>
                    <td className="text-right">
                      {admin && (
                        <>
                          <Button variant="ghost" onClick={() => setStock(i)}>
                            {t("+ Stock")}
                          </Button>
                          <Button variant="ghost" onClick={() => setEdit(i)}>
                            {t("Edit")}
                          </Button>
                        </>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination page={page} pageSize={20} total={list.data.total} onPage={setPage} />
        </Card>
      )}
      {edit && (
        <Modal open title={edit === "new" ? t("New inventory item") : t("Edit {name}", { name: edit.code })} onClose={() => setEdit(null)}>
          <ItemForm initial={edit === "new" ? null : edit} onDone={() => setEdit(null)} />
        </Modal>
      )}
      {stock && (
        <Modal open title={`Add stock: ${stock.code}`} onClose={() => setStock(null)}>
          <StockForm item={stock} onDone={() => setStock(null)} />
        </Modal>
      )}
    </div>
  );
}
