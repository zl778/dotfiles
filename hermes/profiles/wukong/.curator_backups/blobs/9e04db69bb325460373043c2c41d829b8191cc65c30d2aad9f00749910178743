# Auditing a Hermes Install for Problems

How to answer "what is wrong with this Hermes?" with verified findings instead of
`hermes doctor`'s raw warning list. Run `scripts/hermes-health-check.sh` for the
mechanical sweep, then work the diagnosis table below for anything it flags.

## The five layers

Run in this order. Each layer answers a question the previous one cannot.

1. **Capability** — `hermes doctor`. Dependencies, config validity, auth providers,
   profile inventory, directory structure, DB integrity. `--fix` repairs what is safely
   auto-repairable. Treat its output as *leads*, not conclusions: several of its warnings
   are coarse or stale (see below).
2. **Runtime surface** — `hermes gateway status` (which profile's gateway actually runs,
   which profiles are starved), `hermes tools` (toolset deps), `hermes cron list`,
   `hermes update --check`.
3. **Logs, clustered** — never read gateway.log line by line. Cluster by message:
   ```bash
   grep -E " (ERROR|CRITICAL) " ~/.hermes/logs/gateway.log \
     | sed -E 's/^[0-9-]+ [0-9:,]+ [A-Z]+ //' | cut -c1-100 \
     | sort | uniq -c | sort -rn | head -25
   ```
   Wire `-E " (ERROR|CRITICAL) "` with the spaces, or `error_` in message text and
   `ERROR` inside stack frames flood the count and bury the real signal. Add
   `grep -icE "error|failed|traceback"` across `gateway.log*` for a volume trend.
4. **State consistency** — things no doctor check covers: stale update markers, stale
   lock files, `git status --porcelain` on the checkout (must be empty), profile
   credential collisions.
5. **Hygiene** — `du -sh ~/.hermes/* | sort -h`, log rotation sizes, orphaned backups.

## Diagnosis table

| Symptom | Mechanism | Check | Fix |
|---|---|---|---|
| `hermes: a source update is unfinished` on every command | Dependency sync committed but the update *tail* (launchers, products, maintenance) never ran; a marker persists | `find ~/.hermes/installs -name "source-completion-*"` — the marker is `installs/<id>/source-completion-pending`, NOT the `~/.hermes/.hermes-update-*.lock` files | If `git status --porcelain` is clean and HEAD matches the release, re-run `hermes update` so the tail finishes and clears the marker. Never hand-delete the marker: the missing tail is the bug, and it usually also left dependencies unsynced |
| Adapter logs `requirements not met (X/Y not installed)` | The requirement probe reads the venv the gateway *runs*, which may be a different tree than the install venv | `lsof -p <gateway-pid> \| grep site-packages \| head` gives the real site-packages; test imports with that venv's `bin/python` | Run `hermes update` (or the PM install path) so deps land in the generation actually in use. Verify each module individually — the message is coarse and may name modules that ARE present |
| Platform registered but "adapter creation failed" / "No adapter available" | Missing optional dependency for that platform, or bad platform config | Grep the first occurrence of the error for the preceding `requirements not met` line — it names the missing packages | Install the platform's optional deps into the active generation, or unregister the platform if unused |
| Repeated `network error, reconnecting` → `Fatal ... adapter error` | Egress/DNS to the platform is blocked; retries exhaust then the adapter gives up | Cluster the log (layer 3); check for accompanying DNS-over-HTTPS fallback probes | Network/egress fix, not a config fix. Don't rewrite config chasing a network symptom |
| `Duplicate platform credential across profiles` | One bot token can serve exactly one gateway; the second profile's adapter is parked silently | `hermes gateway status` lists the collisions per platform | Give each profile its own token, or keep one owner and route with `gateway.profile_routes`; then `hermes gateway migrate --multiplex` |
| `This gateway is STANDALONE` | Per-profile gateways each serve only themselves; unserved profiles' bots stay silent | `hermes gateway status` | `hermes gateway migrate --multiplex` once credentials/routes are settled — it changes routing semantics, so agree the delivery policy first |
| `session_reset.mode ... is no longer applied` | Timer-based gateway resets were removed from core | `hermes doctor` | Install `hermes-session-reset-policy` to restore idle/daily resets, or accept reset-on-`/new`-only |
| OAuth provider "state is missing access_token" | Partial auth.json entry | `hermes doctor` auth section | `hermes model` / `hermes auth add <provider>` to re-authenticate |
| Install dir unexpectedly large | Retained backups and caches, not live data | `du -sh ~/.hermes/* \| sort -h` | `state.db.malformed-backup-*` (a past corruption dump) and stale `state-snapshots/` are safe to remove; `cache/`, `tools/`, `node/` are regenerable |

## Pitfalls

- **Never trust an interpreter path as proof of which venv is loaded.** A venv's `bin/python`
  symlinks to the store Python, so `ps` shows the *base* interpreter while the process imports
  from the venv's site-packages. Resolve the venv from `lsof`'s site-packages path, then test
  imports there. Testing the install's own `venv/` proves nothing about the running process.
- **Distinguish real faults from configuration noise before reporting.** An unused platform's
  missing optional dependency, an unconfigured `DISCORD_BOT_TOKEN`, or a provider key you don't
  use are config gaps, not breakage. Cross-check the actual delivery targets (e.g. the targets in
  `.restart_pending.json`) to see which platforms are really in play.
- **Warnings that repeat identically every boot are one problem, not N.** Cluster first; six
  `Fatal telegram adapter error` lines are one egress issue, and ten duplicate-credential warnings
  are one multiplexing problem.
- **npm vulnerability counts** in `hermes doctor` come from the shipped lockfiles — wait for an
  upstream fix; they are not locally actionable and not evidence of a broken install.
- **A clean `git status` plus a matching HEAD means the code is fine** — when the CLI still claims
  an update is unfinished, the defect is in the marker/tail machinery, not the checkout.

## Reporting shape

Group findings by blast radius, not by the order doctor printed them:

1. **Real faults** — things that stop messages or tools from working.
2. **State inconsistency** — stale markers, collisions, standalone gateways; often the root
   cause of items in group 1.
3. **Config noise / hygiene** — unused providers, disk, dependency advisories.

Then propose fixes risk-tiered: read-only or file-level cleanups you can do now, versus
anything that restarts the gateway, kills running agents, or changes bot routing — the last
category needs the user's decision. Finish by naming the single highest-leverage action rather
than a flat TODO list.
