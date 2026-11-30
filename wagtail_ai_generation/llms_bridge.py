"""Backward-compatible re-exports; prefer :mod:`wagtail_ai_generation.llm_integration`."""

from __future__ import annotations

from typing import Any

from .llm_integration import (
    get_admin_url_names,
    get_connection_not_found_exception,
    is_llms_integration_enabled,
    llms_agent_context,
    resolve_user_connection,
    run_chat_completion,
    summarize_connection,
)
from .llm_response import extract_completion_text


def list_connections_payload(user) -> list[dict[str, Any]]:
    return llms_agent_context(user).get("connections", [])