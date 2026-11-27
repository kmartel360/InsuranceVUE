"""Framework-agnostic upload stream adapter and safe filename sanitizer.

Replaces ``werkzeug.datastructures.FileStorage`` and ``werkzeug.utils.secure_filename``
so document, template, and media workflows have zero Flask/Werkzeug dependency.
"""

from __future__ import annotations

import os
import re
import shutil
import unicodedata
from pathlib import Path
from typing import Any, BinaryIO

_FILENAME_ASCII_STRIP_RE = re.compile(r"[^A-Za-z0-9_.-]")
_WINDOWS_DEVICE_FILES = frozenset(
    {
        "CON",
        "PRN",
        "AUX",
        "NUL",
        *(f"COM{i}" for i in range(1, 10)),
        *(f"LPT{i}" for i in range(1, 10)),
    }
)


def secure_filename(filename: str) -> str:
    """Return an ASCII, path-traversal-safe version of ``filename``.

    Matches Werkzeug's ``secure_filename`` contract: normalizes Unicode to
    NFKD ASCII, replaces path separators with spaces, collapses unsafe
    characters to underscores, strips leading/trailing dots and underscores,
    and prefixes Windows reserved device names with ``_``.
    """
    filename = unicodedata.normalize("NFKD", filename).encode("ascii", "ignore").decode("ascii")
    for sep in (os.sep, os.altsep, "/", "\\"):
        if sep:
            filename = filename.replace(sep, " ")
    filename = str(_FILENAME_ASCII_STRIP_RE.sub("", "_".join(filename.split()))).strip("._")
    if filename and filename.split(".", 1)[0].upper() in _WINDOWS_DEVICE_FILES:
        filename = f"_{filename}"
    return filename


class UploadedFile:
    """Lightweight binary upload stream wrapper compatible with document/template services."""

    def __init__(
        self,
        stream: BinaryIO,
        filename: str | None = None,
        content_type: str | None = None,
    ) -> None:
        self.stream: BinaryIO = stream
        self.filename: str | None = filename
        self.content_type: str | None = content_type

    @classmethod
    def from_upload_file(cls, upload: Any) -> UploadedFile:
        """Adapt a FastAPI/Starlette ``UploadFile`` into an ``UploadedFile``."""
        upload.file.seek(0)
        return cls(
            stream=upload.file,
            filename=upload.filename or "",
            content_type=upload.content_type or "application/octet-stream",
        )

    def read(self, size: int = -1) -> bytes:
        return self.stream.read(size)

    def seek(self, offset: int, whence: int = 0) -> int:
        return self.stream.seek(offset, whence)

    def tell(self) -> int:
        return self.stream.tell()

    def save(self, dst: str | os.PathLike[str] | BinaryIO, buffer_size: int = 16384) -> None:
        """Persist the stream to a filesystem path or writable binary stream."""
        self.stream.seek(0)
        if isinstance(dst, (str, os.PathLike)):
            with Path(dst).open("wb") as out:
                shutil.copyfileobj(self.stream, out, buffer_size)
        else:
            shutil.copyfileobj(self.stream, dst, buffer_size)
        self.stream.seek(0)
