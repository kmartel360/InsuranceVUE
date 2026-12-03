"""
PDF Conversion Utilities
========================
Single source of truth for converting DOCX and image files to PDF.

Used by:
  - DocumentService._generate_pdf_version()
  - Policy-rewrite document generation & merging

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
import shutil
import subprocess
import tempfile
from pathlib import Path

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Internal helper
# ---------------------------------------------------------------------------

def _set_permissions(path: Path) -> None:
    """Apply 0o660 permissions and PUID/PGID ownership (Docker/Unraid compat)."""
    try:
        os.chmod(path, 0o660)
        puid = os.environ.get('PUID')
        pgid = os.environ.get('PGID')
        if puid and pgid:
            os.chown(path, int(puid), int(pgid))  # type: ignore[attr-defined]
    except Exception:
        pass  # Silently ignored on Windows dev machines


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def convert_docx_to_pdf(docx_path: Path | str, pdf_path: Path | str, *, timeout: int = 60) -> bool:
    """Convert a ``.docx`` file to PDF.

    Args:
        docx_path: Absolute path to the source ``.docx`` file.
        pdf_path:  Absolute path for the output ``.pdf`` file.
        timeout:   Maximum conversion time in seconds (Linux/LibreOffice).

    Returns:
        ``True`` if conversion succeeded and the PDF exists on disk.
    """
    docx_path = Path(docx_path)
    pdf_path = Path(pdf_path)

    try:
        if platform.system() == 'Windows':
            return _docx_to_pdf_windows(docx_path, pdf_path)
        else:
            return _docx_to_pdf_libreoffice(docx_path, pdf_path, timeout=timeout)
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
    image_path = Path(image_path).resolve()
    pdf_path = Path(pdf_path)

    try:
        import img2pdf
        from PIL import Image

        with tempfile.TemporaryDirectory(prefix="img2pdf-") as tmp_dir:
            with Image.open(image_path) as img:
                if img.width * img.height > 50_000_000:
                    raise ValueError("Image resolution exceeds maximum allowed pixel count.")
                # img2pdf cannot handle RGBA/palette modes – convert to RGB first.
                if img.mode in ('RGBA', 'LA', 'P'):
                    rgb = Image.new('RGB', img.size, (255, 255, 255))
                    mask = img.split()[-1] if img.mode in ('RGBA', 'LA') else None
                    rgb.paste(img, mask=mask)
                    tmp_path = Path(tmp_dir) / 'converted.jpg'
                    rgb.save(tmp_path, 'JPEG', quality=95)
                    source = tmp_path
                else:
                    source = image_path

            with open(pdf_path, 'wb') as fh:
                fh.write(img2pdf.convert(str(source)))

        _set_permissions(pdf_path)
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


def _docx_to_pdf_libreoffice(docx_path: Path, pdf_path: Path, *, timeout: int = 60) -> bool:
    """Convert DOCX→PDF on Linux/Docker using LibreOffice in headless mode.

    Allocates an isolated temporary user profile and isolated output directory
    per invocation so concurrent Gunicorn workers never collide on LibreOffice's
    profile lock or shared output files.
    """
    resolved_docx = Path(docx_path).resolve()

    try:
        with (
            tempfile.TemporaryDirectory(prefix="libreoffice-profile-") as profile_dir,
            tempfile.TemporaryDirectory(prefix="libreoffice-out-") as out_dir,
        ):
            profile_uri = Path(profile_dir).resolve().as_uri()
            result = subprocess.run(
                [
                    'soffice',
                    '--headless',
                    '--norestore',
                    '--nofirststartwizard',
                    f'-env:UserInstallation={profile_uri}',
                    '--convert-to', 'pdf',
                    '--outdir', out_dir,
                    str(resolved_docx),
                ],
                capture_output=True,
                text=True,
                timeout=max(5, int(timeout)),
            )
            if result.returncode != 0:
                logger.error("LibreOffice conversion failed (%s): %s", resolved_docx.name, result.stderr)
                return False

            libreoffice_output = Path(out_dir) / (resolved_docx.stem + '.pdf')
            if not libreoffice_output.is_file():
                logger.error("LibreOffice conversion completed but output not found: %s", libreoffice_output)
                return False

            shutil.move(str(libreoffice_output), str(pdf_path))
    except FileNotFoundError:
        logger.error("LibreOffice not found. Install with: apt-get install libreoffice-writer")
        return False
    except subprocess.TimeoutExpired:
        logger.error("LibreOffice PDF conversion timed out for %s", resolved_docx.name)
        return False
    except OSError as exc:
        logger.error("LibreOffice output move failed (%s): %s", resolved_docx.name, exc)
        return False

    if pdf_path.exists():
        _set_permissions(pdf_path)
        return True

    logger.error("LibreOffice conversion completed but output not found: %s", pdf_path)
    return False
