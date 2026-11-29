import json

from django.db import DatabaseError
from django.http import JsonResponse

from .db_errors import format_database_error
from django.utils.translation import gettext as _
from django.views.decorators.http import require_GET, require_POST
from wagtail.admin.auth import require_admin_access

from .ai_body import (
    UI_MODES,
    apply_body_to_page,
    get_page_body_blocks,
    get_body_sections_for_panel,
    parse_ai_response,
    resolve_apply_plan,
)
from .ai_prompt import build_ai_generation_prompt
from .context import build_ai_generation_context
from .llms_bridge import (
    is_llms_integration_enabled,
    resolve_user_connection,
    run_chat_completion,
)
from .stream_fields import get_editable_page, resolve_stream_field_name


def _parse_apply_payload(data):
    page_id = data.get("page_id")
    mode = data.get("mode", "auto")
    target_index = data.get("target_index")
    stream_field_name = data.get("stream_field_name") or data.get("stream_field")

    if not page_id:
        raise ValueError(_("Page id is required."))
    if mode not in UI_MODES:
        raise ValueError(_("Unknown mode: %(mode)s") % {"mode": mode})

    if mode in {"edit", "replace_section"}:
        if target_index is None:
            raise ValueError(_("Section index is required for this mode."))
        try:
            target_index = int(target_index)
        except (TypeError, ValueError):
            raise ValueError(_("Section index must be an integer."))

    return page_id, mode, target_index, stream_field_name


def _apply_ai_content_to_page(
    page,
    user,
    content: str,
    *,
    mode: str,
    target_index,
    stream_field_name: str,
):
    field_name = resolve_stream_field_name(page, stream_field_name)
    parsed = parse_ai_response(content)
    resolved_mode, resolved_target_index = resolve_apply_plan(
        ui_mode=mode,
        ui_target_index=target_index,
        parsed=parsed,
        existing_block_count=len(get_page_body_blocks(page, stream_field_name=field_name)),
    )
    prepared_blocks = apply_body_to_page(
        page,
        parsed.blocks,
        mode=resolved_mode,
        target_index=resolved_target_index,
        user=user,
        stream_field_name=field_name,
    )
    return {
        "mode": resolved_mode,
        "analysis": parsed.summary,
        "block_count": len(prepared_blocks),
        "body": prepared_blocks,
        "streamFieldName": field_name,
    }


@require_admin_access
@require_GET
def ai_generation_context_view(request):
    page_id = request.GET.get("page_id")
    if not page_id:
        return JsonResponse({"enabled": False, "error": "page_id is required"}, status=400)

    try:
        page_id = int(page_id)
    except (TypeError, ValueError):
        return JsonResponse({"enabled": False, "error": "page_id must be an integer"}, status=400)

    stream_field = request.GET.get("stream_field") or request.GET.get("stream_field_name")

    try:
        page = get_editable_page(page_id, request.user)
    except Exception as exc:
        from django.core.exceptions import PermissionDenied

        if isinstance(exc, PermissionDenied):
            return JsonResponse({"enabled": False, "error": str(exc)}, status=403)
        raise

    context = build_ai_generation_context(page, user=request.user, stream_field_name=stream_field)
    if not context:
        return JsonResponse({"enabled": False})

    return JsonResponse({"enabled": True, **context})


@require_admin_access
@require_POST
def ai_generation_view(request):
    if not request.user.is_authenticated:
        return JsonResponse({"error": _("You must be signed in.")}, status=403)

    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({"error": _("Invalid JSON")}, status=400)

    content = data.get("content", "").strip()
    if not content:
        return JsonResponse({"error": _("AI response is empty.")}, status=400)

    try:
        page_id, mode, target_index, stream_field_name = _parse_apply_payload(data)
        page = get_editable_page(page_id, request.user)
    except ValueError as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    except Exception as exc:
        from django.core.exceptions import PermissionDenied

        if isinstance(exc, PermissionDenied):
            return JsonResponse({"error": str(exc)}, status=403)
        raise

    try:
        result = _apply_ai_content_to_page(
            page,
            request.user,
            content,
            mode=mode,
            target_index=target_index,
            stream_field_name=stream_field_name,
        )
    except (ValueError, json.JSONDecodeError, KeyError) as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    except DatabaseError as exc:
        return JsonResponse(
            {
                "error": _("Could not save page: %(detail)s")
                % {"detail": format_database_error(exc)}
            },
            status=400,
        )
    except Exception as exc:
        return JsonResponse(
            {"error": _("Could not apply blocks: %(detail)s") % {"detail": exc}},
            status=400,
        )

    return JsonResponse({"success": True, **result})


@require_admin_access
@require_POST
def ai_generation_run_view(request):
    """Call the user's LLM connection (llms app) and apply the result to the page."""
    if not request.user.is_authenticated:
        return JsonResponse({"error": _("You must be signed in.")}, status=403)

    if not is_llms_integration_enabled():
        return JsonResponse({"error": _("In-app LLM generation is not enabled.")}, status=404)

    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({"error": _("Invalid JSON")}, status=400)

    user_request = (data.get("user_request") or data.get("request") or "").strip()
    if not user_request:
        return JsonResponse({"error": _("Please describe what you want.")}, status=400)

    try:
        page_id, mode, target_index, stream_field_name = _parse_apply_payload(data)
        page = get_editable_page(page_id, request.user)
        field_name = resolve_stream_field_name(page, stream_field_name)
    except ValueError as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    except Exception as exc:
        from django.core.exceptions import PermissionDenied

        if isinstance(exc, PermissionDenied):
            return JsonResponse({"error": str(exc)}, status=403)
        raise

    connection_id = data.get("connection_id")
    if connection_id is not None:
        try:
            connection_id = int(connection_id)
        except (TypeError, ValueError):
            return JsonResponse({"error": _("Connection id must be an integer.")}, status=400)

    sections = get_body_sections_for_panel(page, stream_field_name=field_name)
    current_body = get_page_body_blocks(page, stream_field_name=field_name)
    target_type = None
    if mode in {"edit", "replace_section"} and target_index is not None:
        for section in sections:
            if section["index"] == target_index:
                target_type = section.get("type")
                break

    from llms.models import LlmConnection

    try:
        prompt = build_ai_generation_prompt(
            user_request,
            mode=mode,
            current_body=current_body,
            sections=sections,
            target_index=target_index,
            target_type=target_type,
            page=page,
            stream_field_name=field_name,
        )
        connection = resolve_user_connection(request.user, connection_id)

        llm_model_id = data.get("llm_model_id")
        if llm_model_id is not None:
            try:
                llm_model_id = int(llm_model_id)
            except (TypeError, ValueError):
                return JsonResponse({"error": _("Model id must be an integer.")}, status=400)

        content = run_chat_completion(connection, prompt, llm_model_id=llm_model_id)
        connection.refresh_from_db()
        result = _apply_ai_content_to_page(
            page,
            request.user,
            content,
            mode=mode,
            target_index=target_index,
            stream_field_name=field_name,
        )
    except LlmConnection.DoesNotExist:
        return JsonResponse(
            {
                "error": _(
                    "No LLM connection found. Add one in Django admin under LLM connections."
                )
            },
            status=400,
        )
    except (ValueError, json.JSONDecodeError, KeyError) as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    except DatabaseError as exc:
        return JsonResponse(
            {
                "error": _("Could not save page: %(detail)s")
                % {"detail": format_database_error(exc)}
            },
            status=400,
        )
    except Exception as exc:
        return JsonResponse(
            {"error": _("Generation failed: %(detail)s") % {"detail": exc}},
            status=400,
        )

    return JsonResponse(
        {
            "success": True,
            **result,
            "connection": {
                "id": connection.pk,
                "label": connection.display_label,
                "currentModelId": connection.current_llm_model_id,
                "model": (
                    connection.current_llm_model.litellm_model
                    if connection.current_llm_model_id
                    else None
                ),
            },
        }
    )