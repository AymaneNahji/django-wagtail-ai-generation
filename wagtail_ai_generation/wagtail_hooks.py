import json

from django.urls import path, reverse
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from wagtail import hooks
from wagtail.admin.staticfiles import versioned_static

from . import views
from .conf import get_body_field_name
from .i18n import build_messages_for_active_locale, build_messages_for_all_locales
from .llm_integration import get_admin_url_names, is_llms_integration_enabled


@hooks.register("register_admin_urls")
def register_admin_urls():
    urls = [
        path("ai-generation/context/", views.ai_generation_context_view, name="ai_generation_context"),
        path("ai-generation/", views.ai_generation_view, name="ai_generation"),
    ]
    if is_llms_integration_enabled():
        urls.append(
            path("ai-generation/run/", views.ai_generation_run_view, name="ai_generation_run")
        )
    return urls


@hooks.register("insert_global_admin_css")
def insert_ai_bubble_css():
    return format_html(
        '<link rel="stylesheet" href="{}">',
        versioned_static("wagtail_ai_generation/css/ai_bubble.css"),
    )


@hooks.register("insert_editor_js")
def insert_ai_bubble_js():
    default_field = get_body_field_name()
    config = {
        "defaultStreamField": default_field,
        "bodyFieldName": default_field,
        "generateUrl": reverse("ai_generation"),
        "contextUrl": reverse("ai_generation_context"),
        "messages": build_messages_for_active_locale(),
        "messagesI18n": build_messages_for_all_locales(),
        "llmsEnabled": is_llms_integration_enabled(),
    }
    if is_llms_integration_enabled():
        config["runUrl"] = reverse("ai_generation_run")
        for js_key, url_name in (
            ("connectionsListUrl", "list"),
            ("connectionsCreateUrl", "create"),
            ("connectionsApiUrl", "api"),
            ("setCurrentModelUrl", "setCurrentModel"),
        ):
            url_name_resolved = get_admin_url_names().get(url_name)
            if not url_name_resolved:
                continue
            try:
                config[js_key] = reverse(url_name_resolved)
            except Exception:
                pass

    return format_html(
        '<script>window.wagtailAiGenerationConfig = {};</script>'
        '<script src="{}"></script>',
        mark_safe(json.dumps(config, ensure_ascii=False)),
        versioned_static("wagtail_ai_generation/js/ai_bubble.js"),
    )