"""User feedback recording."""

from __future__ import annotations

from pathlib import Path

from meridian.config import Settings
from meridian.ui.feedback import record_user_feedback


def test_record_user_feedback_jsonl(tmp_path: Path) -> None:
    path = tmp_path / "fb.jsonl"
    settings = Settings(
        mcp_server_url="http://example/mcp",
        openrouter_api_key="k",
        feedback_log_path=str(path),
    )
    msg = record_user_feedback("Helpful", "  Quick and accurate. ", settings=settings)
    assert "Thanks" in msg
    text = path.read_text(encoding="utf-8").strip()
    assert '"rating": "Helpful"' in text
    assert "Quick and accurate" in text
    assert '"ts"' in text
