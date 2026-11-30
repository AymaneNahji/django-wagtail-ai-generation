# wagtail_ai_generation

Self-contained Wagtail app that adds a **floating AI assistant bubble** on page edit: copy a prompt (with live JSON schema from your `StreamField`), paste an external LLM response, or—with **`WAGTAIL_AI_GENERATION_LLM_ENABLED`** and your own hooks—**generate & apply** in one step.

All runtime code lives in this package:

| Path | Purpose |
|------|---------|
| `wagtail_hooks.py` | Bubble CSS/JS + `/cms/ai-generation/` endpoints |
| `static/.../ai_bubble.{css,js}` | Chat-style floating UI |
| `context.py` | Server context for prompts and current body |
| `panels.py` | Optional legacy `AiGenerationPanel` |
| `views.py` | GET context + POST parse/apply AI JSON |
| `ai_body.py` | Normalize values, images, icons; merge/replace logic |
| `ai_prompt.py` | Prompt text, schema builder, block examples |
| `ai_images.py` | Download placeholder URLs into Wagtail images |
| `stream_fields.py` | Discover StreamFields on the edited page |
| `conf.py` | Optional stream/page limits, block examples |
| `llm_integration.py` | `LLM_ENABLED` + hook validation and dispatch |
| `llm_defaults.py` | Optional reference callables (e.g. wire to a `llms` app) |
| `llm_response.py` | Parse OpenAI-style completion payloads |
| `templates/wagtail_ai_generation/panels/ai_generation.html` | Panel UI + client script |

Optional companion: **`wagtail_icon_chooser`** — icon fields using `IconChooserBlock` appear as `lucide_icon` in the generated schema.

## Requirements

- Django 4.2+, Wagtail 5+
- Pillow (image import)
- Page models with at least one `StreamField` (any attribute names)
- Staff users with permission to edit that page (standard Wagtail admin auth)

## Installation

1. Copy `wagtail_ai_generation/` into your project.

2. `INSTALLED_APPS`:

```python
INSTALLED_APPS = [
    # ...
    "wagtail_ai_generation",
    # optional, for Lucide icon pickers in blocks:
    # "wagtail_icon_chooser",
]
```

3. **No Django settings required.** The assistant uses **the page currently open in the editor** (its concrete model). Every `StreamField` on that model is available — not tied to names like `body` or `footer`. If there are several, editors pick one in the bubble; otherwise the only field is used automatically.

4. Wire StreamFields on your page — **no panel is required**. The bubble appears whenever the page has at least one StreamField and you can edit it.

Each body block gets two quick actions (same row as **Copy to pages**): **AI edit** and **AI replace** — they open the assistant with **Edit one section** or **Replace one section** and the target section pre-selected.

```python
from wagtail.admin.panels import FieldPanel

class GenericPage(Page):
    body = StreamField(MY_BLOCKS, blank=True)

    content_panels = Page.content_panels + [
        FieldPanel("body"),
    ]
```

Optional: add `AiGenerationPanel` to `content_panels` if you still want the inline panel UI.

5. Ensure `wagtail_hooks` is loaded (default when the app is in `INSTALLED_APPS`). Routes: `ai_generation` (POST) and `ai_generation_context` (GET) under the Wagtail admin prefix.

6. **Optional — in-app LLM:** set `WAGTAIL_AI_GENERATION_LLM_ENABLED = True` and every required hook in `WAGTAIL_AI_GENERATION_LLM_HOOKS` (see below). Django raises `ImproperlyConfigured` at startup if any are missing. Use `LLM_ENABLED = False` for copy/paste only.

7. No migrations are required **in this app**. Your page model migrations are unchanged unless you alter blocks.

8. After upgrading Wagtail, run **`python manage.py migrate`** (especially `wagtailsearch`). If search migrations are pending, saving a page from the AI assistant can fail with a cryptic PostgreSQL “transaction is aborted” message while updating the search index.

## Optional settings (advanced only)

Leave everything unset for normal use. These only restrict or tune behavior:

| Setting | Default | Description |
|---------|---------|-------------|
| `WAGTAIL_AI_GENERATION_PAGE_MODEL` | unset | Optional: allow AI only on one page class |
| `WAGTAIL_AI_GENERATION_BODY_FIELD` | unset | Optional: preferred StreamField when several exist |
| `WAGTAIL_AI_GENERATION_STREAM_FIELDS` | unset | Optional: allowlist of StreamField attribute names |
| `WAGTAIL_AI_GENERATION_BLOCK_EXAMPLES` | built-in / project | Block type → example JSON for prompts |
| `WAGTAIL_AI_GENERATION_URL_NAME` | `ai_generation` | Admin URL name override |
| `WAGTAIL_AI_GENERATION_LLM_ENABLED` | `False` | Master switch for the in-app agent tab and `/ai-generation/run/` |
| `WAGTAIL_AI_GENERATION_LLM_HOOKS` | unset | Required when enabled — import paths to your callables |

### Custom block examples

Only needed when you want richer samples than the built-in **minimal shape examples** (one example per block type on the page). Match your block field shapes:

```python
# Plain Wagtail text + rich text
WAGTAIL_AI_GENERATION_BLOCK_EXAMPLES = {
    "title_description": {
        "type": "title_description",
        "value": {"title": "Welcome", "description": "<p>Intro text.</p>"},
    },
}
# Localized structs (if your blocks use text_en / text_fr / text_ar)
# WAGTAIL_AI_GENERATION_BLOCK_EXAMPLES = {"my_hero": {"type": "my_hero", "value": {...}}}
```

### LLM integration hooks

Copy/paste needs **no** LLM settings. For the in-app agent:

1. Set **`WAGTAIL_AI_GENERATION_LLM_ENABLED = True`**.
2. Set **every required** key in **`WAGTAIL_AI_GENERATION_LLM_HOOKS`** (import path string or callable).
3. On startup, Django validates hooks and raises **`ImproperlyConfigured`** with a short explanation for each missing or unloadable hook (see `llm_integration.REQUIRED_LLM_HOOK_DOCS`).

**Required hooks**

| Hook | Purpose |
|------|---------|
| `agent_context` | `(user) -> {"connections": [...], "modelsByProvider": {...}}` for the bubble |
| `get_connection` | `(user, connection_id=None) -> connection` with credentials for that staff user |
| `run_completion` | `(connection, prompt, llm_model_id=None) -> str` — assistant text (JSON in a fenced block) |
| `connection_not_found_exception` | Dotted import path, e.g. `myapp.ai.NoConnection` or `pkg.models.Foo.DoesNotExist` |
| `admin_url_names` | `list`, `create`, `api`, `setCurrentModel` → Wagtail URL **names** for connection admin |

**Optional:** `connection_summary(connection) -> dict` for the JSON after generate-and-apply (`id`, `label`, `currentModelId`, `model`).

There are **no auto-defaults** from any Django app label; you must list hooks explicitly.

**Example — project with a connections app (e.g. Casavalley `llms`):**

```python
WAGTAIL_AI_GENERATION_LLM_ENABLED = True
WAGTAIL_AI_GENERATION_LLM_HOOKS = {
    "agent_context": "llms.connections_payload.llms_agent_context_payload",
    "get_connection": "llms.services.get_connection",
    "run_completion": "wagtail_ai_generation.llm_defaults.run_litellm_completion",
    "connection_not_found_exception": "llms.models.LlmConnection.DoesNotExist",
    "connection_summary": "wagtail_ai_generation.llm_defaults.connection_summary",
    "admin_url_names": {
        "list": "llm_connections:list",
        "create": "llm_connections:create",
        "api": "llm_connections:api",
        "setCurrentModel": "llm_connections:set_current_model",
    },
}
```

Another project without `llms`:

```python
WAGTAIL_AI_GENERATION_LLM_ENABLED = True
WAGTAIL_AI_GENERATION_LLM_HOOKS = {
    "agent_context": "myproject.ai.agent_context",
    "get_connection": "myproject.ai.get_connection",
    "run_completion": "myproject.ai.run_wagtail_completion",
    "connection_not_found_exception": "myproject.ai.NoAiConnection",
    "admin_url_names": {"list": "...", "create": "...", "api": "...", "setCurrentModel": "..."},
}
```

Each `connections[]` entry should expose at least `id`, `label`, `providerId`, `currentModelId` (see `llms.connections_payload.list_connections_payload`).

### Schema-driven prompts

`build_prompt_bundle()` builds **content rules** only from field types present on the page (`str`, `rich_text`, `localized`, `localized_html`, `image`, `lucide_icon`, …). Wagtail `RichTextBlock` is `rich_text` (single HTML string). Legacy `CONTENT_RULES` in `ai_prompt.py` is not copied into the prompt unless you fork the bundle builder.

## Editor workflow

1. Save the page at least once (panel needs a `page_id`).
2. Choose **Apply mode** (auto / append / edit / replace section / replace).
3. Describe the change → **Copy prompt** → run in your preferred AI tool (with browsing if copying from a live site).
4. **Paste AI response** — clipboard JSON is POSTed to the admin endpoint; the page reloads with updated draft blocks.

Output shape (preferred):

```json
{
  "analysis": {
    "action": "append",
    "target_index": null,
    "summary": "..."
  },
  "blocks": [{"type": "...", "value": {}}]
}
```

Legacy plain arrays of blocks are still accepted.

## Image and icon fields

- **Images**: public `http(s)` URLs (e.g. placehold.co) are imported into the Wagtail image library on apply.
- **Icons**: use PascalCase Lucide names; fields built with `IconChooserBlock` are typed as `lucide_icon` in the schema.

## Security notes

- Endpoint is **POST-only**, staff-authenticated (Wagtail admin session + CSRF).
- Image import fetches remote URLs server-side — restrict trusted networks or harden `ai_images.py` if needed.
- Review AI output before publish; the panel updates draft stream data only until you save/publish.

## Translations

UI labels for the floating bubble (and optional panel) are in `locale/{en,fr,ar}/LC_MESSAGES/django.po`. Strings are wrapped with Django `gettext` in `wagtail_hooks.py`, `views.py`, and the panel template.

After editing `.po` files, compile catalogs:

```bash
python manage.py compilemessages -l en -l fr -l ar
```

Wagtail admin language follows the staff user’s locale (`en`, `fr`, or `ar`). Arabic uses RTL: the bubble moves to the bottom-left when `dir="rtl"`.

## Tests

```bash
python manage.py test wagtail_ai_generation
```

## Related apps

- **`wagtail_icon_chooser`** — Lucide icon picker; schema marks those fields as `lucide_icon`.
- **`wagtail_blocks_exchange`** — copy a stream block from one page to others in the admin.