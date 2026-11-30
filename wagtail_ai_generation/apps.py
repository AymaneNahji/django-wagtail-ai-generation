from django.apps import AppConfig


class WagtailAiGenerationConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "wagtail_ai_generation"
    verbose_name = "Wagtail AI generation"

    def ready(self) -> None:
        from .llm_integration import validate_llm_integration_settings

        validate_llm_integration_settings()
