"""Optional user feedback — structured logs + optional JSONL file."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from meridian.config import Settings, get_settings

logger = logging.getLogger("meridian.feedback")


def record_user_feedback(
    rating: str,
    comment: str,
    *,
    settings: Settings | None = None,
) -> str:
    """Log feedback and optionally append one JSON object per line to ``feedback_log_path``."""
    cfg = settings or get_settings()
    text = (comment or "").strip()[:8000]
    record: dict[str, Any] = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "rating": rating,
        "comment": text,
    }
    line = json.dumps(record, ensure_ascii=False)
    logger.info("user_feedback %s", line)
    path = cfg.feedback_log_path
    if path:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    return "Thanks — your feedback was recorded."
