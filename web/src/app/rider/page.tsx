"use client";

import { useCallback, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AppShell } from "@/components/AppShell";
import { StatePanel } from "@/components/StatePanel";
import { apiFetch } from "@/lib/api/client";

type Delivery = {
  delivery_id: string;
  status: string;
  order_id: string;
  order_no: string;
  order_status: string;
  has_life_saving: boolean;
  area_name: string;
  store_code: string;
};

/** Design 8.8: assigned deliveries for the rider. Never names a medicine. */
export default function RiderPage() {
  const qc = useQueryClient();
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [confirmId, setConfirmId] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [toast, setToast] = useState(false);

  const q = useQuery({
    queryKey: ["deliveries"],
    queryFn: () => apiFetch<{ deliveries: Delivery[] }>("/api/v1/deliveries?mine=true"),
  });

  const refresh = useCallback(async () => {
    await qc.refetchQueries({ queryKey: ["deliveries"] });
    setLastUpdated(new Date());
  }, [qc]);

  async function setStatus(d: Delivery, status: "picked_up" | "delivered") {
    setMsg(null);
    setBusyId(d.delivery_id);
    try {
      await apiFetch(`/api/v1/deliveries/${d.delivery_id}/status`, {
        method: "POST",
        body: JSON.stringify({ status }),
      });
      if (status === "delivered" && d.has_life_saving) setToast(true);
      await refresh();
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "Update failed");
    } finally {
      setConfirmId(null);
      setBusyId(null);
    }
  }

  function onDeliveredTap(d: Delivery) {
    if (confirmId !== d.delivery_id) {
      setConfirmId(d.delivery_id);
      return;
    }
    void setStatus(d, "delivered");
  }

  const list = q.data?.deliveries ?? [];

  return (
    <AppShell title="Assigned deliveries" onRefresh={refresh} lastUpdated={lastUpdated}>
      <div className="mx-auto w-full max-w-md">
        {toast ? (
          <div
            role="status"
            data-testid="rider-toast"
            className="mx-4 mt-4 flex items-center gap-2 rounded-md border border-success bg-green-100 p-3 text-green-900"
          >
            <span aria-hidden="true">✓</span>
            <span className="font-medium">Medical support has been notified</span>
          </div>
        ) : null}
        <StatePanel loading={q.isLoading} error={q.error?.message} empty={list.length === 0}>
          <div className="flex flex-col gap-4 px-4 py-4 pb-8">
            {list.map((d) => {
              const pickedUp = d.status === "picked_up" || d.status === "delivered";
              const delivered = d.status === "delivered";
              const busy = busyId === d.delivery_id;
              return (
                <article
                  key={d.delivery_id}
                  data-testid={`delivery-card-${d.order_no}`}
                  data-priority={String(d.has_life_saving)}
                  className={
                    d.has_life_saving
                      ? "flex flex-col gap-3 rounded-md border-2 border-error bg-white p-4"
                      : "flex flex-col gap-3 rounded-md border border-slate-300 bg-white p-4"
                  }
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-lg text-on-surface">{d.order_no}</span>
                    {d.has_life_saving ? (
                      <span className="rounded-full bg-error px-3 py-1 text-sm font-medium text-white">
                        Priority: life-saving medicine
                      </span>
                    ) : (
                      <span className="rounded-full bg-surface-container px-3 py-1 text-sm font-medium text-on-surface">
                        Standard
                      </span>
                    )}
                  </div>
                  <div className="flex flex-col gap-1">
                    <p className="text-base font-medium text-on-surface">Area: {d.area_name}</p>
                    <p className="text-on-surface-variant">Pickup: {d.store_code}</p>
                  </div>
                  <div className="grid grid-cols-2 gap-2">
                    <button
                      type="button"
                      data-testid="rider-picked-btn"
                      disabled={pickedUp || busy}
                      onClick={() => void setStatus(d, "picked_up")}
                      className="min-h-touch rounded-md border border-slate-300 bg-slate-100 px-3 font-medium text-on-surface disabled:opacity-60"
                    >
                      {pickedUp ? "Picked up ✓" : "Picked up"}
                    </button>
                    <button
                      type="button"
                      data-testid="rider-delivered-btn"
                      disabled={delivered || busy}
                      onClick={() => onDeliveredTap(d)}
                      className={
                        delivered
                          ? "min-h-touch rounded-md bg-green-100 px-3 font-medium text-green-900 disabled:opacity-80"
                          : "min-h-touch rounded-md bg-primary px-3 font-medium text-white disabled:opacity-60"
                      }
                    >
                      {delivered
                        ? "Delivered ✓"
                        : confirmId === d.delivery_id
                          ? "Tap to confirm"
                          : "Delivered"}
                    </button>
                  </div>
                </article>
              );
            })}
            {msg ? (
              <p role="alert" data-testid="rider-msg" className="text-sm text-error">
                {msg}
              </p>
            ) : null}
          </div>
        </StatePanel>
      </div>
    </AppShell>
  );
}
