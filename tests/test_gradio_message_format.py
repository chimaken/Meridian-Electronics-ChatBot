"""Gradio chat history output shape (messages format for Chatbot postprocess)."""

from __future__ import annotations

from meridian.ui.gradio_app import _append_turn_for_gradio_message_format


def test_append_from_empty_history_messages_format() -> None:
    out = _append_turn_for_gradio_message_format([], "hi", "hello")
    assert out == [
        {"role": "user", "content": "hi"},
        {"role": "assistant", "content": "hello"},
    ]


def test_append_extends_dict_history() -> None:
    prior = [
        {"role": "user", "content": "u1"},
        {"role": "assistant", "content": "a1"},
    ]
    out = _append_turn_for_gradio_message_format(prior, "u2", "a2")
    assert out[-2:] == [
        {"role": "user", "content": "u2"},
        {"role": "assistant", "content": "a2"},
    ]
    assert len(out) == 4


def test_append_from_tuple_pairs_round_trip() -> None:
    """Legacy tuple history → messages output."""
    hist = [["old user", "old bot"]]
    out = _append_turn_for_gradio_message_format(hist, "new user", "new bot")
    assert out[0]["role"] == "user"
    assert out[1]["role"] == "assistant"
    assert out[-2]["content"] == "new user"
    assert out[-1]["content"] == "new bot"
