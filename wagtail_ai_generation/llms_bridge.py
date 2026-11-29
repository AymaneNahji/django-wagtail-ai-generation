from __future__ import annotations

from typing import Any

from .conf import is_llm_app_enabled


def is_llms_integration_enabled() -> bool:
    return is_llm_app_enabled()


def list_connections_payload(user) -> list[dict[str, Any]]:
    return llms_agent_context(user).get("connections", [])


def llms_agent_context(user) -> dict[str, Any]:
    if not is_llms_integration_enabled() or not user.is_authenticated:
        return {"connections": [], "modelsByProvider": {}}

    from llms.connections_payload import llms_agent_context_payload

    return llms_agent_context_payload(user)


def resolve_user_connection(user, connection_id: int | None):
    if not is_llms_integration_enabled():
        raise RuntimeError("LLM integration is not available.")

    from llms.models import LlmConnection
    from llms.services import get_connection

    if connection_id is not None:
        return get_connection(user, connection_id=connection_id)
    return get_connection(user)


def run_chat_completion(
    connection,
    prompt: str,
    *,
    llm_model_id: int | None = None,
) -> str:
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