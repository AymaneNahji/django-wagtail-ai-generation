# wagtail_ai_generation

Self-contained Wagtail app that adds a **floating AI assistant bubble** on page edit: copy a prompt (with live JSON schema from your `StreamField`), paste an external LLM response, or—when the optional **`llms`** app is installed—pick a connection and **generate & apply** in one step.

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
| `conf.py` | Optional limits, block examples, LLM app label |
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

6. **Optional — in-app LLM:** add the `llms` app to `INSTALLED_APPS` (or set `WAGTAIL_AI_GENERATION_LLMS_APP` to another installed app label). Editors manage **LLM connections** and use **Generate and apply** (`POST …/ai-generation/run/`). Set `WAGTAIL_AI_GENERATION_LLMS_APP = None` (or `""`) to hide the agent tab and keep copy/paste only.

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
| `WAGTAIL_AI_GENERATION_LLMS_APP` | `"llms"` | In-app LLM app label; `None` / `""` disables agent |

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