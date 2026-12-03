"""Applied Rating Services endorsement package (PAK) definitions and parser."""

import re


# Canonical PAK combinations from Applied Rating Services <PAKInfo>.
# Item codes are normalized to uppercase (e.g. 43a -> 43A, 43r -> 43R).
PAK_DEFINITIONS: dict[str, tuple[tuple[str, ...], ...]] = {
    "PAK1": (("20", "35", "43"), ("20", "35", "43A"), ("20", "35", "43R")),
    "PAK2": (("27", "35", "43"), ("27", "35", "43A"), ("27", "35", "43R")),
    "PAK3": (("20", "43"), ("20", "43A"), ("20", "43R")),
    "PAK4": (("20", "35"),),
    "PAK5": (("20", "27", "43"), ("20", "27", "43A"), ("20", "27", "43R")),
    "PAK6": (("20", "27"),),
    "PAK7": (("20", "27", "34"), ("20", "27", "35")),
    "PAK8": (("20", "27", "35", "43"), ("20", "27", "35", "43A"), ("20", "27", "35", "43R")),
    "PAK9": (("20", "27", "35"), ("20", "27", "35", "45")),
    "PAK10": (("2", "20", "43"), ("2", "20", "43A"), ("2", "20", "43R")),
    "PAK11": (("2", "20A", "27", "34"), ("2", "20", "27", "34")),
    "PAK12": (("2", "20", "27", "34"),),
    "PAK13": (("2", "20", "27"),),
    "PAK14": (("2", "20", "27", "43"), ("2", "20", "27", "43A"), ("2", "20", "27", "43R")),
    "PAKC1": (("ACCW", "20", "26"),),
    "PAKC2": (("ACCW", "33"),),
    "EVP": (("2", "27", "35"),),
}

PAK_CODES: tuple[str, ...] = tuple(PAK_DEFINITIONS.keys())

PAK_ITEM_TO_COVERAGE_CODE: dict[str, str] = {
    "20": "loss_of_use",
    "20A": "loss_of_use",
    "27": "opcf27",
    "43": "opcf_43",
    "43A": "opcf_43",
    "43R": "opcf_43",
    "ACCW": "accident_forgiveness",
}

_PAK_CODE_RE = re.compile(r"\b(PAKC[12]|PAK(?:1[0-4]|[1-9])|EVP)\b", re.I)
_SKIP_LINE_RE = re.compile(
    r"^\s*(?:[\u25a0\u25cf\u25b2*]|Disclaimer|Prepared\b|Provided\s+by\b|Applied\s+Ref|"
    r"Policy\s+#|Vehicle\s+\d+\s+of\s+\d+|Driver\s+\d+\s+of\s+\d+|"
    r"Operator\b|Annual\s+Premium\b|Total\s+Premium\b|0%\s+Tax\b)",
    re.I,
)
_SECTION_END_RE = re.compile(
    r"^\s*(?:Annual\s+Premium\b|Total\s+Premium\b|0%\s+Tax\b|Optional\s+Accident\s+Benefits\b|"
    r"Operator\b|Applied\s+Ref\b|Prepared\b|Provided\s+by\b|nwodkaerB\b|\d+\s+of\s+\d+\s*\|)",
    re.I,
)
_SUB_ITEM_NUM_RE = re.compile(r"^\s*(?:#|OPCF\s*)?(\d+[AR]?)\b", re.I)
_SUB_ITEM_ACCW_RE = re.compile(
    r"^\s*(?:ACCW\b|Accident\s+Waiver\b|Forgive\s*&\s*Forget\b|Claims\s+Forgiveness\b)",
    re.I,
)


def coverage_codes_for_items(items: list[str] | tuple[str, ...]) -> list[str]:
    """Map Applied PAK item codes to deduplicated system coverage_codes."""
    codes: list[str] = []
    for item in items:
        mapped = PAK_ITEM_TO_COVERAGE_CODE.get(item.upper())
        if mapped and mapped not in codes:
            codes.append(mapped)
    return codes


def _subline_item_code(line: str, allowed_items: set[str]) -> str | None:
    if "ACCW" in allowed_items and _SUB_ITEM_ACCW_RE.match(line):
        return "ACCW"
    match = _SUB_ITEM_NUM_RE.match(line)
    if not match:
        return None
    token = match.group(1).upper()
    if token in allowed_items:
        return token
    # Allow base number match when combo specifies e.g. 43/43A/43R or 20/20A.
    digits = re.sub(r"[A-Z]+$", "", token)
    if digits in allowed_items:
        return digits
    return None


def _label_item_tokens(label: str | None, allowed_items: set[str]) -> set[str]:
    if not label:
        return set()
    found = set()
    for token in re.findall(r"\b(?:ACCW|\d+[AR]?)\b", label, re.I):
        upper = token.upper()
        if upper in allowed_items:
            found.add(upper)
    return found


def _resolve_combo(
    code: str,
    observed_items: list[str],
    label: str | None,
) -> list[str]:
    combos = PAK_DEFINITIONS[code]
    if len(combos) == 1:
        return list(combos[0])

    allowed = {item for combo in combos for item in combo}
    observed_set = {item.upper() for item in observed_items}
    label_set = _label_item_tokens(label, allowed)
    evidence = observed_set | label_set

    if not evidence:
        return list(combos[0])

    def score(indexed_combo: tuple[int, tuple[str, ...]]) -> tuple[int, int, int, int]:
        idx, combo = indexed_combo
        combo_set = set(combo)
        exact_observed = len(observed_set & combo_set)
        exact_all = len(evidence & combo_set)
        # Prefer exact match on observed count (so PAK9 without #45 stays 3 items,
        # while PAK9 with #45 selects the 4-item combo).
        extra_unobserved = len(combo_set - evidence)
        return (exact_observed, exact_all, -extra_unobserved, -idx)

    best_combo = max(enumerate(combos), key=score)[1]
    return list(best_combo)


def extract_endorsement_packages(
    text: str,
    *,
    op_cols: int = 1,
    extract_premiums: bool = False,
    line_premium_fn=None,
) -> tuple[list[dict], list[str], set[int]]:
    """Extract structured PAK entries, raw PAK lines, and consumed sub-line indices.

    Returns ``(packages, raw_lines, consumed_subline_indices)``.
    """
    if not text:
        return [], [], set()

    lines = text.splitlines()
    packages_by_code: dict[str, dict] = {}
    raw_lines: list[str] = []
    consumed_sublines: set[int] = set()

    for idx, line in enumerate(lines):
        stripped = line.strip()
        if not stripped or _SKIP_LINE_RE.match(stripped):
            continue
        match = _PAK_CODE_RE.search(stripped)
        if not match:
            continue

        code = match.group(1).upper()
        combos = PAK_DEFINITIONS[code]
        allowed_items = {item for combo in combos for item in combo}
        prem = (
            line_premium_fn(stripped, op_cols)
            if (extract_premiums and line_premium_fn is not None)
            else None
        )

        # Look ahead for immediately following sub-endorsement rows belonging to this PAK.
        observed: list[str] = []
        sub_indices: list[int] = []
        for j in range(idx + 1, len(lines)):
            sub = lines[j].strip()
            if not sub or _SECTION_END_RE.match(sub) or _PAK_CODE_RE.search(sub):
                break
            if extract_premiums and line_premium_fn is not None and line_premium_fn(sub, op_cols) is not None:
                break
            item = _subline_item_code(sub, allowed_items)
            if item is None:
                break
            observed.append(item)
            sub_indices.append(j)

        # Guard against accidental "EVP" prose matches when not backed by a rated
        # premium or matching sub-endorsement rows.
        if code == "EVP" and prem is None and not observed and not re.search(r"\bInc\.", stripped[match.end():], re.I):
            continue

        label = stripped[:match.start()].strip(" -|:\t") or None
        items = _resolve_combo(code, observed, label)
        entry = {
            "code": code,
            "label": label,
            "items": items,
            "coverage_codes": coverage_codes_for_items(items),
            "quoted_premium": prem,
        }

        consumed_sublines.update(sub_indices)
        if stripped not in raw_lines:
            raw_lines.append(stripped)

        existing = packages_by_code.get(code)
        if existing is None:
            packages_by_code[code] = entry
        else:
            # Never overwrite a rated premium with None; preserve premium when merging better item evidence.
            if existing["quoted_premium"] is None and entry["quoted_premium"] is not None:
                packages_by_code[code] = entry
            elif len(observed) > 0 and existing["items"] != entry["items"]:
                if entry["quoted_premium"] is None and existing["quoted_premium"] is not None:
                    entry = {**entry, "quoted_premium": existing["quoted_premium"]}
                packages_by_code[code] = entry

    return list(packages_by_code.values()), raw_lines, consumed_sublines
