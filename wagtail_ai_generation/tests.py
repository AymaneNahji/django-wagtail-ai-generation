import json

from django.test import SimpleTestCase, TestCase

from wagtail.images import get_image_model
from wagtail.images.tests.utils import get_test_image_file

from wagtail_ai_generation.ai_body import (
    _merge_body_blocks,
    parse_ai_response,
    prepare_body_blocks,
    resolve_apply_plan,
)
from wagtail_ai_generation.ai_images import resolve_image_id, resolve_image_id_from_path
from django.test import override_settings

from wagtail_ai_generation.llm_integration import (
    is_llms_integration_enabled,
    reset_llm_integration_validation_cache,
    validate_llm_integration_settings,
)
from wagtail_ai_generation.llm_response import extract_completion_text


class LlmBridgeTests(SimpleTestCase):
    def tearDown(self):
        reset_llm_integration_validation_cache()

    def test_extract_completion_text_from_dict(self):
        text = extract_completion_text(
            {"choices": [{"message": {"content": '```json\n{"blocks": []}\n```'}}]}
        )
        self.assertIn("blocks", text)

    @override_settings(WAGTAIL_AI_GENERATION_LLM_ENABLED=False)
    def test_llm_integration_off_by_default_setting(self):
        reset_llm_integration_validation_cache()
        self.assertFalse(is_llms_integration_enabled())

    @override_settings(
        WAGTAIL_AI_GENERATION_LLM_ENABLED=True,
        WAGTAIL_AI_GENERATION_LLM_HOOKS={},
    )
    def test_llm_enabled_without_hooks_raises(self):
        reset_llm_integration_validation_cache()
        from django.core.exceptions import ImproperlyConfigured

        with self.assertRaises(ImproperlyConfigured) as ctx:
            validate_llm_integration_settings()
        message = str(ctx.exception)
        self.assertIn("agent_context", message)
        self.assertIn("get_connection", message)
        self.assertIn("run_completion", message)


class AiBodyMergeTests(SimpleTestCase):
    def setUp(self):
        self.existing = [
            {"id": "a", "type": "text_image_section", "value": {"title": "Hero"}},
            {"id": "b", "type": "paginated_events", "value": {"section_id": "events"}},
        ]

    def test_replace_mode_uses_only_new_blocks(self):
        prepared = [{"id": "c", "type": "text_image_section", "value": {"title": "New"}}]
        result = _merge_body_blocks(self.existing, prepared, mode="replace", target_index=None)
        self.assertEqual(result, prepared)

    def test_append_mode_keeps_existing_blocks(self):
        prepared = [{"id": "c", "type": "text_image_section", "value": {"title": "Footer"}}]
        result = _merge_body_blocks(self.existing, prepared, mode="append", target_index=None)
        self.assertEqual(len(result), 3)
        self.assertEqual(result[0]["id"], "a")
        self.assertEqual(result[2]["type"], "text_image_section")

    def test_edit_mode_replaces_selected_block_and_preserves_id(self):
        prepared = [{"id": "new", "type": "text_image_section", "value": {"title": "Updated"}}]
        result = _merge_body_blocks(self.existing, prepared, mode="edit", target_index=0)
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0]["id"], "a")
        self.assertEqual(result[0]["value"]["title"], "Updated")
        self.assertEqual(result[1]["id"], "b")

    def test_edit_mode_patch_merges_partial_value(self):
        existing = [
            {
                "id": "a",
                "type": "text_image_section",
                "value": {
                    "title": {"text_en": "Old title", "text_fr": "Ancien", "text_ar": "قديم"},
                    "description": {"text_en": "Keep me"},
                },
            }
        ]
        prepared = [
            {
                "type": "text_image_section",
                "value": {
                    "title": {"text_en": "New title"},
                },
            }
        ]
        result = _merge_body_blocks(existing, prepared, mode="edit", target_index=0)
        self.assertEqual(result[0]["value"]["title"]["text_en"], "New title")
        self.assertEqual(result[0]["value"]["title"]["text_fr"], "Ancien")
        self.assertEqual(result[0]["value"]["description"]["text_en"], "Keep me")

    def test_edit_mode_list_field_replaces_whole_list(self):
        existing = [
            {
                "id": "a",
                "type": "text_image_section",
                "value": {
                    "title": "Hero",
                    "buttons": [{"url": "/old"}],
                },
            }
        ]
        prepared = [
            {
                "type": "text_image_section",
                "value": {"buttons": [{"url": "/new"}]},
            }
        ]
        result = _merge_body_blocks(existing, prepared, mode="edit", target_index=0)
        self.assertEqual(result[0]["value"]["title"], "Hero")
        self.assertEqual(result[0]["value"]["buttons"], [{"url": "/new"}])

    def test_replace_section_allows_type_change(self):
        prepared = [
            {
                "id": "new",
                "type": "badge_title_description_actions_side_segments_container",
                "value": {"title": "Club"},
            }
        ]
        result = _merge_body_blocks(self.existing, prepared, mode="replace_section", target_index=0)
        self.assertEqual(result[0]["id"], "a")
        self.assertEqual(
            result[0]["type"],
            "badge_title_description_actions_side_segments_container",
        )

    def test_edit_mode_rejects_type_change(self):
        prepared = [{"id": "new", "type": "paginated_products", "value": {}}]
        with self.assertRaisesMessage(ValueError, "Block type must remain"):
            _merge_body_blocks(self.existing, prepared, mode="edit", target_index=0)


class PrepareBodyBlocksTests(SimpleTestCase):
    def test_partial_localized_edit_keeps_only_provided_keys(self):
        from wagtail_custom.models import GenericPage

        stream_block = GenericPage._meta.get_field("body").stream_block
        prepared = prepare_body_blocks(
            [
                {
                    "type": "text_image_section",
                    "value": {
                        "title": {"text_en": "hi aymane"},
                        "description": {"text_en": "hi aymane"},
                    },
                }
            ],
            merge_defaults=False,
            stream_block=stream_block,
        )
        title = prepared[0]["value"]["title"]
        self.assertEqual(title, {"text_en": "hi aymane"})
        self.assertNotIn("text_fr", title)
        self.assertNotIn("text_ar", title)

    def test_edit_prepare_then_merge_preserves_fr_ar(self):
        existing = [
            {
                "id": "a",
                "type": "text_image_section",
                "value": {
                    "title": {
                        "text_en": "Old",
                        "text_fr": "Ancien",
                        "text_ar": "قديم",
                    },
                    "description": {
                        "text_en": "<p>Old desc</p>",
                        "text_fr": "<p>Ancienne</p>",
                        "text_ar": "<p>قديم</p>",
                    },
                    "image": 1,
                },
            }
        ]
        ai_response = {
            "analysis": {"action": "edit", "target_index": 0},
            "blocks": [
                {
                    "type": "text_image_section",
                    "value": {
                        "title": {"text_en": "hi aymane"},
                        "description": {"text_en": "hi aymane"},
                    },
                }
            ],
        }
        from wagtail_custom.models import GenericPage

        stream_block = GenericPage._meta.get_field("body").stream_block
        prepared = prepare_body_blocks(
            ai_response["blocks"],
            merge_defaults=False,
            stream_block=stream_block,
        )
        merged = _merge_body_blocks(existing, prepared, mode="edit", target_index=0)
        self.assertEqual(merged[0]["value"]["title"]["text_en"], "hi aymane")
        self.assertEqual(merged[0]["value"]["title"]["text_fr"], "Ancien")
        self.assertEqual(merged[0]["value"]["description"]["text_fr"], "<p>Ancienne</p>")
        self.assertEqual(merged[0]["value"]["image"], 1)

    def test_create_merge_applies_defaults_before_validate(self):
        from wagtail_ai_generation.ai_body import _block_default_value, _deep_merge_block_values
        from wagtail_ai_generation.conf import get_body_stream_block

        from wagtail_custom.models import GenericPage

        block_def = GenericPage._meta.get_field("body").stream_block.child_blocks[
            "text_image_section"
        ]
        merged = _deep_merge_block_values(
            _block_default_value(block_def),
            {
                "title": {"text_en": "Hello", "text_fr": "Bonjour", "text_ar": "مرحبا"},
            },
        )
        self.assertIn("description", merged)
        self.assertIn("title", merged)

    def test_validate_required_missing_description(self):
        from wagtail_ai_generation.ai_body import validate_block_value

        from wagtail_custom.models import GenericPage

        block_def = GenericPage._meta.get_field("body").stream_block.child_blocks[
            "text_image_section"
        ]
        with self.assertRaises(ValueError) as ctx:
            validate_block_value(
                {
                    "title": {"text_en": "Only title", "text_fr": "T", "text_ar": "T"},
                },
                block_def,
            )
        self.assertIn("required", str(ctx.exception).lower())


class ValidateListBlockItemWrapperTests(SimpleTestCase):
    def test_validate_list_block_unwraps_wagtail_item_wrapper(self):
        from wagtail import blocks

        from wagtail_ai_generation.ai_body import prepare_body_blocks, validate_block_value

        class ButtonBlock(blocks.StructBlock):
            label = blocks.CharBlock(required=True)
            url = blocks.CharBlock(required=True)

        class HeroBlock(blocks.StructBlock):
            buttons = blocks.ListBlock(ButtonBlock(), required=False, default=[])

        hero_def = HeroBlock()
        wrapped_buttons = [
            {
                "id": "btn-1",
                "type": "item",
                "value": {"label": "Services", "url": "/services"},
            }
        ]
        validate_block_value({"buttons": wrapped_buttons}, hero_def)

        stream_block = blocks.StreamBlock([("hero", HeroBlock())])
        prepared = prepare_body_blocks(
            [
                {
                    "type": "hero",
                    "value": {
                        "buttons": [{"label": "Services", "url": "/services"}]
                    },
                }
            ],
            merge_defaults=True,
            stream_block=stream_block,
        )
        self.assertEqual(prepared[0]["value"]["buttons"][0]["value"]["url"], "/services")


class ParseAiResponseTests(SimpleTestCase):
    def test_parses_analysis_object(self):
        payload = {
            "analysis": {
                "action": "replace_section",
                "target_index": 0,
                "summary": "Club hero needs a badge block.",
            },
            "blocks": [{"type": "text_image_section", "value": {}}],
        }
        parsed = parse_ai_response(json.dumps(payload))
        self.assertEqual(parsed.action, "replace_section")
        self.assertEqual(parsed.target_index, 0)
        self.assertEqual(parsed.summary, "Club hero needs a badge block.")
        self.assertEqual(len(parsed.blocks), 1)

    def test_parses_legacy_array(self):
        parsed = parse_ai_response('[{"type":"text_image_section","value":{}}]')
        self.assertIsNone(parsed.action)
        self.assertEqual(len(parsed.blocks), 1)


class ResolveApplyPlanTests(SimpleTestCase):
    def test_auto_mode_uses_ai_analysis(self):
        parsed = parse_ai_response(
            json.dumps(
                {
                    "analysis": {"action": "append", "target_index": None},
                    "blocks": [],
                }
            )
        )
        mode, target_index = resolve_apply_plan(
            ui_mode="auto",
            ui_target_index=None,
            parsed=parsed,
            existing_block_count=3,
        )
        self.assertEqual(mode, "append")
        self.assertIsNone(target_index)

    def test_manual_mode_overrides_ai_analysis(self):
        parsed = parse_ai_response(
            json.dumps(
                {
                    "analysis": {"action": "append", "target_index": None},
                    "blocks": [],
                }
            )
        )
        mode, target_index = resolve_apply_plan(
            ui_mode="edit",
            ui_target_index=1,
            parsed=parsed,
            existing_block_count=3,
        )
        self.assertEqual(mode, "edit")
        self.assertEqual(target_index, 1)


class ResolveImageIdTests(TestCase):
    def setUp(self):
        image_model = get_image_model()
        self.image = image_model(title="Office")
        self.image.file.save("IMAGE_BUREAU_11.png", get_test_image_file())
        self.image.save()
        self.cache: dict[str, int] = {}

    def test_resolves_media_url_to_existing_image_id(self):
        image_id = resolve_image_id(self.image.file.url, self.cache)
        self.assertEqual(image_id, self.image.id)

    def test_resolves_relative_media_path_to_existing_image_id(self):
        image_id = resolve_image_id_from_path(
            f"/media/{self.image.file.name}",
            self.cache,
        )
        self.assertEqual(image_id, self.image.id)
