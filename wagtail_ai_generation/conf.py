"""
Configuration for ``wagtail_ai_generation``.

The assistant uses the page being edited and discovers all StreamFields on that model.
Optional settings only restrict behavior; none are required (see README).
"""

from __future__ import annotations

from django.apps import apps
from django.conf import settings

from .stream_fields import (
    get_optional_page_model_restriction,
    get_stream_block_for_page,
    is_ai_page_instance,
    resolve_stream_field_name,
)

__all__ = [
    "get_block_examples",
    "get_ai_generation_url_name",
    "get_llm_app_label",
    "is_llm_app_enabled",
    "use_llms_integration",
    "is_ai_page_instance",
    "get_body_field_name",
    "get_body_stream_block",
    "get_page_model",
    "get_page_model_label",
    "get_body_blocks",
    "get_stream_block_for_page",
    "resolve_stream_field_name",
]


def get_page_model_label() -> str | None:
    return getattr(settings, "WAGTAIL_AI_GENERATION_PAGE_MODEL", None)


def get_page_model():
    """Optional restriction; when unset, all page types with StreamFields are supported."""
    label = get_page_model_label()
    if not label:
        return get_optional_page_model_restriction()
    try:
        app_label, model_name = label.rsplit(".", 1)
    except ValueError as exc:
        from django.core.exceptions import ImproperlyConfigured

        raise ImproperlyConfigured(
            "WAGTAIL_AI_GENERATION_PAGE_MODEL must look like 'myapp.MyPage', "
            f"got {label!r}."
        ) from exc
    return apps.get_model(app_label, model_name)


def get_body_field_name() -> str | None:
    """
    Optional default StreamField when a page has several (e.g. ``body``).

    When unset, the editor UI picks the first field or the one the editor selects.
    """
    return getattr(settings, "WAGTAIL_AI_GENERATION_BODY_FIELD", None) or None


def get_body_stream_block(page=None, *, stream_field_name: str | None = None):
    """
    Return the ``StreamBlock`` for schema / validation.

    Prefer passing ``page`` and ``stream_field_name``. Legacy callers without a page
    need ``WAGTAIL_AI_GENERATION_PAGE_MODEL`` and ``WAGTAIL_AI_GENERATION_BODY_FIELD``.
    """
    if page is not None:
        field_name = resolve_stream_field_name(page, stream_field_name)
        return get_stream_block_for_page(page, field_name)

    from django.core.exceptions import ImproperlyConfigured

    page_model = get_page_model()
    body_field = get_body_field_name()
    if page_model is None or not body_field:
        raise ImproperlyConfigured(
            "Pass page and stream_field_name, or set WAGTAIL_AI_GENERATION_PAGE_MODEL "
            "and WAGTAIL_AI_GENERATION_BODY_FIELD for legacy schema helpers."
        )
    try:
        stream_field = page_model._meta.get_field(body_field)
    except Exception as exc:
        raise ImproperlyConfigured(
            f"{page_model._meta.label} has no StreamField {body_field!r}."
        ) from exc
    return stream_field.stream_block


def get_body_blocks(page=None, *, stream_field_name: str | None = None):
    stream_block = get_body_stream_block(page, stream_field_name=stream_field_name)
    return stream_block.child_blocks.items()


def get_block_examples() -> dict:
    """
    Optional full JSON examples (unfiltered). Prefer :func:`get_block_examples_for_stream`.
    """
    custom = getattr(settings, "WAGTAIL_AI_GENERATION_BLOCK_EXAMPLES", None)
    if custom is not None:
        return custom
    from .ai_prompt import BLOCK_EXAMPLES

    return BLOCK_EXAMPLES


def get_block_examples_for_stream(stream_block) -> dict:
    """
    Examples keyed by block type, **only for types on this StreamField**.

    ``WAGTAIL_AI_GENERATION_BLOCK_EXAMPLES`` overrides the built-in library.
    Built-in samples are included only when their type exists on the page stream.
    """
    available = set(stream_block.child_blocks.keys())
    custom = getattr(settings, "WAGTAIL_AI_GENERATION_BLOCK_EXAMPLES", None)
    if custom is not None:
        return {key: value for key, value in custom.items() if key in available}

    from .ai_prompt import BLOCK_EXAMPLES

    return {key: value for key, value in BLOCK_EXAMPLES.items() if key in available}


def get_ai_generation_url_name() -> str:
    return getattr(settings, "WAGTAIL_AI_GENERATION_URL_NAME", "ai_generation")


def get_llm_app_label() -> str:
    """
    Django app label that powers in-admin LLM connections (default: ``llms``).

    Set to ``None`` or ``""`` to disable the in-app agent while keeping copy/paste.
    """
    value = getattr(settings, "WAGTAIL_AI_GENERATION_LLMS_APP", "llms")
    if value is None:
        return ""
    return str(value).strip()


def is_llm_app_enabled() -> bool:
    """In-app agent is on when the configured app label is installed."""
    label = get_llm_app_label()
    if not label:
        return False
    return apps.is_installed(label)


def use_llms_integration() -> bool:
    """Alias for :func:`is_llm_app_enabled`."""
    return is_llm_app_enabled()