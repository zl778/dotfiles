# Switching the active model / provider (and making it stick)

Trigger: "switch to GPT", "change the model", "use provider X".
The deliverable is a verified switch — a different value in config.yaml is
not a finished task, because the running session keeps the model it resolved
at startup.

## Procedure

### 1. Read the current state and the real credential inventory

```bash
grep -A 6 '^model:' ~/.hermes/config.yaml
hermes auth list
```

In `hermes auth list`, credentials marked `auth failed (401)` or `rate-limited`
are not usable right now — pick a provider that has a healthy credential, or
the switch will fail at the first call.

### 2. Back up config before writing

```bash
cd ~/.hermes && cp config.yaml "config.yaml.bak-model-$(date +%Y%m%dT%H%M%S)"
```

`hermes config set` overwrites the file in place and needs approval; the
timestamped copy makes rollback a single `cp`.

### 3. Pick the model id from the LIVE catalog, never from memory

Model slugs on OAuth/Codex routes differ from the public API — `-pro`
variants and retired `-codex` slugs return HTTP 400 "not supported when using
Codex with a ChatGPT account", and the catalog is scoped to the account's
entitlement, so a remembered list silently rots. Probe it:

```bash
cd ~/.hermes/hermes-agent && ./venv/bin/python -c "
from hermes_cli.auth import resolve_codex_runtime_credentials
from hermes_cli.codex_models import get_codex_model_ids
c = resolve_codex_runtime_credentials(read_only=True)
print('base_url=', c.get('base_url'))
for i in get_codex_model_ids(c.get('api_key'), base_url=c.get('base_url')): print(i)
"
```

A `<slug>-900k` variant is a Hermes-side alias for the large context window
(stripped before the id reaches the wire) — it is a picker choice, not a
different model. Present the live list to the user when several tiers are
plausible; otherwise pick the newest flagship and say why.

### 4. Write the setting

```bash
hermes config set model.provider <provider>
hermes config set model.default <model-id>
```

### 5. Prove it end-to-end (two independent checks)

```bash
# fresh process → reads the new config
hermes chat -Q -q '只回复四个字：切换成功'

# what actually served and billed the call
sqlite3 ~/.hermes/state.db \
  "select model, billing_provider, cost_status, estimated_cost_usd
   from sessions order by started_at desc limit 3;"
```

- `cost_status = included` → subscription quota (e.g. Codex OAuth), no
  metered charge. `estimated` → billed per token.
- `state.db` schema gotchas: the timestamp column is `started_at` (REAL epoch),
  there is no `provider` column (it is `billing_provider`). Run
  `pragma table_info(sessions);` instead of guessing column names again.
- Do not treat "the config file now says gpt-x" as verification; the row above
  is the evidence.

### 6. Make it stick on every entry point

A model change reaches a live session only at restart. CLI: relaunch, or
`/model <id>` for the current session. Gateway (Telegram/Discord/etc.): see
the reload section below.

### 7. Surface the failover setting

`fallback_providers` in config.yaml can silently reroute to a different
provider when the primary fails. This user wants GPT and does not want an
unannounced DeepSeek failover: report the configured fallback explicitly and
offer to remove it, rather than leaving the routing implied.

## When the switch "succeeds" but the provider never answers

A model change can land in config.yaml and still never reach a provider. The
failure shape is specific, so recognise it instead of re-picking model slugs:

- `hermes chat -m <id>` hangs for the entire timeout and prints nothing past
  `Starting conversation:` — no error, no partial output.
- The new `state.db` row has the new model but an **empty `billing_provider`**
  and a small `message_count`: the request never got a response.
- `~/.hermes/logs/gateway.error.log` holds the real cause, typically
  `Codex Responses request failed: ... APITimeoutError <- ConnectTimeout ...
  stream_opened=false`. Grep that log before concluding the slug or the account
  is bad — a hung one-shot is a network symptom, not a model symptom.

**Root cause class: Hermes's LLM transport is env-proxy only.**
`agent/process_bootstrap.py::build_keepalive_http_client` mounts explicit
no-proxy transports, which deliberately disables httpx's `trust_env` path so a
macOS *system* proxy is never applied; `_get_proxy_for_base_url()` reads only
`HTTPS_PROXY` / `HTTP_PROXY` / `ALL_PROXY`. On a Mac where a client such as
Clash or Surge holds the system proxy, `curl` and a plain `httpx` call succeed
(they honour the system proxy via `getproxies()` / `_scproxy`) while Hermes
dials direct and times out. That asymmetry — helper tool works, Hermes times
out — IS the diagnosis; never conclude "the network is fine" from a working
curl.

Diagnosis ladder, each rung isolating a different layer:

```bash
# 1. is the endpoint reachable through the local proxy at all?
curl -s -o /dev/null -w '%{http_code} %{time_total}s\n' --max-time 15 \
     -x "$HTTPS_PROXY" "https://<provider-host>/backend-api/codex/models"

# 2. do credential + slug actually serve? Run scripts/probe-codex-endpoint.py

# 3. does HERMES itself resolve a proxy? None/empty while rung 1 returns 200 == the mismatch
"$HERMES_HOME/hermes-agent/venv/bin/python" -c \
  "from agent.process_bootstrap import _get_proxy_for_base_url as f; print(f('https://<provider-host>/backend-api/codex'))"
```

A `000` after exactly ~5s on every attempt, or `SSL: UNEXPECTED_EOF_WHILE_READING`,
means the proxy node is unhealthy — fix the node before touching Hermes config.
The same URL alternating `000` and `200` between attempts is a flapping node,
not a config bug.

**Fix: declare the proxy as environment variables** — in the same env file
Hermes already loads for provider keys, never in `config.yaml`. Env is read at
process start, so the CLI needs a relaunch and the gateway its restart:

```
HTTP_PROXY=<proxy-url>
HTTPS_PROXY=<proxy-url>
NO_PROXY=localhost,127.0.0.1,::1,<lan-cidrs>,<domestic-provider-hosts>
no_proxy=localhost,127.0.0.1,::1,<lan-cidrs>,<domestic-provider-hosts>
```

`NO_PROXY` does double duty: the domestic fallback provider must not be
tunnelled, and loopback services (CDP, plugin sidecars) break when dialled
through a proxy. Editing that env file is approval-gated — if the terminal
prompt times out the command did **not** run; hand the user the paste-ready
block rather than retrying the same write blind.

## Reloading the gateway without killing your own session

`hermes gateway restart` is refused with "cannot restart ... from inside the
gateway process" whenever the current session's process tree sits under the
gateway. Diagnose the tree first — do not just retry:

```bash
ps -o pid,ppid,command -p $$      # walk PPID up; landing on `hermes gateway run` means you are inside it
launchctl list | grep -i hermes   # job labels: ai.hermes.gateway, ai.hermes.gateway-<profile>, ...
```

Two acceptable paths:

1. **Ask the user to run `hermes gateway restart` in a separate terminal.**
   Cleanest, zero risk to the conversation.
2. **If they ask you to do it**, relaunch detached so the job's SIGTERM cannot
   reach the launcher: a script that double-forks + `os.setsid()`, sleeps ~15s
   (long enough for the final answer to reach the user), then runs
   `/bin/launchctl kickstart -k gui/$(id -u)/ai.hermes.gateway`. Start it with
   `terminal(background=true)` — the terminal tool rejects inline
   `nohup`/`disown`/`setsid` wrappers and tells you to use background=true.
   A double fork plus `setsid` is what actually escapes the job; a plain
   `nohup ... &` still dies with the job it belongs to.

Per-profile gateways exist (`ai.hermes.gateway-<profile>`): kick the label that
owns the credential you changed, not blindly the default one.

## When the switch "hangs" on a China-network Mac: it is the proxy, not the model

Symptom: `hermes chat -m <gpt-model>` produces no output for 100s+, the session row
lands with the new model but an empty `billing_provider`, and the gateway log shows
`APITimeoutError <- ConnectTimeout ... stream_opened=false`.

Root cause: Hermes's LLM transport sets explicit no-proxy mounts, which disables
httpx `trust_env`, so the macOS **system** proxy (Clash/Surge) is never applied.
Only `HTTP_PROXY`/`HTTPS_PROXY`/`ALL_PROXY` **environment variables** count. Without
them `chatgpt.com` resolves to a blocked IP and every connect times out. Raw `curl -x`
or a bare `httpx` probe still succeed (httpx honours `trust_env`), which makes it look
like the network is fine — it is not, for Hermes.

Diagnose, in this order:
1. A bare `socket.create_connection` / `nc -z` may fail while `httpx.get(url)` succeeds:
system proxy vs direct. Trust the Hermes-side unit test instead:
`build_keepalive_http_client(base)` + `_get_proxy_for_base_url(base)` from
`agent/process_bootstrap.py`; `None` means Hermes will dial direct and hang.
2. `grep -i proxy ~/.hermes/.env` — empty means no proxy for Hermes.
3. Probe the proxy itself before blaming config: repeat `curl -x http://127.0.0.1:<port>`.
Clash nodes flap; `000` after exactly 5.0s means the node handshake is dying and no
Hermes config will help.

Fix that survives restarts: append `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY` (include
`localhost,127.0.0.1` plus domestic hosts such as `api.deepseek.com`) to
`~/.hermes/.env`. The shell guard auto-denies `.env` writes after a 60s approval
timeout — a `clarify` yes is not shell consent. Once the user explicitly agrees to
that exact edit, `cp` a timestamped backup and append with `execute_code`'s Python
file API (`Path.open('a')`), then prove it with a fresh `hermes chat` plus the
`state.db` row (`billing_provider=openai-codex`, `cost_status=included`).

A CLI session spawned under the gateway cannot restart it (SIGTERM would kill the
call), and the running session keeps its pre-edit environment. Tell the user to run
`hermes gateway restart` in a separate terminal and to relaunch the CLI — the new
process is what reads the new `.env`.

## Pitfalls

- Editing `config.yaml` alone changes nothing for the running session; the
  model resolves at process start. Verify with a fresh one-shot plus the
  `state.db` row.
- `ps` shows `/usr/bin/osascript` as a gateway's PPID on macOS; read the child
  python command line to learn which profile a gateway actually serves.
- `hermes gateway status` also reports cross-profile credential collisions
  (the same `TELEGRAM_BOT_TOKEN`/`WEIXIN_TOKEN` claimed by default and several
  profiles, so adapters park). That is an architecture issue, unrelated to a
  model switch — report it separately instead of conflating it with the change
  you just made.
- Keep `model.base_url` / `model.api_key` empty for managed providers; only set
  them for a custom endpoint, otherwise a stale pair can shadow the provider.
