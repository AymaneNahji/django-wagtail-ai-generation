from __future__ import annotations

import json
import re
import uuid
from copy import deepcopy
from dataclasses import dataclass
from typing import Any, Literal

from wagtail import blocks
from wagtail.images import get_image_model
from wagtail.images.blocks import ImageChooserBlock

from .ai_images import resolve_image_id
from .ai_prompt import _is_lucide_icon_block
from .conf import get_body_stream_block
from .stream_fields import resolve_stream_field_name

LANG_KEY_MAP = {
    "en": "text_en",
    "fr": "text_fr",
    "ar": "text_ar",
}

ApplyMode = Literal["replace", "append", "edit", "replace_section"]
APPLY_MODES: tuple[ApplyMode, ...] = ("replace", "append", "edit", "replace_section")
UI_MODES: tuple[str, ...] = ("auto", *APPLY_MODES)


@dataclass
class ParsedAiResponse:
    blocks: list[dict[str, Any]]
    action: ApplyMode | None = None
    target_index: int | None = None
    summary: str | None = None


def _stream_block_for_page(page, stream_field_name: str | None = None):
    field_name = resolve_stream_field_name(page, stream_field_name)
    return get_body_stream_block(page, stream_field_name=field_name), field_name


def parse_ai_response(content: str) -> ParsedAiResponse:
    content = content.strip()
    if not content:
        raise ValueError("AI response is empty.")

    fenced_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", content, re.IGNORECASE)
    if fenced_match:
        content = fenced_match.group(1).strip()

    parsed = json.loads(content)
    action = None
    target_index = None
    summary = None
    blocks_data: list[dict[str, Any]] | None = None

    if isinstance(parsed, dict):
        analysis = parsed.get("analysis")
        if isinstance(analysis, dict):
            action = _normalize_action(analysis.get("action"))
            target_index = _normalize_target_index(analysis.get("target_index"))
            summary = analysis.get("summary") or analysis.get("reasoning")

        blocks_data = parsed.get("blocks")
        if blocks_data is None and "body" in parsed:
            blocks_data = parsed["body"]
    elif isinstance(parsed, list):
        blocks_data = parsed

    if not isinstance(blocks_data, list):
        raise ValueError(
            "AI response must be a JSON array of blocks, or an object with "
            '{"analysis": {...}, "blocks": [...]}.'
        )

    return ParsedAiResponse(
        blocks=blocks_data,
        action=action,
        target_index=target_index,
        summary=summary,
    )


def resolve_apply_plan(
    *,
    ui_mode: str,
    ui_target_index: int | None,
    parsed: ParsedAiResponse,
    existing_block_count: int,
) -> tuple[ApplyMode, int | None]:
    if ui_mode != "auto":
        mode = ui_mode  # type: ignore[assignment]
        target_index = ui_target_index
        if mode not in APPLY_MODES:
            raise ValueError(f"Unknown mode: {mode}")
        if mode in {"edit", "replace_section"} and target_index is None:
            raise ValueError("Section index is required for this mode.")
        return mode, target_index

    mode = parsed.action
    target_index = parsed.target_index

    if mode is None:
        mode = "append" if existing_block_count else "replace"
    if mode not in APPLY_MODES:
        raise ValueError(f"Unsupported analysis action: {mode}")

    if mode in {"edit", "replace_section"}:
        if target_index is None:
            raise ValueError(
                "AI analysis must include target_index for edit/replace_section actions."
            )
        if target_index < 0 or target_index >= existing_block_count:
            raise ValueError(f"AI target_index {target_index} is out of range.")

    return mode, target_index


def _normalize_action(value: Any) -> ApplyMode | None:
    if not isinstance(value, str):
        return None
    value = value.strip().lower()
    if value in APPLY_MODES:
        return value  # type: ignore[return-value]
    return None


def _normalize_target_index(value: Any) -> int | None:
    if value in (None, ""):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _deep_merge_block_values(existing: Any, patch: Any) -> Any:
    """
    PATCH-merge for block values (edit, create/append, replace_section).

    Omitted keys are kept. Provided objects/lists are merged recursively; a provided
    list replaces the whole list at that key. Scalars in the patch overwrite.
    """
    if patch is None:
        return deepcopy(existing) if isinstance(existing, (dict, list)) else existing
    if isinstance(patch, dict):
        if not isinstance(existing, dict):
            return deepcopy(patch)
        if _is_localized_dict(existing) or _is_localized_dict(patch):
            merged = deepcopy(existing)
            for key, item in patch.items():
                if item is None:
                    continue
                if isinstance(item, str) and not item.strip():
                    continue
                merged[key] = item
            return merged
        merged = deepcopy(existing)
        for key, item in patch.items():
            if key in merged:
                merged[key] = _deep_merge_block_values(merged[key], item)
            else:
                merged[key] = deepcopy(item)
        return merged
    if isinstance(patch, list):
        return deepcopy(patch)
    return deepcopy(patch)


def _block_default_value(block_def: blocks.Block) -> Any:
    default = block_def.get_default()
    if default is not None:
        return deepcopy(default)

    if isinstance(block_def, blocks.StructBlock):
        return {name: _block_default_value(child) for name, child in block_def.child_blocks.items()}

    if isinstance(block_def, blocks.ListBlock):
        return []

    if isinstance(block_def, blocks.BooleanBlock):
        return False

    if isinstance(block_def, (blocks.CharBlock, blocks.TextBlock, blocks.RichTextBlock)):
        return ""

    if isinstance(block_def, ImageChooserBlock):
        return None

    return None


def _is_field_empty(value: Any, block_def: blocks.Block) -> bool:
    if value is None:
        return True
    if isinstance(block_def, blocks.BooleanBlock):
        return False
    if isinstance(block_def, (blocks.CharBlock, blocks.TextBlock, blocks.RichTextBlock)):
        return not str(value).strip()
    if isinstance(block_def, blocks.ListBlock):
        return not isinstance(value, list) or len(value) == 0
    if isinstance(block_def, ImageChooserBlock):
        return value in (None, 0, "")
    if isinstance(block_def, blocks.StructBlock):
        if not isinstance(value, dict):
            return True
        if _is_localized_dict(value):
            return not any(str(value.get(key, "")).strip() for key in LANG_KEY_MAP.values())
        if getattr(block_def, "required", False):
            return all(
                _is_field_empty(value.get(name), child)
                for name, child in block_def.child_blocks.items()
                if getattr(child, "required", False)
            )
        return not value
    return value == "" or value == {}


def _validate_list_item(
    item: Any,
    child_block: blocks.Block,
    *,
    path: str,
) -> None:
    """Validate a ListBlock entry after prepare_body_blocks (Wagtail item wrapper)."""
    if isinstance(item, dict) and item.get("type") == "item" and "value" in item:
        validate_block_value(item["value"], child_block, path=path)
        return
    validate_block_value(item, child_block, path=path)


def validate_block_value(value: Any, block_def: blocks.Block, *, path: str = "value") -> None:
    if isinstance(block_def, blocks.StructBlock):
        if not isinstance(value, dict):
            raise ValueError(f"{path} must be an object.")

        for name, child in block_def.child_blocks.items():
            child_path = f"{path}.{name}"
            child_value = value.get(name)
            if getattr(child, "required", False) and _is_field_empty(child_value, child):
                raise ValueError(f"Missing required field: {child_path}.")

            if child_value is None:
                continue

            if isinstance(child, blocks.StructBlock):
                validate_block_value(child_value, child, path=child_path)
            elif isinstance(child, blocks.ListBlock) and isinstance(child_value, list):
                for index, item in enumerate(child_value):
                    _validate_list_item(
                        item,
                        child.child_block,
                        path=f"{child_path}[{index}]",
                    )
        return

    if isinstance(block_def, blocks.ListBlock) and getattr(block_def, "required", False):
        if not isinstance(value, list) or not value:
            raise ValueError(f"{path} requires at least one item.")


def prepare_body_blocks(
    ai_blocks: list[dict[str, Any]],
    *,
    merge_defaults: bool = False,
    page=None,
    stream_field_name: str | None = None,
    stream_block=None,
) -> list[dict[str, Any]]:
    if stream_block is None:
        if page is None:
            raise ValueError("page or stream_block is required for prepare_body_blocks")
        stream_block, _ = _stream_block_for_page(page, stream_field_name)
    image_cache: dict[str, int] = {}
    prepared = []

    for block in ai_blocks:
        block_type = block.get("type")
        if block_type not in stream_block.child_blocks:
            raise ValueError(f"Unknown block type: {block_type}")

        child_def = stream_block.child_blocks[block_type]
        raw_value = block.get("value", {})
        if merge_defaults:
            raw_value = _deep_merge_block_values(_block_default_value(child_def), raw_value)

        normalized = _normalize_value(
            raw_value,
            child_def,
            image_cache,
            partial=not merge_defaults,
        )
        if merge_defaults:
            validate_block_value(normalized, child_def, path=f"blocks[{block_type}]")

        prepared.append(
            {
                "id": block.get("id") or str(uuid.uuid4()),
                "type": block_type,
                "value": normalized,
            }
        )

    return prepared


def get_page_body_blocks(page, *, stream_field_name: str | None = None) -> list[dict[str, Any]]:
    page = page.specific
    latest_revision = page.get_latest_revision()
    if latest_revision:
        page = latest_revision.as_object()

    field_name = resolve_stream_field_name(page, stream_field_name)
    body = getattr(page, field_name)
    stream_data = getattr(body, "stream_data", None)
    if stream_data is not None:
        return list(stream_data)

    raw_data = getattr(body, "raw_data", None)
    if raw_data is not None:
        return list(raw_data)

    return []


def get_body_sections_for_panel(page, *, stream_field_name: str | None = None) -> list[dict[str, Any]]:
    stream_block, field_name = _stream_block_for_page(page, stream_field_name)
    sections = []

    for index, block in enumerate(get_page_body_blocks(page, stream_field_name=field_name)):
        block_type = block.get("type")
        child_block = stream_block.child_blocks.get(block_type)
        if child_block is None:
            continue

        label = getattr(child_block.meta, "label", None) or getattr(child_block, "label", None)
        sections.append(
            {
                "index": index,
                "type": block_type,
                "label": str(label or block_type),
            }
        )

    return sections


def serialize_body_for_ai(
    blocks: list[dict[str, Any]],
    *,
    page=None,
    stream_field_name: str | None = None,
    stream_block=None,
) -> list[dict[str, Any]]:
    if stream_block is None:
        if page is None:
            raise ValueError("page or stream_block is required for serialize_body_for_ai")
        stream_block, _ = _stream_block_for_page(page, stream_field_name)

    serialized = []
    for block in blocks:
        block_type = block.get("type")
        child_block = stream_block.child_blocks.get(block_type)
        if child_block is None:
            continue

        serialized.append(
            {
                "id": block.get("id"),
                "type": block_type,
                "value": _serialize_value_for_ai(block.get("value", {}), child_block),
            }
        )

    return serialized


def apply_body_to_page(
    page,
    ai_blocks: list[dict[str, Any]],
    *,
    mode: ApplyMode = "append",
    target_index: int | None = None,
    user=None,
    stream_field_name: str | None = None,
) -> list[dict[str, Any]]:
    if mode not in APPLY_MODES:
        raise ValueError(f"Unknown apply mode: {mode}")

    page = page.specific
    latest_revision = page.get_latest_revision()
    if latest_revision:
        page = latest_revision.as_object()

    field_name = resolve_stream_field_name(page, stream_field_name)
    existing_blocks = get_page_body_blocks(page, stream_field_name=field_name)
    merge_defaults = mode in ("append", "replace", "replace_section")
    prepared_blocks = prepare_body_blocks(
        ai_blocks,
        merge_defaults=merge_defaults,
        page=page,
        stream_field_name=field_name,
    )
    merged_blocks = _merge_body_blocks(
        existing_blocks,
        prepared_blocks,
        mode=mode,
        target_index=target_index,
    )

    from django.db import transaction

    stream_block = getattr(page, field_name).stream_block
    with transaction.atomic():
        stream_value = stream_block.to_python(merged_blocks)
        setattr(page, field_name, stream_value)
        page.save_revision(user=user)
    return merged_blocks


def _merge_body_blocks(
    existing_blocks: list[dict[str, Any]],
    prepared_blocks: list[dict[str, Any]],
    *,
    mode: ApplyMode,
    target_index: int | None,
) -> list[dict[str, Any]]:
    if mode == "replace":
        return prepared_blocks

    if mode == "append":
        if not prepared_blocks:
            raise ValueError("AI response must include at least one block to append.")
        return [*existing_blocks, *prepared_blocks]

    if mode == "replace_section":
        if target_index is None:
            raise ValueError("Section index is required for replace_section mode.")
        if not prepared_blocks:
            raise ValueError("AI response must include the replacement block.")
        if len(prepared_blocks) != 1:
            raise ValueError("replace_section mode expects exactly one block in the AI response.")
        if target_index < 0 or target_index >= len(existing_blocks):
            raise ValueError(f"Section index {target_index} is out of range.")

        existing_block = existing_blocks[target_index]
        replacement_block = prepared_blocks[0]
        replacement_block["id"] = existing_block.get("id") or replacement_block.get("id")

        merged_blocks = list(existing_blocks)
        merged_blocks[target_index] = replacement_block
        return merged_blocks

    if target_index is None:
        raise ValueError("Section index is required for edit mode.")

    if not prepared_blocks:
        raise ValueError("AI response must include the updated block.")

    if len(prepared_blocks) != 1:
        raise ValueError("Edit mode expects exactly one block in the AI response.")

    if target_index < 0 or target_index >= len(existing_blocks):
        raise ValueError(f"Section index {target_index} is out of range.")

    existing_block = existing_blocks[target_index]
    updated_block = prepared_blocks[0]

    if updated_block["type"] != existing_block.get("type"):
        raise ValueError(
            f"Block type must remain '{existing_block.get('type')}', "
            f"got '{updated_block['type']}'."
        )

    updated_block["id"] = existing_block.get("id") or updated_block.get("id")
    updated_block["value"] = _deep_merge_block_values(
        existing_block.get("value", {}),
        updated_block.get("value", {}),
    )

    merged_blocks = list(existing_blocks)
    merged_blocks[target_index] = updated_block
    return merged_blocks


def _normalize_value(
    value: Any,
    block_def: blocks.Block,
    image_cache: dict[str, int],
    *,
    partial: bool = False,
) -> Any:
    if isinstance(block_def, blocks.StreamBlock):
        return _normalize_stream_value(value, block_def, image_cache, partial=partial)

    if isinstance(block_def, blocks.StructBlock):
        if not isinstance(value, dict):
            raise ValueError(f"Expected object value for struct block {block_def.name}.")
        if _is_localized_dict(value):
            return _normalize_localized_dict(value, partial=partial)

        normalized = {}
        for key, item_value in value.items():
            child_block = block_def.child_blocks.get(key)
            if child_block is None:
                normalized[key] = _normalize_localized_value(item_value, partial=partial)
                continue
            if isinstance(item_value, str) and _is_lucide_icon_block(child_block):
                normalized[key] = normalize_lucide_icon_name(item_value)
                continue
            normalized[key] = _normalize_value(
                item_value, child_block, image_cache, partial=partial
            )
        return normalized

    if isinstance(block_def, blocks.ListBlock):
        if not isinstance(value, list):
            return []
        return [
            _normalize_list_item(item, block_def.child_block, image_cache, partial=partial)
            for item in value
        ]

    if isinstance(block_def, ImageChooserBlock):
        return resolve_image_id(value, image_cache)

    if isinstance(block_def, blocks.ChooserBlock):
        if value in (0, None, ""):
            return None
        return value

    if isinstance(block_def, (blocks.CharBlock, blocks.TextBlock, blocks.RichTextBlock)):
        if isinstance(value, dict) and _is_localized_dict(value):
            for key in LANG_KEY_MAP.values():
                if str(value.get(key, "")).strip():
                    return str(value[key])
            return ""
        if isinstance(value, dict):
            raise ValueError(
                f"Expected a string for {getattr(block_def, 'name', type(block_def).__name__)}, "
                "not an object."
            )
        return "" if value is None else value

    if isinstance(value, (dict, list)):
        return _normalize_localized_value(value, partial=partial)
    return value


def _normalize_stream_value(
    value: Any,
    block_def: blocks.StreamBlock,
    image_cache: dict[str, int],
    *,
    partial: bool = False,
) -> list[dict[str, Any]]:
    if isinstance(value, list):
        return [
            {
                "id": item.get("id") or str(uuid.uuid4()),
                "type": item["type"],
                "value": _normalize_value(
                    item.get("value", {}),
                    block_def.child_blocks[item["type"]],
                    image_cache,
                    partial=partial,
                ),
            }
            for item in value
            if isinstance(item, dict) and item.get("type") in block_def.child_blocks
        ]

    if isinstance(value, dict):
        if value.get("type") in block_def.child_blocks:
            block_type = value["type"]
            return [
                {
                    "id": value.get("id") or str(uuid.uuid4()),
                    "type": block_type,
                    "value": _normalize_value(
                        value.get("value", {}),
                        block_def.child_blocks[block_type],
                        image_cache,
                        partial=partial,
                    ),
                }
            ]

        stream_items = []
        for block_type, item_value in value.items():
            if block_type not in block_def.child_blocks:
                continue
            stream_items.append(
                {
                    "id": str(uuid.uuid4()),
                    "type": block_type,
                    "value": _normalize_value(
                        item_value,
                        block_def.child_blocks[block_type],
                        image_cache,
                        partial=partial,
                    ),
                }
            )
        if stream_items:
            return stream_items

    raise ValueError(
        "Stream block value must be an array like "
        '[{"type":"block_name","value":{...}}] or an object keyed by block type.'
    )


def _normalize_list_item(
    item: Any,
    child_block: blocks.Block,
    image_cache: dict[str, int],
    *,
    partial: bool = False,
) -> dict[str, Any]:
    if isinstance(item, dict) and item.get("type") == "item" and "value" in item:
        return {
            "id": item.get("id") or str(uuid.uuid4()),
            "type": "item",
            "value": _normalize_value(item["value"], child_block, image_cache, partial=partial),
        }
    return {
        "id": str(uuid.uuid4()),
        "type": "item",
        "value": _normalize_value(item, child_block, image_cache, partial=partial),
    }


def _normalize_localized_value(value: Any, *, partial: bool = False) -> Any:
    if isinstance(value, dict):
        if _is_localized_dict(value):
            return _normalize_localized_dict(value, partial=partial)
        return {
            key: _normalize_localized_value(item, partial=partial) for key, item in value.items()
        }
    if isinstance(value, list):
        return [_normalize_localized_value(item, partial=partial) for item in value]
    return value


def _is_localized_dict(value: dict[str, Any]) -> bool:
    keys = set(value.keys())
    return bool(keys) and keys <= set(LANG_KEY_MAP.keys())


def _normalize_localized_dict(
    value: dict[str, Any],
    *,
    partial: bool = False,
) -> dict[str, str]:
    if partial:
        localized: dict[str, str] = {}
        if "text_en" in value:
            localized["text_en"] = value["text_en"]
        elif "en" in value:
            localized["text_en"] = value["en"]
        if "text_fr" in value:
            localized["text_fr"] = value["text_fr"]
        elif "fr" in value:
            localized["text_fr"] = value["fr"]
        if "text_ar" in value:
            localized["text_ar"] = value["text_ar"]
        elif "ar" in value:
            localized["text_ar"] = value["ar"]
        return localized

    return {
        "text_en": value.get("en", value.get("text_en", "")),
        "text_fr": value.get("fr", value.get("text_fr", "")),
        "text_ar": value.get("ar", value.get("text_ar", "")),
    }


def _to_pascal_case_icon(value: str) -> str:
    if re.match(r"^[A-Z][a-zA-Z0-9]*$", value):
        return value
    parts = re.split(r"[-_\s]+", value)
    normalized = []
    for part in parts:
        if not part:
            continue
        if part.isdigit():
            normalized.append(part)
        else:
            normalized.append(part[0].upper() + part[1:].lower())
    return "".join(normalized)


def normalize_lucide_icon_name(value: str) -> str:
    """Normalize icon chooser values (multi-library or legacy Lucide PascalCase)."""
    value = value.strip()
    if not value:
        return value

    if ":" in value:
        library, identifier = value.split(":", 1)
        library = library.strip().lower()
        identifier = identifier.strip()
        if not library or not identifier:
            return value
        if library == "lucide":
            return f"lucide:{_to_pascal_case_icon(identifier)}"
        if library == "fontawesome":
            return f"fontawesome:{identifier.lower().replace('_', '-')}"
        return f"{library}:{identifier.lower().replace('_', '-')}"

    return _to_pascal_case_icon(value)


def _serialize_value_for_ai(value: Any, block_def: blocks.Block) -> Any:
    if isinstance(block_def, blocks.StreamBlock):
        if not isinstance(value, list):
            return []
        return [
            {
                "type": item.get("type"),
                "value": _serialize_value_for_ai(
                    item.get("value", {}),
                    block_def.child_blocks[item["type"]],
                ),
            }
            for item in value
            if isinstance(item, dict) and item.get("type") in block_def.child_blocks
        ]

    if isinstance(block_def, blocks.StructBlock):
        if not isinstance(value, dict):
            return value
        if _is_localized_dict(value):
            return value
        return {
            key: _serialize_value_for_ai(item_value, block_def.child_blocks[key])
            if key in block_def.child_blocks
            else item_value
            for key, item_value in value.items()
        }

    if isinstance(block_def, blocks.ListBlock):
        if not isinstance(value, list):
            return []
        return [_serialize_list_item_for_ai(item, block_def.child_block) for item in value]

    if isinstance(block_def, ImageChooserBlock):
        return _serialize_image_value(value)

    return value


def _serialize_list_item_for_ai(item: Any, child_block: blocks.Block) -> Any:
    if isinstance(item, dict) and item.get("type") == "item" and "value" in item:
        return _serialize_value_for_ai(item["value"], child_block)
    if isinstance(item, dict) and "value" in item:
        return _serialize_value_for_ai(item["value"], child_block)
    return _serialize_value_for_ai(item, child_block)


def _serialize_image_value(value: Any) -> Any:
    if isinstance(value, str) and value.startswith(("http://", "https://")):
        return value

    if value in (0, None, ""):
        return value

    if isinstance(value, int):
        image = get_image_model().objects.filter(pk=value).first()
        if image and image.file:
            return image.file.url

    return value
