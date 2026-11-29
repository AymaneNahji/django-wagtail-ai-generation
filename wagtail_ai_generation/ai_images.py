import hashlib
import mimetypes
import re
from io import BytesIO
from pathlib import PurePosixPath
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.files.base import ContentFile
from PIL import Image as PILImage
from wagtail.images import get_image_model

AI_IMAGE_TITLE_PREFIX = "ai-import:"

CONTENT_TYPE_EXTENSIONS = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
    "image/svg+xml": ".svg",
}


def resolve_image_id(value, cache: dict[str, int]) -> int | None:
    if isinstance(value, str):
        if value.startswith(("http://", "https://")):
            normalized_url = normalize_image_url(value)
            if normalized_url in cache:
                return cache[normalized_url]
            image_id = get_or_import_image_from_url(normalized_url)
            cache[normalized_url] = image_id
            return image_id

        image_id = resolve_image_id_from_path(value, cache)
        if image_id is not None:
            return image_id

    if value in (0, None, ""):
        return fallback_image_id()

    if isinstance(value, int):
        image_model = get_image_model()
        if image_model.objects.filter(pk=value).exists():
            return value

    return value


def resolve_image_id_from_path(path: str, cache: dict[str, int]) -> int | None:
    normalized_path = path.strip()
    if not normalized_path:
        return None

    if normalized_path in cache:
        return cache[normalized_path]

    file_name = normalized_path
    media_url = settings.MEDIA_URL
    if file_name.startswith(media_url):
        file_name = file_name[len(media_url) :]
    elif file_name.startswith("/media/"):
        file_name = file_name[len("/media/") :]

    file_name = file_name.lstrip("/")
    if not file_name:
        return None

    image_model = get_image_model()
    image = image_model.objects.filter(file=file_name).first()
    if image is None:
        basename = PurePosixPath(file_name).name
        image = image_model.objects.filter(file__endswith=f"/{basename}").first()
        if image is None:
            image = image_model.objects.filter(file__endswith=basename).first()

    if image is None:
        return None

    cache[normalized_path] = image.id
    cache[file_name] = image.id
    return image.id


def normalize_image_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.netloc.lower().endswith("placehold.co"):
        path = parsed.path.rstrip("/")
        if path and not re.search(r"\.(png|jpg|jpeg|webp|gif|svg)$", path, re.I):
            if not path.endswith(("/png", "/jpg", "/jpeg", "/webp", "/gif", "/svg")):
                path = f"{path}/png"
        return parsed._replace(path=path).geturl()
    return url


def get_or_import_image_from_url(url: str) -> int:
    url = normalize_image_url(url)
    image_model = get_image_model()
    title = image_title_for_url(url)
    existing = image_model.objects.filter(title=title).first()
    if existing:
        return existing.id

    request = Request(url, headers={"User-Agent": "CasavalleyWagtailAI/1.0"})
    with urlopen(request, timeout=30) as response:
        content = response.read()
        content_type = response.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()

    filename = filename_for_image(url, content, content_type)
    width, height = image_dimensions(content, url)

    image = image_model(title=title)
    image.file.save(filename, ContentFile(content), save=False)
    image.width = width
    image.height = height
    image.save()
    return image.id


def image_title_for_url(url: str) -> str:
    return f"{AI_IMAGE_TITLE_PREFIX}{url}"[:255]


def filename_for_image(url: str, content: bytes, content_type: str) -> str:
    dimension_match = re.search(r"/(\d+x\d+)", url, re.I)
    base_name = dimension_match.group(1).lower() if dimension_match else "ai-image"

    try:
        with PILImage.open(BytesIO(content)) as pil_image:
            pil_image.load()
            extension = f".{pil_image.format.lower()}" if pil_image.format else ".png"
    except Exception:
        extension = CONTENT_TYPE_EXTENSIONS.get(content_type) or mimetypes.guess_extension(content_type) or ".png"

    digest = hashlib.sha1(content).hexdigest()[:8]
    return f"{base_name}-{digest}{extension}"


def image_dimensions(content: bytes, url: str) -> tuple[int, int]:
    try:
        with PILImage.open(BytesIO(content)) as pil_image:
            pil_image.load()
            return pil_image.width, pil_image.height
    except Exception:
        match = re.search(r"/(\d+)x(\d+)", url)
        if match:
            return int(match.group(1)), int(match.group(2))
        return 600, 400


def fallback_image_id() -> int | None:
    image = get_image_model().objects.order_by("id").first()
    return image.id if image else None
