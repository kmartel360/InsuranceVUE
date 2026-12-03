"""Inspect and normalize AcroForms without changing their printed content."""

import argparse
import hashlib
import json
import logging
import os
import re
import subprocess
import tempfile
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from pypdf import PdfReader, PdfWriter
from pypdf.generic import DictionaryObject, NameObject, NumberObject, TextStringObject

logger = logging.getLogger(__name__)

_TYPES = {"/Tx": "Text", "/Btn": "Button", "/Ch": "Choice", "/Sig": "Signature"}
_RADIO = 1 << 15
_PDF_TRUTHY = frozenset({"yes", "true", "1", "on", "\u2612"})


def _named_fields(reader):
    def visit(reference, prefix="", inherited_type=None):
        field = reference.get_object()
        name = ".".join(part for part in (prefix, str(field.get("/T", ""))) if part)
        kind = field.get("/FT", inherited_type)
        children = [child.get_object() for child in field.get("/Kids", [])]
        named_children = [child for child in children if "/T" in child]
        if named_children:
            for child in named_children:
                yield from visit(child, name, kind)
        elif name and kind:
            yield name, field, kind, children or [field]

    root = reader._root_object if isinstance(reader, PdfWriter) else reader.trailer["/Root"]
    form = root.get("/AcroForm")
    if form:
        for reference in form.get_object().get("/Fields", []):
            yield from visit(reference)


def inspect_pdf(path):
    reader = PdfReader(path)
    if reader.is_encrypted:
        raise ValueError("Encrypted PDFs are not supported. Upload an unencrypted fillable PDF.")
    pages = {
        id(annotation.get_object()): number
        for number, page in enumerate(reader.pages, 1)
        for annotation in page.get("/Annots", [])
    }
    result = {}
    for name, field, kind, widgets in _named_fields(reader):
        if name in result:
            raise ValueError(f"Duplicate PDF field name: {name}.")
        options = []
        if kind == "/Btn":
            options = list(dict.fromkeys(
                str(state).removeprefix("/")
                for widget in widgets
                for state in widget.get("/AP", {}).get("/N", {})
            ))
        elif kind == "/Ch":
            options = [str(option[0] if isinstance(option, list) else option)
                       for option in field.get("/Opt", [])]
        checked = [option for option in options if option != "Off"]
        radio = kind == "/Btn" and (bool(int(field.get("/Ff", 0)) & _RADIO) or len(checked) > 1)
        result[name] = {
            "name": name, "type": _TYPES.get(kind, str(kind)),
            "options": options, "radio": radio,
            "pages": sorted({pages[id(widget)] for widget in widgets if id(widget) in pages}),
            "warnings": (
                ["Choice group is missing its PDF radio flag."]
                if radio and not int(field.get("/Ff", 0)) & _RADIO else []
            ) + (["Signature fields are not ordinary text fields."] if kind == "/Sig" else []),
        }
    return result


def normalize_pdf(source, destination, *, text_fields=()):
    source, destination = Path(source), Path(destination)
    if source.resolve() == destination.resolve():
        raise ValueError("Normalization must write a separate PDF; the original is never overwritten.")
    original_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    before = PdfReader(source)
    metadata = inspect_pdf(source)
    if set(text_fields) - metadata.keys():
        raise ValueError("A requested text-field repair does not exist in this PDF.")
    writer = PdfWriter(clone_from=str(source))
    changes = []
    for name, field, kind, widgets in _named_fields(writer):
        if name in text_fields:
            if kind != "/Sig" or field.get("/V") is not None:
                raise ValueError(f"{name}: text repair requires an unsigned, incorrectly typed Signature field.")
            field[NameObject("/FT")] = NameObject("/Tx")
            field[NameObject("/DA")] = TextStringObject(str(writer._root_object["/AcroForm"].get("/DA", "/Helv 0 Tf 0 g")))
            for widget in widgets:
                if "/FT" in widget:
                    widget[NameObject("/FT")] = NameObject("/Tx")
            changes.append({"field": name, "field_type_repaired": {"from": "Signature", "to": "Text"}})
            continue
        if kind != "/Btn":
            continue
        if field.get("/AA") or field.get("/A") or any(w.get("/AA") or w.get("/A") for w in widgets):
            raise ValueError(f"PDF field {name} has actions that require manual review before normalization.")
        info = metadata[name]
        replacements = {}
        for option in info["options"]:
            match = re.fullmatch(r"(yes|no)(?:_\d+)?", option, re.IGNORECASE)
            if match:
                replacements[option] = match[1].title()
        normalized = [replacements.get(option, option) for option in info["options"]]
        if len(set(normalized)) != len(normalized):
            raise ValueError(f"Normalizing {name} would merge distinct PDF choices.")
        replacements = {old: new for old, new in replacements.items() if old != new}
        repaired_radio = info["radio"] and not int(field.get("/Ff", 0)) & _RADIO
        if repaired_radio:
            field[NameObject("/Ff")] = NumberObject(int(field.get("/Ff", 0)) | _RADIO)
        for widget in widgets:
            appearance = widget.get("/AP", {}).get("/N")
            if isinstance(appearance, DictionaryObject) and replacements:
                renamed = DictionaryObject({
                    NameObject("/" + replacements.get(str(key).removeprefix("/"), str(key).removeprefix("/"))): value
                    for key, value in appearance.items()
                })
                widget["/AP"][NameObject("/N")] = renamed
        for node in [field, *widgets]:
            for key in ("/V", "/DV", "/AS"):
                old = str(node.get(key, "")).removeprefix("/")
                if old in replacements:
                    node[NameObject(key)] = NameObject("/" + replacements[old])
            if "/Opt" in node:
                for index, value in enumerate(node["/Opt"]):
                    if str(value) in replacements:
                        node["/Opt"][index] = TextStringObject(replacements[str(value)])
        if replacements or repaired_radio:
            changes.append({"field": name, "option_renames": replacements, "radio_flag_repaired": repaired_radio})
    writer.write(destination)
    after = PdfReader(destination)
    if len(before.pages) != len(after.pages) or set(metadata) != set(inspect_pdf(destination)):
        raise ValueError("Normalization changed the PDF's page or field inventory.")
    for first, second in zip(before.pages, after.pages):
        first_content, second_content = first.get_contents(), second.get_contents()
        if (first_content.get_data() if first_content else b"") != (second_content.get_data() if second_content else b""):
            raise ValueError("Normalization changed printed PDF content.")
    if hashlib.sha256(source.read_bytes()).hexdigest() != original_hash:
        raise ValueError("The original PDF changed during normalization.")
    return {"source_sha256": original_hash, "pages": len(after.pages), "fields": len(metadata), "changes": changes}


def _get_pdf_field_info(pdf_path: str) -> dict[str, dict]:
    """Parse full AcroForm field metadata from a PDF via pdftk dump_data_fields_utf8."""
    resolved = str(Path(pdf_path).resolve())
    info: dict[str, dict] = {}
    try:
        result = subprocess.run(
            ["pdftk", resolved, "dump_data_fields_utf8"],
            capture_output=True,
            text=True,
            timeout=30,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(
            "pdftk is not installed or not on PATH. "
            "Install pdftk-java on the server (Dockerfile already includes it)."
        ) from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("pdftk timed out while inspecting PDF form fields.") from exc

    if result.returncode != 0:
        raise RuntimeError(
            f"pdftk dump_data_fields_utf8 failed (exit {result.returncode}): {result.stderr.strip()}"
        )

    current: dict[str, Any] = {}
    for line in result.stdout.splitlines():
        if line.startswith("---"):
            if current.get("name"):
                info[current["name"]] = {
                    "type": current.get("type", "Text"),
                    "state_options": current.get("state_options", []),
                    "value": current.get("value", ""),
                }
            current = {}
        elif line.startswith("FieldType:"):
            current["type"] = line.split(":", 1)[1].strip()
        elif line.startswith("FieldName:"):
            current["name"] = line.split(":", 1)[1].strip()
        elif line.startswith("FieldValue:"):
            current["value"] = line.split(":", 1)[1].strip()
        elif line.startswith("FieldStateOption:"):
            current.setdefault("state_options", []).append(line.split(":", 1)[1].strip())
    if current.get("name"):
        info[current["name"]] = {
            "type": current.get("type", "Text"),
            "state_options": current.get("state_options", []),
            "value": current.get("value", ""),
        }
    return info


def fill_pdf_form(
    template_path: str,
    context: dict[str, Any],
    output_path: str,
    *,
    flatten: bool = True,
) -> None:
    """Fill a PDF AcroForm using pdftk + fdfgen and write the output PDF."""
    try:
        from fdfgen import forge_fdf
    except ImportError as exc:
        raise RuntimeError("fdfgen is not installed. Add 'fdfgen' to requirements.txt.") from exc

    field_info = _get_pdf_field_info(template_path)

    fields = []
    for name, value in context.items():
        info = field_info.get(name, {})
        field_type = info.get("type", "Text")
        state_options = info.get("state_options", [])

        if field_type == "Button":
            val_str = str(value).strip() if value is not None else ""
            matching_option = next(
                (
                    s
                    for s in state_options
                    if s.lower() == val_str.lower() and s.lower() != "off"
                ),
                None,
            )
            if matching_option:
                fields.append((name, matching_option))
            else:
                checked_val = next((s for s in state_options if s.lower() != "off"), "Yes")
                is_truthy = (value is True) or (val_str.lower() in _PDF_TRUTHY)
                fields.append((name, checked_val if is_truthy else "Off"))
        elif value is None:
            fields.append((name, ""))
        elif isinstance(value, bool):
            fields.append((name, str(value)))
        else:
            fields.append((name, str(value)))

    fdf_data = forge_fdf("", fields, [], [], [])

    with tempfile.NamedTemporaryFile(suffix=".fdf", delete=False) as fdf_file:
        fdf_path = fdf_file.name
        fdf_file.write(fdf_data)

    resolved_template = str(Path(template_path).resolve())
    resolved_output = str(Path(output_path).resolve())
    try:
        result = subprocess.run(
            [
                "pdftk",
                resolved_template,
                "fill_form",
                fdf_path,
                "output",
                resolved_output,
                *(["flatten"] if flatten else []),
            ],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if result.returncode != 0:
            raise RuntimeError(
                f"pdftk failed (exit {result.returncode}): {result.stderr.strip()}"
            )
    except FileNotFoundError as exc:
        raise RuntimeError(
            "pdftk is not installed or not on PATH. "
            "Install pdftk-java on the server (Dockerfile already includes it)."
        ) from exc
    finally:
        if os.path.exists(fdf_path):
            os.remove(fdf_path)


def roundtrip_options(path):
    """Test every actual choice using the same pdftk renderer used in production."""
    fields = inspect_pdf(path)
    options = {name: [value for value in info["options"] if value != "Off"]
               for name, info in fields.items() if info["type"] in {"Button", "Choice"}}
    if any(not values for values in options.values()):
        missing = ", ".join(name for name, values in options.items() if not values)
        raise ValueError(f"PDF choice fields have no readable stored options: {missing}.")
    tested = 0
    with tempfile.TemporaryDirectory(prefix="pdf-option-validation-") as directory:
        for index in range(max(map(len, options.values()), default=0)):
            values = {name: choices[index] for name, choices in options.items() if index < len(choices)}
            output = Path(directory) / f"options-{index}.pdf"
            fill_pdf_form(str(path), values, str(output), flatten=False)
            saved = PdfReader(output).get_fields()
            for name, expected in values.items():
                actual = str(saved[name].get("/V", ""))
                if fields[name]["type"] == "Button":
                    actual = actual.removeprefix("/")
                if actual != expected:
                    raise ValueError(f"PDF option roundtrip failed for {name}: expected {expected}, received {actual}.")
                tested += 1
    return tested


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--normalize-copy", type=Path)
    parser.add_argument("--text-field", action="append", default=[], help="Explicitly repair a verified unsigned Signature field that is actually a text box.")
    parser.add_argument("--roundtrip", action="store_true", help="Require pdftk and test every stored choice.")
    parser.add_argument("--report", type=Path)
    parser.add_argument("--mappings", type=Path, help="Validate reviewed field_mappings against a prebuilt source.")
    parser.add_argument("--context", type=Path, help="Roundtrip mappings with explicit document-context QA data; never included in the report.")
    arguments = parser.parse_args()
    report = {}
    path = arguments.pdf
    if arguments.normalize_copy:
        report["normalization"] = normalize_pdf(path, arguments.normalize_copy, text_fields=arguments.text_field)
        path = arguments.normalize_copy
    elif arguments.text_field:
        raise ValueError("Text-field repairs require --normalize-copy; originals are never overwritten.")
    report["pdf_fields"] = list(inspect_pdf(path).values())
    if not report["pdf_fields"]:
        raise ValueError("The PDF has no readable AcroForm fields.")
    if arguments.mappings:
        from app.services.policy.rewrite_documents import service
        from app.services.policy.rewrite_documents.mapping import validate_mapping_rule
        configuration = json.loads(arguments.mappings.read_text())
        contract_type = configuration.get("contract_type")
        if contract_type not in {"auto", "home", "commercial", "garage_auto"}:
            raise ValueError("Offline mapping validation needs an explicit prebuilt contract_type; validate builder Forms in the application.")
        mappings = {
            name: (value if isinstance(value, str) else validate_mapping_rule(value))
            for name, value in configuration["field_mappings"].items()
        }
        purpose = configuration.get("purpose", "insurer_form")
        service._validate_mappings(mappings, "pdf_form", purpose, configuration.get("input_fields", []))
        service._validate_mapping_sources(configuration, mappings, configuration.get("input_fields", []))
        service._validate_pdf_targets(path, mappings)
        report["validated_mappings"] = len(mappings)
        if arguments.context:
            from app.services.policy.rewrite_documents.mapping import pdf_values
            template = SimpleNamespace(
                field_mappings=mappings, file_type="pdf_form",
                input_fields=configuration.get("input_fields", []),
            )
            context = {
                "data": json.loads(arguments.context.read_text()),
                "fields": service.build_field_catalogue(contract_type=contract_type)["fields"],
            }
            target_metadata = inspect_pdf(path)
            values = pdf_values(service._pdf_context(template, context), target_metadata)
            with tempfile.TemporaryDirectory(prefix="pdf-mapping-validation-") as directory:
                output = Path(directory) / "mapped.pdf"
                fill_pdf_form(str(path), values, str(output), flatten=False)
                saved = PdfReader(output).get_fields()
                for name, value in values.items():
                    actual = str(saved[name].get("/V", ""))
                    if target_metadata[name]["type"] == "Button":
                        actual = actual.removeprefix("/")
                    expected = "" if value is None else str(value)
                    if actual != expected and not (expected == "Off" and actual == ""):
                        raise ValueError(f"Mapped value roundtrip failed for PDF field {name}.")
            report["mapped_value_roundtrips_passed"] = len(values)
    elif arguments.context:
        raise ValueError("--context requires --mappings.")
    if arguments.roundtrip:
        report["option_roundtrips_passed"] = roundtrip_options(path)
    if arguments.report:
        arguments.report.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: value for key, value in report.items() if key != "pdf_fields"}, indent=2))
    print(f"Inspected {len(report['pdf_fields'])} fields.")


if __name__ == "__main__":
    main()
