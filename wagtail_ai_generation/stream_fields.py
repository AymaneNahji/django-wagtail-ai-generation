"""Discover and resolve StreamFields on Wagtail pages for AI generation."""

from __future__ import annotations

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404
from django.utils.translation import gettext as _
from wagtail.fields import StreamField
from wagtail.models import Page


def get_optional_page_model_restriction():
    """
    When ``WAGTAIL_AI_GENERATION_PAGE_MODEL`` is set, only that page class is allowed.
    When unset, every ``Page`` subclass with at least one StreamField may use the assistant.
    """
    label = getattr(settings, "WAGTAIL_AI_GENERATION_PAGE_MODEL", None)
    if not label:
        return None
    from django.apps import apps

    try:
        app_label, model_name = label.rsplit(".", 1)
    except ValueError as exc:
        from django.core.exceptions import ImproperlyConfigured

        raise ImproperlyConfigured(
            "WAGTAIL_AI_GENERATION_PAGE_MODEL must look like 'myapp.MyPage'."
        ) from exc
    return apps.get_model(app_label, model_name)


def is_ai_page_instance(instance) -> bool:
    if instance is None or not isinstance(instance, Page):
        return False
    restriction = get_optional_page_model_restriction()
    if restriction is None:
        return bool(get_page_stream_field_names(instance))
    return isinstance(instance, restriction)


def get_stream_field_allowlist() -> list[str] | None:
    value = getattr(settings, "WAGTAIL_AI_GENERATION_STREAM_FIELDS", None)
    if value is None:
        return None
    if isinstance(value, str):
        return [value]
    return list(value)


def get_page_stream_field_names(page) -> list[str]:
    page_class = page.specific_class
    allowlist = get_stream_field_allowlist()
    names: list[str] = []
    for field in page_class._meta.get_fields():
        if not isinstance(field, StreamField):
            continue
        if allowlist is not None and field.name not in allowlist:
            continue
        names.append(field.name)

    names.sort(
        key=lambda name: (getattr(page_class._meta.get_field(name), "verbose_name", name), name)
    )
    return names


def get_stream_field_label(page, field_name: str) -> str:
    field = page.specific_class._meta.get_field(field_name)
    return str(getattr(field, "verbose_name", field_name) or field_name)


def list_stream_fields_for_page(page) -> list[dict[str, str]]:
    return [
        {
            "name": name,
            "label": get_stream_field_label(page, name),
        }
        for name in get_page_stream_field_names(page)
    ]


def get_default_stream_field_name(page) -> str | None:
    names = get_page_stream_field_names(page)
    if not names:
        return None
    legacy = getattr(settings, "WAGTAIL_AI_GENERATION_BODY_FIELD", None)
    if legacy and legacy in names:
        return legacy
    return names[0]


def resolve_stream_field_name(page, field_name: str | None) -> str:
    names = get_page_stream_field_names(page)
    if not names:
        raise ValueError(_("This page has no StreamField available for AI generation."))
    if field_name:
        if field_name not in names:
            raise ValueError(
                _("Stream field %(field)s is not available on this page.")
                % {"field": field_name}
            )
        return field_name
    default = get_default_stream_field_name(page)
    assert default is not None
    return default


def get_stream_block_for_page(page, field_name: str):
    field = page.specific_class._meta.get_field(field_name)
    if not isinstance(field, StreamField):
        raise ValueError(
            _("Field %(field)s is not a StreamField on this page.")
            % {"field": field_name}
        )
    return field.stream_block


def get_editable_page(page_id: int, user) -> Page:
    page = get_object_or_404(Page, pk=page_id).specific
    if not page.permissions_for_user(user).can_edit():
        raise PermissionDenied(_("You do not have permission to edit this page."))
    restriction = get_optional_page_model_restriction()
    if restriction is not None and not isinstance(page, restriction):
        raise PermissionDenied(_("AI generation is not enabled for this page type."))
    return page