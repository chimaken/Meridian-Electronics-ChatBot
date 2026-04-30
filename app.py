"""Hugging Face Spaces / Docker entrypoint — `python app.py`.

Forces the `meridian` package to load from this repo's `src/` folder (not an old
`site-packages` copy that might only show the chatbot and no sign-in).
"""

from __future__ import annotations

import sys
from pathlib import Path

_root = Path(__file__).resolve().parent
_src = _root / "src"
if _src.is_dir():
    sys.path.insert(0, str(_src))

from meridian.ui.gradio_app import build_ui, main  # noqa: E402

# Hugging Face Spaces (Gradio SDK) introspects `demo`; local/HF both run `python app.py`.
demo = build_ui()

if __name__ == "__main__":
    main(demo)
