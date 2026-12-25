// Scrub And Validate — WF1 node "Scrub And Validate" (PLAN §4.3.1)
const out = [];
for (const item of $input.all()) {
  const p = item.json.body ?? item.json;
  const errors = [];
  const phoneOk = /^\+91\d{10}$/.test(p?.customer?.phone_e164 ?? '');
  const emailOk = /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(p?.customer?.email ?? '');
  if (!p?.checkin_id) errors.push('checkin_id missing');
  if (!/^MA-[A-Z0-9]{4}$/.test(p?.session_code ?? '')) errors.push('bad session_code');
  if (!phoneOk && !p?.customer?.telegram_chat_id && !emailOk) errors.push('no reachable channel');
  const first = (p?.customer?.first_name ?? 'there').replace(/[^\p{L} ]/gu, '').slice(0, 30);
  const code = p?.session_code;
  const text = `Hi ${first}, this is medical support checking in on your recent order ${p?.order?.order_no}.\n` +
    `Is everything OK? Reply with a number and your code ${code}:\n` +
    `1 = All good\n2 = Talk to medical support\n3 = Need an ambulance\n4 = Other help\n` +
    `Demo only. In an emergency call 112.`;
  out.push({
    json: {
      valid: errors.length === 0,
      errors,
      checkin_id: p?.checkin_id,
      ticket_no: p?.ticket_no,
      session_code: code,
      wait_minutes: Math.min(Math.max(Number(p?.wait_minutes ?? 30), 1), 120),
      phone_e164: phoneOk ? p.customer.phone_e164 : null,
      email: emailOk ? p.customer.email : null,
      telegram_chat_id: p?.customer?.telegram_chat_id ?? null,
      order_no: p?.order?.order_no,
      message_text: text,
    },
  });
}
return out;