export function formatPaise(paise: number): string {
  return `₹${(paise / 100).toLocaleString("en-IN", { minimumFractionDigits: 0, maximumFractionDigits: 2 })}`;
}

/** All displayed times in IST (R-007). */
export function formatIst(date: Date | string | number): string {
  const d = typeof date === "string" || typeof date === "number" ? new Date(date) : date;
  return d.toLocaleString("en-IN", {
    timeZone: "Asia/Kolkata",
    dateStyle: "medium",
    timeStyle: "short",
  });
}

export function formatIstTime(date: Date): string {
  return date.toLocaleString("en-IN", {
    timeZone: "Asia/Kolkata",
    timeStyle: "short",
  });
}

/** Compact IST label for ticket timeline and messages (ends with IST). */
export function formatIstLabel(date: Date | string | number): string {
  const d = typeof date === "string" || typeof date === "number" ? new Date(date) : date;
  return `${formatIstTime(d)} IST`;
}

export function formatPriorityLabel(priority: string): string {
  const word = priority.charAt(0) + priority.slice(1).toLowerCase();
  return `Priority: ${word}`;
}

export function formatInrAmount(amountInr: number): string {
  return `₹${amountInr.toFixed(2)}`;
}

const TICKET_STATUS_LABELS: Record<string, string> = {
  OPEN: "Ticket opened",
  CHECKIN_SENT: "Check-in sent",
  NEEDS_CALLBACK: "Needs callback",
  ESCALATED: "Escalated",
  AMBULANCE_ASSIGNED: "Ambulance assigned",
  AMBULANCE_COMPLETED: "Ambulance completed",
  RESOLVED: "Resolved",
  CLOSED: "Closed",
  CANCELLED: "Cancelled",
};

export function ticketTimelineStatusLabel(status: string): string {
  return TICKET_STATUS_LABELS[status] ?? status.replaceAll("_", " ");
}

export function formatActorLabel(actorType: string): string {
  const key = actorType.toLowerCase();
  if (key === "agent") return "Agent";
  if (key === "system") return "System";
  if (key === "n8n") return "n8n";
  return actorType;
}

const INBOUND_REPLY_LABELS: Record<string, string> = {
  ALL_GOOD: "All good",
  TALK: "Talk to support",
  AMBULANCE: "Need ambulance",
  OTHER: "Other",
  UNMATCHED: "Unrecognised reply",
};

function channelDisplayName(channel: string): string {
  const ch = channel.toLowerCase();
  if (ch === "whatsapp") return "WhatsApp";
  if (ch === "telegram") return "Telegram";
  if (ch === "email" || ch === "gmail") return "Email";
  return channel;
}

export function formatSeverityLabel(severity: string): string {
  return severity.charAt(0).toUpperCase() + severity.slice(1).toLowerCase();
}

export function formatMessageDisplay(message: {
  direction: string;
  channel: string;
  body_preview: string | null;
  status: string;
}): string {
  if (message.direction === "outbound") {
    const ch = channelDisplayName(message.channel);
    const status = message.status ? ` (${message.status})` : "";
    return `Check-in sent on ${ch}${status}`;
  }
  let action = "OTHER";
  if (message.body_preview) {
    try {
      const parsed = JSON.parse(message.body_preview) as { action?: string };
      if (parsed.action) action = parsed.action;
    } catch {
      action = "UNMATCHED";
    }
  }
  const label = INBOUND_REPLY_LABELS[action] ?? INBOUND_REPLY_LABELS.OTHER;
  return `Customer replied: ${label}`;
}
/** Short relative time such as "just now", "2 min ago", "3 h ago". */
export function formatRelativeAgo(value: Date | string | number | null | undefined, now: Date = new Date()): string {
  if (value == null) return "";
  const d = typeof value === "string" || typeof value === "number" ? new Date(value) : value;
  const mins = Math.max(0, Math.floor((now.getTime() - d.getTime()) / 60_000));
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins} min ago`;
  const hours = Math.floor(mins / 60);
  if (hours < 24) return `${hours} h ago`;
  return `${Math.floor(hours / 24)} d ago`;
}
