"""
Reference hook implementations for the Casavalley ``llms`` app.

Import these paths in ``WAGTAIL_AI_GENERATION_LLM_HOOKS`` — they are **not** applied automatically.
"""

from __future__ import annotations

from typing import Any

from .llm_response import extract_completion_text

DEFAULT_ADMIN_URL_NAMES = {
    "list": "llm_connections:list",
    "create": "llm_connections:create",
    "api": "llm_connections:api",
    "setCurrentModel": "llm_connections:set_current_model",
}


def run_litellm_completion(connection, prompt: str, *, llm_model_id: int | None = None) -> str:
    from llms.services import completion

    response = completion(
        connection,
        llm_model_id=llm_model_id,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a Wagtail CMS assistant. Follow the user's instructions exactly and "
                    "return only the requested JSON in a fenced ```json code block."
                ),
            },
            {"role": "user", "content": prompt},
        ],
    )
    return extract_completion_text(response)


def connection_summary(connection) -> dict[str, Any]:
    model_name = None
    current = getattr(connection, "current_llm_model", None)
    if current is not None:
        model_name = getattr(current, "litellm_model", None)
    return {
        "id": connection.pk,
        "label": getattr(connection, "display_label", str(connection)),
        "currentModelId": getattr(connection, "current_llm_model_id", None),
        "model": model_name,
    }