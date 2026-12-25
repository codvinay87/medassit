"use client";

import { useCallback, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AppShell } from "@/components/AppShell";
import { StatePanel } from "@/components/StatePanel";
import { apiFetch } from "@/lib/api/client";
import { formatIstLabel, formatRelativeAgo } from "@/lib/format";

type AmbulanceRequest = {
  id: string;
  ticket_no: string;
  status: string;
  distance_km: number | null;
  delivery_address: string;
  requested_at: string | null;
};

const ACTIVE = ["ASSIGNED", "EN_ROUTE", "ARRIVED"];

function pillText(status: string): string | null {
  if (status === "EN_ROUTE") return "En route… arriving";
  if (status === "ARRIVED") return "Arrived";
  if (status === "HANDED_OVER") return "Handed over";
  return null;
}

function buttonText(status: string): string {
  if (status === "ARRIVED") return "Handed over";
  if (status === "HANDED_OVER") return "Session completed";
  if (status === "EN_ROUTE") return "Waiting for arrival…";
  return "Start session";
}

/** Design 8.7: one big button per step for the ambulance driver. */
export default function DriverPage() {
  const qc = useQueryClient();
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [completedId, setCompletedId] = useState<string | null>(null);

  const q = useQuery({
    queryKey: ["ambulance"],
    queryFn: () => apiFetch<{ items: AmbulanceRequest[] }>("/api/v1/ambulance-requests?mine=true"),
    // Arrival is set by a backend timer, so poll while a job is on the road.
    refetchInterval: (query) =>
      query.state.data?.items.some((r) => r.status === "EN_ROUTE") ? 5000 : false,
  });

  const refresh = useCallback(async () => {
    await qc.refetchQueries({ queryKey: ["ambulance"] });
    setLastUpdated(new Date());
  }, [qc]);

  const list = q.data?.items ?? [];
  const active = list.find((r) => ACTIVE.includes(r.status));
  const current = active ?? list.find((r) => r.id === completedId && r.status === "HANDED_OVER");
  const past = list.filter((r) => r.status === "HANDED_OVER");

  async function setStatus(id: string, status: "en_route" | "handed_over") {
    setMsg(null);
    setBusy(true);
    try {
      await apiFetch(`/api/v1/ambulance-requests/${id}/status`, {
        method: "POST",
        body: JSON.stringify({ status }),
      });
      if (status === "handed_over") setCompletedId(id);
      setConfirming(false);
      await refresh();
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "Update failed");
    } finally {
      setBusy(false);
    }
  }

  function onActionClick() {
    if (!current) return;
    if (current.status === "ASSIGNED") void setStatus(current.id, "en_route");
    else if (current.status === "ARRIVED") setConfirming(true);
  }

  const actionEnabled =
    !!current && !busy && (current.status === "ASSIGNED" || current.status === "ARRIVED");
  const pill = current ? pillText(current.status) : null;

  return (
    <AppShell title="Ambulance session" onRefresh={refresh} lastUpdated={lastUpdated}>
      <StatePanel loading={q.isLoading} error={q.error?.message}>
        <div className="mx-auto flex w-full max-w-md flex-col gap-6 pb-6">
          {current ? (
            <section
              aria-label="Assigned ambulance job"
              data-testid="driver-reach"
              className="flex w-full flex-col gap-3 bg-error p-6 text-white"
            >
              <div className="flex items-center justify-between">
                <span className="text-base font-semibold uppercase tracking-wide">Reach here</span>
                <span className="text-sm tabular-nums">
                  {current.distance_km != null ? `${current.distance_km} km` : "Distance n/a"}
                  {current.requested_at ? ` • ${formatRelativeAgo(current.requested_at)}` : ""}
                </span>
              </div>
              <p data-testid="driver-address" className="text-2xl font-semibold">
                {current.delivery_address}
              </p>
              <div className="rounded-md bg-white p-3 text-on-surface">
                <span data-testid="driver-ticket-no" className="font-mono text-lg">
                  {current.ticket_no}
                </span>
              </div>
            </section>
          ) : (
            <p data-testid="driver-no-job" className="p-6 text-on-surface-variant">
              No ambulance job assigned right now.
            </p>
          )}

          <section aria-label="Session controls" className="flex flex-col gap-3 px-4">
            {pill ? (
              <div
                data-testid="driver-status-pill"
                className={
                  current?.status === "HANDED_OVER"
                    ? "rounded-md bg-green-100 p-3 text-center text-lg font-semibold text-green-900"
                    : "rounded-md bg-teal-100 p-3 text-center text-lg font-semibold text-teal-900"
                }
              >
                {pill}
              </div>
            ) : null}

            {current ? (
              <button
                type="button"
                data-testid="driver-action-btn"
                disabled={!actionEnabled}
                onClick={onActionClick}
                className="min-h-touch w-full rounded-md bg-primary px-4 py-3 text-lg font-semibold text-white disabled:opacity-50"
              >
                {buttonText(current.status)}
              </button>
            ) : null}

            {confirming && current ? (
              <div
                data-testid="handover-confirm"
                className="flex flex-col gap-2 rounded-md bg-amber-100 p-3 text-amber-900"
              >
                <span className="font-medium">Confirm handover?</span>
                <div className="grid grid-cols-2 gap-2">
                  <button
                    type="button"
                    data-testid="handover-cancel"
                    onClick={() => setConfirming(false)}
                    className="min-h-touch rounded-md border border-slate-300 bg-white px-3 text-on-surface"
                  >
                    Cancel
                  </button>
                  <button
                    type="button"
                    data-testid="handover-yes"
                    disabled={busy}
                    onClick={() => void setStatus(current.id, "handed_over")}
                    className="min-h-touch rounded-md bg-success px-3 text-white disabled:opacity-50"
                  >
                    Yes, handed over
                  </button>
                </div>
              </div>
            ) : null}

            {msg ? (
              <p role="alert" data-testid="driver-msg" className="text-sm text-error">
                {msg}
              </p>
            ) : null}
          </section>

          <section aria-label="Past jobs today" className="flex flex-col gap-2 px-4">
            <h2 className="text-lg font-semibold text-on-surface">Past jobs today</h2>
            {past.length === 0 ? (
              <p className="text-sm text-on-surface-variant">No finished jobs yet.</p>
            ) : (
              <ul className="flex flex-col gap-2">
                {past.map((r) => (
                  <li
                    key={r.id}
                    data-testid="driver-past-job"
                    className="flex items-center justify-between gap-2 rounded-md border border-slate-200 bg-white p-3"
                  >
                    <div className="flex flex-col">
                      <span className="font-medium text-on-surface">{r.delivery_address}</span>
                      <span className="text-sm tabular-nums text-on-surface-variant">
                        {r.requested_at ? formatIstLabel(r.requested_at) : ""} •{" "}
                        <span className="font-mono">{r.ticket_no}</span>
                      </span>
                    </div>
                    <span className="rounded-full bg-green-100 px-3 py-1 text-sm font-medium text-green-900">
                      Handed over
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      </StatePanel>
    </AppShell>
  );
}
