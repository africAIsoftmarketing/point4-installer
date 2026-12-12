"""Sérialisation canonique stable pour les hachages."""

from __future__ import annotations

import json
from typing import Any


def canon(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
