"""Google Gemini text & image generation for Social Content, plus deterministic branding."""

from __future__ import annotations

import base64
import json
from io import BytesIO
from typing import Any

import requests
import structlog
from PIL import Image, ImageDraw, ImageFont, ImageOps, UnidentifiedImageError

from app.config import get_config
from app.services.integrations.crypto import IntegrationCryptoError, decrypt_secret

logger = structlog.get_logger(__name__)

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta"
MAX_IMAGE_BYTES = 10 * 1024 * 1024
FORMATS: dict[str, tuple[int, int]] = {"square": (1080, 1080), "portrait": (1080, 1350)}
ASPECT_RATIOS: dict[str, str] = {"square": "1:1", "portrait": "4:5"}

_COPY_SYSTEM_INSTRUCTION = """
You write social media drafts for a Canadian insurance brokerage. The user must review every draft.
Never provide individualized insurance advice or imply that a person, property, vehicle, or business is covered.
Never invent coverage terms, insurer names, prices, discounts, eligibility, claims outcomes, contact details, or legal facts.
Use cautious general language and invite readers to speak with their broker about their own situation.
Do not include customer-specific personal information. Keep captions clear, concise, and suitable for the selected platforms.
Return only valid JSON matching the requested schema with title and caption fields.
""".strip()

_IMAGE_SYSTEM_GUIDANCE = (
    "Generate one clean, realistic insurance campaign photograph or illustration. "
    "Do not depict real customers, documents, license plates, or personal data. "
    "Include NO text, NO lettering, NO watermarks, NO logos, NO invented insurance guarantees or prices."
)


class GeminiIntegrationError(Exception):
    """Raised when Gemini credentials are missing/invalid or generation fails."""

    def __init__(self, message: str, status_code: int = 503) -> None:
        super().__init__(message)
        self.status_code = status_code


def get_text_model() -> str:
    return str(get_config("GEMINI_TEXT_MODEL", "gemini-2.5-flash") or "gemini-2.5-flash").strip()


def get_image_model() -> str:
    return str(
        get_config("GEMINI_IMAGE_MODEL", "gemini-2.5-flash-image") or "gemini-2.5-flash-image"
    ).strip()


def resolve_gemini_api_key(user: Any) -> tuple[str | None, str]:
    """Return ``(api_key, source)`` preferring the user's encrypted key over server config."""
    if user is not None and getattr(user, "gemini_api_key", None):
        try:
            user_key = decrypt_secret(user.gemini_api_key)
        except IntegrationCryptoError as exc:
            raise GeminiIntegrationError(str(exc), status_code=503) from exc
        if user_key:
            return user_key, "user"

    server_key = str(get_config("GEMINI_API_KEY", "") or "").strip()
    if server_key:
        return server_key, "server"
    return None, "none"


def require_gemini_api_key(user: Any) -> str:
    api_key, _source = resolve_gemini_api_key(user)
    if not api_key:
        raise GeminiIntegrationError(
            "Connect your Google Gemini API key in Account Settings first.",
            status_code=400,
        )
    return api_key


def _extract_error_message(response: requests.Response, fallback: str) -> str:
    try:
        payload = response.json()
    except ValueError:
        return fallback
    if isinstance(payload, dict):
        err = payload.get("error")
        if isinstance(err, dict) and err.get("message"):
            return str(err["message"])
    return fallback


def validate_api_key(api_key: str) -> dict[str, str]:
    """Validate a Gemini API key against the configured text model endpoint."""
    cleaned = api_key.strip()
    if not cleaned:
        raise GeminiIntegrationError("Enter a Google Gemini API key.", status_code=422)

    model = get_text_model()
    try:
        response = requests.get(
            f"{GEMINI_API_BASE}/models/{model}",
            headers={"x-goog-api-key": cleaned},
            timeout=(5, 15),
        )
    except requests.Timeout as exc:
        raise GeminiIntegrationError(
            "Google Gemini did not respond in time. Please try again.",
            status_code=503,
        ) from exc
    except requests.RequestException as exc:
        logger.warning("gemini.validate_failed", exc_type=type(exc).__name__)
        raise GeminiIntegrationError(
            "Could not reach Google Gemini right now. Please try again.",
            status_code=503,
        ) from exc

    if response.status_code in (400, 401, 403):
        raise GeminiIntegrationError(
            "Google Gemini rejected this API key. Check the key in Google AI Studio.",
            status_code=422,
        )
    if response.status_code == 429:
        raise GeminiIntegrationError(
            "Google Gemini rate limit reached. Try again shortly.",
            status_code=429,
        )
    if response.status_code >= 400:
        raise GeminiIntegrationError(
            _extract_error_message(
                response,
                f"Google Gemini returned an error (HTTP {response.status_code}).",
            ),
            status_code=400 if response.status_code < 500 else 503,
        )

    return {"text_model": model, "image_model": get_image_model()}


def _generate_content(
    api_key: str,
    model: str,
    payload: dict[str, Any],
    *,
    timeout: tuple[int, int] = (10, 45),
) -> dict[str, Any]:
    try:
        response = requests.post(
            f"{GEMINI_API_BASE}/models/{model}:generateContent",
            headers={
                "x-goog-api-key": api_key.strip(),
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=timeout,
        )
    except requests.Timeout as exc:
        raise GeminiIntegrationError(
            "Google Gemini generation timed out. Please try again.",
            status_code=503,
        ) from exc
    except requests.RequestException as exc:
        logger.warning("gemini.request_failed", model=model, exc_type=type(exc).__name__)
        raise GeminiIntegrationError(
            "Could not reach Google Gemini right now. Please try again.",
            status_code=503,
        ) from exc

    if response.status_code in (401, 403):
        raise GeminiIntegrationError(
            "Google Gemini rejected your API key. Update it in Account Settings.",
            status_code=422,
        )
    if response.status_code == 429:
        raise GeminiIntegrationError(
            "Google Gemini quota or rate limit exceeded. Please try again later.",
            status_code=429,
        )
    if response.status_code >= 400:
        detail = _extract_error_message(
            response,
            f"Google Gemini returned an error (HTTP {response.status_code}).",
        )
        raise GeminiIntegrationError(
            detail,
            status_code=400 if response.status_code < 500 else 503,
        )

    try:
        body = response.json()
    except ValueError as exc:
        raise GeminiIntegrationError(
            "Google Gemini returned an unexpected response.",
            status_code=503,
        ) from exc
    if not isinstance(body, dict):
        raise GeminiIntegrationError("Google Gemini returned an unexpected response.", status_code=503)
    return body


def generate_campaign_copy(api_key: str, brief: dict[str, Any]) -> dict[str, str]:
    """Generate one reviewable social post title and caption with Gemini."""
    prompt = "\n".join(
        (
            "Create one editable social post draft from this brief.",
            f"Audience: {brief['audience']} insurance clients.",
            f"Platforms: {', '.join(brief['platforms'])}.",
            f"Tone: {brief['tone']}.",
            f"Campaign brief: {brief['brief']}",
            "Return a short internal title (max 180 chars) and one ready-to-review caption (max 5000 chars).",
            "Do not add made-up brand or policy specifics.",
        )
    )

    payload: dict[str, Any] = {
        "systemInstruction": {"parts": [{"text": _COPY_SYSTEM_INSTRUCTION}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseSchema": {
                "type": "OBJECT",
                "properties": {
                    "title": {"type": "STRING"},
                    "caption": {"type": "STRING"},
                },
                "required": ["title", "caption"],
            },
            "temperature": 0.7,
        },
    }

    body = _generate_content(api_key, get_text_model(), payload, timeout=(10, 40))
    candidates = body.get("candidates") or []
    text_chunks: list[str] = []
    if isinstance(candidates, list) and candidates:
        parts = (candidates[0].get("content") or {}).get("parts") or []
        for part in parts:
            if isinstance(part, dict) and isinstance(part.get("text"), str):
                text_chunks.append(part["text"])

    raw_text = "".join(text_chunks).strip()
    if not raw_text:
        raise GeminiIntegrationError("Google Gemini returned no campaign copy.", status_code=503)

    try:
        result = json.loads(raw_text)
    except (json.JSONDecodeError, TypeError) as exc:
        raise GeminiIntegrationError(
            "Google Gemini returned an invalid campaign draft.",
            status_code=503,
        ) from exc

    if not isinstance(result, dict):
        raise GeminiIntegrationError(
            "Google Gemini returned an invalid campaign draft.",
            status_code=503,
        )

    title = result.get("title")
    caption = result.get("caption")
    if not isinstance(title, str) or not title.strip() or len(title.strip()) > 180:
        raise GeminiIntegrationError(
            "Google Gemini returned an invalid campaign title.",
            status_code=503,
        )
    if not isinstance(caption, str) or not caption.strip() or len(caption.strip()) > 5000:
        raise GeminiIntegrationError(
            "Google Gemini returned an invalid campaign caption.",
            status_code=503,
        )
    return {"title": title.strip(), "caption": caption.strip()}


def generate_image(
    api_key: str,
    prompt: str,
    image_format: str,
    guidelines: str = "",
) -> bytes:
    """Generate one campaign artwork image with Gemini and return validated bytes."""
    aspect_ratio = ASPECT_RATIOS.get(image_format, "1:1")
    full_prompt = (
        f"{_IMAGE_SYSTEM_GUIDANCE}\n"
        f"Format: {image_format} ({aspect_ratio}).\n"
        f"Creative brief: {prompt}\n"
        f"Visual brand preferences: {guidelines or 'Clean, trustworthy Canadian insurance photography.'}"
    )

    payload: dict[str, Any] = {
        "contents": [{"role": "user", "parts": [{"text": full_prompt}]}],
        "generationConfig": {
            "responseModalities": ["IMAGE"],
            "imageConfig": {"aspectRatio": aspect_ratio},
        },
    }

    body = _generate_content(api_key, get_image_model(), payload, timeout=(10, 60))
    candidates = body.get("candidates") or []
    for candidate in candidates:
        if not isinstance(candidate, dict):
            continue
        parts = (candidate.get("content") or {}).get("parts") or []
        for part in parts:
            if not isinstance(part, dict):
                continue
            inline = part.get("inlineData") or part.get("inline_data")
            if not isinstance(inline, dict) or not inline.get("data"):
                continue
            try:
                raw_bytes = base64.b64decode(inline["data"])
            except (ValueError, TypeError) as exc:
                raise GeminiIntegrationError(
                    "Google Gemini returned malformed image data.",
                    status_code=503,
                ) from exc
            if len(raw_bytes) > MAX_IMAGE_BYTES:
                raise GeminiIntegrationError(
                    "Generated image exceeded the 10 MB size limit.",
                    status_code=503,
                )
            try:
                with Image.open(BytesIO(raw_bytes)) as img:
                    if img.format not in ("PNG", "JPEG", "WEBP"):
                        raise GeminiIntegrationError(
                            "Google Gemini returned an unsupported image format.",
                            status_code=503,
                        )
            except (UnidentifiedImageError, OSError) as exc:
                raise GeminiIntegrationError(
                    "Google Gemini returned an unreadable image.",
                    status_code=503,
                ) from exc
            return raw_bytes

    raise GeminiIntegrationError(
        "Google Gemini did not return an image. Check that your API key has access to the configured image model.",
        status_code=503,
    )


def compose_branding(
    content: bytes,
    image_format: str,
    settings: dict[str, Any] | None,
    logo_content: bytes | None = None,
) -> bytes:
    """Compose artwork above a deterministic branded footer rendered locally with Pillow."""
    width, height = FORMATS[image_format]
    artwork_height = height - 300 if settings is not None else height
    artwork = Image.new("RGB", (width, height), "#ffffff")
    with Image.open(BytesIO(content)) as source:
        if source.width * source.height > 40_000_000:
            raise GeminiIntegrationError("Generated image exceeds the pixel limit.", status_code=503)
        fitted = ImageOps.pad(source.convert("RGB"), (width, artwork_height), color="#ffffff")
        artwork.paste(fitted, (0, 0))
    if settings is not None:
        footer_top = height - 300
        draw = ImageDraw.Draw(artwork)
        background = settings.get("primary_color", "#152638")
        draw.rectangle((0, footer_top, width, height), fill=background)
        draw.rectangle(
            (0, footer_top, width, footer_top + 8),
            fill=settings.get("secondary_color", "#009ddc"),
        )
        red, green, blue = Image.new("RGB", (1, 1), background).getpixel((0, 0))
        ink = "#111111" if (red * 299 + green * 587 + blue * 114) / 1000 > 160 else "#ffffff"
        text_left = 40
        if logo_content:
            with Image.open(BytesIO(logo_content)) as logo:
                logo = logo.convert("RGBA")
                logo.thumbnail((150, 150))
                artwork.paste(logo, (40, footer_top + 40), logo)
                text_left = 220
        lines = [
            settings.get("business_name", ""),
            settings.get("broker_name", ""),
            settings.get("tagline", ""),
            settings.get("phone", ""),
            settings.get("email", ""),
            settings.get("website", ""),
        ]
        cursor = footer_top + 30
        for index, line in enumerate(lines):
            if not line:
                continue
            size = 38 if index == 0 else 26
            font = ImageFont.truetype("DejaVuSans.ttf", size=size)
            while draw.textbbox((0, 0), line, font=font)[2] > width - text_left - 40 and size > 1:
                size -= 1
                font = ImageFont.truetype("DejaVuSans.ttf", size=size)
            draw.text((text_left, cursor), line, font=font, fill=ink)
            cursor += 48 if index == 0 else 34
    output = BytesIO()
    artwork.save(output, format="PNG")
    if output.tell() > MAX_IMAGE_BYTES:
        raise GeminiIntegrationError("Generated image is too large to save.", status_code=503)
    return output.getvalue()
