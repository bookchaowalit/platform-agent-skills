#!/usr/bin/env python3
"""headersHelper for the solo-empire tool hub: print the Authorization header as JSON.

The bearer comes from Infisical folder /mcp through the logged-in Infisical CLI and is never
written to a config file. Claude Code hides credential-like environment variables from
plugin helpers, and cloud sessions do not install plugins, so a cloud session adds the
server itself with a literal ${SOLO_MCP_REMOTE_TOKEN} header (see the remote MCP README).

A machine with no Infisical login of its own (the Mac: keys are read on the development host)
names that host's ssh alias in ~/.config/solo-empire/mcp-token-host. This helper then runs
itself there over ssh and passes the header on; the token only crosses the ssh connection and
is not written anywhere. Without a token from either place it prints {} and the server
answers 401, so the tool hub simply stays unavailable.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ENV_FILE = Path.home() / ".config" / "solo-empire" / "environment.sh"
HOST_FILE = Path.home() / ".config" / "solo-empire" / "mcp-token-host"
NO_RELAY = "--no-relay"
# Claude Code waits 10 seconds for a headersHelper. With a relay host named, both lookups share
# this budget and the local one leaves room for the relay.
DEADLINE_SECONDS = 9.0
# With no relay host nothing changes: the local lookup keeps the timeout it always had, so a
# read that answers just inside Claude Code's 10 seconds is still used.
LOCAL_ONLY_SECONDS = 20.0
LOCAL_SHARE_SECONDS = 3.0
MIN_SECONDS = 0.5
# An ssh alias only: a value starting with "-" would be read by ssh as an option.
HOST = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,62}")
# RFC 6750 b64token: a comma or a quote would let one value read as two header parts.
BEARER = re.compile(r"Bearer (?=.{1,4096}\Z)[A-Za-z0-9._~+/-]+=*")


def infisical_project() -> str | None:
    if os.environ.get("INFISICAL_PROJECT_ID"):
        return os.environ["INFISICAL_PROJECT_ID"]
    try:
        text = ENV_FILE.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return None
    match = re.search(r"INFISICAL_PROJECT_ID=[\"']?([\w-]+)", text)
    return match.group(1) if match else None


def token(timeout: float = LOCAL_ONLY_SECONDS) -> str | None:
    cli = shutil.which("infisical") or str(Path.home() / ".local" / "bin" / "infisical")
    project = infisical_project()
    if not project or not Path(cli).exists():
        return None
    try:
        result = subprocess.run(
            [
                cli,
                "secrets",
                "get",
                "SOLO_MCP_REMOTE_TOKEN",
                "--projectId",
                project,
                "--env",
                "dev",
                "--path",
                "/mcp",
                "--plain",
                "--silent",
            ],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    value = result.stdout.strip()
    return value if result.returncode == 0 and value else None


def relay_host() -> str | None:
    try:
        value = HOST_FILE.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        return None
    return value if HOST.fullmatch(value) else None


def relayed(host: str, timeout: float = DEADLINE_SECONDS) -> str | None:
    """The Authorization value from this same helper run on ``host`` (it never relays again)."""
    ssh = shutil.which("ssh")
    if not ssh:
        return None
    try:
        result = subprocess.run(
            [
                ssh,
                "-T",
                # No agent or X11 forwarding either: the lookup only runs one command.
                "-a",
                "-x",
                "-o",
                "BatchMode=yes",
                "-o",
                f"ConnectTimeout={max(1, int(timeout))}",
                # The alias may be set up for interactive use (tmux, tunnels): none of it applies here.
                "-o",
                "RemoteCommand=none",
                "-o",
                "ClearAllForwardings=yes",
                "-o",
                "SessionType=default",
                "-o",
                "StdinNull=no",
                host,
                f"python3 - {NO_RELAY}",
            ],
            input=Path(__file__).read_text(encoding="utf-8"),
            capture_output=True,
            text=True,
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    if result.returncode != 0:
        return None
    # The remote login shell may print a greeting first: the helper's answer is the last line.
    lines = result.stdout.strip().splitlines()
    # Parsed as pairs: a dict would silently keep the last of two fields with the same name.
    try:
        pairs = json.loads(lines[-1], object_pairs_hook=list) if lines else None
    except ValueError:
        return None
    # Exactly one field, once: anything beside the header, or the header twice, is refused.
    if not isinstance(pairs, list) or len(pairs) != 1:
        return None
    pair = pairs[0]
    if not isinstance(pair, tuple) or pair[0] != "Authorization":
        return None
    value = pair[1]
    return value if isinstance(value, str) and BEARER.fullmatch(value) else None


def header(argv: list[str]) -> dict[str, str]:
    started = time.monotonic()
    host = None if NO_RELAY in argv else relay_host()
    value = token(LOCAL_SHARE_SECONDS if host else LOCAL_ONLY_SECONDS)
    if value:
        return {"Authorization": f"Bearer {value}"}
    left = DEADLINE_SECONDS - (time.monotonic() - started)
    value = relayed(host, left) if host and left >= MIN_SECONDS else None
    return {"Authorization": value} if value else {}


def main() -> int:
    print(json.dumps(header(sys.argv[1:])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
