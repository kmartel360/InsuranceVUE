"""
PDF Conversion Utilities
========================
Single source of truth for converting DOCX and image files to PDF.

Used by:
  - DocumentService._generate_pdf_version()
  - TemplateService.generate_document()

Platform strategy
-----------------
* **Windows** – uses ``docx2pdf`` which delegates to Microsoft Word via COM.
* **Linux / Docker** – uses LibreOffice (``soffice``) in headless mode.
"""

from __future__ import annotations

import contextlib
import logging
import os
import platform
import subprocess
import tempfile
from pathlib import Path

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Internal helper
# ---------------------------------------------------------------------------

def _set_permissions(path: Path) -> None:
    """Apply 0o666 permissions and PUID/PGID ownership (Docker/Unraid compat)."""
    try:
        os.chmod(path, 0o666)
        puid = os.environ.get('PUID')
        pgid = os.environ.get('PGID')
        if puid and pgid:
            os.chown(path, int(puid), int(pgid))  # type: ignore[attr-defined]
    except Exception:
        pass  # Silently ignored on Windows dev machines


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def convert_docx_to_pdf(docx_path: Path | str, pdf_path: Path | str) -> bool:
    """Convert a ``.docx`` file to PDF.

    Args:
        docx_path: Absolute path to the source ``.docx`` file.
        pdf_path:  Absolute path for the output ``.pdf`` file.

    Returns:
        ``True`` if conversion succeeded and the PDF exists on disk.
    """
    docx_path = Path(docx_path)
    pdf_path = Path(pdf_path)

    try:
        if platform.system() == 'Windows':
            return _docx_to_pdf_windows(docx_path, pdf_path)
        else:
            return _docx_to_pdf_libreoffice(docx_path, pdf_path)
    except Exception as exc:
        logger.error("DOCX→PDF conversion error (%s): %s", docx_path.name, exc)
        return False


def convert_image_to_pdf(image_path: Path | str, pdf_path: Path | str) -> bool:
    """Convert an image file (JPEG, PNG, etc.) to a single-page PDF.

    Args:
        image_path: Absolute path to the source image.
        pdf_path:   Absolute path for the output ``.pdf`` file.

    Returns:
        ``True`` if conversion succeeded and the PDF exists on disk.
    """
    image_path = Path(image_path)
    pdf_path = Path(pdf_path)

    try:
        import img2pdf
        from PIL import Image

        img = Image.open(image_path)
        # img2pdf cannot handle RGBA/palette modes – convert to RGB first.
        if img.mode in ('RGBA', 'LA', 'P'):
            rgb = Image.new('RGB', img.size, (255, 255, 255))
            mask = img.split()[-1] if img.mode in ('RGBA', 'LA') else None
            rgb.paste(img, mask=mask)
            tmp_path = image_path.with_suffix('._tmp.jpg')
            rgb.save(tmp_path, 'JPEG', quality=95)
            img.close()
            source = tmp_path
        else:
            img.close()
            source = image_path

        with open(pdf_path, 'wb') as fh:
            fh.write(img2pdf.convert(str(source)))

        _set_permissions(pdf_path)

        # Clean up temp JPEG if we created one
        if source != image_path:
            with contextlib.suppress(OSError):
                source.unlink()

        return True

    except Exception as exc:
        logger.error("Image→PDF conversion failed (%s): %s", image_path.name, exc)
        return False


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------

def _docx_to_pdf_windows(docx_path: Path, pdf_path: Path) -> bool:
    """Convert DOCX→PDF on Windows using docx2pdf (requires Microsoft Word)."""
    try:
        from docx2pdf import convert  # type: ignore
        convert(str(docx_path), str(pdf_path))
        _set_permissions(pdf_path)
        return True
    except Exception as exc:
        logger.error("docx2pdf conversion failed (%s): %s", docx_path.name, exc)
        return False


def _docx_to_pdf_libreoffice(docx_path: Path, pdf_path: Path) -> bool:
    """Convert DOCX→PDF on Linux/Docker using LibreOffice in headless mode.

    Allocates an isolated temporary user profile per invocation so concurrent
    Gunicorn workers never collide on LibreOffice's shared profile lock.
    """
    output_dir = pdf_path.parent

    try:
        with tempfile.TemporaryDirectory(prefix="libreoffice-profile-") as profile_dir:
            profile_uri = Path(profile_dir).resolve().as_uri()
            result = subprocess.run(
                [
                    'soffice',
                    '--headless',
                    '--norestore',
                    '--nofirststartwizard',
                    f'-env:UserInstallation={profile_uri}',
                    '--convert-to', 'pdf',
                    '--outdir', str(output_dir),
                    str(docx_path),
                ],
                capture_output=True,
                text=True,
                timeout=60,
            )
    except FileNotFoundError:
        logger.error("LibreOffice not found. Install with: apt-get install libreoffice-writer")
        return False
    except subprocess.TimeoutExpired:
        logger.error("LibreOffice PDF conversion timed out for %s", docx_path.name)
        return False

    if result.returncode != 0:
        logger.error("LibreOffice conversion failed (%s): %s", docx_path.name, result.stderr)
        return False

    # LibreOffice writes <basename>.pdf into outdir; rename to requested pdf_path if needed.
    libreoffice_output = output_dir / (docx_path.stem + '.pdf')
    if libreoffice_output.exists() and libreoffice_output != pdf_path:
        libreoffice_output.rename(pdf_path)

    if pdf_path.exists():
        _set_permissions(pdf_path)
        return True

    logger.error("LibreOffice conversion completed but output not found: %s", pdf_path)
    return False
