"""Wagtail admin panel + API to apply AI-generated StreamField JSON to pages."""

__all__ = ["AiGenerationPanel"]


def __getattr__(name: str):
    if name == "AiGenerationPanel":
        from .panels import AiGenerationPanel

        return AiGenerationPanel
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")