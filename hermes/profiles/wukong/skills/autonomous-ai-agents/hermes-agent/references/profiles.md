# Profiles — multiple isolated agents

CLI surface is in `references/cli-reference.md`; this file is the SEMANTICS that
costs sessions time (marker confusion, "switch didn't work" reports).

## Layout

- `default` lives at the Hermes root (`~/.hermes/`, config.yaml, skills/, SOUL.md).
- Every named profile lives at `~/.hermes/profiles/<name>/` with the SAME layout:
  `config.yaml`, `.env`, `SOUL.md`, `skills/`, `memories/`, `sessions/`, `cron/`, `plugins/`.
- Resolve the live home from `$HERMES_HOME`; never hardcode `~/.hermes` inside a session.

## Inventory ("what agents exist?")

Run `hermes profile list` — columns: Profile, Model, Gateway, Alias, Distribution.
It also surfaces credential-sharing warnings (see below).

Answer with TWO layers, because the user means either:

1. **Static profiles** — persistent identities with own memory/skills/model.
2. **Dynamic subagents** — `delegate_task` children, spawned per task and destroyed.
   Current count: `delegate_task(action="list")`; ceiling: `delegation.max_concurrent_children`
   in config.yaml (plus `max_spawn_depth`).

Useful per-profile detail: `hermes profile show <name>` → path, model+provider,
gateway state, skill count, `.env`/`SOUL.md` presence. Cheapest health check.
Personality lives in that profile's `SOUL.md` (default's is `~/.hermes/SOUL.md`).

## Switching, and why the marker lies

```
hermes profile use <name>      # set the STICKY default for new sessions
hermes -p <name> ...           # one-off, no sticky change
```

- `use` writes/removes `~/.hermes/active_profile`. **`default` is represented by the
  file being ABSENT** — a missing file is the success state, not breakage.
- After `use`, the `◆` marker in `hermes profile list` may STILL sit on the old
  profile. `◆` marks the profile THIS session is bound to (from `$HERMES_HOME`),
  not the sticky default — inside a session the two legitimately disagree.
- Verify the sticky default from a clean env instead:

  ```
  cd ~ && env -u HERMES_HOME -u HERMES_GATEWAY_PROFILE_PIN hermes profile list
  ```

- **A switch never re-identifies the running session.** `$HERMES_HOME` is baked into
  the process environment at startup, so memory, skills, SOUL and model stay those
  of the original profile until the session ends. Say this explicitly and give the
  exit: `/new`, or restart the CLI. Never claim the current conversation "is now"
  the other profile.

## Reconciliation with the user's expectation

When asked to "switch to X", do all three: run `use`, verify from the clean env,
then state which profile the CURRENT conversation still runs on and how to leave it.
Do the verification before reporting success — `use` printing "Switched to:" only
confirms the file write, not the state the user cares about.

## Boundaries

- Never edit another profile's skills/cron/memories/plugins. `~/.hermes/skills/`,
  `~/.hermes/plugins/`, `~/.hermes/cron/`, `~/.hermes/memories/` belong to whichever
  profile owns them (default when no profile is active).
- Each profile has its own model, provider, gateway, and `.env`. Two profiles can be
  on different models simultaneously; gateway processes are per-profile too.

## Shared bot credentials

Profiles copying the same email / Telegram / Weixin token produce a warning and
block `hermes gateway migrate --multiplex` — one bot can belong to only one profile.
Fix belongs to the USER (give each profile its own bot via `hermes -p <name> setup`,
set it in the dashboard Messaging page, or remove the duplicate token). This is a
config decision, not an error to route around; CLI-only profiles can simply ignore it.
