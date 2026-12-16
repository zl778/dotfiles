#!/usr/bin/env python3
"""Probe the Codex / ChatGPT-OAuth route end-to-end without starting an agent.

Answers three questions in one run, so a broken "switch to GPT" can be
attributed to the right layer instead of re-picking model slugs:

  1. is the stored OAuth token still valid (JWT exp)?
  2. does the requested model slug actually serve a streaming response?
  3. was the call dialled direct, or through the proxy env var Hermes reads?

Usage (run with the Hermes venv interpreter, which has httpx):

    "$HERMES_HOME/hermes-agent/venv/bin/python" probe-codex-endpoint.py [model-slug]

Without an argument it uses `model.default` from the profile's config.yaml.
Exit codes: 0 = served, 1 = failed, 2 = setup problem.

Interpretation: HTTP 200 here with Hermes still timing out means the network
path and credentials are fine and the gap is Hermes's proxy configuration
(see references/model-and-provider-switching.md). A ConnectTimeout with
proxy="(none)" means this probe took the same direct route Hermes does.
"""

import base64
import json
import os
import sys
import time
from pathlib import Path

home = Path(os.environ.get("HERMES_HOME") or (Path.home() / ".hermes"))
root = home / "hermes-agent"
if not root.is_dir():
    print(f"setup: no hermes-agent tree at {root}", file=sys.stderr)
    sys.exit(2)
sys.path.insert(0, str(root))

try:
    import httpx
    from hermes_cli.auth import resolve_codex_runtime_credentials
except Exception as exc:  # noqa: BLE001 - report, never traceback on a probe
    print(f"setup: cannot import Hermes modules: {exc}", file=sys.stderr)
    sys.exit(2)


def default_model() -> str:
    try:
        import yaml

        with open(home / "config.yaml", encoding="utf-8") as fh:
            return str((yaml.safe_load(fh) or {}).get("model", {}).get("default") or "")
    except Exception:
        return ""


model = (sys.argv[1] if len(sys.argv) > 1 else default_model()).strip()
if not model:
    print("setup: no model slug given and none found in config.yaml", file=sys.stderr)
    sys.exit(2)

creds = resolve_codex_runtime_credentials(read_only=True)
token = creds.get("api_key") or ""
base = (creds.get("base_url") or "").rstrip("/")

# Decode exp only - never print the token itself.
expires_at = None
parts = token.split(".")
if len(parts) == 3:
    try:
        claims = json.loads(base64.urlsafe_b64decode(parts[1] + "=" * (-len(parts[1]) % 4)))
        expires_at = claims.get("exp")
    except Exception:
        pass

proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""
print(f"model    : {model}")
print(f"base_url : {base}")
print(f"token    : len={len(token)} exp={expires_at} "
      f"expired={bool(expires_at and expires_at < time.time())}")
print(f"proxy    : {proxy or '(none - direct dial, same route Hermes uses)'}")

headers = {
    "Authorization": f"Bearer {token}",
    "Content-Type": "application/json",
    "OpenAI-Beta": "responses=experimental",
    "originator": "codex_cli_rs",
    "session_id": f"probe-{int(time.time())}",
}
body = {
    "model": model,
    "instructions": "You are a terse assistant.",
    "input": [
        {
            "type": "message",
            "role": "user",
            "content": [{"type": "input_text", "text": "reply with exactly: OK"}],
        }
    ],
    "stream": True,
    "store": False,
}

started = time.time()
events = 0
try:
    timeout = httpx.Timeout(connect=10.0, read=30.0, write=10.0, pool=5.0)
    with httpx.Client(timeout=timeout, proxy=proxy or None) as client:
        with client.stream("POST", f"{base}/responses", headers=headers, json=body) as resp:
            print(f"response : HTTP {resp.status_code} in {time.time() - started:.1f}s")
            if resp.status_code >= 400:
                print(resp.read().decode("utf-8", "replace")[:600])
                sys.exit(1)
            for line in resp.iter_lines():
                if not line.startswith("data:"):
                    continue
                try:
                    event = json.loads(line[5:].strip())
                except json.JSONDecodeError:
                    continue
                print("  event:", event.get("type"))
                events += 1
                if events >= 4:
                    break
except Exception as exc:  # noqa: BLE001
    print(f"failure  : {type(exc).__name__} after {time.time() - started:.1f}s: {exc}"[:400])
    sys.exit(1)

print("verdict  : served" if events else "verdict  : stream opened, no events parsed")
sys.exit(0 if events else 1)
