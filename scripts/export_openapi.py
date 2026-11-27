#!/usr/bin/env python3
"""Export the FastAPI OpenAPI 3.1 schema to JSON without needing a live database.

Usage:
    .venv/bin/python scripts/export_openapi.py
    .venv/bin/python scripts/export_openapi.py --check
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

DEFAULT_OUTPUT = REPO_ROOT / "frontend-primevue" / "openapi.json"


def render_openapi_json() -> str:
    from app.asgi import build_openapi_schema

    schema = build_openapi_schema()
    return json.dumps(schema, indent=2, sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Export FastAPI OpenAPI JSON schema.")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"Target JSON path (default: {DEFAULT_OUTPUT})",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Exit non-zero if the existing file differs from the live FastAPI schema.",
    )
    args = parser.parse_args(argv)
    rendered = render_openapi_json()

    if args.check:
        if not args.output.exists():
            print(f"OpenAPI spec missing at {args.output}. Run scripts/export_openapi.py.", file=sys.stderr)
            return 1
        current = args.output.read_text(encoding="utf-8")
        if current != rendered:
            print(
                f"OpenAPI spec drift detected in {args.output}. "
                "Run `pnpm --dir frontend-primevue run api:types` to regenerate.",
                file=sys.stderr,
            )
            return 1
        print(f"OpenAPI spec up to date: {args.output}")
        return 0

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(rendered, encoding="utf-8")
    print(f"Wrote OpenAPI spec to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
