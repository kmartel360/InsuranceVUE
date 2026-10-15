"""
One-time migration: split TemplateSection 41 ("Property Coverage") into two steps —
location-scoped coverages stay on step 41 (renamed "Location Coverages"), and the
business-wide coverages that were bundled in with it move to a new step 43
("Non-Location Coverages").

Rationale: step 41 mixed per-building coverages (Building/Condo/EDP/Sign Floater,
which conceptually belong per physical location) with whole-business coverages
(Business Interruption/Equipment Breakdown/Legal/Cyber/Crime). Splitting them is a
prerequisite for a future step-level "repeat this step once per location" feature.

Does NOT touch any CommercialPolicyCoverage.coverage_data — fields are keyed by
FormComponent.code, not step id, so all existing data is preserved untouched.

Usage:
    python migrate_split_property_coverage_step.py           # dry run (default)
    python migrate_split_property_coverage_step.py --apply    # commit changes
"""
import sys
import json
from sqlalchemy.orm.attributes import flag_modified

from app import create_app
import models

STEP_41_ID = 41
LOCATION_COMPONENT_IDS = [322, 324, 325, 326]  # Building, Condo, EDP, Sign Floater
NON_LOCATION_COMPONENT_IDS = [339, 340, 344, 343, 341]  # Business Interruption, Equipment Breakdown, Legal, Cyber, Crime

STEP_41_NEW_NAME = "Location Coverages"
NEW_STEP_NAME = "Non-Location Coverages"
NEW_STEP_CODE = "non_location_coverages"

COVERAGE_TEMPLATE_IDS = [16, 18]


def main():
    apply = "--apply" in sys.argv
    app = create_app()
    with app.app_context():
        step41 = models.TemplateSection.query.get(STEP_41_ID)
        if not step41:
            print(f"TemplateSection {STEP_41_ID} not found — aborting.")
            return

        print(f"Step {STEP_41_ID} current name: {step41.name!r} -> {STEP_41_NEW_NAME!r}")

        existing_new = models.TemplateSection.query.filter_by(code=NEW_STEP_CODE).first()
        if existing_new:
            print(f"A TemplateSection with code {NEW_STEP_CODE!r} already exists (id={existing_new.id}) — aborting.")
            return

        tsc_rows = models.TemplateSectionComponents.query.filter_by(wizard_step_id=STEP_41_ID).all()
        to_move = [t for t in tsc_rows if t.form_component_id in NON_LOCATION_COMPONENT_IDS]
        to_keep = [t for t in tsc_rows if t.form_component_id in LOCATION_COMPONENT_IDS]
        unexpected = [t for t in tsc_rows if t.form_component_id not in NON_LOCATION_COMPONENT_IDS + LOCATION_COMPONENT_IDS]

        if unexpected:
            print("UNEXPECTED component ids on step 41, not in either list — aborting:",
                  [t.form_component_id for t in unexpected])
            return

        print(f"\nComponents staying on step {STEP_41_ID} ({STEP_41_NEW_NAME}): {[t.form_component_id for t in to_keep]}")
        print(f"Components moving to new step ({NEW_STEP_NAME}): {[t.form_component_id for t in to_move]}")

        print("\nCoverageTemplate.section_config changes:")
        templates = models.CoverageTemplate.query.filter(models.CoverageTemplate.id.in_(COVERAGE_TEMPLATE_IDS)).all()
        for ct in templates:
            sc = ct.section_config or {}
            steps = sc.get("steps", [])
            idx41 = next((i for i, s in enumerate(steps) if s.get("step_id") == STEP_41_ID), None)
            if idx41 is None:
                print(f"  Template {ct.id} ({ct.name}): step {STEP_41_ID} not found in section_config — skipping")
                continue
            print(f"  Template {ct.id} ({ct.name}): step {STEP_41_ID} entry components "
                  f"{steps[idx41].get('components')} -> will split into "
                  f"{LOCATION_COMPONENT_IDS} (step {STEP_41_ID}) + {NON_LOCATION_COMPONENT_IDS} (new step)")

        if not apply:
            print("\nDry run only — rerun with --apply to commit.")
            return

        # 1. Rename step 41
        step41.name = STEP_41_NEW_NAME

        # 2. Create the new step
        new_step = models.TemplateSection(
            code=NEW_STEP_CODE,
            name=NEW_STEP_NAME,
            category=step41.category,
            is_specialty=False,
            is_active=True,
            order_priority=step41.order_priority,
        )
        models.db.session.add(new_step)
        models.db.session.flush()  # populate new_step.id
        print(f"\nCreated new TemplateSection id={new_step.id} code={NEW_STEP_CODE!r}")

        # 3. Move the non-location TemplateSectionComponents rows to the new step,
        # renumbering order_position 1..N in their original relative order.
        to_move_sorted = sorted(to_move, key=lambda t: t.order_position)
        for i, t in enumerate(to_move_sorted, start=1):
            t.wizard_step_id = new_step.id
            t.order_position = i

        # Renumber the ones staying behind too, in their original relative order.
        to_keep_sorted = sorted(to_keep, key=lambda t: t.order_position)
        for i, t in enumerate(to_keep_sorted, start=1):
            t.order_position = i

        # 4. Update section_config on both CoverageTemplates
        for ct in templates:
            sc = ct.section_config or {}
            steps = sc.get("steps", [])
            idx41 = next((i for i, s in enumerate(steps) if s.get("step_id") == STEP_41_ID), None)
            if idx41 is None:
                continue
            steps[idx41]["name"] = STEP_41_NEW_NAME
            steps[idx41]["components"] = LOCATION_COMPONENT_IDS
            new_entry = {
                "step_id": new_step.id,
                "name": NEW_STEP_NAME,
                "components": NON_LOCATION_COMPONENT_IDS,
            }
            steps.insert(idx41 + 1, new_entry)
            sc["steps"] = steps
            ct.section_config = sc
            flag_modified(ct, "section_config")

        models.db.session.commit()
        print("\nAPPLIED: committed changes.")


if __name__ == "__main__":
    main()
