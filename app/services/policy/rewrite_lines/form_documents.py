"""Published-key document projection of frozen builder-form answers."""

from copy import deepcopy

from app.services import coverage_builder_rewrite_forms
from app.services.coverage_builder_rewrite import CoverageBuilderRewriteError
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError


_ADDRESS_PARTS = ("address1", "address2", "city", "province", "postal_code")


def build_form_documents(contract):
    form_id, number = contract.get("form_id"), contract.get("form_version")
    pinned = coverage_builder_rewrite_forms.get_published_version(form_id, number)
    if pinned is None:
        raise PolicyRewriteQuoteError("The published document-source form version was not found.", 409)
    try:
        form = coverage_builder_rewrite_forms.serialize_policy_version(pinned)
    except CoverageBuilderRewriteError as error:
        raise PolicyRewriteQuoteError(str(error), error.status_code) from error
    definitions = {}

    def define(path, label, kind):
        definitions[path] = {"path": path, "label": label, "type": kind}

    def read_fields(target, fields, answers, locked, path, item_id=None):
        for field in fields:
            key, kind = field.get("key"), field["type"]
            if not key or kind in {"label", "spacer", "member"}:
                continue
            field_id = f"{item_id}:{field['id']}" if item_id else field["id"]
            source = locked if field.get("source") else answers
            label = field.get("label") or key
            field_path = f"{path}.{key}"
            if kind == "address":
                target[key] = {}
                for part in _ADDRESS_PARTS:
                    define(f"{field_path}.{part}", f"{label} - {part.replace('_', ' ').title()}", "string")
                    target[key][part] = deepcopy(source.get(f"{field_id}:{part}"))
            else:
                define(field_path, label, {
                    "checkbox": "boolean", "checkbox_group": "array",
                    "currency": "currency", "number": "number", "date": "date",
                }.get(kind, "string"))
                target[key] = deepcopy(source.get(field_id, [] if kind == "checkbox_group" else None))

    def block_values(block, answers, locked, path):
        result = {}
        for section in block["definition"].get("sections") or []:
            for group in section.get("groups") or []:
                if group.get("kind") == "repeat":
                    key = group["repeat"]["key"]
                    define(f"{path}.{key}", group["repeat"]["item_label"], "array")
                    read_fields({}, group["fields"], {}, {}, f"{path}.{key}[]")
                    result[key] = []
                    for item_id in answers.get(f"{group['id']}:items") or []:
                        item = {}
                        read_fields(item, group["fields"], answers, locked, f"{path}.{key}[]", item_id)
                        result[key].append(item)
                elif group.get("kind") == "table":
                    table = group["table"]
                    for row in table["rows"]:
                        if row.get("type") == "spacer":
                            continue
                        key = row["key"]
                        result[key] = {}
                        included = row.get("included_checkbox", table["included_column"])
                        if included:
                            define(f"{path}.{key}.included", f"{row['label']} - Included", "boolean")
                            result[key]["included"] = answers.get(f"{row['id']}:included")
                        for column in [*table["columns"], *row.get("inputs", [])]:
                            if column["id"] in row.get("na_column_ids", []):
                                continue
                            column_key = column["key"]
                            define(
                                f"{path}.{key}.{column_key}", f"{row['label']} - {column['label']}",
                                column["type"] if column["type"] in {"number", "currency"} else "string",
                            )
                            answer_key = (
                                column["id"] if column in row.get("inputs", [])
                                else f"{row['id']}:{column['id']}"
                            )
                            result[key][column_key] = deepcopy(answers.get(answer_key))
                else:
                    read_fields(result, group.get("fields") or [], answers, locked, path)
        return result

    def scope_values(scope, answers, locked, selected, root):
        result = {}
        for page in [*form["pages"], *form["specialty_pages"]]:
            if page.get("scope", "policy") != scope:
                continue
            active = page["kind"] == "standard" or page["id"] in selected
            result[page["key"]] = {}
            for block in page["blocks"]:
                path = f"{root}.{page['key']}.{block['key']}"
                raw = (answers.get(page["id"]) or {}).get(block["id"]) or {} if active else {}
                frozen = (locked.get(page["id"]) or {}).get(block["id"]) or {} if active else {}
                result[page["key"]][block["key"]] = block_values(block, raw, frozen, path)
        return result

    define("contract.form.name", "Form Name", "string")
    define("contract.form.version", "Published Form Version", "number")
    define("contract.locations", "Locations", "array")
    for part in _ADDRESS_PARTS:
        define(f"contract.locations[].address.{part}", f"Location {part.replace('_', ' ').title()}", "string")
    policy = scope_values(
        "policy", contract.get("policy_answers") or {}, contract.get("policy_locked_answers") or {},
        contract.get("policy_specialty_pages") or [], "contract.policy_answers",
    )
    scope_values("location", {}, {}, [], "contract.locations[].answers")
    locations = []
    for location in contract.get("locations") or []:
        locations.append({
            "address": {part: deepcopy((location.get("address") or {}).get(part)) for part in _ADDRESS_PARTS},
            "answers": scope_values(
                "location", location.get("answers") or {}, location.get("locked_answers") or {},
                location.get("specialty_pages") or [], "contract.locations[].answers",
            ),
        })
    return {
        "form": {"name": form["name"], "version": number},
        "policy_answers": policy,
        "locations": locations,
    }, list(definitions.values())
