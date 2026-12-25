"use client";

import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api/client";

type CallScript = {
  order_no: string;
  customer: { name: string; phone_e164: string; address: string };
};

type BookingResult = {
  ambulance_request_id: string;
  ticket_id: string;
  driver_id: string | null;
  status: string;
  distance_km: number | null;
};

const REASONS = [
  { value: "customer_requested", label: "Customer requested" },
  { value: "agent_judgement", label: "Agent judgement" },
  { value: "no_response_risk", label: "No response and risk" },
];

const STEPS = [
  { key: "assigned", label: "Assigned", active: true },
  { key: "en-route", label: "En route", active: false },
  { key: "arrived", label: "Arrived", active: false },
  { key: "handed-over", label: "Handed over", active: false },
];

type Props = {
  ticketId: string;
  ticketNo: string;
  orderId: string;
  onClose: () => void;
  onBooked: () => void | Promise<void>;
};

/** Design 8.5: confirm-before-booking sheet for medical support. */
export function AmbulanceBookingSheet({ ticketId, ticketNo, orderId, onClose, onBooked }: Props) {
  const [verified, setVerified] = useState(false);
  const [reason, setReason] = useState(REASONS[0].value);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<BookingResult | null>(null);
  const dialogRef = useRef<HTMLDivElement>(null);

  const script = useQuery({
    queryKey: ["call-script", orderId],
    queryFn: () => apiFetch<CallScript>(`/api/v1/orders/${orderId}/call-script`),
  });

  useEffect(() => {
    dialogRef.current?.focus();
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  async function submit() {
    if (!verified || pending) return;
    setPending(true);
    setError(null);
    try {
      const res = await apiFetch<BookingResult>(`/api/v1/tickets/${ticketId}/ambulance-requests`, {
        method: "POST",
        headers: { "Idempotency-Key": `web-amb-${ticketId}` },
      });
      setResult(res);
      await onBooked();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Booking failed");
    } finally {
      setPending(false);
    }
  }

  const customer = script.data?.customer;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="amb-modal-title"
        tabIndex={-1}
        data-testid="amb-sheet"
        className="flex max-h-full w-full max-w-lg flex-col gap-4 overflow-y-auto rounded-lg border border-slate-300 bg-white p-6 shadow-lg"
      >
        <header className="flex items-center justify-between border-b border-slate-200 pb-3">
          <h2 id="amb-modal-title" className="text-xl font-semibold text-on-surface">
            Book ambulance
          </h2>
          <span data-testid="amb-ticket-no" className="font-mono text-sm text-on-surface-variant">
            {ticketNo}
          </span>
        </header>

        <div
          data-testid="amb-customer"
          className="flex flex-col gap-1 rounded-md border border-slate-200 bg-slate-50 p-3"
        >
          {script.isLoading ? (
            <p className="text-sm text-on-surface-variant">Loading customer details…</p>
          ) : script.error ? (
            <p role="alert" className="text-sm text-error">
              {script.error.message}
            </p>
          ) : customer ? (
            <>
              <div className="flex items-center justify-between gap-2">
                <span data-testid="amb-customer-name" className="font-medium text-on-surface">
                  {customer.name}
                </span>
                <span data-testid="amb-customer-phone" className="font-mono text-sm text-on-surface">
                  {customer.phone_e164}
                </span>
              </div>
              <p data-testid="amb-customer-address" className="text-sm text-on-surface-variant">
                {customer.address}
              </p>
            </>
          ) : null}
        </div>

        {result ? (
          <div data-testid="amb-assigned" className="flex flex-col gap-3">
            <div className="flex flex-col gap-1 rounded-md bg-green-100 p-3 text-green-900">
              <span className="text-sm font-medium">Nearest driver assigned automatically</span>
              <span data-testid="amb-distance" className="text-sm tabular-nums">
                {result.distance_km != null ? `${result.distance_km} km away` : "Distance not available"}
              </span>
            </div>
            <ol className="grid grid-cols-4 gap-1 text-center">
              {STEPS.map((s) => (
                <li
                  key={s.key}
                  data-testid={`amb-step-${s.key}`}
                  data-active={String(s.active)}
                  className={
                    s.active
                      ? "rounded bg-teal-100 p-2 text-sm font-medium text-teal-900"
                      : "rounded bg-slate-100 p-2 text-sm text-on-surface-variant"
                  }
                >
                  {s.label}
                </li>
              ))}
            </ol>
          </div>
        ) : (
          <div data-testid="amb-form" className="flex flex-col gap-4">
            <label className="flex min-h-touch cursor-pointer items-start gap-3 rounded-md border border-slate-300 p-3">
              <input
                type="checkbox"
                data-testid="amb-verify"
                checked={verified}
                onChange={(e) => setVerified(e.target.checked)}
                className="mt-1 h-5 w-5"
              />
              <span className="text-on-surface">
                I have verified with the customer that an ambulance is needed
              </span>
            </label>

            <label className="flex flex-col gap-1">
              <span className="text-sm font-medium text-on-surface">Reason</span>
              <select
                data-testid="amb-reason"
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                className="min-h-touch rounded border border-slate-400 bg-white px-3"
              >
                {REASONS.map((r) => (
                  <option key={r.value} value={r.value}>
                    {r.label}
                  </option>
                ))}
              </select>
            </label>

            <p className="text-sm text-error">
              Also advise the customer to call 112 if life-threatening.
            </p>

            {error ? (
              <p role="alert" data-testid="amb-error" className="text-sm text-error">
                {error}
              </p>
            ) : null}

            <button
              type="button"
              data-testid="amb-submit"
              disabled={!verified || pending}
              onClick={() => void submit()}
              className="min-h-touch w-full rounded-md bg-error px-4 py-3 font-semibold text-white disabled:cursor-not-allowed disabled:opacity-45"
            >
              {pending ? "Assigning nearest driver..." : "Book ambulance"}
            </button>
          </div>
        )}

        <footer className="flex items-center justify-between border-t border-slate-200 pt-3">
          <button
            type="button"
            data-testid="amb-close"
            onClick={onClose}
            className="min-h-touch text-sm font-medium text-primary underline"
          >
            Back to {ticketNo}
          </button>
        </footer>
      </div>
    </div>
  );
}
