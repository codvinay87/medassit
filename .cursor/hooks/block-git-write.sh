#!/usr/bin/env bash
# Cursor beforeShellExecution hook (project hook: runs from the repo root).
# Denies git commands that write history or move branches/tags. Vinay commits and pushes himself.
# Allows read-only git (status, diff, log, show, branch listing, ...).
# Input: JSON on stdin, e.g. {"command":"git push origin main","cwd":"...","sandbox":false}
# Output: {"permission":"allow"} or {"permission":"deny","user_message":"...","agent_message":"..."}
# Parser: python3 if available, else jq, else a conservative grep fallback (works on stock macOS).

set -u
input="$(cat)"

PY=""
if command -v python3 >/dev/null 2>&1; then PY=python3
elif command -v python >/dev/null 2>&1 && python -c 'import sys; sys.exit(0 if sys.version_info[0]==3 else 1)' 2>/dev/null; then PY=python
fi

allow() { printf '{"permission":"allow"}\n'; exit 0; }

deny() {
  local what="$1"
  if [ -n "$PY" ]; then
    "$PY" - "$what" <<'PYEOF'
import json, sys
what = sys.argv[1]
print(json.dumps({
    "permission": "deny",
    "user_message": f"Blocked: {what}. Git writes are reserved for Vinay.",
    "agent_message": (
        f"The MedAssist project hook blocked '{what}'. Agents must not commit, push, merge, rebase, "
        "reset --hard, tag, or create branches. Read-only git (status, diff, log, show) is allowed. "
        "Leave the changes in the working tree and tell Vinay what changed so he can commit himself."
    ),
}))
PYEOF
  else
    printf '{"permission":"deny","user_message":"Blocked: %s. Git writes are reserved for Vinay.","agent_message":"Agents must not run git write commands. Leave changes uncommitted for Vinay."}\n' "$what"
  fi
  exit 0
}

# Quick exit for commands that do not mention git at all.
case "$input" in
  *git*) ;;
  *) allow ;;
esac

if [ -n "$PY" ]; then
  result="$(printf '%s' "$input" | "$PY" -c '
import json, re, shlex, sys

raw = sys.stdin.read()
try:
    cmd = str(json.loads(raw).get("command", ""))
except Exception:
    cmd = raw

OPERATORS = {"&&", "||", ";", "|", "&", "(", ")", "{", "}", ";;", "\n"}
WRAPPERS = {"sudo", "command", "exec", "env", "nohup", "time", "builtin", "xargs", "nice", "eval"}
GLOBAL_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--super-prefix", "--config-env"}
BLOCK_ALWAYS = {"commit", "push", "merge", "rebase", "tag"}

def tokens_of(s):
    try:
        lex = shlex.shlex(s.replace("\n", " ; "), posix=True, punctuation_chars=";&|(){}")
        lex.whitespace_split = True
        return list(lex)
    except ValueError:
        return re.findall(r"[^\s;&|()]+|[;&|()]", s)

def segments(toks):
    seg, out = [], []
    for t in toks:
        if t in OPERATORS or (t and all(ch in ";&|()" for ch in t)):
            if seg: out.append(seg)
            seg = []
        else:
            seg.append(t)
    if seg: out.append(seg)
    return out

def is_git(tok):
    return tok == "git" or tok.endswith("/git")

def check_git(args):
    # args: tokens after "git"
    i = 0
    while i < len(args) and args[i].startswith("-"):
        if args[i] in GLOBAL_WITH_VALUE:
            i += 2
        else:
            i += 1
    if i >= len(args):
        return None
    sub = args[i]
    rest = args[i + 1:]
    if sub in BLOCK_ALWAYS:
        return "git " + sub
    if sub == "reset" and any(a == "--hard" for a in rest):
        return "git reset --hard"
    if sub == "checkout" and any(a in ("-b", "-B") or a.startswith("-b") or a.startswith("-B") for a in rest if not a.startswith("--")):
        return "git checkout -b"
    if sub == "switch" and any(a in ("-c", "-C") or a.startswith("--create") for a in rest):
        return "git switch -c"
    return None

def scan(cmd, depth=0):
    if depth > 4:
        return None
    for seg in segments(tokens_of(cmd)):
        # drop leading env assignments and wrappers
        j = 0
        while j < len(seg) and (re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", seg[j]) or seg[j] in WRAPPERS or seg[j].startswith("-")):
            j += 1
        if j >= len(seg):
            continue
        head = seg[j]
        if is_git(head):
            hit = check_git(seg[j + 1:])
            if hit:
                return hit
        elif head in ("bash", "sh", "zsh", "dash") or head.endswith(("/bash", "/sh", "/zsh")):
            k = j + 1
            while k < len(seg):
                if re.match(r"^-[A-Za-z]*c[A-Za-z]*$", seg[k]) and k + 1 < len(seg):
                    hit = scan(seg[k + 1], depth + 1)
                    if hit:
                        return hit
                    break
                k += 1
        elif head == "eval":
            hit = scan(" ".join(seg[j + 1:]), depth + 1)
            if hit:
                return hit
    return None

hit = scan(cmd)
print(hit or "")
')"
  if [ -n "$result" ]; then deny "$result"; else allow; fi
fi

if command -v jq >/dev/null 2>&1; then
  cmd="$(printf '%s' "$input" | jq -r '.command // empty' 2>/dev/null)"
else
  cmd="$input"
fi

# Fallback without python3 or jq: walk the words of the command with bash itself.
norm="$(printf '%s' "$cmd" | tr '\n;&|()"' "'" | tr "'" ' ')"
prev=""
prev2=""
after_git=0
skip_next=0
sub=""
reset_hard=0
checkout_b=0
for w in $norm; do
  if [ "$after_git" = 1 ]; then
    case "$w" in
      -*)
        case "$w" in
          -C|-c|--git-dir|--work-tree|--namespace|--exec-path) skip_next=1 ;;
        esac
        case "$w" in
          --hard) reset_hard=1 ;;
          -b|-B|-b*|-B*) [ "$sub" = checkout ] && checkout_b=1 ;;
        esac
        ;;
      *)
        if [ "$skip_next" = 1 ]; then skip_next=0
        elif [ -z "$sub" ]; then sub="$w"; fi
        ;;
    esac
  fi
  case "$w" in
    git|*/git) after_git=1; sub="" ;;
  esac
  prev2="$prev"
  prev="$w"
done
case "$sub" in
  commit|push|merge|rebase|tag) deny "git $sub" ;;
  reset) [ "$reset_hard" = 1 ] && deny "git reset --hard" ;;
  checkout) [ "$checkout_b" = 1 ] && deny "git checkout -b" ;;
esac
allow
