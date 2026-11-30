"""N1: read a batch of requests from CSV."""
import csv
from dataclasses import dataclass
from pathlib import Path
from typing import List

GROUPS = {"affiliated": "affiliated", "non-affiliated": "non-affiliated", "nonaffiliated": "non-affiliated",
          "non affiliated": "non-affiliated"}


class BatchError(ValueError):
    pass


@dataclass
class RequestIn:
    id: str
    group: str
    subject: str
    description: str


def parse_batch(path) -> List[RequestIn]:
    path = Path(path)
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        missing = {"id", "group", "subject", "description"} - set(reader.fieldnames or [])
        if missing:
            raise BatchError(f"{path.name}: missing columns {sorted(missing)}")
        out, seen = [], set()
        for n, row in enumerate(reader, start=2):
            rid = (row.get("id") or "").strip()
            if not rid:
                raise BatchError(f"row {n}: missing id")
            group = GROUPS.get((row.get("group") or "").strip().lower())
            if not group:
                raise BatchError(f"row {n} ({rid}): unknown group {row.get('group')!r}")
            if rid in seen:
                raise BatchError(f"row {n}: duplicate id {rid}")
            seen.add(rid)
            out.append(RequestIn(rid, group, (row.get("subject") or "").strip(),
                                 (row.get("description") or "").strip()))
    return out
