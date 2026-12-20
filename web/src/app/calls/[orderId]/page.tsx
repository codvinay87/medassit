"use client";

import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { AppShell } from "@/components/AppShell";
import { StatePanel } from "@/components/StatePanel";
import { apiFetch } from "@/lib/api/client";

export default function CallScreenPage() {
  const { orderId } = useParams();
  const oid = String(orderId);
  const [ticketId, setTicketId] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const orderQ = useQuery({
    queryKey: ["order", oid],
    queryFn: () => apiFetch<{ call_id: string | null; order_no: string }>(`/api/v1/orders/${oid}`),
  });

  const scriptQ = useQuery({
    queryKey: ["call-script", oid],
    queryFn: () =>
      apiFetch<{
        general_steps: string[];
        medicines: Array<{ name: string; pointers: Array<{ source_title: string; url: string }> }>;
      }>(`/api/v1/orders/${oid}/call-script`),
  });

  const callId = orderQ.data?.call_id;

  const startCall = useCallback(async () => {
    if (!callId) {
      setMsg("No call task yet — mark the order delivered first");
      return;
    }
    try {
      const res = await apiFetch<{ ticket_id: string }>(`/api/v1/calls/${callId}/start`, { method: "POST" });
      setTicketId(res.ticket_id);
      setMsg("Call started");
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "Start failed");
    }
  }, [callId]);

  const completeCall = useCallback(async () => {
    if (!callId) return;
    try {
      await apiFetch(`/api/v1/calls/${callId}/complete`, {
        method: "POST",
        body: JSON.stringify({ outcome: "reached_ok" }),
      });
      setMsg("Call completed — check-in scheduled");
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "Complete failed");
    }
  }, [callId]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "s" && (e.metaKey || e.ctrlKey)) {
        e.preventDefault();
        void startCall();
      }
      if (e.key === "c" && (e.metaKey || e.ctrlKey)) {
        e.preventDefault();
        void completeCall();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [completeCall, startCall]);

  return (
    <AppShell title="Call screen">
      <StatePanel loading={scriptQ.isLoading || orderQ.isLoading} error={scriptQ.error?.message || orderQ.error?.message}>
        <div className="space-y-4 p-4">
          <p className="text-xs text-on-surface-variant">Shortcuts: ⌘S start · ⌘C complete</p>
          <ol className="list-decimal space-y-2 pl-5 text-sm">
            {(scriptQ.data?.general_steps ?? []).map((s) => (
              <li key={s}>{s}</li>
            ))}
          </ol>
          {(scriptQ.data?.medicines ?? []).map((m) => (
            <section key={m.name}>
              <h3 className="font-semibold">{m.name}</h3>
              <ul className="mt-1 list-disc space-y-1 pl-5 text-sm">
                {m.pointers.map((p) => (
                  <li key={p.url}>
                    <a href={p.url} className="text-primary underline" target="_blank" rel="noreferrer">
                      {p.source_title}
                    </a>
                  </li>
                ))}
              </ul>
            </section>
          ))}
          <div className="flex flex-wrap gap-2">
            <button type="button" className="min-h-touch rounded-md bg-primary px-4 text-white" onClick={() => void startCall()}>
              Start call
            </button>
            <button type="button" className="min-h-touch rounded-md border px-4" onClick={() => void completeCall()}>
              Complete call
            </button>
          </div>
          {ticketId ? <p className="font-mono text-sm">Ticket {ticketId}</p> : null}
          {msg ? <p className="text-sm">{msg}</p> : null}
        </div>
      </StatePanel>
    </AppShell>
  );
}