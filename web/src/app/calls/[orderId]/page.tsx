"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AppShell } from "@/components/AppShell";
import { StatePanel } from "@/components/StatePanel";
import { apiFetch } from "@/lib/api/client";
import { openBearerStream } from "@/lib/api/sse";

type CallOutcome = "reached_ok" | "reached_concern" | "not_reachable";

const OUTCOME_OPTIONS: Array<{ value: CallOutcome; label: string }> = [
  { value: "reached_ok", label: "Reached, all OK" },
  { value: "reached_concern", label: "Reached, has concern" },
  { value: "not_reachable", label: "Not reachable" },
];

type RagMatch = {
  text: string;
  source_title: string;
  url: string;
};

export default function CallScreenPage() {
  const { orderId } = useParams();
  const oid = String(orderId);
  const qc = useQueryClient();
  const [ticketId, setTicketId] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [symptomText, setSymptomText] = useState("");
  const [severity, setSeverity] = useState<"mild" | "moderate" | "severe">("moderate");
  const [ragResults, setRagResults] = useState<RagMatch[]>([]);
  const [ragSearching, setRagSearching] = useState(false);
  const [symptomLogged, setSymptomLogged] = useState(false);
  const [outcome, setOutcome] = useState<CallOutcome>("reached_ok");
  const [notes, setNotes] = useState("");
  const [summaryText, setSummaryText] = useState<string | null>(null);
  const [copyLabel, setCopyLabel] = useState("Copy number");
  const symptomInputRef = useRef<HTMLInputElement>(null);
  const streamAbort = useRef<AbortController | null>(null);

  const orderQ = useQuery({
    queryKey: ["order", oid],
    queryFn: () => apiFetch<{ call_id: string | null; order_no: string }>(`/api/v1/orders/${oid}`),
  });

  const scriptQ = useQuery({
    queryKey: ["call-script", oid],
    queryFn: () =>
      apiFetch<{
        order_no: string;
        customer: { name: string; phone_e164: string; address: string };
        general_steps: string[];
        medicines: Array<{
          name: string;
          pointers: Array<{ text: string; source_title: string; url: string }>;
        }>;
        disclaimer: string;
      }>(`/api/v1/orders/${oid}/call-script`),
  });

  const callId = orderQ.data?.call_id;
  const customer = scriptQ.data?.customer;

  const refresh = useCallback(async () => {
    await qc.invalidateQueries({ queryKey: ["order", oid] });
    await qc.invalidateQueries({ queryKey: ["call-script", oid] });
  }, [qc, oid]);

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

  const searchLibrary = useCallback(async () => {
    if (!ticketId || !symptomText.trim()) return;
    streamAbort.current?.abort();
    const ac = new AbortController();
    streamAbort.current = ac;
    setRagSearching(true);
    setRagResults([]);
    setMsg(null);
    try {
      await openBearerStream(
        `/api/v1/tickets/${ticketId}/symptoms/stream`,
        (event, data) => {
          if (event === "symptom.saved") {
            setSymptomLogged(true);
          }
          if (event === "match") {
            const parsed = JSON.parse(data) as RagMatch;
            setRagResults((prev) => [...prev, parsed]);
          }
          if (event === "done") {
            setRagSearching(false);
          }
        },
        ac.signal,
        undefined,
        {
          method: "POST",
          body: JSON.stringify({ text: symptomText.trim(), severity }),
        },
      );
      setRagSearching(false);
    } catch (e) {
      if ((e as Error).name !== "AbortError") {
        setMsg(e instanceof Error ? e.message : "Library search failed");
      }
      setRagSearching(false);
    }
  }, [severity, symptomText, ticketId]);

  const fetchSummary = useCallback(async () => {
    if (!ticketId) return;
    setMsg(null);
    try {
      const res = await apiFetch<{ summary: string | null; message: string | null }>(
        `/api/v1/tickets/${ticketId}/summary`,
        { method: "POST" },
      );
      if (res.summary) {
        setSummaryText(res.summary);
      } else {
        setMsg(res.message ?? "Summary unavailable");
      }
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "Summary failed");
    }
  }, [ticketId]);

  const completeCall = useCallback(async () => {
    if (!callId) return;
    try {
      await apiFetch(`/api/v1/calls/${callId}/complete`, {
        method: "POST",
        body: JSON.stringify({
          outcome,
          notes: notes.trim() || undefined,
        }),
      });
      setMsg("Call completed — check-in scheduled");
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "Complete failed");
    }
  }, [callId, notes, outcome]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement | null)?.tagName ?? "";
      const inField = tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT";
      if (e.key.toLowerCase() === "s" && !e.metaKey && !e.ctrlKey && !inField) {
        e.preventDefault();
        symptomInputRef.current?.focus();
      }
      if (e.key === "Enter" && e.ctrlKey && ticketId) {
        e.preventDefault();
        void completeCall();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [completeCall, ticketId]);

  useEffect(() => () => streamAbort.current?.abort(), []);

  async function copyPhone() {
    if (!customer?.phone_e164) return;
    try {
      await navigator.clipboard.writeText(customer.phone_e164);
      setCopyLabel("Copied");
      window.setTimeout(() => setCopyLabel("Copy number"), 1500);
    } catch {
      setMsg("Could not copy number");
    }
  }

  const orderNo = scriptQ.data?.order_no ?? orderQ.data?.order_no ?? "—";

  return (
    <AppShell title="Call workspace" onRefresh={refresh}>
      <StatePanel loading={scriptQ.isLoading || orderQ.isLoading} error={scriptQ.error?.message || orderQ.error?.message}>
        <div className="mx-auto grid max-w-7xl grid-cols-1 gap-4 p-4 lg:grid-cols-12" data-testid="call-workspace">
          <div className="flex flex-col gap-4 lg:col-span-7">
            <CallPanel>
              <div className="mb-3 flex items-center gap-2">
                <Link href="/alerts" className="text-sm text-primary underline">
                  Live alerts
                </Link>
                <h2 className="text-lg font-semibold">Call script</h2>
                <span className="font-mono text-sm text-on-surface-variant">{orderNo}</span>
              </div>
              <ol className="list-decimal space-y-2 pl-5 text-sm">
                {(scriptQ.data?.general_steps ?? []).map((s) => (
                  <li key={s}>{s}</li>
                ))}
              </ol>
            </CallPanel>
            {(scriptQ.data?.medicines ?? []).map((m) => (
              <CallPanel key={m.name}>
                <h3 className="font-semibold">{m.name}</h3>
                <ul className="mt-2 space-y-2">
                  {m.pointers.map((p) => (
                    <li key={`${p.url}-${p.source_title}`} className="rounded border bg-surface-container-low p-2 text-sm">
                      <p>{p.text}</p>
                      <a href={p.url} className="mt-1 inline-block text-primary underline" target="_blank" rel="noreferrer">
                        {p.source_title}
                      </a>
                    </li>
                  ))}
                </ul>
              </CallPanel>
            ))}
            {scriptQ.data?.disclaimer ? (
              <p className="text-xs text-on-surface-variant">{scriptQ.data.disclaimer}</p>
            ) : null}
          </div>

          <p className="sr-only">Call workspace</p>

          <div className="flex flex-col gap-4 lg:col-span-5">
            <CallPanel>
              <h2 className="text-lg font-semibold">{customer?.name ?? "Customer"}</h2>
              <p className="font-mono text-sm" data-testid="customer-phone">
                {customer?.phone_e164}
              </p>
              <p className="text-sm text-on-surface-variant">{customer?.address}</p>
              <button
                type="button"
                className="mt-2 min-h-touch rounded-md border px-3 py-2 text-sm"
                onClick={() => void copyPhone()}
                data-testid="copy-phone-btn"
              >
                {copyLabel}
              </button>
            </CallPanel>

            <CallPanel>
              <h3 className="font-semibold">Log symptom</h3>
              <input
                ref={symptomInputRef}
                type="text"
                className="mt-2 min-h-touch w-full rounded border px-3 py-2 text-sm"
                placeholder="Describe symptom..."
                value={symptomText}
                onChange={(e) => setSymptomText(e.target.value)}
                disabled={!ticketId}
                data-testid="symptom-input"
              />
              <div className="mt-2 flex gap-2">
                <select
                  aria-label="Severity"
                  className="min-h-touch flex-1 rounded border px-3 py-2 text-sm"
                  value={severity}
                  onChange={(e) => setSeverity(e.target.value as typeof severity)}
                  disabled={!ticketId}
                  data-testid="symptom-severity"
                >
                  <option value="mild">Mild</option>
                  <option value="moderate">Moderate</option>
                  <option value="severe">Severe</option>
                </select>
                <button
                  type="button"
                  className="min-h-touch rounded-md bg-primary px-4 text-sm text-white disabled:opacity-50"
                  disabled={!ticketId || !symptomText.trim() || ragSearching}
                  onClick={() => void searchLibrary()}
                  data-testid="search-library-btn"
                >
                  Search library
                </button>
              </div>
              {symptomLogged ? (
                <p className="sr-only" data-testid="symptom-logged">
                  Symptom logged
                </p>
              ) : null}
              {ragSearching ? (
                <p className="mt-2 text-sm text-primary" data-testid="rag-searching">
                  Searching…
                </p>
              ) : null}
              <div className="mt-2 space-y-2" data-testid="rag-results">
                {ragResults.map((r, i) => (
                  <div key={`${r.source_title}-${i}`} className="rounded border bg-surface-container-low p-2 text-sm" data-testid="rag-result">
                    <p>{r.text}</p>
                    <span className="mt-1 inline-block text-primary" data-testid="rag-source-title">
                      {r.source_title}
                    </span>
                  </div>
                ))}
              </div>
            </CallPanel>

            <CallPanel>
              <label className="flex flex-col gap-1 text-sm">
                <span className="font-medium">Call outcome</span>
                <select
                  className="min-h-touch rounded border px-3 py-2"
                  value={outcome}
                  onChange={(e) => setOutcome(e.target.value as CallOutcome)}
                  disabled={!ticketId}
                  data-testid="call-outcome"
                >
                  {OUTCOME_OPTIONS.map((o) => (
                    <option key={o.value} value={o.value}>
                      {o.label}
                    </option>
                  ))}
                </select>
              </label>
              <label className="mt-2 flex flex-col gap-1 text-sm">
                <span className="font-medium">Notes</span>
                <textarea
                  rows={2}
                  className="rounded border px-3 py-2"
                  placeholder="Add brief call notes..."
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  disabled={!ticketId}
                  data-testid="call-notes"
                />
              </label>
              <div className="mt-2 flex flex-wrap gap-2">
                <button
                  type="button"
                  className="min-h-touch rounded-md border px-4 text-sm disabled:opacity-50"
                  disabled={!ticketId || !symptomLogged}
                  onClick={() => void fetchSummary()}
                  data-testid="summary-btn"
                >
                  Summary
                </button>
                <button
                  type="button"
                  className="min-h-touch rounded-md bg-primary px-4 text-sm text-white disabled:opacity-50"
                  disabled={!callId}
                  onClick={() => void startCall()}
                  data-testid="start-call-btn"
                >
                  Start call
                </button>
                <button
                  type="button"
                  className="min-h-touch rounded-md border px-4 text-sm disabled:opacity-50"
                  disabled={!ticketId}
                  onClick={() => void completeCall()}
                  data-testid="complete-call-btn"
                >
                  Complete call and schedule check-in
                </button>
              </div>
              {summaryText ? (
                <p className="mt-3 rounded border bg-surface-container-low p-3 text-sm" data-testid="call-summary-text">
                  {summaryText}
                </p>
              ) : null}
              {msg ? (
                <p className="mt-2 text-sm" data-testid="call-status-msg">
                  {msg}
                </p>
              ) : null}
            </CallPanel>
          </div>
        </div>
      </StatePanel>
    </AppShell>
  );
}

function CallPanel({ children }: { children: ReactNode }) {
  return <section className="rounded-md border border-outline-variant bg-white p-4">{children}</section>;
}