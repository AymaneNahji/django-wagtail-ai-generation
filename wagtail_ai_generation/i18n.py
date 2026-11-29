from __future__ import annotations

from django.conf import settings
from django.utils import translation
from django.utils.translation import gettext as _


def _bubble_messages() -> dict[str, str | dict[str, str]]:
    return {
        "title": _("AI assistant"),
        "openLabel": _("Open AI assistant"),
        "closeLabel": _("Close"),
        "loading": _("Loading…"),
        "intro": _(
            "Choose how you want to work: the in-app agent (your LLM connection) "
            "or copy/paste with an external assistant."
        ),
        "workflowAgent": _("In-app agent"),
        "workflowExternal": _("External copy / paste"),
        "agentIntro": _(
            "Uses your saved LLM connection to generate JSON and apply it to this page automatically."
        ),
        "externalIntro": _(
            "Copy a full prompt to ChatGPT or another tool, then paste the JSON response here."
        ),
        "manageConnections": _("Manage connections"),
        "addConnection": _("Add connection"),
        "agentSetupRequired": _(
            "Add at least one LLM connection before using the agent."
        ),
        "modeLabel": _("Apply mode"),
        "modeAuto": _("Auto — let AI decide (recommended)"),
        "modeAppend": _("Add new section(s)"),
        "modeReplaceSection": _("Replace one section (type may change)"),
        "modeEdit": _("Edit one section (same type)"),
        "modeReplace": _("Replace entire page body"),
        "quickActionEdit": _("AI edit"),
        "quickActionReplaceSection": _("AI replace"),
        "streamFieldLabel": _("StreamField"),
        "sectionLabel": _("Target section"),
        "requestLabel": _("What do you want?"),
        "requestPlaceholder": _("Example: Add a hero section with a badge, title, and two CTA buttons"),
        "copyPrompt": _("Copy prompt"),
        "pasteResponse": _("Paste AI response"),
        "providerModelLabel": _("Provider / model"),
        "chooseModel": _("Select a provider and model."),
        "generateApply": _("Generate and apply"),
        "generating": _("Calling your LLM and applying blocks…"),
        "noConnections": _(
            "No LLM connection for your user. Add one in admin (LLM connections), "
            "or use Copy prompt with an external assistant."
        ),
        "describeRequest": _("Please describe what you want."),
        "chooseSection": _("Please choose a target section."),
        "promptCopied": _("Prompt copied to clipboard."),
        "copyFailed": _("Could not copy prompt to clipboard."),
        "savePageFirst": _("Save the page first before applying AI blocks."),
        "saveSectionFirst": _("Save at least one body section before targeting a specific section."),
        "clipboardReadFailed": _("Could not read from clipboard."),
        "clipboardEmpty": _("Clipboard is empty."),
        "applying": _("Applying blocks..."),
        "requestFailed": _("Request failed."),
        "reloading": _("Reloading page... Publish to make them live on the site."),
        "modeHelp": {
            "auto": _(
                "AI analyzes your request, picks append/edit/replace_section/replace, "
                "and chooses the right block type."
            ),
            "append": _("Keeps current sections and adds new ones at the end."),
            "replace_section": _(
                "Replaces one section. Use when the new layout needs a different block type."
            ),
            "edit": _("Updates one section without changing its block type."),
            "replace": _("Removes all current sections and replaces them with the AI output."),
        },
        "modeResult": {
            "auto": _("blocks applied."),
            "append": _("section(s) added."),
            "replace_section": _("section replaced."),
            "edit": _("section updated."),
            "replace": _("page body replaced."),
        },
    }


def build_messages_for_active_locale():
    return _bubble_messages()


def build_messages_for_all_locales():
    catalogs = {}
    for lang_code, _label in settings.LANGUAGES:
        base = lang_code.split("-")[0]
        if base in catalogs:
            continue
        with translation.override(lang_code):
            catalogs[base] = _bubble_messages()
    return catalogs