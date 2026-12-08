import json

from wagtail import blocks
from wagtail.images.blocks import ImageChooserBlock

from .conf import get_body_blocks, get_body_stream_block

OUTPUT_FORMAT = (
    "Reply with ONE fenced ```json code block only.\n"
    "Preferred output shape:\n"
    "{\n"
    '  "analysis": {\n'
    '    "action": "append|edit|replace_section|replace",\n'
    '    "target_index": null or 0-based section index,\n'
    '    "target_type": "wagtail block type key or null",\n'
    '    "summary": "1-3 sentences explaining what you decided and why"\n'
    "  },\n"
    '  "blocks": [{"type":"...","value":{...}}]\n'
    "}\n"
    "Legacy plain arrays are accepted but discouraged."
)

CONTENT_RULES = (
    "Content rules:\n"
    "- All user-facing text must include text_en, text_fr, and text_ar.\n"
    "- For image fields use a public URL from https://placehold.co (example: https://placehold.co/1200x800).\n"
    "- Image URLs are downloaded into the Wagtail media library.\n"
    "- For icon fields use library:name (e.g. lucide:Users, bootstrap:house, fontawesome:github); "
    "(examples: Handshake, Users, Building2, GraduationCap).\n"
    "- Use null (not 0) for optional activity fields when unused.\n"
    "- Do not include block ids (they are added later).\n"
    "- When editing or creating sections (append / replace_section), you may send a PARTIAL block "
    "value (PATCH): include only fields you set or change.\n"
    "- On create/append: omitted fields start from block defaults; every field marked REQUIRED in the "
    "schema (no ? suffix) must be present and non-empty in the final merged block.\n"
    "- On edit: omitted fields are kept from the saved section on the server.\n"
    "- When you include a list field (actions, items, buttons), that list replaces the whole list "
    "for that field — omit the key if the list should stay unchanged.\n"
    "- When the user asks for a real copy from a reference URL, open/read that URL first and extract the actual text, "
    "buttons, and layout. Do not invent similar placeholder copy."
)

NESTED_STRUCTURE_RULES = (
    "Nested structure rules (CRITICAL — shallow blocks break the frontend):\n"
    "1. Struct fields are plain JSON objects, NOT wrapped in {type, value}.\n"
    "   Example: \"badge\": {\"icon\": \"Users\", \"text\": {\"text_en\": \"...\", \"text_fr\": \"...\", \"text_ar\": \"...\"}}\n"
    "2. List fields (actions, buttons, items) are plain JSON arrays of objects.\n"
    "   Example: \"actions\": [{\"label\": {...}, \"url\": \"/register\", \"variant\": \"default\", \"size\": \"lg\", \"new_tab\": false}]\n"
    "3. Localized fields ALWAYS use: {\"text_en\": \"...\", \"text_fr\": \"...\", \"text_ar\": \"...\"}\n"
    "4. HTML/rich-text fields use the same 3 keys with <p>...</p> content.\n"
    "5. StreamBlock fields (e.g. zone) use an array: [{\"type\": \"block_type_key\", \"value\": {...}}]\n"
    "6. NEVER output an empty nested container when the reference section has visible content:\n"
    "   - badge_title_description_actions_side_segments_container MUST include:\n"
    "     badge (icon+text), title, description, actions (1-2 buttons), "
    "side_icon_title_segments_container with items (3-5 icon_title_segment objects)\n"
    "   - text_image_section MUST include: title, description, image URL, buttons (if CTAs exist)\n"
    "   - icon_title_segments_container MUST include items with at least 3 segments\n"
    "   - vertical_icon_title_link_items_container MUST include items with icon, title, description, link\n"
    "   - two_column_text_card_container MUST include side_card when the layout has a side card\n"
    "7. Each icon_title_segment needs: title, icon, gradient_from, gradient_to, link "
    "(and optionally hover_shadow, border_radius).\n"
    "8. Copy nested content from the reference page: every visible badge, button, card, and icon circle "
    "must appear in the matching nested field.\n"
    "9. Use the full examples below as the depth/quality standard — match that nesting level."
)

BLOCK_EXAMPLES = {
    "badge_title_description_actions_side_segments_container": {
        "type": "badge_title_description_actions_side_segments_container",
        "value": {
            "badge": {
                "icon": "Users",
                "text": {
                    "text_en": "BUSINESS OPPORTUNITIES NETWORK",
                    "text_fr": "RÉSEAU D'OPPORTUNITÉS D'AFFAIRES",
                    "text_ar": "شبكة فرص الأعمال",
                },
            },
            "title": {
                "text_en": "Casavalley Club",
                "text_fr": "Casavalley Club",
                "text_ar": "نادي كازا فالي",
            },
            "description": {
                "text_en": "<p>A dynamic business referral network connecting leaders, entrepreneurs, and professionals.</p>",
                "text_fr": "<p>Un réseau de recommandation d'affaires dynamique pour connecter dirigeants, entrepreneurs et professionnels.</p>",
                "text_ar": "<p>شبكة إحالة أعمال ديناميكية تربط القادة ورواد الأعمال والمهنيين.</p>",
            },
            "actions": [
                {
                    "label": {
                        "text_en": "Register",
                        "text_fr": "S'inscrire",
                        "text_ar": "التسجيل",
                    },
                    "url": "/register",
                    "variant": "default",
                    "size": "lg",
                    "new_tab": False,
                },
                {
                    "label": {
                        "text_en": "Learn more",
                        "text_fr": "En savoir plus",
                        "text_ar": "اعرف المزيد",
                    },
                    "url": "/club#sections",
                    "variant": "outline",
                    "size": "lg",
                    "new_tab": False,
                },
            ],
            "side_icon_title_segments_container": {
                "section_id": "club-segments",
                "items": [
                    {
                        "title": {
                            "text_en": "Sections",
                            "text_fr": "Sections",
                            "text_ar": "الأقسام",
                        },
                        "icon": "Briefcase",
                        "gradient_from": "#2563EB",
                        "gradient_to": "#06B6D4",
                        "hover_shadow": "shadow-xl",
                        "link": "/club#sections",
                        "activity": None,
                        "border_radius": "",
                    },
                    {
                        "title": {
                            "text_en": "Members",
                            "text_fr": "Membres",
                            "text_ar": "الأعضاء",
                        },
                        "icon": "Users",
                        "gradient_from": "#16A34A",
                        "gradient_to": "#84CC16",
                        "hover_shadow": "shadow-xl",
                        "link": "/club#members",
                        "activity": None,
                        "border_radius": "",
                    },
                    {
                        "title": {
                            "text_en": "Partnerships",
                            "text_fr": "Partenariats",
                            "text_ar": "الشراكات",
                        },
                        "icon": "Handshake",
                        "gradient_from": "#F97316",
                        "gradient_to": "#FACC15",
                        "hover_shadow": "shadow-xl",
                        "link": "/club#partnerships",
                        "activity": None,
                        "border_radius": "",
                    },
                    {
                        "title": {
                            "text_en": "Events",
                            "text_fr": "Événements",
                            "text_ar": "الفعاليات",
                        },
                        "icon": "Calendar",
                        "gradient_from": "#8B5CF6",
                        "gradient_to": "#EC4899",
                        "hover_shadow": "shadow-xl",
                        "link": "/club#events",
                        "activity": None,
                        "border_radius": "",
                    },
                ],
                "is_row_layout": False,
                "border_radius": "xl",
            },
        },
    },
    "text_image_section": {
        "type": "text_image_section",
        "value": {
            "section_id": "hero",
            "title": {
                "text_en": "About Casa Valley",
                "text_fr": "À propos de Casa Valley",
                "text_ar": "من نحن",
            },
            "description": {
                "text_en": "<p>Company description in English.</p>",
                "text_fr": "<p>Description de l'entreprise en français.</p>",
                "text_ar": "<p>وصف الشركة بالعربية.</p>",
            },
            "image": "https://placehold.co/1200x800",
            "reverse_places": False,
            "buttons": [
                {
                    "label": {
                        "text_en": "Contact us",
                        "text_fr": "Nous contacter",
                        "text_ar": "تواصل معنا",
                    },
                    "url": "/contact",
                    "variant": "default",
                    "size": "default",
                    "new_tab": False,
                }
            ],
            "bottom_icon_title_segments_container": {
                "section_id": "",
                "items": [],
                "is_row_layout": False,
                "border_radius": "",
            },
        },
    },
    "icon_title_segments_container": {
        "type": "icon_title_segments_container",
        "value": {
            "section_id": "values",
            "items": [
                {
                    "title": {
                        "text_en": "Integrity",
                        "text_fr": "Intégrité",
                        "text_ar": "النزاهة",
                    },
                    "icon": "ShieldCheck",
                    "gradient_from": "#2563EB",
                    "gradient_to": "#06B6D4",
                    "hover_shadow": "shadow-xl",
                    "link": "/about",
                    "activity": None,
                    "border_radius": "",
                }
            ],
            "is_row_layout": True,
            "border_radius": "xl",
        },
    },
}


BLOCK_DEPTH_HINTS = {
    "badge_title_description_actions_side_segments_container": (
        "badge, title, description, actions, and side_icon_title_segments_container with items"
    ),
    "text_image_section": "title, description, image URL, optional buttons",
    "icon_title_segments_container": "items with at least several icon_title_segment objects",
    "vertical_icon_title_link_items_container": "items with icon, title, description, link",
    "two_column_text_card_container": "include side_card when the layout has a side card",
}

GENERIC_CONTENT_RULES_PREFIX = (
    "Content rules:\n"
    "- Use only block types and field shapes from the schema below.\n"
    "- Do not include block ids (they are added later).\n"
    "- On create/append: partial values merge with block defaults; every REQUIRED schema field "
    "(no ? suffix) must be present in the merged result.\n"
    "- On edit: omitted fields are kept from the saved section on the server.\n"
    "- When you include a list field, that list replaces the whole list — omit the key to keep it unchanged.\n"
    "- When the user asks for copy from a reference URL, read that URL and use real text and layout.\n"
)

GENERIC_NESTED_RULES = (
    "Nested structure rules:\n"
    "1. Inside a block's \"value\", struct fields are plain JSON objects (not {type, value}).\n"
    "2. List fields are JSON arrays of objects.\n"
    "3. Follow the schema type for each field (str, rich_text, localized, image, etc.).\n"
    "4. Use streamArrayOf shape only where the schema defines a nested StreamBlock.\n"
    "5. Do not leave required nested containers empty when the user or reference expects visible content.\n"
)


def _collect_schema_field_types(schema: dict) -> set[str]:
    found: set[str] = set()

    def walk(node):
        if isinstance(node, dict):
            type_name = node.get("type")
            if isinstance(type_name, str):
                found.add(type_name)
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(schema.get("blocks", {}))
    return found


def build_content_rules(schema: dict) -> str:
    used = _collect_schema_field_types(schema)
    lines = [GENERIC_CONTENT_RULES_PREFIX.rstrip("\n")]

    if "localized" in used:
        lines.append(
            "- Localized fields: use text_en, text_fr, and text_ar object keys as in the schema."
        )
    if "localized_html" in used:
        lines.append(
            "- Localized HTML fields: object with text_en, text_fr, text_ar; use <p>...</p> in each."
        )
    if "rich_text" in used:
        lines.append(
            '- Rich text fields: a single HTML string (e.g. "<p>Paragraph one.</p><p>Paragraph two.</p>"). '
            "NOT a text_en/text_fr/text_ar object."
        )
    if "str" in used:
        lines.append('- Plain string fields: a JSON string (e.g. "My title"), not an object.')
    lines.append(
        "- CRITICAL: each field's JSON shape must match its schema type exactly (str vs rich_text vs localized)."
    )
    if "image" in used:
        lines.append(
            "- Image fields: public https URL (e.g. https://placehold.co/1200x800); "
            "imported into Wagtail on apply."
        )
    if "lucide_icon" in used:
        lines.append(
            "- Icon fields: use library:identifier — lucide:PascalCase "
            "(e.g. lucide:Users, lucide:Handshake); bootstrap:house; remix:home-line; "
            "tabler:home; phosphor:house; fontawesome:github. "
            "Legacy bare PascalCase (Users) is treated as Lucide."
        )

    return "\n".join(lines)


def build_nested_structure_rules(block_type_keys: set[str]) -> str:
    parts = [GENERIC_NESTED_RULES.rstrip("\n")]
    hints = [
        f"   - {block_type}: {BLOCK_DEPTH_HINTS[block_type]}"
        for block_type in sorted(block_type_keys)
        if block_type in BLOCK_DEPTH_HINTS
    ]
    if hints:
        parts.append("6. Block-type notes for this page:")
        parts.extend(hints)
    return "\n".join(parts)


def build_block_layout_guide(stream_block) -> str:
    lines = ["Block types on THIS page (only these may appear in blocks[].type):"]
    for name, block in stream_block.child_blocks.items():
        label = _struct_label(block) or name
        hint = BLOCK_DEPTH_HINTS.get(name)
        if hint:
            lines.append(f"- {name} ({label}): {hint}")
        else:
            lines.append(f"- {name} ({label})")
    return "\n".join(lines)


def _minimal_value_for_field_type(type_name: str):
    if type_name == "str":
        return "Example text"
    if type_name == "rich_text":
        return "<p>Example paragraph.</p>"
    if type_name == "bool":
        return False
    if type_name == "image":
        return "https://placehold.co/800x600"
    if type_name == "lucide_icon":
        return "lucide:Sparkles"
    return None


def _minimal_block_example(block_type: str, block_def) -> dict | None:
    if not isinstance(block_def, blocks.StructBlock):
        return None
    value: dict = {}
    for name, child in block_def.child_blocks.items():
        field_type = _compact_type(child, {})
        if isinstance(field_type, dict):
            if "arrayOf" in field_type:
                continue
            field_type = field_type.get("type", "any")
        if field_type == "localized":
            value[name] = {"text_en": "English", "text_fr": "French", "text_ar": "Arabic"}
        elif field_type == "localized_html":
            value[name] = {
                "text_en": "<p>English</p>",
                "text_fr": "<p>French</p>",
                "text_ar": "<p>Arabic</p>",
            }
        else:
            sample = _minimal_value_for_field_type(str(field_type))
            if sample is not None:
                value[name] = sample
    if not value:
        return None
    return {"type": block_type, "value": value}


def build_schema_shape_examples(stream_block) -> str:
    lines = ["Minimal shape examples (match these field types exactly):"]
    added = False
    for name, block in stream_block.child_blocks.items():
        example = _minimal_block_example(name, block)
        if example:
            lines.append(f"\n--- {name} ---")
            lines.append(json.dumps(example, indent=2, ensure_ascii=False))
            added = True
    return "\n".join(lines) if added else ""


def format_block_examples_for_stream(stream_block) -> str:
    from .conf import get_block_examples_for_stream

    examples = get_block_examples_for_stream(stream_block)
    minimal = build_schema_shape_examples(stream_block)
    if not examples and not minimal:
        return ""

    lines = []
    if minimal:
        lines.append(minimal)
    if not examples:
        return "\n".join(lines)

    lines.append("Full block examples for types on this page:")
    for block_type, example in examples.items():
        lines.append(f"\n--- {block_type} ---")
        lines.append(json.dumps(example, indent=2, ensure_ascii=False))
    return "\n".join(lines)


def format_block_examples(page=None, *, stream_field_name: str | None = None, stream_block=None) -> str:
    if stream_block is None:
        if page is None:
            return ""
        stream_block = get_body_stream_block(page, stream_field_name=stream_field_name)
    return format_block_examples_for_stream(stream_block)


def build_prompt_bundle(page, *, stream_field_name: str | None = None) -> dict:
    stream_block = get_body_stream_block(page, stream_field_name=stream_field_name)
    block_keys = set(stream_block.child_blocks.keys())
    schema = get_body_blocks_json_schema(
        page, stream_field_name=stream_field_name, stream_block=stream_block
    )
    examples_text = format_block_examples_for_stream(stream_block)
    return {
        "outputFormat": OUTPUT_FORMAT,
        "contentRules": build_content_rules(schema),
        "nestedRules": build_nested_structure_rules(block_keys),
        "blockExamples": examples_text,
        "workflow": WORKFLOW_INSTRUCTIONS,
        "blockGuide": build_block_layout_guide(stream_block),
        "modeInstructions": MODE_OVERRIDE_INSTRUCTIONS,
        "schema": schema,
    }

WORKFLOW_INSTRUCTIONS = (
    "You are a Wagtail CMS editor.\n\n"
    "STEP 1 — ANALYZE before generating JSON:\n"
    "1. Read the user request, the current page body, and any reference URL.\n"
    "2. Decide the best action:\n"
    "   - append: add NEW section(s) at the end; existing sections stay unchanged\n"
    "   - edit: update ONE existing section; keep the SAME block type; change only requested fields\n"
    "   - replace_section: replace ONE existing section and the block type MAY change "
    "(use when the reference layout needs a different block type)\n"
    "   - replace: rebuild the ENTIRE page body (only when the user clearly wants a full rewrite)\n"
    "3. Pick target_index from the section catalog when editing or replacing one section.\n"
    "4. If the user gives a reference URL, inspect that page and map its hero/section layout to the "
    "closest Wagtail block type from the guide below.\n"
    "5. If the requested result needs a different block type than the selected section, use replace_section, "
    "NOT edit.\n"
    "6. Prefer append over replace_section, and replace_section over replace. Never replace the full page "
    "unless explicitly requested.\n"
    "7. Write a short summary in analysis.summary explaining your decision.\n\n"
    "STEP 2 — GENERATE blocks that match the chosen action:\n"
    "- append: output ONLY new block(s); partial value is OK but all required schema fields must be filled\n"
    "- edit: output EXACTLY one block with the SAME type; value may be partial (only changed fields)\n"
    "- replace_section: output EXACTLY one block (type may differ from the old section)\n"
    "- replace: output the full page body array\n"
    "- Populate nested fields required by the schema; empty containers when content is expected is wrong."
)

BLOCK_LAYOUT_GUIDE = (
    "Block layout guide — map visual sections to Wagtail block types:\n"
    "- badge_title_description_actions_side_segments_container: full-screen hero with badge, large title, "
    "rich description, action buttons, and side icon segments. Used for club-style heroes like /fr/club.\n"
    "- text_image_section: hero/about section with title, description, large image on the side, and buttons.\n"
    "- icon_title_segments_container: row/grid of icon cards with gradients.\n"
    "- two_column_text_card_container: two-column content with highlight and side card.\n"
    "- vertical_icon_title_link_items_container: vertical list of icon + title + description items.\n"
    "- icon_title_description_zone: icon header with nested zone content.\n"
    "- paginated_events / paginated_trainings / paginated_products / paginated_publications: listing sections."
)

MODE_OVERRIDE_INSTRUCTIONS = {
    "replace": (
        "User override: force action replace. Replace the entire page body. "
        "Still explain your plan in analysis.summary."
    ),
    "append": (
        "User override: force action append. Add only new block(s) at the end. "
        "Partial value is PATCH-merged with block defaults; all required fields in the schema must "
        "be provided. Still explain your plan in analysis.summary."
    ),
    "edit": (
        "User override: force action edit on the selected section. "
        "Output exactly one block with the SAME type as that section. "
        "The server PATCH-merges your value into the saved section — only send fields you change. "
        "If the user request actually needs a different block type, say so in analysis.summary "
        "and recommend replace_section."
    ),
    "replace_section": (
        "User override: force action replace_section on the selected section. "
        "Output exactly one replacement block. Block type may change. "
        "Partial value is PATCH-merged with defaults for the new type; required schema fields must be set."
    ),
}

# Backward compatibility for templates still reading OUTPUT_INSTRUCTIONS.
OUTPUT_INSTRUCTIONS = "\n\n".join(
    [OUTPUT_FORMAT, CONTENT_RULES, NESTED_STRUCTURE_RULES, WORKFLOW_INSTRUCTIONS, BLOCK_LAYOUT_GUIDE]
)

MODE_INSTRUCTIONS = MODE_OVERRIDE_INSTRUCTIONS


def get_body_blocks_json_schema(page=None, *, stream_field_name: str | None = None, stream_block=None):
    registry: dict = {}
    if stream_block is None:
        stream_block = get_body_stream_block(page, stream_field_name=stream_field_name)
    block_types = {
        name: _compact_struct(block, registry)
        for name, block in stream_block.child_blocks.items()
    }
    _finalize_schema_registry(registry, block_types)
    return {
        "output": "object with analysis + blocks (preferred) or array of {type, value}",
        "types": registry,
        "blocks": block_types,
    }


def _finalize_schema_registry(registry: dict, block_types: dict) -> None:
    """Add legend entries for primitive field types used in this schema."""
    used = _collect_schema_field_types({"blocks": block_types})
    labels = {
        "localized": "object with text_en, text_fr, text_ar strings",
        "localized_html": "object with text_en, text_fr, text_ar HTML strings",
        "rich_text": "single HTML string (Wagtail RichTextField)",
        "image": "public image URL (https://…)",
        "lucide_icon": "icon library:name (e.g. lucide:Users, bootstrap:house)",
        "str": "plain string",
        "bool": "boolean",
        "any": "any JSON value",
    }
    for key in used:
        if key in labels:
            registry[key] = {"type": key, "label": labels[key]}


def build_section_catalog(sections: list[dict]) -> str:
    if not sections:
        return "Section catalog: (empty page — use append or replace)"

    lines = ["Section catalog (0-based index):"]
    for section in sections:
        lines.append(
            f"- #{section['index']}: {section.get('label', section['type'])} "
            f"[type={section['type']}]"
        )
    return "\n".join(lines)


def build_ai_generation_prompt(
    user_request: str,
    *,
    mode: str = "auto",
    current_body: list | None = None,
    sections: list[dict] | None = None,
    target_index: int | None = None,
    target_type: str | None = None,
    page=None,
    stream_field_name: str | None = None,
) -> str:
    user_request = user_request.strip()
    if not user_request:
        raise ValueError("User request is required.")

    bundle = build_prompt_bundle(page, stream_field_name=stream_field_name)
    schema = bundle["schema"]
    parts = [
        bundle["outputFormat"],
        bundle["contentRules"],
        bundle["nestedRules"],
        WORKFLOW_INSTRUCTIONS,
        bundle["blockGuide"],
        "Schema:",
        json.dumps(schema, separators=(",", ":")),
    ]
    if bundle["blockExamples"]:
        parts.insert(3, bundle["blockExamples"])

    if sections:
        parts.append(build_section_catalog(sections))

    if current_body:
        parts.append("Current page body:")
        parts.append(json.dumps(current_body, separators=(",", ":")))

    if mode == "auto":
        parts.append(
            "Mode: auto. Analyze the request and choose the best action yourself. "
            "Do not blindly follow a pre-selected section if the user intent points elsewhere."
        )
    else:
        if mode not in MODE_OVERRIDE_INSTRUCTIONS:
            raise ValueError(f"Unknown mode: {mode}")
        parts.append(MODE_OVERRIDE_INSTRUCTIONS[mode])
        if target_index is not None:
            section_label = f"section #{target_index}"
            if target_type:
                section_label += f" (type: {target_type})"
            parts.append(f"Selected {section_label}.")

    parts.append(f"User request: {user_request}")
    return "\n\n".join(parts)


def _compact_struct(block, registry):
    fields = {}
    for name, child in block.child_blocks.items():
        field_name = f"{name}?" if not getattr(child, "required", False) else name
        if name == "icon" or _is_lucide_icon_block(child):
            fields[field_name] = _with_label(child, "lucide_icon")
        else:
            fields[field_name] = _compact_field(child, registry)

    result = {"fields": fields}
    block_label = _struct_label(block)
    if block_label:
        result["blockLabel"] = block_label
    return result


def _compact_field(block, registry):
    return _with_label(block, _compact_type(block, registry))


def _with_label(block, type_value):
    label = _field_label(block)
    if not label:
        return type_value
    return {"type": type_value, "label": label}


def _field_label(block) -> str | None:
    label = str(getattr(block, "label", "") or "").strip()
    help_text = str(getattr(block, "help_text", "") or "").strip()

    if label and help_text and help_text not in label:
        return f"{label}. {help_text}"
    if label:
        return label
    if help_text:
        return help_text
    return None


def _struct_label(block) -> str | None:
    label = getattr(block.meta, "label", None) or getattr(block, "label", None)
    label = str(label or "").strip()
    return label or None


def _compact_type(block, registry):
    if _is_localized_char(block):
        return "localized"

    if _is_localized_html(block):
        return "localized_html"

    if isinstance(block, blocks.StructBlock):
        type_name = _type_name(block)
        if type_name not in registry:
            registry[type_name] = _compact_struct(block, registry)
        return type_name

    if isinstance(block, blocks.ListBlock):
        inner = _compact_type(block.child_block, registry)
        return _with_label(block, {"arrayOf": inner})

    if isinstance(block, blocks.StreamBlock):
        allowed = block.child_blocks.keys()
        return {
            "streamArrayOf": [
                {"type": block_type, "value": "object matching that block's fields"}
                for block_type in allowed
            ]
        }

    if isinstance(block, blocks.BooleanBlock):
        return "bool"

    if isinstance(block, blocks.ChoiceBlock):
        choices = [choice[0] for choice in block.field.choices if choice[0]]
        return "|".join(choices)

    if isinstance(block, blocks.RichTextBlock):
        return "rich_text"

    if _is_lucide_icon_block(block):
        return "lucide_icon"

    if isinstance(block, (blocks.CharBlock, blocks.TextBlock)):
        return "str"

    if isinstance(block, ImageChooserBlock):
        return "image"

    if isinstance(block, blocks.ChooserBlock):
        return "activity?"

    return "any"


def _type_name(block):
    name = block.__class__.__name__
    if name.endswith("Block"):
        name = name[:-5]
    return _camel_to_snake(name)


def _camel_to_snake(name):
    chars = []
    for index, char in enumerate(name):
        if char.isupper() and index > 0:
            chars.append("_")
        chars.append(char.lower())
    return "".join(chars)


def _is_lucide_icon_block(block) -> bool:
    if not isinstance(block, blocks.CharBlock):
        return False
    field = getattr(block, "field", None)
    widget = getattr(field, "widget", None) if field is not None else None
    if widget is None:
        return False
    attrs = getattr(widget, "attrs", None) or {}
    return attrs.get("data-icon-chooser") == "true"


def _is_localized_char(block):
    if not isinstance(block, blocks.StructBlock):
        return False
    if set(block.child_blocks) != {"text_en", "text_fr", "text_ar"}:
        return False
    return all(isinstance(child, blocks.CharBlock) for child in block.child_blocks.values())


def _is_localized_html(block):
    if not isinstance(block, blocks.StructBlock):
        return False
    if set(block.child_blocks) != {"text_en", "text_fr", "text_ar"}:
        return False
    return all(isinstance(child, blocks.RichTextBlock) for child in block.child_blocks.values())
