"use client";

import { useParams } from "next/navigation";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { AppShell } from "@/components/AppShell";
import { StatePanel } from "@/components/StatePanel";
import { StatusPill } from "@/components/StatusPill";
import { apiFetch } from "@/lib/api/client";

export default function TicketDetailPage() {
  const { id } = useParams();
  const ticketId = String(id);
  const [bookMsg, setBookMsg] = useState<string | null>(null);

  const q = useQuery({
    queryKey: ["ticket", ticketId],
    queryFn: () =>
      apiFetch<{
        ticket: {
          ticket_no: string;
          status: string;
          order_no: string;
        };
      }>(`/api/v1/tickets/${ticketId}`),
  });

  async function bookAmbulance() {
    setBookMsg(null);
    try {
      await apiFetch(`/api/v1/tickets/${ticketId}/ambulance-requests`, {
        method: "POST",
        headers: { "Idempotency-Key": `web-amb-${ticketId}` },
      });
      setBookMsg("Ambulance requested");
    } catch (e) {
      setBookMsg(e instanceof Error ? e.message : "Booking failed");
    }
  }

  const ticket = q.data?.ticket;
  const escalated = ticket?.status === "ESCALATED";

  return (
    <AppShell title={ticket?.ticket_no ?? "Ticket"}>
      <StatePanel loading={q.isLoading} error={q.error?.message}>
        {ticket ? (
          <div className="space-y-3 p-4">
            <StatusPill tone={escalated ? "red" : "amber"} label={ticket.status.replaceAll("_", " ")} />
            <p className="font-mono">{ticket.order_no}</p>
            {escalated ? (
              <button
                type="button"
                data-testid="book-ambulance"
                onClick={() => void bookAmbulance()}
                className="min-h-touch w-full rounded-md bg-error font-semibold text-white"
              >
                Book ambulance
              </button>
            ) : null}
            {bookMsg ? <p className="text-sm">{bookMsg}</p> : null}
          </div>
        ) : null}
      </StatePanel>
    </AppShell>
  );
}