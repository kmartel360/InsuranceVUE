"""Line-specific Home contract schemas for the shared rewrite lifecycle."""

from marshmallow import RAISE, Schema, fields, pre_load, validate, validates, validates_schema
from marshmallow import ValidationError as MarshmallowValidationError

from app.services.policy.rewrite_home.coverage_catalogue import (
    COVERAGES,
    ENDORSEMENTS,
    POLICY_TYPES,
)


_POLICY_TYPE_VALUES = [item["value"] for item in POLICY_TYPES]


class RewriteHomePropertyInputSchema(Schema):
    class Meta:
        unknown = RAISE

    risk_address = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=256))
    risk_city = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=100))
    risk_province = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=2))
    risk_postal_code = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=10))
    year_built = fields.Integer(allow_none=True, load_default=None, validate=validate.Range(min=1600, max=2100))
    construction_type = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=100))
    roof_type = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=100))
    roof_year = fields.Integer(allow_none=True, load_default=None, validate=validate.Range(min=1600, max=2100))
    square_footage = fields.Integer(allow_none=True, load_default=None, validate=validate.Range(min=0))
    num_stories = fields.Integer(allow_none=True, load_default=None, validate=validate.Range(min=0))
    num_full_baths = fields.Integer(allow_none=True, load_default=None, validate=validate.Range(min=0))
    num_half_baths = fields.Integer(allow_none=True, load_default=None, validate=validate.Range(min=0))
    occupancy_type = fields.String(
        allow_none=True, load_default=None,
        validate=validate.OneOf(["owner_occupied", "tenant_occupied", "seasonal"]),
    )
    structure_type = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=100))
    dwelling_occupied_since = fields.Date(allow_none=True, load_default=None)
    mortgage_count = fields.Integer(allow_none=True, load_default=None, validate=validate.Range(min=0))
    family_count = fields.Integer(allow_none=True, load_default=None, validate=validate.Range(min=0))
    number_of_units = fields.Integer(allow_none=True, load_default=None, validate=validate.Range(min=0))
    in_law_suite = fields.Boolean(allow_none=True, load_default=None)
    basement_present = fields.Boolean(allow_none=True, load_default=None)
    garage_type = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=100))
    garage_spaces = fields.Integer(allow_none=True, load_default=None, validate=validate.Range(min=0))
    basement_area_sqft = fields.Integer(allow_none=True, load_default=None, validate=validate.Range(min=0))
    finished_basement_percent = fields.Integer(
        allow_none=True, load_default=None, validate=validate.Range(min=0, max=100),
    )
    metres_to_hydrant = fields.Float(allow_none=True, load_default=None, validate=validate.Range(min=0))
    kilometres_to_firehall = fields.Float(allow_none=True, load_default=None, validate=validate.Range(min=0))
    coverage_type = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=100))
    single_limit = fields.Boolean(allow_none=True, load_default=None)
    replacement_cost_guaranteed = fields.Boolean(allow_none=True, load_default=None)
    dwelling_limit = fields.Decimal(allow_none=True, load_default=None, places=2, as_string=False, validate=validate.Range(min=0))
    detached_structures = fields.Decimal(allow_none=True, load_default=None, places=2, as_string=False, validate=validate.Range(min=0))
    improvements_limit = fields.Decimal(allow_none=True, load_default=None, places=2, as_string=False, validate=validate.Range(min=0))
    loss_assessment = fields.Decimal(allow_none=True, load_default=None, places=2, as_string=False, validate=validate.Range(min=0))
    unit_owners_protection = fields.Boolean(allow_none=True, load_default=None)
    contents_limit = fields.Decimal(allow_none=True, load_default=None, places=2, as_string=False, validate=validate.Range(min=0))
    contents_deductible = fields.Decimal(allow_none=True, load_default=None, places=2, as_string=False, validate=validate.Range(min=0))
    additional_living = fields.Decimal(allow_none=True, load_default=None, places=2, as_string=False, validate=validate.Range(min=0))
    liability_limit = fields.Decimal(allow_none=True, load_default=None, places=2, as_string=False, validate=validate.Range(min=0))
    base_deductible = fields.Decimal(allow_none=True, load_default=None, places=2, as_string=False, validate=validate.Range(min=0))
    water_damage_deductible = fields.Decimal(allow_none=True, load_default=None, places=2, as_string=False, validate=validate.Range(min=0))
    all_risk_contents = fields.Boolean(allow_none=True, load_default=None)
    all_peril_deductible = fields.Decimal(allow_none=True, load_default=None, places=2, as_string=False, validate=validate.Range(min=0))


class RewriteHomeCoverageInputSchema(Schema):
    class Meta:
        unknown = RAISE

    code = fields.String(required=True, validate=validate.Length(min=1, max=100))
    label = fields.String(required=True, validate=validate.Length(min=1, max=160))
    status = fields.String(required=True, validate=validate.OneOf(["included", "unavailable", "unknown"]))
    limit_amount = fields.Decimal(allow_none=True, load_default=None, places=2, as_string=False, validate=validate.Range(min=0))
    deductible = fields.Decimal(allow_none=True, load_default=None, places=2, as_string=False, validate=validate.Range(min=0))
    premium = fields.Decimal(allow_none=True, load_default=None, places=2, as_string=False, validate=validate.Range(min=0))
    source_pages = fields.List(fields.Integer(strict=True, validate=validate.Range(min=1)), load_default=list)
    notes = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=2000))


class RewriteHomeMortgageInputSchema(Schema):
    class Meta:
        unknown = RAISE

    name = fields.String(required=True, validate=validate.Length(min=1, max=256))
    address = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=1024))
    city = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=128))
    province = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=64))
    postal_code = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=32))

    @validates("name")
    def validate_name(self, value, **kwargs):
        if not value.strip():
            raise MarshmallowValidationError("Mortgage company name cannot be blank.")


class RewriteHomeLocationInputSchema(Schema):
    class Meta:
        unknown = RAISE

    location_id = fields.String(required=True, validate=validate.Length(min=1, max=64))
    policy_type = fields.String(required=True, validate=validate.OneOf(_POLICY_TYPE_VALUES))
    property = fields.Nested(RewriteHomePropertyInputSchema, required=True)
    coverages = fields.List(fields.Nested(RewriteHomeCoverageInputSchema), load_default=list)
    mortgages = fields.List(fields.Nested(RewriteHomeMortgageInputSchema), load_default=list)

    @validates_schema
    def validate_coverage_rows(self, data, **kwargs):
        policy_type = data["policy_type"]
        rows = data.get("coverages") or []
        data["coverages"] = rows
        aliases = {
            item["key"]: item.get("source_code", item["key"])
            for item in COVERAGES
            if item.get("source_code")
        }
        for item in ENDORSEMENTS:
            aliases[item["code"].lower()] = item.get("source_code", item["code"].lower())
        for row in rows:
            row["code"] = aliases.get(row["code"], row["code"])
        codes = [row["code"] for row in rows]
        if len(codes) != len(set(codes)):
            raise MarshmallowValidationError({"coverages": ["Coverage codes must be unique within the location."]})

        applicable = {}
        for item in COVERAGES:
            applicable[item.get("source_code", item["key"])] = item["applies_to"]
            applicable[item["key"]] = item["applies_to"]
        for item in ENDORSEMENTS:
            applicable[item.get("source_code", item["code"].lower())] = item["applies_to"]
            applicable[item["code"].lower()] = item["applies_to"]

        invalid = [
            row["code"] for row in rows
            if not row["code"].startswith("other:")
            and row["code"] in applicable
            and policy_type not in applicable[row["code"]]
        ]
        unknown = [
            row["code"] for row in rows
            if not row["code"].startswith("other:") and row["code"] not in applicable
        ]
        if invalid or unknown:
            errors = []
            if invalid:
                errors.append("These coverages do not apply to the selected policy type: " + ", ".join(invalid) + ".")
            if unknown:
                errors.append("Unclassified source coverages must use an other: code: " + ", ".join(unknown) + ".")
            raise MarshmallowValidationError({"coverages": errors})

        property_data = data["property"]
        rows_by_code = {row["code"]: row for row in rows}
        property_keys = {
            "dwelling": "dwelling_limit",
            "detached_structures": "detached_structures",
            "contents": "contents_limit",
            "additional_living": "additional_living",
            "liability": "liability_limit",
            "improvements": "improvements_limit",
            "loss_assessment": "loss_assessment",
            "contingent_liability": None,
            "unit_owners_protection": None,
        }
        for item in COVERAGES:
            if not item.get("required") or policy_type not in item["applies_to"]:
                continue
            code = item.get("source_code", item["key"])
            row = rows_by_code.get(code)
            if row is None:
                row = {
                    "code": code,
                    "label": item["label"],
                    "status": "included",
                    "limit_amount": None,
                    "deductible": None,
                    "premium": None,
                    "source_pages": [],
                    "notes": None,
                }
                rows.append(row)
                rows_by_code[code] = row
            else:
                row["status"] = "included"
            property_key = property_keys.get(code)
            if property_key:
                if row["limit_amount"] is None:
                    row["limit_amount"] = property_data.get(property_key)
                if property_data.get(property_key) is None:
                    property_data[property_key] = row["limit_amount"]
        if policy_type == "condo":
            property_data["unit_owners_protection"] = True


class PolicyRewriteHomeContractInputSchema(Schema):
    class Meta:
        unknown = RAISE

    schema_version = fields.Integer(load_default=2, strict=True, validate=validate.OneOf([2]))
    locations = fields.List(
        fields.Nested(RewriteHomeLocationInputSchema),
        required=True,
        validate=validate.Length(min=1),
    )

    @pre_load
    def migrate_single_location_contract(self, data, **kwargs):
        if not isinstance(data, dict) or "locations" in data:
            return data
        if "policy_type" not in data or "property" not in data:
            return data
        return {
            "schema_version": 2,
            "locations": [
                {
                    "location_id": "location-1",
                    "policy_type": data["policy_type"],
                    "property": data["property"],
                    "coverages": data.get("coverages", []),
                    "mortgages": data.get("mortgages", []),
                }
            ],
        }

    @validates_schema
    def validate_unique_location_ids(self, data, **kwargs):
        locations = data.get("locations") or []
        ids = [location["location_id"] for location in locations]
        if len(ids) != len(set(ids)):
            raise MarshmallowValidationError({
                "locations": ["Location IDs must be unique within the contract."],
            })