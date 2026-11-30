from __future__ import annotations

from typing import Any


def extract_completion_text(response: Any) -> str:
    if response is None:
        raise ValueError("Empty response from the language model.")

    if isinstance(response, dict):
        choices = response.get("choices") or []
        if choices:
            message = choices[0].get("message") or {}
            content = message.get("content")
            if content:
                return str(content).strip()

    choices = getattr(response, "choices", None)
    if choices:
        message = choices[0].message
        content = getattr(message, "content", None)
        if content:
            return str(content).strip()

    raise ValueError("Could not read text from the language model response.")