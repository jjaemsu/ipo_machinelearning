from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MISSING_LOG = PROJECT_ROOT / "data/logs/missing_values.jsonl"


def missing_value(
    field: str,
    source: str,
    *,
    record_id: str | None = None,
    reason: str = "not_found",
    log_path: Path = DEFAULT_MISSING_LOG,
) -> float:
    if not field.strip() or not source.strip() or not reason.strip():
        raise ValueError("field, source, and reason must be non-empty")

    log_path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source": source,
        "record_id": record_id,
        "field": field,
        "reason": reason,
    }
    with log_path.open("a", encoding="utf-8") as log_file:
        log_file.write(json.dumps(record, ensure_ascii=False) + "\n")
    return math.nan