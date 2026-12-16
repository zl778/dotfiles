---
name: hermes-maintenance
description: "Use when maintaining Hermes. Verify updates and recovery."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [macos, linux, windows]
metadata:
  hermes:
    tags: [hermes, update, maintenance, dependencies, uv, verification]
---

# Hermes maintenance

## When to Use

Use this skill for Hermes Doctor findings, upgrades, update recovery, dependency audits, cache maintenance, runtime repair, and verification of source, runtime, and Gateway state.

## Procedure

1. Load the `hermes-agent` skill before changing Hermes itself; use its documented CLI and path conventions.
2. For a version check only, run `hermes update --check` and report the selected channel and release; do not turn the check into an install. For an install, run `hermes update` from a normal shell with ordinary approval behavior. Preserve the requested command and flags; do not add `--yolo` or force a restart. When the service impact is unclear, inspect it first with the read-only `hermes update --plan`. If the launcher reports an unfinished source update, resume it with `hermes update`, not `hermes doctor --fix` — the latter diagnoses and repairs local findings but does not continue the updater. Keep diagnosis, auto-repair, and updating separate unless the user authorizes the next operation.
3. Read the complete updater result. Track source position, dependency/runtime preparation, Desktop rebuild if applicable, and service outcome separately. An unchanged commit can still need update finalization; a skipped restart because the Gateway already runs the target code is not a failure. Distinguish a blocking runtime build failure from warnings about missing dependencies for configured adapters on the next restart. Preserve any old update stashes for review.
4. If the updater says that `uv.lock` needs updating, do not use the system `uv` blindly. Check the Hermes-managed resolver first:
   `~/.hermes/bin/uv --version`
   Then, from the Hermes source checkout, validate or regenerate the lock with the managed resolver:
   `cd ~/.hermes/hermes-agent && ~/.hermes/bin/uv lock --check`
   If the check fails because the lock is genuinely stale, run:
   `~/.hermes/bin/uv lock`
   and rerun the update.
5. If the source update is current but runtime preparation still fails, test the managed environment directly with the same locked dependency graph before claiming completion:
   `~/.hermes/bin/uv sync --locked --all-packages --all-extras --python <managed-python> --compile-bytecode`
   Treat a dependency download/build failure as an incomplete update, not as a successful update.
6. Verify after every attempt with `hermes --version` and, for a source install, `git -C ~/.hermes/hermes-agent status --short --branch` (use `git -C ~/.hermes/hermes-agent rev-parse --short=12 HEAD` to match the release commit). Stable source installs can legitimately be detached at the release commit. Run `hermes gateway status` if a Gateway was running, `hermes doctor` to confirm an unfinished-update warning is gone and reassess prior findings, and `hermes pm doctor` if runtime health remains in doubt.
7. Report what completed, what remains, and the safe next step. Keep the update exit code separate from the Doctor exit code: unchanged optional integrations or upstream lockfile advisories do not imply the update failed. For Node dependency advisories, distinguish package severity from actual exposure before recommending a change; use the scoped audits in `references/node-dependency-audit.md`. Prefer an upstream lockfile fix and verify after upgrading; do not run `npm audit fix --force` on the active install, because it can introduce incompatible changes and the updater reinstalls the committed versions.

## Doctor triage

- Run plain `hermes doctor` for diagnosis and use `--fix` only when authorized. Compare the actual findings and reported repairs, not just the exit code: an unchanged nonzero exit may reflect missing credentials for optional integrations. For safety-sensitive findings (e.g. session database corruption), check the guarded recovery procedure in `hermes-agent` before running a mutating repair against a live Gateway.
- If asked how to handle a warning, run the relevant diagnostics first; keep cache pruning, lockfile edits, and updates separate from advice. Report what actually changed, what still needs action, and what is optional. After a repair on an installation with a running Gateway, confirm service status separately.

## Safety and recovery rules

- 从 Gateway 内的 cron 执行更新时，若 `~/.hermes/logs/update.log` 显示 draining 正在等待当前 cron/managed run，说明更新与调用方相互等待；不要反复启动 updater 或强杀 Gateway。记录超时和 receipt 的未完成状态，继续独立备份步骤，最终报告更新未完成。
- Dotfiles 自动提交前扫描暂存新增内容及配置备份中的明文密钥；发现真实形态的 `api_key` 时停止 commit/push，保留现场并报告，不因用户要求自动备份而发布凭据，也不自动修改实际 profile 或清除历史。

- If a session interrupts `hermes update`, inspect the checkout, updater log, and Gateway before retrying. A CLI displaying the target version does not prove finalization or a Gateway restart. If the Gateway log shows graceful draining waiting on the current chat turn, finish that turn instead of repeatedly signalling or force-stopping the Gateway; verify the replacement process from a later turn or independent shell.
- Preserve updater-created stashes until their contents are reviewed; a clean working tree does not prove that local changes were restored.
- Never discard stale update stashes automatically; `git stash show -p <stash>` is the review step, and `git stash apply <stash>` is the recovery step.
- Keep the system `uv` and Hermes-managed `uv` distinct: the project may require a newer resolver or syntax than the user's PATH provides, so invoking the wrong binary can produce a misleading lockfile error.
- Do not convert an unresolved dependency or network failure into a recommended workaround; record only a procedure that has been successfully exercised and verify it before reporting success.

## References

- `references/node-dependency-audit.md` — reproduce Doctor's scoped audits with Hermes-managed tooling, assess exposure, and verify or prune the Hermes pnpm store.
- For the full Hermes CLI and profile/gateway behavior, consult the protected `hermes-agent` skill.
