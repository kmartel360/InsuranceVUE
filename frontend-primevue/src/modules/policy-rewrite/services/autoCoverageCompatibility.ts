import type { AutoCoverageCatalogue, AutoBenefitCode } from "./autoCoverageCatalogueApi";
import {
  defaultAccidentBenefits,
  type AccidentBenefitsOptions,
  type AutoVehicleCoverage,
  type CoverageMeta,
} from "./autoEditor";

export function copyRecordedCoverages(rows: AutoVehicleCoverage[]): AutoVehicleCoverage[] {
  return rows.map((row) => ({
    ...row,
    endorsements: row.endorsements.map((entry) => ({ ...entry })),
  }));
}
export function familyProtectionFollowsLiability(row: AutoVehicleCoverage | undefined): boolean {
  if (!row?.notes) return false;
  try {
    const notes: unknown = JSON.parse(row.notes);
    return (
      !!notes &&
      typeof notes === "object" &&
      "catalogue_limit_basis" in notes &&
      notes.catalogue_limit_basis === "liability"
    );
  } catch {
    return false;
  }
}

export function familyProtectionNotes(notes: string | null | undefined, follows: boolean): string {
  return JSON.stringify({
    ...coverageNotes(notes),
    catalogue_limit_basis: follows ? "liability" : "fixed",
  });
}

function coverageNotes(notes: string | null | undefined): Record<string, unknown> {
  let recorded: Record<string, unknown> = {};
  if (notes) {
    try {
      const value: unknown = JSON.parse(notes);
      recorded =
        value && typeof value === "object" && !Array.isArray(value)
          ? { ...value }
          : { recorded_notes: notes };
    } catch {
      recorded = { recorded_notes: notes };
    }
  }
  return recorded;
}

export function catalogueMetadata(catalogue: AutoCoverageCatalogue): CoverageMeta[] {
  return catalogue.coverages.map((definition) => {
    const ownership = Object.entries(catalogue.rules.ownership_required).find(([, codes]) =>
      codes.some((code) => code === definition.code),
    )?.[0];
    return {
      code: definition.code,
      label: definition.label,
      hasLimit:
        definition.limit_presets.length > 0 || definition.new_draft_selection.limit_basis === "fixed",
      hasDeductible: definition.deductible_presets.length > 0,
      mandatory: definition.required,
      ...(definition.limit_presets.length ? { limitOptions: [...definition.limit_presets] } : {}),
      ...(definition.deductible_presets.length
        ? { deductibleOptions: [...definition.deductible_presets] }
        : {}),
      endorsement: ["endorsement", "protection"].includes(definition.group),
      ...(definition.duration_month_presets.length
        ? { monthsOptions: [...definition.duration_month_presets] }
        : {}),
      ...(ownership ? { autoRequiredWhen: ownership } : {}),
    };
  });
}

export function catalogueBenefitDefaults(
  catalogue: AutoCoverageCatalogue,
): AccidentBenefitsOptions {
  const selections = new Map(
    catalogue.benefits.map((benefit) => [benefit.code, benefit.new_draft_selection]),
  );
  const defaults = defaultAccidentBenefits();
  function selected(code: AutoBenefitCode) {
    const selection = selections.get(code);
    if (!selection) throw new Error(`Missing catalogue benefit: ${code}`);
    return selection.included ? selection.option_code : null;
  }
  const income = selected("income_replacement");
  if (income != null && !["400", "600", "800", "1000"].includes(income))
    throw new Error(`Unsupported income-replacement default: ${income}`);
  const death = selected("death");
  if (death != null && death !== "25k_10k" && death !== "50k_20k")
    throw new Error(`Unsupported death-benefit default: ${death}`);
  const funeral = selected("funeral");
  if (funeral != null && funeral !== "6000" && funeral !== "8000")
    throw new Error(`Unsupported funeral-benefit default: ${funeral}`);
  const medical = selected("medical_rehab");
  if (medical !== "base" && medical !== "130k" && medical !== "1m_all_injuries")
    throw new Error(`Unsupported medical-benefit default: ${medical}`);
  const caregiver = selected("caregiver");
  const housekeeping = selected("housekeeping");
  for (const condition of [caregiver, housekeeping]) {
    if (condition != null && condition !== "catastrophic_only" && condition !== "impairment")
      throw new Error(`Unsupported benefit condition: ${condition}`);
  }
  return {
    ...defaults,
    med_rehab_upgrade: medical === "base" ? "none" : medical === "130k" ? "130k" : "1m",
    med_rehab_catastrophic: selected("additional_catastrophic") != null,
    income_replacement:
      income === "400" || income === "600" || income === "800" || income === "1000"
        ? income
        : "none",
    non_earner: selections.get("non_earner")?.included ? "185" : "none",
    caregiver: selections.get("caregiver")?.included ? "250_50" : "none",
    caregiver_condition:
      caregiver === "catastrophic_only" || caregiver === "impairment" ? caregiver : null,
    housekeeping: selections.get("housekeeping")?.included ? "100" : "none",
    housekeeping_condition:
      housekeeping === "catastrophic_only" || housekeeping === "impairment" ? housekeeping : null,
    death_benefit: death ?? "none",
    funeral: funeral ?? "none",
    dependant_care: selections.get("dependant_care")?.included ? "150" : "none",
    lost_education: selections.get("lost_education")?.included ? "15k" : "none",
    visitors_expenses: selections.get("visitors_expenses")?.included ?? false,
    personal_items: selections.get("personal_items")?.included ?? false,
    indexation: selections.get("indexation")?.included ?? false,
    opcf48: false,
  };
}

export function newCatalogueCoverages(
  catalogue: AutoCoverageCatalogue,
  ownership?: string | null,
): AutoVehicleCoverage[] {
  const { opcf48: _legacyOpcf48, ...benefits } = catalogueBenefitDefaults(catalogue);
  const liability = catalogue.coverages.find((definition) => definition.code === "tpl")
    ?.new_draft_selection.limit_amount;
  return catalogue.coverages.map((definition) => {
    const selection = definition.new_draft_selection;
    const ownershipControlled = Object.values(catalogue.rules.ownership_required).some((codes) =>
      codes.some((code) => code === definition.code),
    );
    const requiredByOwnership = Object.entries(catalogue.rules.ownership_required).some(
      ([value, codes]) => value === ownership && codes.some((code) => code === definition.code),
    );
    return {
      coverage_code: definition.code,
      is_waived: !(ownershipControlled && ownership != null
        ? requiredByOwnership
        : selection.included),
      limit_amount:
        selection.limit_basis === "liability" ? (liability ?? null) : selection.limit_amount,
      deductible: selection.deductible,
      endorsements: [],
      notes:
        definition.code === "accident_benefits"
          ? JSON.stringify(benefits)
          : definition.code === "opcf_44"
            ? familyProtectionNotes(null, true)
            : definition.code === "loss_of_use"
              ? JSON.stringify({
                  catalogue_eligibility_preference:
                    catalogue.rules.loss_of_use.default_when_eligible,
                })
              : null,
    };
  });
}
export function applyOwnershipCoverageRequirements(
  source: AutoVehicleCoverage[],
  catalogue: AutoCoverageCatalogue,
  ownership?: string | null,
): AutoVehicleCoverage[] {
  const rows = copyRecordedCoverages(source);
  const codes =
    Object.entries(catalogue.rules.ownership_required).find(
      ([value]) => value === ownership,
    )?.[1] ?? [];
  for (const code of codes) {
    const recorded = rows.find((row) => row.coverage_code === code);
    if (recorded) {
      recorded.is_waived = false;
      recorded.is_unrecorded = false;
    } else {
      const required = newCatalogueCoverages(catalogue, ownership).find(
        (row) => row.coverage_code === code,
      );
      if (required) rows.push(required);
    }
  }
  return rows;
}

export function coverageDisabledReason(
  rows: AutoVehicleCoverage[],
  code: string,
  catalogue: AutoCoverageCatalogue,
  ownership?: string | null,
): string {
  const active = (value: string) =>
    rows.some((row) => row.coverage_code === value && !row.is_waived);
  const definition = catalogue.coverages.find((entry) => entry.code === code);
  if (catalogue.rules.derived_from_driver_assignments.some((entry) => entry === code))
    return "Managed through driver exclusions";
  if (definition?.required && active(code)) return "Required coverage";
  if (
    Object.entries(catalogue.rules.ownership_required).some(
      ([value, codes]) => value === ownership && codes.some((entry) => entry === code),
    ) &&
    active(code)
  )
    return `Required for ${ownership} vehicles`;
  if (
    rows.some((row) => row.coverage_code === "dcpd" && row.is_waived && !row.is_unrecorded) &&
    catalogue.rules.opcf49.excludes.some((entry) => entry === code)
  )
    return "Unavailable with OPCF 49";
  if (active("all_perils") && catalogue.rules.all_perils_excludes.some((entry) => entry === code))
    return "Included in All Perils";
  for (const pair of catalogue.rules.mutually_exclusive) {
    if (
      pair.some((entry) => entry === code) &&
      pair.some((entry) => entry !== code && active(entry))
    )
      return "Incompatible physical-damage selection";
  }
  if (code === "loss_of_use" && !catalogue.rules.loss_of_use.requires_any.some(active))
    return "Requires physical-damage coverage";
  return "";
}

export interface CoverageToggleMemory {
  lossOfUse?: boolean;
}

export function toggleCatalogueCoverage(
  source: AutoVehicleCoverage[],
  code: string,
  included: boolean,
  catalogue: AutoCoverageCatalogue,
  ownership: string | null | undefined,
  memory: CoverageToggleMemory,
): AutoVehicleCoverage[] {
  if (coverageDisabledReason(source, code, catalogue, ownership))
    return copyRecordedCoverages(source);
  const rows = copyRecordedCoverages(source);
  let target = rows.find((row) => row.coverage_code === code);
  if (!target) {
    const fallback = newCatalogueCoverages(catalogue, ownership).find(
      (row) => row.coverage_code === code,
    );
    if (!fallback) throw new Error(`Unknown coverage: ${code}`);
    target = fallback;
    rows.push(target);
  }
  target.is_waived = !included;
  target.is_unrecorded = false;
  if (code === "dcpd") {
    target.notes = JSON.stringify({
      ...coverageNotes(target.notes),
      catalogue_dcpd_selection: included ? "included" : "declined",
    });
  }
  if (code === "loss_of_use") {
    memory.lossOfUse = included;
    target.notes = JSON.stringify({
      ...coverageNotes(target.notes),
      catalogue_eligibility_preference: included,
    });
  }
  const exclude = (codes: string[]) => {
    for (const row of rows)
      if (codes.includes(row.coverage_code)) {
        row.is_waived = true;
        row.is_unrecorded = false;
      }
  };
  if (included && code === "all_perils") exclude(catalogue.rules.all_perils_excludes);
  if (included && catalogue.rules.all_perils_excludes.some((entry) => entry === code))
    exclude(["all_perils"]);
  if (!included && code === "dcpd") {
    const loss = source.find((row) => row.coverage_code === "loss_of_use");
    if (loss && !loss.is_waived) memory.lossOfUse = true;
    exclude(catalogue.rules.opcf49.excludes);
  }
  let loss = rows.find((row) => row.coverage_code === "loss_of_use");
  if (
    !loss &&
    catalogue.rules.loss_of_use.requires_any.some((entry) => entry === code) &&
    !coverageDisabledReason(rows, "loss_of_use", catalogue, ownership)
  ) {
    loss = newCatalogueCoverages(catalogue, ownership).find(
      (row) => row.coverage_code === "loss_of_use",
    );
    if (loss) rows.push(loss);
  }
  if (loss) {
    const wasEligible = !coverageDisabledReason(source, "loss_of_use", catalogue, ownership);
    const eligible = !coverageDisabledReason(rows, "loss_of_use", catalogue, ownership);
    if (!eligible) {
      if (wasEligible) {
        const previous = source.find((row) => row.coverage_code === "loss_of_use");
        memory.lossOfUse = previous ? !previous.is_waived : true;
        loss.notes = JSON.stringify({
          ...coverageNotes(loss.notes),
          catalogue_eligibility_preference: memory.lossOfUse,
        });
      }
      loss.is_waived = true;
    } else if (!wasEligible) {
      const preference = coverageNotes(loss.notes).catalogue_eligibility_preference;
      const recorded = source.find((row) => row.coverage_code === "loss_of_use");
      loss.is_waived = !(typeof preference === "boolean"
        ? preference
        : recorded
          ? !recorded.is_waived
          : (memory.lossOfUse ?? catalogue.rules.loss_of_use.default_when_eligible));
    }
  }
  return rows;
}

export function catalogueCoverageErrors(
  rows: AutoVehicleCoverage[],
  catalogue: AutoCoverageCatalogue,
  ownership?: string | null,
): string[] {
  const active = (code: string) => rows.some((row) => row.coverage_code === code && !row.is_waived);
  const errors: string[] = [];
  for (const definition of catalogue.coverages) {
    if (
      definition.required &&
      rows.some(
        (row) => row.coverage_code === definition.code && row.is_waived && !row.is_unrecorded,
      )
    )
      errors.push(`${definition.label} must be included.`);
  }
  for (const [value, codes] of Object.entries(catalogue.rules.ownership_required)) {
    if (ownership === value)
      for (const code of codes)
        if (!active(code)) errors.push(`${code} is required for ${ownership} vehicles.`);
  }
  const benefitNotes = rows.find((row) => row.coverage_code === "accident_benefits")?.notes;
  if (benefitNotes) {
    try {
      const options: unknown = JSON.parse(benefitNotes);
      if (!options || typeof options !== "object" || Array.isArray(options)) {
        errors.push("Accident Benefits settings must be an object.");
      } else {
        const fields: Record<string, string> = { death: "death_benefit" };
        for (const benefit of catalogue.benefits) {
          const field = fields[benefit.code] ?? benefit.code;
          if (
            benefit.required &&
            field in options &&
            (Reflect.get(options, field) === "none" || Reflect.get(options, field) === false)
          )
            errors.push(`${benefit.label} cannot be declined for this effective date.`);
        }
      }
    } catch {
      errors.push("Accident Benefits settings are not valid JSON.");
    }
  }
  if (rows.some((row) => row.coverage_code === "dcpd" && row.is_waived && !row.is_unrecorded)) {
    for (const code of catalogue.rules.opcf49.excludes) {
      if (active(code)) errors.push(`OPCF 49 is incompatible with ${code}.`);
    }
  }
  if (active("all_perils") && catalogue.rules.all_perils_excludes.some(active))
    errors.push("All Perils cannot be combined with Collision, Comprehensive or Specified Perils.");
  if (catalogue.rules.mutually_exclusive.some((pair) => pair.every(active)))
    errors.push("Comprehensive and Specified Perils cannot both be included.");
  if (active("loss_of_use") && !catalogue.rules.loss_of_use.requires_any.some(active))
    errors.push("OPCF 20 requires physical-damage coverage.");
  for (const code of catalogue.rules.duration_required_when_included) {
    const row = rows.find((entry) => entry.coverage_code === code && !entry.is_waived);
    const definition = catalogue.coverages.find((entry) => entry.code === code);
    if (row && (!row.notes || !definition?.duration_month_presets.includes(Number(row.notes))))
      errors.push("Select a supported OPCF 43 duration.");
  }
  return errors;
}
