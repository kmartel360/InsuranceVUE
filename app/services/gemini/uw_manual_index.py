"""Ontario Underwriting Manual PDF indexer and BM25 retriever.

Indexes PDF underwriting manuals stored in ``docs/uw/`` (or ``UW_MANUALS_DIR``),
caches extracted page chunks on disk in ``instance/uw_manual_index.json`` with a
file-manifest fingerprint so additions or updates automatically rebuild, and
provides fast, deterministic BM25 retrieval with carrier filtering and
diversity balancing.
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

_INDEX_VERSION = 1
_CHUNK_MAX_CHARS = 1350
_CHUNK_OVERLAP_CHARS = 180
_MIN_CHUNK_CHARS = 40

_TOKEN_RE = re.compile(r"[a-z0-9]+")
_WHITESPACE_RE = re.compile(r"\s+")
_OPCF_RE = re.compile(r"\bopcf[\s\-]*([0-9]+[a-z]?)\b", re.IGNORECASE)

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
)

# Domain-specific synonym groups for Ontario auto & general underwriting search.
_SYNONYM_GROUPS: tuple[tuple[str, ...], ...] = (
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
)

_SYNONYM_MAP: dict[str, set[str]] = {}
for _group in _SYNONYM_GROUPS:
    for _term in _group:
        _SYNONYM_MAP.setdefault(_term, set()).update(_group)
        _SYNONYM_MAP[_term].discard(_term)


@dataclass(frozen=True)
class ManualInfo:
    carrier: str
    filename: str
    page_count: int


@dataclass(frozen=True)
class ManualChunk:
    carrier: str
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
    # Normalize OPCF references ("OPCF 43", "OPCF-44R") into both "opcf" and "opcf43" tokens
    augmented = _OPCF_RE.sub(lambda m: f" opcf opcf{m.group(1).lower()} {m.group(1).lower()} ", text)
    # Normalize common hyphenated insurance terms
    augmented = re.sub(r"\bat[\s\-]+fault\b", " atfault at fault ", augmented, flags=re.IGNORECASE)
    augmented = re.sub(
        r"\bnon[\s\-]+payment\b", " nonpayment non payment ", augmented, flags=re.IGNORECASE
    )
    augmented = re.sub(
        r"\bnon[\s\-]+owned\b", " nonowned non owned ", augmented, flags=re.IGNORECASE
    )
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
            # Try to break cleanly near a sentence or word boundary.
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


def _extract_pdf_chunks(pdf_path: Path) -> tuple[ManualInfo, list[dict[str, Any]]]:
    carrier = infer_carrier_name(pdf_path.name)
    reader = PdfReader(str(pdf_path))
    if reader.is_encrypted:
        try:
            reader.decrypt("")
        except Exception:
            logger.warning("uw_manual.decrypt_failed", filename=pdf_path.name)
            return ManualInfo(carrier=carrier, filename=pdf_path.name, page_count=0), []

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
                    "carrier": carrier,
                    "filename": pdf_path.name,
                    "page": idx,
                    "text": piece,
                }
            )
    return ManualInfo(carrier=carrier, filename=pdf_path.name, page_count=page_count), records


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
        self._fingerprint: list[list[Any]] | None = None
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

    def _compile_chunks(self, manuals: list[ManualInfo], raw_records: list[dict[str, Any]]) -> None:
        chunks: list[ManualChunk] = []
        df: Counter[str] = Counter()
        postings: dict[str, list[int]] = {}
        total_len = 0

        for rec in raw_records:
            text = str(rec.get("text") or "")
            tokens = _tokenize(text)
            if not tokens:
                continue
            tf = dict(Counter(tokens))
            idx = len(chunks)
            chunk = ManualChunk(
                carrier=str(rec["carrier"]),
                filename=str(rec["filename"]),
                page=int(rec["page"]),
                text=text,
                tokens=tuple(tokens),
                tf=tf,
                length=len(tokens),
            )
            chunks.append(chunk)
            total_len += chunk.length
            for tok in tf:
                df[tok] += 1
                postings.setdefault(tok, []).append(idx)

        n_docs = len(chunks)
        idf: dict[str, float] = {}
        for tok, freq in df.items():
            # Standard Okapi BM25 IDF with +1 smoothing to stay strictly positive.
            idf[tok] = math.log(1.0 + (n_docs - freq + 0.5) / (freq + 0.5))

        self._manuals = sorted(manuals, key=lambda m: (m.carrier.lower(), m.filename.lower()))
        self._chunks = chunks
        self._idf = idf
        self._avg_dl = (total_len / n_docs) if n_docs else 1.0
        self._postings = postings

    def _try_load_cache(self, cache_path: Path, expected_manifest: list[list[Any]]) -> bool:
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
        manuals_raw = payload.get("manuals")
        chunks_raw = payload.get("chunks")
        if not isinstance(manuals_raw, list) or not isinstance(chunks_raw, list):
            return False
        manuals = [
            ManualInfo(
                carrier=str(m["carrier"]),
                filename=str(m["filename"]),
                page_count=int(m["page_count"]),
            )
            for m in manuals_raw
            if isinstance(m, dict)
        ]
        self._compile_chunks(manuals, chunks_raw)
        self._fingerprint = expected_manifest
        return True

    def _save_cache(
        self,
        cache_path: Path,
        manifest: list[list[Any]],
        manuals: list[ManualInfo],
        raw_records: list[dict[str, Any]],
    ) -> None:
        try:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            tmp_path = cache_path.with_suffix(".tmp")
            payload = {
                "version": _INDEX_VERSION,
                "manifest": manifest,
                "manuals": [
                    {
                        "carrier": m.carrier,
                        "filename": m.filename,
                        "page_count": m.page_count,
                    }
                    for m in manuals
                ],
                "chunks": raw_records,
            }
            tmp_path.write_text(json.dumps(payload), encoding="utf-8")
            tmp_path.replace(cache_path)
        except OSError as exc:
            logger.warning("uw_manual.cache_write_failed", error=str(exc))

    def ensure_loaded(self) -> None:
        manuals_dir = self._resolve_manuals_dir()
        pdfs, manifest = self._compute_manifest(manuals_dir)
        with self._lock:
            if self._fingerprint == manifest:
                return
            cache_path = self._resolve_cache_path()
            if self._try_load_cache(cache_path, manifest):
                logger.info(
                    "uw_manual.index_loaded_cache",
                    manuals=len(self._manuals),
                    chunks=len(self._chunks),
                )
                return

            manuals: list[ManualInfo] = []
            raw_records: list[dict[str, Any]] = []
            for pdf in pdfs:
                info, records = _extract_pdf_chunks(pdf)
                manuals.append(info)
                raw_records.extend(records)

            self._compile_chunks(manuals, raw_records)
            self._fingerprint = manifest
            if manifest:
                self._save_cache(cache_path, manifest, self._manuals, raw_records)
            logger.info(
                "uw_manual.index_built",
                manuals=len(self._manuals),
                chunks=len(self._chunks),
            )

    def list_manuals(self) -> list[ManualInfo]:
        self.ensure_loaded()
        return list(self._manuals)

    def search(
        self,
        query: str,
        *,
        carriers: list[str] | None = None,
        boost_carrier: str | None = None,
        top_k: int = 8,
    ) -> list[ManualSearchHit]:
        """Search underwriting manual chunks using Okapi BM25 + synonym expansion."""
        self.ensure_loaded()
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
            resolved = {c for c in resolved if c in available_carriers}
            if resolved:
                allowed_carriers = resolved

        # If the caller didn't explicitly filter carriers, check whether the user
        # named specific carrier(s) in their question.
        mentioned_carriers = detect_carriers_in_query(query, available_carriers)
        if allowed_carriers is None and mentioned_carriers:
            allowed_carriers = set(mentioned_carriers)

        resolved_boost = match_carrier_name(boost_carrier) if boost_carrier else None

        # Remove carrier-name tokens from pure BM25 term weights if they were
        # already used to filter carriers (avoids scoring cover pages over actual rules).
        carrier_name_tokens: set[str] = set()
        for canonical, aliases in _CARRIER_PATTERNS:
            carrier_name_tokens.update(_tokenize(canonical))
            for alias in aliases:
                carrier_name_tokens.update(_tokenize(alias))

        core_tokens = [t for t in raw_tokens if t not in carrier_name_tokens] or raw_tokens

        # Build weighted query terms: core tokens (1.0) + light synonym expansion (0.35).
        term_weights: dict[str, float] = {}
        for tok in core_tokens:
            term_weights[tok] = max(term_weights.get(tok, 0.0), 1.0)
            for syn in _SYNONYM_MAP.get(tok, ()):
                if syn not in term_weights:
                    term_weights[syn] = 0.35

        # Candidate chunk indices from inverted postings.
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

        # Extract meaningful 2-word phrases from core tokens for exact phrase bonus.
        bigrams = [
            f"{core_tokens[i]} {core_tokens[i + 1]}"
            for i in range(len(core_tokens) - 1)
        ]

        scored: list[tuple[float, int]] = []
        for idx in candidate_indices:
            chunk = self._chunks[idx]
            if allowed_carriers is not None and chunk.carrier not in allowed_carriers:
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

            # Coverage bonus when multiple distinct core query concepts match.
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

            # Slight penalty for table-of-contents style pages with dense dot leaders.
            if "........" in chunk.text or ". . . . ." in chunk.text:
                score *= 0.45

            # Mild boost for active policy's insurer when user hasn't explicitly narrowed carriers.
            if (
                resolved_boost
                and allowed_carriers is None
                and chunk.carrier == resolved_boost
                and "compare" not in query_lower
            ):
                score *= 1.25

            scored.append((score, idx))

        if not scored:
            return []

        scored.sort(key=lambda item: item[0], reverse=True)

        # Diversify results across carriers and avoid repeating the exact same page.
        # If restricted to 1 carrier, allow up to top_k from it; across multiple carriers,
        # cap per-carrier hits so brokers get a balanced cross-carrier view.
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
                )
            )
            if len(selected) >= top_k:
                break

        # If diversity capping left room (e.g., only 1 carrier had matches), backfill cleanly.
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
                    )
                )
                if len(selected) >= top_k:
                    break

        return selected


_default_index = UnderwritingManualIndex()


def get_default_uw_index() -> UnderwritingManualIndex:
    return _default_index


def list_uw_manuals() -> list[ManualInfo]:
    return _default_index.list_manuals()


def search_uw_manuals(
    query: str,
    *,
    carriers: list[str] | None = None,
    boost_carrier: str | None = None,
    top_k: int = 8,
) -> list[ManualSearchHit]:
    return _default_index.search(
        query,
        carriers=carriers,
        boost_carrier=boost_carrier,
        top_k=top_k,
    )
