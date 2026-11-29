"""Ontario Underwriting Manual PDF indexer and BM25 retriever.

Indexes PDF underwriting manuals stored in ``docs/uw/`` (or ``UW_MANUALS_DIR``),
caches extracted per-page text on disk in ``instance/uw_manual_index.json`` with a
file-manifest fingerprint so additions/replacements rebuild automatically while
admin metadata edits (carrier, line category, title, active toggle) recompile
the in-memory BM25 index instantaneously without re-reading PDFs.
"""

from __future__ import annotations

import json
import math
import os
import re
import threading
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import structlog
from pypdf import PdfReader

from app.config import get_config, get_instance_path

logger = structlog.get_logger(__name__)

_INDEX_VERSION = 2
_CHUNK_MAX_CHARS = 1350
_CHUNK_OVERLAP_CHARS = 180
_MIN_CHUNK_CHARS = 40

_TOKEN_RE = re.compile(r"[a-z0-9]+")
_WHITESPACE_RE = re.compile(r"\s+")
_OPCF_RE = re.compile(r"\bopcf[\s\-]*([0-9]+[a-z]?)\b", re.IGNORECASE)

LINE_CATEGORY_LABELS: dict[str, str] = {
    "personal_auto": "Personal Auto",
    "property": "Property / Habitational",
    "commercial_auto": "Commercial Auto",
    "commercial_property": "Commercial Property / CGL",
    "other": "Other",
}

VALID_LINE_CATEGORIES: frozenset[str] = frozenset(LINE_CATEGORY_LABELS.keys())

_STOPWORDS: frozenset[str] = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "can",
        "do",
        "does",
        "for",
        "from",
        "has",
        "have",
        "how",
        "i",
        "if",
        "in",
        "is",
        "it",
        "its",
        "me",
        "my",
        "of",
        "on",
        "or",
        "our",
        "that",
        "the",
        "their",
        "them",
        "there",
        "these",
        "they",
        "this",
        "to",
        "us",
        "was",
        "we",
        "were",
        "what",
        "when",
        "where",
        "which",
        "who",
        "why",
        "will",
        "with",
        "would",
        "you",
        "your",
    }
)

# Canonical Ontario insurer names matched against PDF filenames and user queries.
_CARRIER_PATTERNS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Aviva", ("aviva",)),
    ("CAA", ("caa",)),
    ("Echelon", ("echelon",)),
    ("Economical", ("economical", "definity")),
    ("Intact", ("intact",)),
    ("Jevco", ("jevco",)),
    ("Pafco", ("pafco",)),
    ("Pembridge", ("pembridge",)),
    ("SGI Canada", ("sgi", "sgi canada")),
    ("Unica", ("unica",)),
    ("Wawanesa", ("wawanesa",)),
    ("Gore Mutual", ("gore", "gore mutual")),
    ("Chubb", ("chubb",)),
    ("Travelers", ("travelers",)),
    ("Northbridge", ("northbridge",)),
    ("Portage Mutual", ("portage",)),
)

# Domain-specific synonym groups for Ontario Auto, Property/Habitational & Commercial UW search.
_SYNONYM_GROUPS: tuple[tuple[str, ...], ...] = (
    # Auto underwriting
    ("accident", "collision", "atfault", "chargeable", "claim", "loss"),
    ("conviction", "ticket", "infraction", "violation", "minor", "major", "serious"),
    ("winter", "snow", "tire", "tires", "tyre", "tyres"),
    ("lapse", "gap", "cancellation", "cancelled", "nonpayment", "nsf"),
    ("young", "youth", "occasional", "secondary", "student", "novice", "g1", "g2"),
    ("rideshare", "uber", "lyft", "tnc", "delivery", "courier", "doordash"),
    ("commercial", "business", "artisan", "gvw", "gvwr", "fleet"),
    ("telematics", "ubi", "usage"),
    ("decline", "ineligible", "unacceptable", "refer", "referral", "prohibited"),
    ("waiver", "depreciation", "opcf43", "opcf43a"),
    ("rental", "loss", "use", "opcf20"),
    ("nonowned", "opcf27", "opcf27b"),
    ("family", "protection", "opcf44", "opcf44r"),
    ("accident", "forgiveness", "opcf39", "first"),
    ("excluded", "driver", "opcf28", "opcf28a"),
    ("modified", "lifted", "custom", "performance", "salvage", "rebuilt", "branded"),
    ("conviction", "free", "discount", "multi", "vehicle", "bundle"),
    ("credit", "score", "consent"),
    ("right", "hand", "drive", "rhd", "grey", "import"),
    # Property / Habitational underwriting
    ("roof", "shingle", "shingles", "asphalt", "metal", "flat", "tar", "gravel"),
    ("oil", "tank", "fuel", "furnace", "heating"),
    ("wiring", "electrical", "knob", "tube", "aluminum", "aluminium", "fuse", "breaker", "amps"),
    ("plumbing", "polyb", "kitec", "galvanized", "copper", "pex", "lead"),
    ("water", "sewer", "backup", "overland", "flood", "sump", "pump", "backwater"),
    ("wood", "stove", "wett", "fireplace", "pellet", "chimney"),
    ("vacant", "unoccupied", "seasonal", "cottage", "secondary"),
    ("rented", "rental", "tenant", "landlord", "airbnb", "shortterm", "rooming"),
    ("dog", "breed", "canine", "trampoline", "pool"),
    ("replacement", "cost", "guaranteed", "grc", "coinsurance", "scheduled", "jewellery", "jewelry"),
    ("hydrant", "firehall", "fire", "protection", "unprotected", "rural"),
)

_SYNONYM_MAP: dict[str, set[str]] = {}
for _group in _SYNONYM_GROUPS:
    for _term in _group:
        _SYNONYM_MAP.setdefault(_term, set()).update(_group)
        _SYNONYM_MAP[_term].discard(_term)


@dataclass(frozen=True)
class ManualMetadataOverride:
    manual_id: int
    carrier: str
    line_category: str
    title: str
    edition: str | None = None
    is_active: bool = True


@dataclass(frozen=True)
class ManualInfo:
    carrier: str
    filename: str
    page_count: int
    line_category: str = "personal_auto"
    title: str = ""
    manual_id: int | None = None
    edition: str | None = None
    chunk_count: int = 0


@dataclass(frozen=True)
class ManualChunk:
    carrier: str
    line_category: str
    title: str
    manual_id: int | None
    filename: str
    page: int
    text: str
    tokens: tuple[str, ...]
    tf: dict[str, int]
    length: int


@dataclass(frozen=True)
class ManualSearchHit:
    carrier: str
    filename: str
    page: int
    excerpt: str
    score: float
    line_category: str = "personal_auto"
    title: str = ""
    manual_id: int | None = None


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def get_uw_manuals_dir() -> Path:
    configured = str(get_config("UW_MANUALS_DIR", "") or os.environ.get("UW_MANUALS_DIR", "")).strip()
    if configured:
        return Path(configured)
    return _repo_root() / "docs" / "uw"


def get_uw_index_cache_path() -> Path:
    return get_instance_path() / "uw_manual_index.json"


def infer_carrier_name(filename: str) -> str:
    lower = filename.lower()
    for canonical, aliases in _CARRIER_PATTERNS:
        for alias in aliases:
            if re.search(rf"(?:^|[^a-z0-9]){re.escape(alias)}(?:[^a-z0-9]|$)", lower):
                return canonical
    stem = Path(filename).stem
    cleaned = re.sub(r"[_\-]+", " ", stem).strip()
    return cleaned[:60] or filename


def infer_line_category(filename: str) -> str:
    lower = filename.lower()
    has_commercial = bool(re.search(r"\b(commercial|cgl|business|artisan|garage|fleet)\b", lower))
    has_auto = bool(
        re.search(r"\b(auto|automobile|vehicle|ppv|private\s*passenger|motor|fleet|garage)\b", lower)
    )
    has_property = bool(
        re.search(
            r"\b(property|home|homeowner|homeowners|habitational|hab|dwelling|condo|tenant|residential|seasonal)\b",
            lower,
        )
    )
    if has_commercial and has_auto:
        return "commercial_auto"
    if has_commercial:
        return "commercial_property"
    if has_property and not has_auto:
        return "property"
    if has_auto:
        return "personal_auto"
    if has_property:
        return "property"
    return "personal_auto"


def infer_manual_title(filename: str) -> str:
    stem = Path(filename).stem
    cleaned = re.sub(r"[_\s]+", " ", stem).strip(" .-")
    return cleaned[:180] or filename


def match_carrier_name(value: str | None) -> str | None:
    """Resolve an arbitrary carrier label or insurer name to a canonical manual carrier."""
    if not value:
        return None
    lower = value.lower()
    for canonical, aliases in _CARRIER_PATTERNS:
        if canonical.lower() in lower:
            return canonical
        for alias in aliases:
            if re.search(rf"(?:^|[^a-z0-9]){re.escape(alias)}(?:[^a-z0-9]|$)", lower):
                return canonical
    return None


def detect_carriers_in_query(query: str, available_carriers: set[str] | None = None) -> list[str]:
    """Return canonical carrier names explicitly mentioned in ``query``."""
    lower = query.lower()
    found: list[str] = []
    for canonical, aliases in _CARRIER_PATTERNS:
        if available_carriers is not None and canonical not in available_carriers:
            continue
        for alias in aliases:
            if re.search(rf"(?:^|[^a-z0-9]){re.escape(alias)}(?:[^a-z0-9]|$)", lower):
                found.append(canonical)
                break
    if available_carriers:
        for carrier in sorted(available_carriers):
            if carrier in found:
                continue
            if re.search(rf"(?:^|[^a-z0-9]){re.escape(carrier.lower())}(?:[^a-z0-9]|$)", lower):
                found.append(carrier)
    return found


def _normalize_text(raw: str) -> str:
    if not raw:
        return ""
    cleaned = raw.replace("\x00", " ")
    cleaned = _WHITESPACE_RE.sub(" ", cleaned).strip()
    return cleaned


def _tokenize(text: str) -> list[str]:
    if not text:
        return []
    augmented = _OPCF_RE.sub(lambda m: f" opcf opcf{m.group(1).lower()} {m.group(1).lower()} ", text)
    augmented = re.sub(r"\bat[\s\-]+fault\b", " atfault at fault ", augmented, flags=re.IGNORECASE)
    augmented = re.sub(
        r"\bnon[\s\-]+payment\b", " nonpayment non payment ", augmented, flags=re.IGNORECASE
    )
    augmented = re.sub(
        r"\bnon[\s\-]+owned\b", " nonowned non owned ", augmented, flags=re.IGNORECASE
    )
    augmented = re.sub(r"\bpoly[\s\-]?b\b", " polyb poly b ", augmented, flags=re.IGNORECASE)
    augmented = re.sub(r"\bshort[\s\-]+term\b", " shortterm short term ", augmented, flags=re.IGNORECASE)
    tokens: list[str] = []
    for tok in _TOKEN_RE.findall(augmented.lower()):
        if tok in _STOPWORDS:
            continue
        if len(tok) == 1 and not tok.isdigit():
            continue
        tokens.append(tok)
    return tokens


def _split_page_text(text: str) -> list[str]:
    if len(text) <= _CHUNK_MAX_CHARS:
        return [text] if len(text) >= _MIN_CHUNK_CHARS else []
    chunks: list[str] = []
    start = 0
    total = len(text)
    while start < total:
        end = min(total, start + _CHUNK_MAX_CHARS)
        if end < total:
            split_at = text.rfind(". ", start + _CHUNK_MAX_CHARS // 2, end)
            if split_at == -1:
                split_at = text.rfind(" ", start + _CHUNK_MAX_CHARS // 2, end)
            if split_at > start:
                end = split_at + 1
        piece = text[start:end].strip()
        if len(piece) >= _MIN_CHUNK_CHARS:
            chunks.append(piece)
        if end >= total:
            break
        start = max(end - _CHUNK_OVERLAP_CHARS, start + 1)
    return chunks


def extract_pdf_page_count(pdf_path: Path) -> int:
    reader = PdfReader(str(pdf_path))
    if reader.is_encrypted:
        reader.decrypt("")
    return len(reader.pages)


def _extract_pdf_raw(pdf_path: Path) -> tuple[int, list[dict[str, Any]]]:
    reader = PdfReader(str(pdf_path))
    if reader.is_encrypted:
        try:
            reader.decrypt("")
        except Exception:
            logger.warning("uw_manual.decrypt_failed", filename=pdf_path.name)
            return 0, []

    page_count = len(reader.pages)
    records: list[dict[str, Any]] = []
    for idx, page in enumerate(reader.pages, start=1):
        try:
            raw_text = page.extract_text() or ""
        except Exception:
            continue
        normalized = _normalize_text(raw_text)
        if len(normalized) < _MIN_CHUNK_CHARS:
            continue
        for piece in _split_page_text(normalized):
            records.append(
                {
                    "filename": pdf_path.name,
                    "page": idx,
                    "text": piece,
                }
            )
    return page_count, records


def _overrides_signature(
    overrides: dict[str, ManualMetadataOverride] | None,
) -> tuple[tuple[Any, ...], ...]:
    if not overrides:
        return ()
    return tuple(
        (
            fname,
            ov.manual_id,
            ov.carrier,
            ov.line_category,
            ov.title,
            ov.edition,
            ov.is_active,
        )
        for fname, ov in sorted(overrides.items())
    )


class UnderwritingManualIndex:
    """Thread-safe BM25 index over Ontario underwriting manual PDFs."""

    def __init__(
        self,
        manuals_dir: Path | None = None,
        cache_path: Path | None = None,
    ) -> None:
        self._manuals_dir = manuals_dir
        self._cache_path = cache_path
        self._lock = threading.Lock()
        self._file_manifest: list[list[Any]] | None = None
        self._override_sig: tuple[tuple[Any, ...], ...] | None = None
        self._raw_page_counts: dict[str, int] = {}
        self._raw_records: list[dict[str, Any]] = []
        self._manuals: list[ManualInfo] = []
        self._chunks: list[ManualChunk] = []
        self._idf: dict[str, float] = {}
        self._avg_dl: float = 1.0
        self._postings: dict[str, list[int]] = {}

    def _resolve_manuals_dir(self) -> Path:
        return self._manuals_dir if self._manuals_dir is not None else get_uw_manuals_dir()

    def _resolve_cache_path(self) -> Path:
        return self._cache_path if self._cache_path is not None else get_uw_index_cache_path()

    def _compute_manifest(self, manuals_dir: Path) -> tuple[list[Path], list[list[Any]]]:
        if not manuals_dir.is_dir():
            return [], []
        pdfs = sorted(
            (p for p in manuals_dir.iterdir() if p.is_file() and p.suffix.lower() == ".pdf"),
            key=lambda p: p.name.lower(),
        )
        manifest: list[list[Any]] = []
        for pdf in pdfs:
            stat = pdf.stat()
            manifest.append([pdf.name, stat.st_size, stat.st_mtime_ns])
        return pdfs, manifest

    def _try_load_raw_cache(self, cache_path: Path, expected_manifest: list[list[Any]]) -> bool:
        if not cache_path.is_file():
            return False
        try:
            payload = json.loads(cache_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return False
        if not isinstance(payload, dict):
            return False
        if payload.get("version") != _INDEX_VERSION:
            return False
        if payload.get("manifest") != expected_manifest:
            return False
        page_counts = payload.get("page_counts")
        chunks_raw = payload.get("chunks")
        if not isinstance(page_counts, dict) or not isinstance(chunks_raw, list):
            return False
        self._raw_page_counts = {str(k): int(v) for k, v in page_counts.items()}
        self._raw_records = chunks_raw
        self._file_manifest = expected_manifest
        return True

    def _save_raw_cache(
        self,
        cache_path: Path,
        manifest: list[list[Any]],
        page_counts: dict[str, int],
        raw_records: list[dict[str, Any]],
    ) -> None:
        try:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            tmp_path = cache_path.with_suffix(".tmp")
            payload = {
                "version": _INDEX_VERSION,
                "manifest": manifest,
                "page_counts": page_counts,
                "chunks": raw_records,
            }
            tmp_path.write_text(json.dumps(payload), encoding="utf-8")
            tmp_path.replace(cache_path)
        except OSError as exc:
            logger.warning("uw_manual.cache_write_failed", error=str(exc))

    def _compile_with_overrides(
        self,
        overrides: dict[str, ManualMetadataOverride] | None,
    ) -> None:
        ov_map = overrides or {}
        chunks: list[ManualChunk] = []
        df: Counter[str] = Counter()
        postings: dict[str, list[int]] = {}
        chunk_counts_by_file: Counter[str] = Counter()
        total_len = 0

        for rec in self._raw_records:
            filename = str(rec.get("filename") or "")
            ov = ov_map.get(filename)
            if ov is not None and not ov.is_active:
                continue

            carrier = ov.carrier if ov is not None else infer_carrier_name(filename)
            line_cat = ov.line_category if ov is not None else infer_line_category(filename)
            title = ov.title if ov is not None else infer_manual_title(filename)
            manual_id = ov.manual_id if ov is not None else None

            text = str(rec.get("text") or "")
            tokens = _tokenize(text)
            if not tokens:
                continue
            tf = dict(Counter(tokens))
            idx = len(chunks)
            chunk = ManualChunk(
                carrier=carrier,
                line_category=line_cat,
                title=title,
                manual_id=manual_id,
                filename=filename,
                page=int(rec["page"]),
                text=text,
                tokens=tuple(tokens),
                tf=tf,
                length=len(tokens),
            )
            chunks.append(chunk)
            chunk_counts_by_file[filename] += 1
            total_len += chunk.length
            for tok in tf:
                df[tok] += 1
                postings.setdefault(tok, []).append(idx)

        manuals: list[ManualInfo] = []
        for filename, page_count in self._raw_page_counts.items():
            ov = ov_map.get(filename)
            if ov is not None and not ov.is_active:
                continue
            manuals.append(
                ManualInfo(
                    carrier=ov.carrier if ov is not None else infer_carrier_name(filename),
                    filename=filename,
                    page_count=page_count,
                    line_category=(
                        ov.line_category if ov is not None else infer_line_category(filename)
                    ),
                    title=ov.title if ov is not None else infer_manual_title(filename),
                    manual_id=ov.manual_id if ov is not None else None,
                    edition=ov.edition if ov is not None else None,
                    chunk_count=chunk_counts_by_file.get(filename, 0),
                )
            )

        n_docs = len(chunks)
        idf: dict[str, float] = {}
        for tok, freq in df.items():
            idf[tok] = math.log(1.0 + (n_docs - freq + 0.5) / (freq + 0.5))

        self._manuals = sorted(
            manuals,
            key=lambda m: (m.carrier.lower(), m.line_category.lower(), m.title.lower()),
        )
        self._chunks = chunks
        self._idf = idf
        self._avg_dl = (total_len / n_docs) if n_docs else 1.0
        self._postings = postings
        self._override_sig = _overrides_signature(overrides)

    def ensure_loaded(
        self,
        overrides: dict[str, ManualMetadataOverride] | None = None,
        *,
        force_rebuild: bool = False,
    ) -> None:
        manuals_dir = self._resolve_manuals_dir()
        pdfs, manifest = self._compute_manifest(manuals_dir)
        wanted_ov_sig = _overrides_signature(overrides)

        with self._lock:
            files_changed = force_rebuild or self._file_manifest != manifest
            if files_changed:
                cache_path = self._resolve_cache_path()
                if not force_rebuild and self._try_load_raw_cache(cache_path, manifest):
                    logger.info(
                        "uw_manual.raw_cache_loaded",
                        files=len(self._raw_page_counts),
                        chunks=len(self._raw_records),
                    )
                else:
                    page_counts: dict[str, int] = {}
                    raw_records: list[dict[str, Any]] = []
                    for pdf in pdfs:
                        pages, records = _extract_pdf_raw(pdf)
                        page_counts[pdf.name] = pages
                        raw_records.extend(records)
                    self._raw_page_counts = page_counts
                    self._raw_records = raw_records
                    self._file_manifest = manifest
                    if manifest:
                        self._save_raw_cache(cache_path, manifest, page_counts, raw_records)
                    logger.info(
                        "uw_manual.raw_index_built",
                        files=len(page_counts),
                        chunks=len(raw_records),
                    )
                self._compile_with_overrides(overrides)
            elif self._override_sig != wanted_ov_sig:
                self._compile_with_overrides(overrides)

    def list_manuals(
        self,
        overrides: dict[str, ManualMetadataOverride] | None = None,
    ) -> list[ManualInfo]:
        self.ensure_loaded(overrides)
        return list(self._manuals)

    def stats(
        self,
        overrides: dict[str, ManualMetadataOverride] | None = None,
    ) -> dict[str, int]:
        self.ensure_loaded(overrides)
        return {
            "active_manuals": len(self._manuals),
            "total_pages": sum(m.page_count for m in self._manuals),
            "total_chunks": len(self._chunks),
        }

    def search(
        self,
        query: str,
        *,
        carriers: list[str] | None = None,
        line_categories: list[str] | None = None,
        boost_carrier: str | None = None,
        boost_line_category: str | None = None,
        top_k: int = 8,
        overrides: dict[str, ManualMetadataOverride] | None = None,
    ) -> list[ManualSearchHit]:
        """Search underwriting manual chunks using Okapi BM25 + synonym expansion."""
        self.ensure_loaded(overrides)
        if not self._chunks or not query.strip():
            return []

        raw_tokens = _tokenize(query)
        if not raw_tokens:
            return []

        available_carriers = {m.carrier for m in self._manuals}

        allowed_carriers: set[str] | None = None
        if carriers:
            resolved = {
                match_carrier_name(c) or c.strip()
                for c in carriers
                if c and c.strip()
            }
            # Allow exact matches against custom admin-entered carrier names as well.
            allowed = {c for c in resolved if c in available_carriers}
            if allowed:
                allowed_carriers = allowed

        allowed_lines: set[str] | None = None
        if line_categories:
            cleaned_lines = {c.strip() for c in line_categories if c and c.strip() in VALID_LINE_CATEGORIES}
            if cleaned_lines:
                allowed_lines = cleaned_lines

        mentioned_carriers = detect_carriers_in_query(query, available_carriers)
        if allowed_carriers is None and mentioned_carriers:
            allowed_carriers = set(mentioned_carriers)

        resolved_boost = match_carrier_name(boost_carrier) if boost_carrier else None
        if not resolved_boost and boost_carrier and boost_carrier in available_carriers:
            resolved_boost = boost_carrier

        carrier_name_tokens: set[str] = set()
        for canonical, aliases in _CARRIER_PATTERNS:
            carrier_name_tokens.update(_tokenize(canonical))
            for alias in aliases:
                carrier_name_tokens.update(_tokenize(alias))

        core_tokens = [t for t in raw_tokens if t not in carrier_name_tokens] or raw_tokens

        term_weights: dict[str, float] = {}
        for tok in core_tokens:
            term_weights[tok] = max(term_weights.get(tok, 0.0), 1.0)
            for syn in _SYNONYM_MAP.get(tok, ()):
                if syn not in term_weights:
                    term_weights[syn] = 0.35

        candidate_indices: set[int] = set()
        for tok in term_weights:
            for idx in self._postings.get(tok, ()):
                candidate_indices.add(idx)

        if not candidate_indices:
            return []

        k1 = 1.5
        b = 0.75
        avg_dl = self._avg_dl
        query_lower = query.lower()
        opcf_codes = [m.group(1).lower() for m in _OPCF_RE.finditer(query)]
        bigrams = [
            f"{core_tokens[i]} {core_tokens[i + 1]}"
            for i in range(len(core_tokens) - 1)
        ]

        scored: list[tuple[float, int]] = []
        for idx in candidate_indices:
            chunk = self._chunks[idx]
            if allowed_carriers is not None and chunk.carrier not in allowed_carriers:
                continue
            if allowed_lines is not None and chunk.line_category not in allowed_lines:
                continue

            score = 0.0
            matched_core = 0
            dl_norm = 1.0 - b + b * (chunk.length / avg_dl)
            for tok, weight in term_weights.items():
                freq = chunk.tf.get(tok)
                if not freq:
                    continue
                if weight >= 1.0:
                    matched_core += 1
                idf = self._idf.get(tok, 0.0)
                score += weight * idf * ((freq * (k1 + 1.0)) / (freq + k1 * dl_norm))

            if score <= 0.0:
                continue

            if len(core_tokens) > 1 and matched_core > 1:
                score *= 1.0 + 0.12 * min(matched_core - 1, 5)

            lower_text = chunk.text.lower()
            for bg in bigrams:
                if bg in lower_text:
                    score *= 1.15
                    break

            for code in opcf_codes:
                if f"opcf {code}" in lower_text or f"opcf-{code}" in lower_text or f"opcf{code}" in lower_text:
                    score *= 1.35
                    break

            if "........" in chunk.text or ". . . . ." in chunk.text:
                score *= 0.45

            if (
                resolved_boost
                and allowed_carriers is None
                and chunk.carrier == resolved_boost
                and "compare" not in query_lower
            ):
                score *= 1.25

            if (
                boost_line_category
                and allowed_lines is None
                and chunk.line_category == boost_line_category
            ):
                score *= 1.4

            scored.append((score, idx))

        if not scored:
            return []

        scored.sort(key=lambda item: item[0], reverse=True)

        if allowed_carriers is not None and len(allowed_carriers) == 1:
            max_per_carrier = top_k
        elif allowed_carriers is not None and len(allowed_carriers) <= 3:
            max_per_carrier = max(2, math.ceil(top_k / len(allowed_carriers)) + 1)
        else:
            max_per_carrier = 2

        selected: list[ManualSearchHit] = []
        carrier_counts: Counter[str] = Counter()
        seen_pages: set[tuple[str, int]] = set()

        for score, idx in scored:
            chunk = self._chunks[idx]
            page_key = (chunk.filename, chunk.page)
            if page_key in seen_pages:
                continue
            if carrier_counts[chunk.carrier] >= max_per_carrier:
                continue
            seen_pages.add(page_key)
            carrier_counts[chunk.carrier] += 1
            selected.append(
                ManualSearchHit(
                    carrier=chunk.carrier,
                    filename=chunk.filename,
                    page=chunk.page,
                    excerpt=chunk.text,
                    score=round(score, 3),
                    line_category=chunk.line_category,
                    title=chunk.title,
                    manual_id=chunk.manual_id,
                )
            )
            if len(selected) >= top_k:
                break

        if len(selected) < top_k:
            for score, idx in scored:
                chunk = self._chunks[idx]
                page_key = (chunk.filename, chunk.page)
                if page_key in seen_pages:
                    continue
                seen_pages.add(page_key)
                selected.append(
                    ManualSearchHit(
                        carrier=chunk.carrier,
                        filename=chunk.filename,
                        page=chunk.page,
                        excerpt=chunk.text,
                        score=round(score, 3),
                        line_category=chunk.line_category,
                        title=chunk.title,
                        manual_id=chunk.manual_id,
                    )
                )
                if len(selected) >= top_k:
                    break

        return selected


_default_index = UnderwritingManualIndex()


def get_default_uw_index() -> UnderwritingManualIndex:
    return _default_index


def list_uw_manuals(
    overrides: dict[str, ManualMetadataOverride] | None = None,
) -> list[ManualInfo]:
    return _default_index.list_manuals(overrides)


def search_uw_manuals(
    query: str,
    *,
    carriers: list[str] | None = None,
    line_categories: list[str] | None = None,
    boost_carrier: str | None = None,
    boost_line_category: str | None = None,
    top_k: int = 8,
    overrides: dict[str, ManualMetadataOverride] | None = None,
) -> list[ManualSearchHit]:
    return _default_index.search(
        query,
        carriers=carriers,
        line_categories=line_categories,
        boost_carrier=boost_carrier,
        boost_line_category=boost_line_category,
        top_k=top_k,
        overrides=overrides,
    )
