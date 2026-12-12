from __future__ import annotations

from collections.abc import Callable

import pytest


@pytest.fixture
def make_phone(tmp_path) -> Callable[[str], str]:
    """Write an executable fake `phone` script and return its path."""

    def _make(body: str) -> str:
        path = tmp_path / "phone"
        path.write_text("#!/usr/bin/env python3\n" + body, encoding="utf-8")
        path.chmod(0o755)
        return str(path)

    return _make


@pytest.fixture
def phone_ok(make_phone) -> str:
    return make_phone(
        """
import json
import sys

args = sys.argv[1:]
if "dial" in args:
    if "--yes" not in args or "--json" not in args:
        print(json.dumps({"ok": False, "error": {"code": "no_confirmation",
                          "message": "missing --yes"}}))
        sys.exit(1)
    number = args[args.index("dial") + 1]
    call = {
        "id": "call-1",
        "number": number,
        "direction": "outgoing",
        "state": "dialing",
        "started_at": 1765340000000,
    }
    print(json.dumps({"call": call}))
elif "devices" in args:
    print(json.dumps({"devices": [
        {"id": "mock-0", "name": "Mock phone", "backend": "mock", "state": "mock"}
    ]}))
elif "calls" in args:
    print(json.dumps({"calls": []}))
elif "answer" in args or "hangup" in args:
    print(json.dumps({"call": {
        "id": "call-1", "number": "+819012345678", "direction": "outgoing",
        "state": "active", "started_at": 1765340000000,
    }}))
else:
    print(json.dumps({
        "daemon_version": "0.1.0",
        "protocol_version": 1,
        "backend": "mock",
        "call": None,
    }))
"""
    )


@pytest.fixture
def phone_error(make_phone) -> str:
    return make_phone(
        """
import json
import sys

print(json.dumps({"ok": False, "error": {
    "code": "busy",
    "message": "another call is already in progress",
    "hint": "hang up the current call first: `phone hangup`",
}}))
sys.exit(1)
"""
    )
