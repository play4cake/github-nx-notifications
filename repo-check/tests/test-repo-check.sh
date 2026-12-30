#!/usr/bin/env bash
# EN: Test of p4c-repo-check on fake repositories, a SEND_CMD stub and a fake Telegram Bot API
#   (everything lives in a scratch directory, the system is not touched).
#     bash test-repo-check.sh <path to p4c-repo-check> <empty scratch directory>
# RU: Тест p4c-repo-check на поддельных репозиториях, с заглушкой SEND_CMD и поддельным Telegram Bot API
#   (всё лежит во временном каталоге, система не затрагивается).
#     bash test-repo-check.sh <путь к p4c-repo-check> <пустой временный каталог>
# shellcheck disable=SC2015,SC2143  # test checks of the form "A && ok || bad" are intentional · проверки вида "A && ok || bad" сделаны намеренно
set -uo pipefail
BIN="$(readlink -f "$1")"; T="$(readlink -f "$2")"
[[ -x "$BIN" || -f "$BIN" ]] || { echo "no $BIN"; exit 2; }
mkdir -p "$T" && cd "$T" || exit 2
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@t GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@t GIT_CONFIG_GLOBAL=/dev/null
export HOME="$T"
unset SEND_CMD TG_BOT_TOKEN TG_CHAT_ID REPO_CHECK_ENV CREDENTIALS_DIRECTORY
fail=0
ok()  { echo "  ok   $*"; }
bad() { echo "  FAIL $*"; fail=1; }
has()   { grep -qF -- "$2" <<< "$1" && ok "$3" || { bad "$3"; printf '%s\n' "$1" | sed 's/^/       | /'; }; }
hasnt() { grep -qF -- "$2" <<< "$1" && { bad "$3"; printf '%s\n' "$1" | sed 's/^/       | /'; } || ok "$3"; }
mkrepo() { git init -q -b main "$1" && git -C "$1" commit -q --allow-empty -m init; }

INFRA="$T/infra with space!"; STER="$T/public"
mkrepo "$INFRA"
printf '/clean/\n/svc/\n' > "$INFRA/.gitignore"; git -C "$INFRA" add .gitignore; git -C "$INFRA" commit -q -m ign
mkrepo "$INFRA/clean"
mkrepo "$INFRA/svc"; printf '# x\n\n## 1.2.0 — 2026-12-28\n' > "$INFRA/svc/CHANGELOG.md"; git -C "$INFRA/svc" add -A; git -C "$INFRA/svc" commit -q -m v
# EN: nested, not in .gitignore (and an HTML special character)
# RU: вложенное, нет в .gitignore (и спецсимвол HTML)
mkrepo "$INFRA/a&b"
echo dirty > "$INFRA/dirty.txt"                        # uncommitted in the root · незакоммиченное в корне
git -C "$INFRA/clean" branch feature-x                 # extra branch · лишняя ветка
# public copy with an origin: 1 ahead, 1 behind · публичная копия с origin: 1 впереди, 1 позади
git init -q --bare -b main "$T/remote.git"
mkrepo "$STER/svc-public"; printf '## 1.1.0\n' > "$STER/svc-public/CHANGELOG.md"; git -C "$STER/svc-public" add -A; git -C "$STER/svc-public" commit -q -m v
git -C "$STER/svc-public" remote add origin "$T/remote.git"; git -C "$STER/svc-public" push -q origin main 2>/dev/null
git clone -q "$T/remote.git" "$T/other" && git -C "$T/other" commit -q --allow-empty -m up && git -C "$T/other" push -q origin main 2>/dev/null
git -C "$STER/svc-public" fetch -q origin; git -C "$STER/svc-public" commit -q --allow-empty -m local
# import checks · проверки импорта
mkdir -p "$INFRA/chk"; printf 'exit 0\n' > "$INFRA/chk/ok.sh"; printf 'exit 3\n' > "$INFRA/chk/stale.sh"; printf 'exit 1\n' > "$INFRA/chk/err.sh"
git -C "$INFRA" add chk; git -C "$INFRA" commit -q -m chk

cat > "$T/repos.conf" <<CONFEOF
# test
INFRA=$INFRA
STERILE=$STER
pair|svc|svc-public
pair|clean|nope
check|ok|bash chk/ok.sh --check
check|stale|bash chk/stale.sh --check
check|err|bash chk/err.sh --check
CONFEOF
cat > "$T/send-stub" <<'STUBEOF'
#!/usr/bin/env bash
{ cat; echo "=== END"; } >> "$STUB_LOG"
STUBEOF
chmod +x "$T/send-stub"
export P4C_REPO_CHECK_CONF="$T/repos.conf" P4C_REPO_CHECK_STATE="$T/state" P4C_REPO_CHECK_HOST="test<h>" STUB_LOG="$T/sent.log"
export SEND_CMD="'$T/send-stub'"
sends() { grep -c '^=== END' "$STUB_LOG" 2>/dev/null || echo 0; }

echo "== --print"
out="$(bash "$BIN" --print)"; rc=$?
[[ $rc == 0 ]] && ok "exit code 0" || bad "exit code $rc"
has "$out" "infra: uncommitted files: 1" "uncommitted file in the root"
has "$out" "infra: nested repo not in .gitignore: a&b" "nested repo not in .gitignore"
has "$out" "infra/clean: extra branches: feature-x" "extra branch"
has "$out" "public/svc-public: main is 1 ahead of origin/main" "ahead of origin"
has "$out" "public/svc-public: main is 1 behind origin/main" "behind origin"
has "$out" "public/svc-public: version 1.1.0, infra/svc has 1.2.0" "pair versions"
has "$out" "pair clean ↔ nope: directory missing" "pair without a directory"
has "$out" "import stale: copies are stale" "stale import (code 3)"
has "$out" "import err: check failed (code 1)" "import error"
hasnt "$out" "import ok" "import ok is silent"
hasnt "$out" "infra/a&b:" "clean nested repo has no problems"
[[ ! -e "$T/sent.log" && ! -e "$T/state" ]] && ok "--print sends and remembers nothing" || bad "--print left traces"
[[ -z "$(git -C "$INFRA" status --porcelain | grep -v -e dirty.txt -e 'a&b')" ]] && ok "repos untouched" || bad "the repos changed"

echo "== sending (SEND_CMD)"
bash "$BIN" >/dev/null; msg="$(cat "$T/sent.log")"
[[ "$(sends)" == 1 ]] && ok "one message" || bad "messages: $(sends)"
has "$msg" "Repositories on test&lt;h&gt;</b>: 9 problem(s)" "heading, host escaped"
has "$msg" "• infra: nested repo not in .gitignore: a&amp;b" "& escaped"
bash "$BIN" >/dev/null
[[ "$(sends)" == 1 ]] && ok "unchanged - not sent again" || bad "repeat: $(sends)"
bash "$BIN" --force >/dev/null
[[ "$(sends)" == 2 ]] && ok "--force sends" || bad "--force: $(sends)"

echo "== all fixed"
rm "$INFRA/dirty.txt"; echo '/a&b/' >> "$INFRA/.gitignore"; git -C "$INFRA" commit -q -am ign2
git -C "$INFRA/clean" branch -q -D feature-x
git -C "$STER/svc-public" reset -q --hard origin/main; printf '## 1.2.0\n' > "$STER/svc-public/CHANGELOG.md"
git -C "$STER/svc-public" add -A; git -C "$STER/svc-public" commit -q -m v12; git -C "$STER/svc-public" push -q origin main 2>/dev/null
sed -i -e '/^pair|clean/d' -e '/stale/d' -e '/err\.sh/d' "$T/repos.conf"
out="$(bash "$BIN" --print)"; has "$out" "problems 0" "--print: problems 0"
bash "$BIN" >/dev/null; msg="$(tail -n 3 "$T/sent.log")"
[[ "$(sends)" == 3 ]] && ok "\"all clean\" message" || bad "messages: $(sends)"
has "$msg" "all clean (problems before: 9)" "\"all clean\" text"
bash "$BIN" >/dev/null
[[ "$(sends)" == 3 ]] && ok "still clean - silent" || bad "extra: $(sends)"

echo "== first run on clean repos"
rm -rf "$T/state" "$T/sent.log"
bash "$BIN" >/dev/null
[[ "$(sends)" == 0 && -s "$T/state/last.sha" ]] && ok "silent, but remembers" || bad "first clean run: $(sends)"

echo "== Telegram Bot API (fake server, token from an env file)"
echo dirty2 > "$INFRA/dirty2.txt"
cat > "$T/fake_tg.py" <<'PYEOF'
import http.server, sys, urllib.parse
log, port_file, status = sys.argv[1], sys.argv[2], int(sys.argv[3])
class H(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode()
        with open(log, "a") as f:
            f.write(self.path + "\n" + repr(urllib.parse.parse_qs(body)) + "\n")
        self.send_response(status); self.end_headers(); self.wfile.write(b'{"ok":true}')
    def log_message(self, *a): pass
s = http.server.HTTPServer(("127.0.0.1", 0), H)
open(port_file, "w").write(str(s.server_port))
s.serve_forever()
PYEOF
start_tg() { rm -f "$T/port"; python3 "$T/fake_tg.py" "$T/tg.log" "$T/port" "$1" & TG_PID=$!
             for _ in $(seq 50); do [[ -s "$T/port" ]] && break; sleep 0.1; done; }
start_tg 200
printf 'TG_BOT_TOKEN="123:secret-token"\nTG_CHAT_ID=-100500\n' > "$T/telegram.env"
out="$(env -u SEND_CMD REPO_CHECK_ENV="$T/telegram.env" TG_API="http://127.0.0.1:$(cat "$T/port")" bash "$BIN" 2>&1)"
kill "$TG_PID" 2>/dev/null; wait "$TG_PID" 2>/dev/null
tg="$(cat "$T/tg.log" 2>/dev/null)"
has "$tg" "/bot123:secret-token/sendMessage" "token from the env file, sendMessage"
has "$tg" "'chat_id': ['-100500']" "chat id"
has "$tg" "'parse_mode': ['HTML']" "HTML mode"
has "$tg" "1 problem(s)" "message text"
has "$out" "sent: problems 1" "reported as sent"

echo "== Telegram refuses -> state not saved, retried next run"
echo dirty3 > "$INFRA/dirty3.txt"; rm -f "$T/tg.log"
start_tg 500
before="$(cat "$T/state/last.sha")"
env -u SEND_CMD REPO_CHECK_ENV="$T/telegram.env" TG_API="http://127.0.0.1:$(cat "$T/port")" bash "$BIN" >/dev/null 2>&1; rc=$?
kill "$TG_PID" 2>/dev/null; wait "$TG_PID" 2>/dev/null
[[ $rc == 0 && "$(cat "$T/state/last.sha")" == "$before" ]] && ok "exit 0, summary not remembered" || bad "rc=$rc or state changed"
out="$(env -u SEND_CMD bash "$BIN" 2>&1)"
has "$out" "neither SEND_CMD nor TG_BOT_TOKEN/TG_CHAT_ID is set" "nothing configured - says so"

echo "== config errors"
P4C_REPO_CHECK_CONF="$T/nope.conf" bash "$BIN" --print >/dev/null 2>&1; [[ $? == 2 ]] && ok "no config - code 2" || bad "no config"
printf 'INFRA=%s/nope\n' "$T" > "$T/bad.conf"; P4C_REPO_CHECK_CONF="$T/bad.conf" bash "$BIN" --print >/dev/null 2>&1; [[ $? == 2 ]] && ok "no INFRA - code 2" || bad "no INFRA"
printf 'INFRA=%s\ngarbage\n' "$INFRA" > "$T/bad.conf"; P4C_REPO_CHECK_CONF="$T/bad.conf" bash "$BIN" --print >/dev/null 2>&1; [[ $? == 2 ]] && ok "garbage line - code 2" || bad "garbage"

echo; (( fail )) && { echo "RESULT: FAILURES"; exit 1; } || echo "RESULT: all checks passed"
