"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useMemo, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AppShell } from "@/components/AppShell";
import { StatePanel } from "@/components/StatePanel";
import { StatusPill } from "@/components/StatusPill";
import { AmbulanceBookingSheet } from "@/components/AmbulanceBookingSheet";
import { useAuth } from "@/components/AuthProvider";
import { apiFetch } from "@/lib/api/client";
import {
  formatActorLabel,
  formatInrAmount,
  formatIstLabel,
  formatMessageDisplay,
  formatPriorityLabel,
  formatSeverityLabel,
  ticketTimelineStatusLabel,
} from "@/lib/format";

type TimelineEvent = {
  id: number;
  from_status: string | null;
  to_status: string;
  actor_type: string;
  actor_id: string | null;
  reason: string | null;
  created_at: string;
};

type MessageRow = {
  id: number;
  channel: string;
  direction: string;
  body_preview: string | null;
  status: string;
  created_at: string;
};

type CostRow = {
  cost_type: string;
  quantity: number;
  unit_cost_inr: number;
  amount_inr: number;
  created_at: string;
};

type SymptomRow = {
  id: string;
  text: string;
  severity: string;
  created_at: string;
};

type TicketDetail = {
  ticket: {
    ticket_no: string;
    order_id: string;
    order_no: string;
    status: string;
    priority: string;
    closed_at: string | null;
  };
  timeline: TimelineEvent[];
  messages: MessageRow[];
  costs: CostRow[];
  symptoms: SymptomRow[];
};

function timelineHasStatus(timeline: TimelineEvent[], status: string): boolean {
  return timeline.some((e) => e.to_status === status);
}

function statusPillTone(status: string): "green" | "amber" | "red" | "slate" {
  if (status === "ESCALATED" || status === "AMBULANCE_ASSIGNED") return "red";
  if (status === "NEEDS_CALLBACK" || status === "CHECKIN_SENT") return "amber";
  if (status === "RESOLVED" || status === "CLOSED") return "green";
  return "slate";
}

export default function TicketDetailPage() {
  const { id } = useParams();
  const ticketId = String(id);
  const qc = useQueryClient();
  const { user } = useAuth();
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);
  const [actionMsg, setActionMsg] = useState<string | null>(null);
  const [summaryText, setSummaryText] = useState<string | null>(null);
  const [summaryMsg, setSummaryMsg] = useState<string | null>(null);
  const [sheetOpen, setSheetOpen] = useState(false);

  const isMedicalSupport = Boolean(user?.roles.includes("medical_support"));

  const q = useQuery({
    queryKey: ["ticket", ticketId],
    queryFn: () => apiFetch<TicketDetail>(`/api/v1/tickets/${ticketId}`),
  });

  const refresh = useCallback(async () => {
    await qc.invalidateQueries({ queryKey: ["ticket", ticketId] });
    setLastUpdated(new Date());
  }, [qc, ticketId]);

  const data = q.data;
  const ticket = data?.ticket;
  const timeline = data?.timeline ?? [];
  const messages = data?.messages ?? [];
  const costs = data?.costs ?? [];
  const symptoms = data?.symptoms ?? [];

  const timelineNewestFirst = useMemo(() => [...timeline].reverse(), [timeline]);

  const costTotal = useMemo(() => {
    const sum = costs.reduce((acc, c) => acc + Number(c.amount_inr), 0);
    return Math.round(sum * 100) / 100;
  }, [costs]);

  const hasInbound = messages.some((m) => m.direction === "inbound");
  const showEscalationPath = timelineHasStatus(timeline, "ESCALATED");

  const progressDone = {
    step1: true,
    step2: timelineHasStatus(timeline, "CHECKIN_SENT"),
    step3: hasInbound,
    step4: ticket?.status === "CLOSED",
  };

  const escalationDone = {
    step1: timelineHasStatus(timeline, "ESCALATED"),
    step2: timelineHasStatus(timeline, "AMBULANCE_ASSIGNED"),
    step3: timelineHasStatus(timeline, "AMBULANCE_COMPLETED"),
  };

  const status = ticket?.status ?? "";
  const canResend = status === "OPEN" || status === "CHECKIN_SENT" || status === "NEEDS_CALLBACK";
  const canCallbackDone = status === "NEEDS_CALLBACK";
  const canClose = status === "RESOLVED";
  const showBookAmbulance = isMedicalSupport && status === "ESCALATED";

  const closeReason = (() => {
    if (canClose) return null;
    if (status === "ESCALATED" || status === "AMBULANCE_ASSIGNED") {
      return "Can't close: ambulance in progress";
    }
    return "Can't close: resolve the ticket first";
  })();

  async function resendCheckin() {
    setActionMsg(null);
    try {
      const res = await apiFetch<{ session_code: string }>(
        `/api/v1/tickets/${ticketId}/checkin/resend`,
        { method: "POST" },
      );
      setActionMsg(`Check-in resent (code ${res.session_code})`);
      await refresh();
    } catch (e) {
      setActionMsg(e instanceof Error ? e.message : "Resend failed");
    }
  }

  async function markCallbackDone() {
    setActionMsg(null);
    try {
      await apiFetch(`/api/v1/tickets/${ticketId}/transition`, {
        method: "POST",
        body: JSON.stringify({ event: "agent_resolved" }),
      });
      setSummaryText(null);
      setSummaryMsg(null);
      await refresh();
    } catch (e) {
      setActionMsg(e instanceof Error ? e.message : "Update failed");
    }
  }

  async function closeTicket() {
    setActionMsg(null);
    try {
      await apiFetch(`/api/v1/tickets/${ticketId}/transition`, {
        method: "POST",
        body: JSON.stringify({ event: "close" }),
      });
      await refresh();
    } catch (e) {
      setActionMsg(e instanceof Error ? e.message : "Close failed");
    }
  }

  async function onAmbulanceBooked() {
    setActionMsg("Ambulance requested");
    await refresh();
  }

  async function fetchSummary() {
    setSummaryMsg(null);
    setSummaryText(null);
    try {
      const res = await apiFetch<{ summary: string | null; message: string | null }>(
        `/api/v1/tickets/${ticketId}/summary`,
        { method: "POST" },
      );
      if (res.summary) {
        setSummaryText(res.summary);
      } else {
        setSummaryMsg(res.message ?? "Summary unavailable");
      }
    } catch (e) {
      setSummaryMsg(e instanceof Error ? e.message : "Summary failed");
    }
  }

  function progressStepClass(done: boolean): string {
    return done
      ? "rounded-full bg-green-100 px-3 py-1 text-sm font-medium text-green-900"
      : "rounded-full bg-slate-100 px-3 py-1 text-sm font-medium text-slate-600";
  }

  function escalationStepClass(done: boolean): string {
    return done
      ? "rounded-full bg-red-100 px-3 py-1 text-sm font-medium text-red-900"
      : "rounded-full bg-slate-100 px-3 py-1 text-sm font-medium text-slate-600";
  }

  return (
    <AppShell title={ticket?.ticket_no ?? "Ticket"} onRefresh={refresh} lastUpdated={lastUpdated}>
      <StatePanel loading={q.isLoading} error={q.error?.message}>
        {ticket ? (
          <div
            data-testid="ticket-detail"
            className="mx-auto flex max-w-7xl flex-col gap-4 p-4"
          >
            <div className="flex flex-wrap items-center gap-3 border-b border-slate-200 pb-3">
              <Link href="/alerts" className="min-h-touch text-sm font-medium text-primary underline">
                Live alerts
              </Link>
              <span data-testid="ticket-no" className="font-mono text-lg font-semibold">
                {ticket.ticket_no}
              </span>
              <span data-testid="ticket-status">
                <StatusPill
                  tone={statusPillTone(ticket.status)}
                  label={ticket.status.replaceAll("_", " ")}
                />
              </span>
              <span
                data-testid="ticket-priority"
                className="rounded-full bg-amber-100 px-3 py-1 text-sm font-medium text-amber-900"
              >
                {formatPriorityLabel(ticket.priority)}
              </span>
              <span data-testid="ticket-order-no" className="text-sm text-on-surface-variant">
                Order {ticket.order_no}
              </span>
            </div>

            <section
              aria-label="Ticket progress"
              data-testid="ticket-progress"
              className="rounded-lg border border-slate-200 bg-white p-4"
            >
              <div className="flex flex-wrap items-center gap-2">
                <span data-testid="progress-step-1" data-done={String(progressDone.step1)} className={progressStepClass(progressDone.step1)}>
                  1. Open
                </span>
                <span aria-hidden="true">→</span>
                <span data-testid="progress-step-2" data-done={String(progressDone.step2)} className={progressStepClass(progressDone.step2)}>
                  2. Check-in sent
                </span>
                <span aria-hidden="true">→</span>
                <span data-testid="progress-step-3" data-done={String(progressDone.step3)} className={progressStepClass(progressDone.step3)}>
                  3. Replied
                </span>
                <span aria-hidden="true">→</span>
                <span data-testid="progress-step-4" data-done={String(progressDone.step4)} className={progressStepClass(progressDone.step4)}>
                  4. Closed
                </span>
              </div>
              {showEscalationPath ? (
                <div
                  data-testid="ticket-escalation-path"
                  className="mt-3 flex flex-wrap items-center gap-2 border-t border-slate-200 pt-3"
                >
                  <span className="text-sm font-medium text-red-700">Escalation path:</span>
                  <span data-testid="escalation-step-1" data-done={String(escalationDone.step1)} className={escalationStepClass(escalationDone.step1)}>
                    Escalated
                  </span>
                  <span aria-hidden="true">→</span>
                  <span data-testid="escalation-step-2" data-done={String(escalationDone.step2)} className={escalationStepClass(escalationDone.step2)}>
                    Ambulance assigned
                  </span>
                  <span aria-hidden="true">→</span>
                  <span data-testid="escalation-step-3" data-done={String(escalationDone.step3)} className={escalationStepClass(escalationDone.step3)}>
                    Completed
                  </span>
                </div>
              ) : null}
            </section>

            <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
              <section className="rounded-lg border border-slate-200 bg-white p-4 lg:col-span-4">
                <h2 className="mb-3 text-lg font-semibold">Timeline</h2>
                <ol data-testid="ticket-timeline" className="flex flex-col gap-3">
                  {timelineNewestFirst.map((ev) => (
                    <li key={ev.id} data-testid="timeline-item" className="text-sm">
                      <p className="font-medium">{ticketTimelineStatusLabel(ev.to_status)}</p>
                      <p className="text-on-surface-variant">
                        {formatIstLabel(ev.created_at)} · {formatActorLabel(ev.actor_type)}
                      </p>
                    </li>
                  ))}
                </ol>
              </section>

              <section className="rounded-lg border border-slate-200 bg-white p-4 lg:col-span-4">
                <h2 className="mb-3 text-lg font-semibold">Messages</h2>
                <ul data-testid="ticket-messages" className="flex flex-col gap-2">
                  {messages.map((m) => (
                    <li
                      key={m.id}
                      data-testid="message-item"
                      data-direction={m.direction}
                      className="rounded-md border border-slate-100 bg-slate-50 p-2 text-sm"
                    >
                      <p>{formatMessageDisplay(m)}</p>
                      <p className="text-xs text-on-surface-variant">{formatIstLabel(m.created_at)}</p>
                    </li>
                  ))}
                </ul>
              </section>

              <section className="flex flex-col gap-4 lg:col-span-4">
                <div className="rounded-lg border border-slate-200 bg-white p-4">
                  <h2 className="mb-2 text-lg font-semibold">Actions</h2>
                  <div className="flex flex-col gap-2">
                  <button
                    type="button"
                    data-testid="resend-checkin-btn"
                    disabled={!canResend}
                    onClick={() => void resendCheckin()}
                    className="min-h-touch w-full rounded-md border border-slate-300 bg-white px-4 py-3 font-medium text-primary disabled:opacity-50"
                  >
                    Resend check-in
                  </button>
                  <button
                    type="button"
                    data-testid="callback-done-btn"
                    disabled={!canCallbackDone}
                    onClick={() => void markCallbackDone()}
                    className="min-h-touch w-full rounded-md border border-slate-300 bg-white px-4 py-3 font-medium disabled:opacity-50"
                  >
                    Mark callback done
                  </button>
                  {showBookAmbulance ? (
                    <button
                      type="button"
                      data-testid="book-ambulance"
                      onClick={() => {
                        setActionMsg(null);
                        setSheetOpen(true);
                      }}
                      className="min-h-touch w-full rounded-md bg-error px-4 py-3 font-semibold text-white"
                    >
                      Book ambulance
                    </button>
                  ) : null}
                  <button
                    type="button"
                    data-testid="close-ticket-btn"
                    disabled={!canClose}
                    onClick={() => void closeTicket()}
                    className="min-h-touch w-full rounded-md border border-slate-300 bg-slate-100 px-4 py-3 font-medium disabled:opacity-50"
                  >
                    Close ticket
                  </button>
                  {closeReason ? (
                    <p data-testid="close-ticket-reason" className="text-sm text-amber-800">
                      {closeReason}
                    </p>
                  ) : null}
                  {actionMsg ? (
                    <p data-testid="ticket-action-msg" className="text-sm text-on-surface-variant">
                      {actionMsg}
                    </p>
                  ) : null}
                  </div>
                </div>

                <div data-testid="ticket-costs" className="rounded-lg border border-slate-200 bg-white p-4">
                  <div className="mb-2 flex items-center justify-between">
                    <h3 className="text-base font-semibold">Support cost</h3>
                    <span data-testid="cost-total" className="font-semibold text-primary">
                      {formatInrAmount(costTotal)}
                    </span>
                  </div>
                  {costs.length === 0 ? (
                    <p data-testid="costs-empty" className="text-sm text-on-surface-variant">
                      No costs recorded yet
                    </p>
                  ) : (
                    <ul className="space-y-1 text-sm text-on-surface-variant">
                      {costs.map((c, i) => (
                        <li key={`${c.cost_type}-${i}`} data-testid="cost-item" className="flex justify-between">
                          <span>{c.cost_type}</span>
                          <span>{formatInrAmount(Number(c.amount_inr))}</span>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>

                <div className="rounded-lg border border-slate-200 bg-white p-4">
                  <h3 className="mb-2 text-base font-semibold">Logged symptoms</h3>
                  <ul data-testid="ticket-symptoms" className="flex flex-col gap-2">
                    {symptoms.map((s) => (
                      <li
                        key={s.id}
                        data-testid="symptom-item"
                        className="rounded-md border border-slate-100 bg-slate-50 p-2 text-sm"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span>{s.text}</span>
                          <span className="rounded-full bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-900">
                            {formatSeverityLabel(s.severity)}
                          </span>
                        </div>
                      </li>
                    ))}
                  </ul>
                  <p className="mb-2 mt-4 text-sm font-medium">AI summary</p>
                  <button
                    type="button"
                    data-testid="ticket-summary-btn"
                    onClick={() => void fetchSummary()}
                    className="min-h-touch w-full rounded-md border border-primary bg-primary-container px-4 py-2 text-sm font-medium text-primary"
                  >
                    Generate summary
                  </button>
                  {summaryText ? (
                    <p data-testid="ticket-summary-text" className="mt-2 text-sm whitespace-pre-wrap">
                      {summaryText}
                    </p>
                  ) : null}
                  {summaryMsg ? (
                    <p data-testid="ticket-summary-msg" className="mt-2 text-sm text-on-surface-variant">
                      {summaryMsg}
                    </p>
                  ) : null}
                </div>
              </section>
            </div>
            {sheetOpen ? (
              <AmbulanceBookingSheet
                ticketId={ticketId}
                ticketNo={ticket.ticket_no}
                orderId={ticket.order_id}
                onClose={() => setSheetOpen(false)}
                onBooked={onAmbulanceBooked}
              />
            ) : null}
          </div>
        ) : null}
      </StatePanel>
    </AppShell>
  );
}
