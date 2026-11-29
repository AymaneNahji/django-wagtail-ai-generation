from __future__ import annotations

from typing import Any

from django.urls import NoReverseMatch, reverse

from .ai_body import get_body_sections_for_panel, get_page_body_blocks, serialize_body_for_ai
from .ai_prompt import build_prompt_bundle
from .llms_bridge import is_llms_integration_enabled, llms_agent_context
from .stream_fields import is_ai_page_instance, list_stream_fields_for_page, resolve_stream_field_name


def build_ai_generation_context(
    instance,
    *,
    user=None,
    stream_field_name: str | None = None,
) -> dict[str, Any] | None:
    if not is_ai_page_instance(instance):
        return None

    page = instance.specific
    stream_fields = list_stream_fields_for_page(page)
    if not stream_fields:
        return None

    try:
        resolved_field = resolve_stream_field_name(page, stream_field_name)
    except ValueError:
        return None

    page_id = page.pk
    prompt = build_prompt_bundle(page, stream_field_name=resolved_field)
    body_blocks = get_page_body_blocks(page, stream_field_name=resolved_field) if page_id else []

    return {
        "pageId": page_id,
        "streamFieldName": resolved_field,
        "streamFields": stream_fields,
        "bodyFieldName": resolved_field,
        "outputFormat": prompt["outputFormat"],
        "contentRules": prompt["contentRules"],
        "nestedRules": prompt["nestedRules"],
        "blockExamples": prompt["blockExamples"],
        "workflow": prompt["workflow"],
        "blockGuide": prompt["blockGuide"],
        "modeInstructions": prompt["modeInstructions"],
        "schema": prompt["schema"],
        "currentBody": serialize_body_for_ai(
            body_blocks,
            page=page,
            stream_field_name=resolved_field,
        )
        if page_id
        else [],
        "currentSections": get_body_sections_for_panel(page, stream_field_name=resolved_field)
        if page_id
        else [],
        "hasPageId": bool(page_id),
        "llms": _llms_context(user),
    }


def _llms_context(user) -> dict[str, Any]:
    enabled = is_llms_integration_enabled() and bool(user and user.is_authenticated)
    urls: dict[str, str] = {}
    if enabled:
        for key, name in (
            ("list", "llm_connections:list"),
            ("create", "llm_connections:create"),
            ("api", "llm_connections:api"),
            ("setCurrentModel", "llm_connections:set_current_model"),
        ):
            try:
                urls[key] = reverse(name)
            except NoReverseMatch:
                pass
    agent = llms_agent_context(user) if user and enabled else {}
    return {
        "enabled": enabled,
        "connections": agent.get("connections", []),
        "modelsByProvider": agent.get("modelsByProvider", {}),
        "urls": urls,
    }