"""
In-app LLM agent for wagtail_ai_generation.

Set ``WAGTAIL_AI_GENERATION_LLM_ENABLED = True`` and supply every required entry in
``WAGTAIL_AI_GENERATION_LLM_HOOKS``. No automatic wiring from the ``llms`` app.
"""

from __future__ import annotations

from typing import Any, Callable

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from importlib import import_module

from django.utils.module_loading import import_string

REQUIRED_ADMIN_URL_KEYS = ("list", "create", "api", "setCurrentModel")

REQUIRED_LLM_HOOK_DOCS: dict[str, str] = {
    "agent_context": (
        "Callable (user) -> dict with ``connections`` (list) and ``modelsByProvider`` "
        "(dict). Each connection object should include id, label, providerId, "
        "currentModelId for the editor dropdown (see llms.connections_payload for reference)."
    ),
    "get_connection": (
        "Callable (user, connection_id=None) -> connection. Loads API credentials for "
        "the staff user; raise your own exception when none exists (see "
        "connection_not_found_exception)."
    ),
    "run_completion": (
        "Callable (connection, prompt, llm_model_id=None) -> str. Calls the model and "
        "returns assistant text (JSON in a fenced ```json block)."
    ),
    "connection_not_found_exception": (
        "Import path to an exception class raised by get_connection when the user has "
        "no usable connection (e.g. llms.models.LlmConnection.DoesNotExist)."
    ),
    "admin_url_names": (
        f"Dict with keys {', '.join(REQUIRED_ADMIN_URL_KEYS)} mapping to Wagtail URL "
        "names for managing connections (list/create/api/set-current-model pages)."
    ),
}

OPTIONAL_LLM_HOOK_DOCS: dict[str, str] = {
    "connection_summary": (
        "Callable (connection) -> dict with id, label, currentModelId, model for the "
        "JSON response after generate-and-apply. If omitted, generic attributes are used."
    ),
}

_settings_validated = False


def import_dotted_path(path: str) -> Any:
    """Import a callable, class, or exception given a dotted path (incl. ``Model.DoesNotExist``)."""
    components = path.split(".")
    for i in range(len(components) - 1, 0, -1):
        mod_path = ".".join(components[:i])
        try:
            mod = import_module(mod_path)
        except ImportError:
            continue
        obj: Any = mod
        for comp in components[i:]:
            obj = getattr(obj, comp)
        return obj
    raise ImportError(f"Could not import {path!r}")


def _coerce_hook(path: str | Callable | None) -> Callable | None:
    if path is None:
        return None
    if callable(path):
        return path
    return import_string(path)


def _llm_enabled_flag() -> bool:
    return bool(getattr(settings, "WAGTAIL_AI_GENERATION_LLM_ENABLED", False))


def get_llm_hook_config() -> dict[str, Any]:
    custom = getattr(settings, "WAGTAIL_AI_GENERATION_LLM_HOOKS", None)
    if custom is None:
        custom = {}
    if not isinstance(custom, dict):
        raise TypeError("WAGTAIL_AI_GENERATION_LLM_HOOKS must be a dict.")

    cfg = dict(custom)
    if "run_completion" not in cfg and "completion" in cfg:
        cfg["run_completion"] = cfg["completion"]
    return cfg


def _format_missing_hooks_message(missing: list[str]) -> str:
    lines = [
        "WAGTAIL_AI_GENERATION_LLM_ENABLED is True but WAGTAIL_AI_GENERATION_LLM_HOOKS "
        "is incomplete. Set every required hook in settings (import path or callable).",
        "",
        "Required hooks:",
    ]
    for key in missing:
        doc = REQUIRED_LLM_HOOK_DOCS.get(key, "")
        lines.append(f"  • {key}")
        if doc:
            lines.append(f"      {doc}")
    lines.append("")
    lines.append("Optional hooks:")
    for key, doc in OPTIONAL_LLM_HOOK_DOCS.items():
        lines.append(f"  • {key}")
        lines.append(f"      {doc}")
    lines.append("")
    lines.append(
        "Copy/paste AI apply works without these settings. Set WAGTAIL_AI_GENERATION_LLM_ENABLED "
        "= False to disable the in-app agent tab."
    )
    return "\n".join(lines)


def validate_llm_integration_settings() -> None:
    global _settings_validated
    if _settings_validated:
        return

    if not _llm_enabled_flag():
        return

    cfg = get_llm_hook_config()
    missing: list[str] = []

    for key in REQUIRED_LLM_HOOK_DOCS:
        value = cfg.get(key)
        if value is None or value == "" or value == {}:
            missing.append(key)
            continue
        if key == "admin_url_names":
            if not isinstance(value, dict):
                missing.append(key)
                continue
            for sub in REQUIRED_ADMIN_URL_KEYS:
                if not value.get(sub):
                    missing.append(f"admin_url_names[{sub!r}]")
            continue
        try:
            if key == "connection_not_found_exception":
                if isinstance(value, str):
                    import_dotted_path(value)
            else:
                _coerce_hook(value)
        except Exception as exc:
            raise ImproperlyConfigured(
                f"WAGTAIL_AI_GENERATION_LLM_HOOKS[{key!r}] could not be loaded: {exc}"
            ) from exc

    if missing:
        raise ImproperlyConfigured(_format_missing_hooks_message(missing))

    _settings_validated = True


def reset_llm_integration_validation_cache() -> None:
    """For tests after ``override_settings``."""
    global _settings_validated
    _settings_validated = False


def is_llms_integration_enabled() -> bool:
    if not _llm_enabled_flag():
        return False
    validate_llm_integration_settings()
    return True


def llms_agent_context(user) -> dict[str, Any]:
    if not is_llms_integration_enabled() or not user.is_authenticated:
        return {"connections": [], "modelsByProvider": {}}

    cfg = get_llm_hook_config()
    fn = _coerce_hook(cfg["agent_context"])
    assert fn is not None
    result = fn(user)
    if not isinstance(result, dict):
        raise TypeError("agent_context hook must return a dict.")
    return {
        "connections": result.get("connections", []),
        "modelsByProvider": result.get("modelsByProvider", {}),
    }


def resolve_user_connection(user, connection_id: int | None):
    validate_llm_integration_settings()
    cfg = get_llm_hook_config()
    fn = _coerce_hook(cfg["get_connection"])
    assert fn is not None
    return fn(user, connection_id=connection_id)


def run_chat_completion(
    connection,
    prompt: str,
    *,
    llm_model_id: int | None = None,
) -> str:
    validate_llm_integration_settings()
    cfg = get_llm_hook_config()
    fn = _coerce_hook(cfg["run_completion"])
    assert fn is not None

    try:
        return str(fn(connection, prompt, llm_model_id=llm_model_id)).strip()
    except TypeError:
        return str(fn(connection, prompt)).strip()


def get_connection_not_found_exception() -> type[BaseException] | tuple[type[BaseException], ...]:
    cfg = get_llm_hook_config()
    path = cfg["connection_not_found_exception"]
    if isinstance(path, (tuple, list)):
        return tuple(
            import_dotted_path(p) if isinstance(p, str) else p for p in path
        )
    if isinstance(path, str):
        return import_dotted_path(path)
    return path


def _generic_connection_summary(connection) -> dict[str, Any]:
    model_name = None
    current = getattr(connection, "current_llm_model", None)
    if current is not None:
        model_name = getattr(current, "litellm_model", None) or getattr(current, "name", None)
    return {
        "id": connection.pk,
        "label": getattr(connection, "display_label", str(connection)),
        "currentModelId": getattr(connection, "current_llm_model_id", None),
        "model": model_name,
    }


def summarize_connection(connection) -> dict[str, Any]:
    cfg = get_llm_hook_config()
    fn = _coerce_hook(cfg.get("connection_summary"))
    if fn:
        return dict(fn(connection))
    return _generic_connection_summary(connection)


def get_admin_url_names() -> dict[str, str]:
    cfg = get_llm_hook_config()
    names = cfg.get("admin_url_names") or {}
    return dict(names) if isinstance(names, dict) else {}


use_llms_integration = is_llms_integration_enabled