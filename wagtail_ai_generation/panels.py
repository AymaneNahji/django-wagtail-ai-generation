from django.urls import reverse
from wagtail.admin.panels import Panel

from .ai_body import get_body_sections_for_panel, get_page_body_blocks, serialize_body_for_ai
from .ai_prompt import build_prompt_bundle
from .conf import is_ai_page_instance


class AiGenerationPanel(Panel):
    """Panel for AI-assisted StreamField body generation."""

    def __init__(self, *args, stream_field_name: str | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        self.stream_field_name = stream_field_name

    class BoundPanel(Panel.BoundPanel):
        template_name = "wagtail_ai_generation/panels/ai_generation.html"

        def get_context_data(self, parent_context=None):
            context = super().get_context_data(parent_context)
            instance = self.instance
            stream_field_name = getattr(self.panel, "stream_field_name", None)
            context["page_id"] = instance.pk if instance and instance.pk else None

            if instance and instance.pk and is_ai_page_instance(instance):
                prompt = build_prompt_bundle(instance, stream_field_name=stream_field_name)
                context["ai_generation_url"] = reverse("ai_generation")
                context["ai_generation_output_format"] = prompt["outputFormat"]
                context["ai_generation_content_rules"] = prompt["contentRules"]
                context["ai_generation_nested_rules"] = prompt["nestedRules"]
                context["ai_generation_block_examples"] = prompt["blockExamples"]
                context["ai_generation_workflow"] = prompt["workflow"]
                context["ai_generation_block_guide"] = prompt["blockGuide"]
                context["ai_generation_mode_instructions"] = prompt["modeInstructions"]
                context["ai_generation_schema"] = prompt["schema"]
                body_blocks = get_page_body_blocks(instance, stream_field_name=stream_field_name)
                context["current_body_sections"] = get_body_sections_for_panel(
                    instance,
                    stream_field_name=stream_field_name,
                )
                context["current_body_json"] = serialize_body_for_ai(
                    body_blocks,
                    page=instance,
                    stream_field_name=stream_field_name,
                )
            else:
                context["current_body_sections"] = []
                context["current_body_json"] = []

            return context
