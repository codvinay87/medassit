#!/usr/bin/env bash
# Cursor stop hook (project hook: runs from the repo root).
# Definition-of-Done backstop for the Agile Manager.
#
# Reads docs/agile/SPRINT.md. Any story whose Status is "In Review" or "Done" must have
# docs/agile/evidence/<ID>/verdict.md that contains a line "VERDICT: PASS" and no FAIL rows
# (a table cell equal to FAIL, or an "AC-n: FAIL" line; case-insensitive).
# If not, prints {"followup_message": "..."} so Cursor auto-submits a reminder to run /qa-playwright.
# Otherwise prints {}.
#
# Loop safety:
#   - stop input carries "loop_count" (auto follow-ups already sent) and "status".
#   - status "aborted" or "error"        -> {} (never fight a cancelled or failed turn)
#   - "stop_hook_active": true          -> {} (Claude-style flag, honoured if present)
#   - loop_count >= DOD_GATE_MAX_LOOPS  -> {} (default 3), logged to stderr
#   - hooks.json also caps this script with "loop_limit": 3
# Always exits 0 with valid JSON.

set -u
input="$(cat)"

PY=""
if command -v python3 >/dev/null 2>&1; then PY=python3
elif command -v python >/dev/null 2>&1 && python -c 'import sys; sys.exit(0 if sys.version_info[0]==3 else 1)' 2>/dev/null; then PY=python
fi

if [ -z "$PY" ]; then
  echo '{}'
  exit 0
fi

# Project root: this script lives in <root>/.cursor/hooks/
ROOT="$(cd "$(dirname "$0")/../.." 2>/dev/null && pwd)"
if [ ! -f "$ROOT/docs/agile/SPRINT.md" ] && [ -f "./docs/agile/SPRINT.md" ]; then
  ROOT="$(pwd)"
fi

printf '%s' "$input" | DOD_ROOT="$ROOT" "$PY" -c '
import json, os, re, sys

BT = chr(96)
MD_MARKS = "*_" + BT

def done(obj):
    print(json.dumps(obj))
    sys.exit(0)

try:
    payload = json.loads(sys.stdin.read() or "{}")
    if not isinstance(payload, dict):
        payload = {}
except Exception:
    payload = {}

status = str(payload.get("status", "completed"))
if status in ("aborted", "error"):
    done({})
if payload.get("stop_hook_active") is True:
    done({})
try:
    loop_count = int(payload.get("loop_count", 0) or 0)
except Exception:
    loop_count = 0
try:
    max_loops = int(os.environ.get("DOD_GATE_MAX_LOOPS", "3"))
except Exception:
    max_loops = 3
if loop_count >= max_loops:
    sys.stderr.write("dod-gate: loop_count %d reached limit %d; not sending another follow-up.\n" % (loop_count, max_loops))
    done({})

root = os.environ.get("DOD_ROOT", ".")
sprint = os.path.join(root, "docs", "agile", "SPRINT.md")
if not os.path.isfile(sprint):
    done({})

ID_RE = re.compile(r"\bMA-\d{3,}\b")
STATUS_WORDS = ["in review", "in progress", "ready", "done", "blocked", "todo"]

def norm(s):
    s = re.sub("[" + re.escape(MD_MARKS) + "]", "", s)
    return re.sub(r"\s+", " ", s).strip().lower()

stories = {}
order = []
status_col = None
lines = open(sprint, encoding="utf-8", errors="replace").read().splitlines()

for line in lines:
    if "|" in line:
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        lowered = [norm(c) for c in cells]
        if "status" in lowered and not ID_RE.search(line):
            status_col = lowered.index("status")
            continue
        if cells and all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
            continue
        m = ID_RE.search(line)
        if not m:
            continue
        sid = m.group(0)
        st = None
        if status_col is not None and status_col < len(cells):
            st = norm(cells[status_col])
        if st not in STATUS_WORDS:
            found = [w for w in STATUS_WORDS if re.search(r"\b" + w + r"\b", norm(line))]
            st = found[0] if found else None
        if st:
            if sid not in stories:
                order.append(sid)
            stories[sid] = st
    else:
        # Non-table form, e.g. "- MA-001: In Review"
        m = ID_RE.search(line)
        if not m:
            continue
        sid = m.group(0)
        found = [w for w in STATUS_WORDS if re.search(r"\b" + w + r"\b", norm(line))]
        if found:
            if sid not in stories:
                order.append(sid)
            stories[sid] = found[0]

MARK = r"[*_ \t" + BT + r"]*"

def verdict_ok(sid):
    path = os.path.join(root, "docs", "agile", "evidence", sid, "verdict.md")
    if not os.path.isfile(path):
        return False, "there is no docs/agile/evidence/%s/verdict.md" % sid
    text = open(path, encoding="utf-8", errors="replace").read()
    has_pass = False
    fail_rows = 0
    for raw in text.splitlines():
        line = raw.strip()
        if re.match("^" + MARK + "VERDICT" + MARK + ":" + MARK + "PASS\\b", line, re.I):
            has_pass = True
        if re.match("^" + MARK + "VERDICT" + MARK + ":" + MARK + "FAIL\\b", line, re.I):
            return False, "its verdict.md says VERDICT: FAIL"
        if "|" in line:
            cells = [norm(c) for c in line.strip("|").split("|")]
            if any(c == "fail" for c in cells):
                fail_rows += 1
        elif re.match(r"^[-*\s]*[*_]*AC-\d+[*_]*\s*[:=\-]\s*[*_]*FAIL\b", line, re.I):
            fail_rows += 1
    if fail_rows:
        return False, "its verdict.md has %d FAIL row(s)" % fail_rows
    if not has_pass:
        return False, "its verdict.md has no VERDICT: PASS line"
    return True, "ok"

problems = []
for sid in order:
    st = stories[sid]
    if st in ("in review", "done"):
        ok, why = verdict_ok(sid)
        if not ok:
            problems.append("%s is %s but %s" % (sid, "In Review" if st == "in review" else "Done", why))

if not problems:
    done({})

ids = [p.split(" ")[0] for p in problems]
msg = (
    "Definition of Done gate: " + "; ".join(problems) + ". "
    "Run /qa-playwright for " + ", ".join(ids) + " (headed Playwright: cd web && npx playwright test --headed --workers 1 -g \"" + ids[0] + "\"), "
    "make sure docs/agile/evidence/<ID>/verdict.md has every AC row PASS and a final line VERDICT: PASS, "
    "and only then mark the story Done in docs/agile/SPRINT.md. "
    "If QA fails, send the failing AC back to the dev (max 3 rounds, then mark Blocked and ask Vinay). "
    "Do not finish while a story is In Review or Done without PASS evidence."
)
done({"followup_message": msg})
'
exit 0
