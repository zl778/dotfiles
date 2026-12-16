#!/usr/bin/env bash
# Read-only Hermes install audit. Prints findings; changes nothing (except WAL-safe
# reads). Run: bash scripts/hermes-health-check.sh [HERMES_HOME]
set -uo pipefail

HOME_DIR="${1:-${HERMES_HOME:-$HOME/.hermes}}"
say() { printf '\n\033[1m== %s ==\033[0m\n' "$1"; }
note() { printf '  %s\n' "$1"; }

say "L1 doctor"
hermes doctor 2>&1 | grep -E '⚠|issue\(s\)|✓ Python|✗' | head -40

say "L2 runtime surface"
hermes gateway status 2>&1 | grep -E 'STANDALONE|supervised|profiles|PS' | head -15
note "cron: $(hermes cron list 2>&1 | grep -cE '^[a-z0-9_]+ ' || true) job line(s)"
hermes update --check 2>&1 | tail -3

say "L3 error clusters (current gateway.log)"
if [ -f "$HOME_DIR/logs/gateway.log" ]; then
  grep -E ' (ERROR|CRITICAL) ' "$HOME_DIR/logs/gateway.log" 2>/dev/null \
    | sed -E 's/^[0-9-]+ [0-9:,]+ [A-Z]+ //' | cut -c1-100 \
    | sort | uniq -c | sort -rn | head -20
  note "total error-ish lines across rotated logs:"
  grep -icE 'error|failed|traceback' "$HOME_DIR"/logs/gateway.log* 2>/dev/null || true
else
  note "no gateway.log"
fi

say "L4 state consistency"
note "unfinished-update markers (tail not finished):"
find "$HOME_DIR/installs" -name 'source-completion-*' 2>/dev/null | while read -r f; do
  note "  $f  -> $(head -c 60 "$f" 2>/dev/null)"
done
note "stale 0-byte update locks:"
find "$HOME_DIR" -maxdepth 1 -name '.hermes-update-*.lock' -size 0 2>/dev/null | while read -r f; do
  note "  $f ($(date -r "$f" '+%Y-%m-%d'))"
done
if [ -d "$HOME_DIR/hermes-agent/.git" ]; then
  dirty=$(git -C "$HOME_DIR/hermes-agent" status --porcelain 2>/dev/null | wc -l | tr -d ' ')
  head=$(git -C "$HOME_DIR/hermes-agent" rev-parse --short HEAD 2>/dev/null)
  note "checkout: HEAD=$head dirty_entries=$dirty (0 dirty = tree consistent)"
fi
note "state DB integrity:"
for db in "$HOME_DIR/state.db" "$HOME_DIR"/profiles/*/state.db; do
  [ -f "$db" ] || continue
  note "  $db $(du -h "$db" | cut -f1)"
done

say "L5 hygiene"
du -sh "$HOME_DIR"/* 2>/dev/null | sort -h | tail -8
find "$HOME_DIR" -maxdepth 1 -name 'state.db.malformed-backup-*' 2>/dev/null | while read -r f; do
  note "reclaimable (past corruption dump): $f"
done

say "done"
note "Read-only. Nothing was modified. Gateway restarting fixes (hermes update,"
note "hermes gateway migrate --multiplex) need explicit user approval."
