"""Runtime policy loader for GENESIS.

The server owns the policy JSON. Clients receive it during registration.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any


POLICY_PATH = Path(__file__).resolve().parent.parent / "server" / "genesis_policy.json"


def load_policy(path: str | Path | None = None) -> dict:
    target = Path(path) if path else POLICY_PATH
    with target.open("r", encoding="utf-8") as f:
        return json.load(f)


def policy_get(policy: dict | None, path: str, default: Any = None) -> Any:
    current: Any = policy or {}
    for part in path.split("."):
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return default
    return current


def policy_num(policy: dict | None, path: str, default: float) -> float:
    value = policy_get(policy, path, default)
    try:
        return float(value)
    except (TypeError, ValueError):
        return float(default)


def policy_int(policy: dict | None, path: str, default: int) -> int:
    value = policy_get(policy, path, default)
    try:
        return int(value)
    except (TypeError, ValueError):
        return int(default)


def policy_list(policy: dict | None, path: str, default: list | None = None) -> list:
    value = policy_get(policy, path, default or [])
    return list(value) if isinstance(value, list) else list(default or [])


def scrub_policy_for_client(policy: dict) -> dict:
    """Return a defensive copy of the server policy for clients."""
    return copy.deepcopy(policy or {})
