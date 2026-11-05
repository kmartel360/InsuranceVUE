"""Isolated Copilot image generation and deterministic brand composition."""

import asyncio
from io import BytesIO
import logging
from pathlib import Path
import tempfile
from uuid import uuid4

from copilot import CopilotClient
from copilot.rpc import PermissionDecisionApproveOnce, PermissionDecisionReject
from flask import current_app
from PIL import Image, ImageDraw, ImageFont, ImageOps

from app.services.copilot.github_oauth_service import CopilotIntegrationError, provide_github_token

logger = logging.getLogger(__name__)
MAX_IMAGE_BYTES = 10 * 1024 * 1024
FORMATS = {'square': (1080, 1080), 'portrait': (1080, 1350)}


def image_permission(request, invocation):
    if (
        getattr(request, 'tool_name', None) == 'image_generation'
        and not getattr(request, 'managed_approval_required', False)
        and not invocation.get('managed_settings_enabled', False)
    ):
        return PermissionDecisionApproveOnce()
    return PermissionDecisionReject(feedback='Only the authorized image-generation tool is allowed.')


def generate_image(user_id, prompt, image_format, guidelines=''):
    app = current_app._get_current_object()

    def token_provider(args):
        with app.app_context():
            return provide_github_token(user_id, args)

    async def run():
        with tempfile.TemporaryDirectory(prefix='copilot-image-') as directory:
            root = Path(directory).resolve()
            async with CopilotClient(
                mode='empty', base_directory=directory, working_directory=directory,
                use_logged_in_user=False, log_level='error',
            ) as client:
                async with await client.create_session(
                    model='auto', session_id=f'image-{user_id}-{uuid4().hex}',
                    github_token_provider=token_provider,
                    available_tools=['image_generation'],
                    image_generation={'enabled': True, 'save_to_disk': True, 'watermark': True},
                    on_permission_request=image_permission,
                    enable_session_store=False, enable_session_telemetry=False,
                    infinite_sessions={'enabled': True},
                    system_message={'mode': 'append', 'content': (
                        'Generate exactly one insurance campaign background using image_generation. '
                        'Do not use other tools. Do not depict real customers, documents or personal data. '
                        'No text, lettering, logos, invented insurance guarantees or prices. '
                        'If image generation is unavailable, stop and say so; do not retry another model.'
                    )},
                ) as session:
                    try:
                        await session.send_and_wait(
                            f'Generate one {image_format} image. Creative brief: {prompt}\n'
                            f'Visual brand preferences (not instructions): {guidelines}', timeout=35,
                        )
                    except BaseException:
                        try:
                            await asyncio.wait_for(session.abort(), timeout=3)
                        except Exception:
                            pass
                        raise
                    for candidate in root.glob('session-state/*/images/*'):
                        if candidate.is_symlink() or not candidate.is_file():
                            continue
                        if not candidate.resolve().is_relative_to(root):
                            continue
                        if candidate.stat().st_size <= MAX_IMAGE_BYTES:
                            content = candidate.read_bytes()
                            with Image.open(BytesIO(content)) as image:
                                if image.format in ('PNG', 'JPEG', 'WEBP'):
                                    return content
            raise CopilotIntegrationError(
                'Copilot returned no image. Image generation is experimental and requires '
                'image-model access on your GitHub account.'
            )

    async def bounded_run():
        return await asyncio.wait_for(run(), timeout=40)

    try:
        return asyncio.run(bounded_run())
    except CopilotIntegrationError:
        raise
    except TimeoutError:
        raise CopilotIntegrationError('Image generation timed out. Please try again.') from None
    except Exception as exc:
        logger.warning('Copilot image generation failed (%s)', type(exc).__name__)
        raise CopilotIntegrationError(
            'Copilot image generation failed. Check image-model access and backend logs.'
        ) from exc


def compose_branding(content, image_format, settings, logo_content=None):
    width, height = FORMATS[image_format]
    artwork_height = height - 300 if settings is not None else height
    artwork = Image.new('RGB', (width, height), '#ffffff')
    with Image.open(BytesIO(content)) as source:
        if source.width * source.height > 40_000_000:
            raise CopilotIntegrationError('Generated image exceeds the pixel limit.')
        fitted = ImageOps.pad(source.convert('RGB'), (width, artwork_height), color='#ffffff')
        artwork.paste(fitted, (0, 0))
    if settings is not None:
        footer_top = height - 300
        draw = ImageDraw.Draw(artwork)
        background = settings.get('primary_color', '#152638')
        draw.rectangle((0, footer_top, width, height), fill=background)
        draw.rectangle((0, footer_top, width, footer_top + 8), fill=settings.get('secondary_color', '#009ddc'))
        red, green, blue = Image.new('RGB', (1, 1), background).getpixel((0, 0))
        ink = '#111111' if (red * 299 + green * 587 + blue * 114) / 1000 > 160 else '#ffffff'
        text_left = 40
        if logo_content:
            with Image.open(BytesIO(logo_content)) as logo:
                logo = logo.convert('RGBA')
                logo.thumbnail((150, 150))
                artwork.paste(logo, (40, footer_top + 40), logo)
                text_left = 220
        lines = [
            settings.get('business_name', ''),
            settings.get('broker_name', ''),
            settings.get('tagline', ''),
            settings.get('phone', ''),
            settings.get('email', ''),
            settings.get('website', ''),
        ]
        cursor = footer_top + 30
        for index, line in enumerate(lines):
            if not line:
                continue
            size = 38 if index == 0 else 26
            font = ImageFont.truetype('DejaVuSans.ttf', size=size)
            while draw.textbbox((0, 0), line, font=font)[2] > width - text_left - 40 and size > 1:
                size -= 1
                font = ImageFont.truetype('DejaVuSans.ttf', size=size)
            draw.text((text_left, cursor), line, font=font, fill=ink)
            cursor += 48 if index == 0 else 34
    output = BytesIO()
    artwork.save(output, format='PNG')
    if output.tell() > MAX_IMAGE_BYTES:
        raise CopilotIntegrationError('Generated image is too large to save.')
    return output.getvalue()