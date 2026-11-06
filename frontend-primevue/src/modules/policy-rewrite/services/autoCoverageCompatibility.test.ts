import { describe, expect, it } from "vite-plus/test";
import fixture from "@/services/__fixtures__/autoCoverageCatalogue.json";
import type { AutoCoverageCatalogue } from "./autoCoverageCatalogueApi";
import {
  catalogueBenefitDefaults,
  catalogueCoverageErrors,
  copyRecordedCoverages,
  coverageDisabledReason,
  familyProtectionFollowsLiability,
  familyProtectionNotes,
  newCatalogueCoverages,
  toggleCatalogueCoverage,
  type CoverageToggleMemory,
} from "./autoCoverageCompatibility";
import {
  recordedRewriteCoveragesForEditor,
  rewriteCoveragesFromEditor,
} from "@/services/policyRewriteApi";
import { normalizeCoverages, type AutoVehicleCoverage } from "./autoEditor";

const catalogue = fixture as AutoCoverageCatalogue;
const row = (rows: AutoVehicleCoverage[], code: string) =>
  rows.find((entry) => entry.coverage_code === code)!;

describe("coverage catalogue compatibility", () => {
  it("uses the approved new-draft amounts and benefit bundle", () => {
    const rows = newCatalogueCoverages(catalogue, "owned");
    expect(row(rows, "tpl").limit_amount).toBe(2000000);
    expect(row(rows, "opcf27").limit_amount).toBe(50000);
    expect(row(rows, "collision")).toMatchObject({ is_waived: true, deductible: 1000 });
    expect(row(rows, "loss_of_use")).toMatchObject({ is_waived: true, limit_amount: 1500 });
    expect(familyProtectionFollowsLiability(row(rows, "opcf_44"))).toBe(true);
    expect(JSON.parse(row(rows, "accident_benefits").notes!)).toMatchObject({
      death_benefit: "25k_10k",
      income_replacement: "400",
      caregiver: "none",
      housekeeping: "none",
      visitors_expenses: true,
      personal_items: true,
      indexation: false,
    });
    expect(JSON.parse(row(rows, "accident_benefits").notes!)).not.toHaveProperty("opcf48");
    expect(catalogueCoverageErrors(rows, catalogue, "owned")).toEqual([]);
  });

  it("derives historical required benefits without changing existing records", () => {
    const historical = structuredClone(catalogue);
    for (const benefit of historical.benefits) {
      if (["caregiver", "housekeeping"].includes(benefit.code))
        benefit.new_draft_selection.included = true;
    }
    expect(catalogueBenefitDefaults(historical)).toMatchObject({
      caregiver: "250_50",
      caregiver_condition: "catastrophic_only",
      housekeeping: "100",
      housekeeping_condition: "catastrophic_only",
    });
  });

  it("applies ownership requirements independently of the fetched ownership", () => {
    const leasedCatalogue = structuredClone(catalogue);
    leasedCatalogue.coverages.find(
      (definition) => definition.code === "opcf_5a",
    )!.new_draft_selection.included = true;
    expect(row(newCatalogueCoverages(leasedCatalogue, "owned"), "opcf_5a").is_waived).toBe(true);
    expect(row(newCatalogueCoverages(catalogue, "leased"), "opcf_5a").is_waived).toBe(false);
    expect(row(newCatalogueCoverages(catalogue, "financed"), "opcf_23a").is_waived).toBe(false);
  });

  it("clones saved rows without defaulting, dropping unknowns or rewriting notes", () => {
    const source: AutoVehicleCoverage[] = [
      {
        coverage_code: "carrier_extra",
        is_waived: true,
        limit_amount: 12345,
        deductible: null,
        notes: "opaque",
        endorsements: [{ code: "X", label: "Extra" }],
      },
    ];
    const copied = copyRecordedCoverages(source);
    expect(copied).toEqual(source);
    copied[0]!.endorsements[0]!.label = "Changed";
    expect(source[0]!.endorsements[0]!.label).toBe("Extra");
    const recorded = [{ coverage_code: "tpl", state: "unknown" as const, limit_amount: null }];
    expect(
      rewriteCoveragesFromEditor(recordedRewriteCoveragesForEditor(recorded), recorded)[0]!.state,
    ).toBe("unknown");
  });

  it("does not interpret an unknown DCPD selection as an OPCF 49 election", () => {
    const recorded = [{ coverage_code: "dcpd", state: "unknown" as const }];
    const rows = recordedRewriteCoveragesForEditor(recorded);
    expect(coverageDisabledReason(rows, "collision", catalogue)).toBe("");
    expect(catalogueCoverageErrors(rows, catalogue)).toEqual([]);
    const edited = toggleCatalogueCoverage(rows, "collision", true, catalogue, "owned", {});
    expect(
      rewriteCoveragesFromEditor(edited, recorded).find((row) => row.coverage_code === "dcpd")!
        .state,
    ).toBe("unknown");
  });

  it("clears OPCF 49 exclusions, retains amounts and restores only eligible OPCF 20", () => {
    const memory: CoverageToggleMemory = {};
    let rows = newCatalogueCoverages(catalogue);
    rows = toggleCatalogueCoverage(rows, "collision", true, catalogue, "owned", memory);
    expect(row(rows, "loss_of_use").is_waived).toBe(false);
    rows = toggleCatalogueCoverage(rows, "dcpd", false, catalogue, "owned", memory);
    expect(row(rows, "collision")).toMatchObject({ is_waived: true, deductible: 1000 });
    expect(row(rows, "loss_of_use")).toMatchObject({ is_waived: true, limit_amount: 1500 });
    expect(coverageDisabledReason(rows, "collision", catalogue)).toContain("OPCF 49");
    rows = toggleCatalogueCoverage(rows, "dcpd", true, catalogue, "owned", memory);
    expect(row(rows, "collision").is_waived).toBe(true);
    rows = toggleCatalogueCoverage(rows, "collision", true, catalogue, "owned", memory);
    expect(row(rows, "loss_of_use").is_waived).toBe(false);
  });

  it("keeps a catalogue OPCF 49 decline intact in the legacy issued-policy normalizer", () => {
    const rows = toggleCatalogueCoverage(
      newCatalogueCoverages(catalogue),
      "dcpd",
      false,
      catalogue,
      "owned",
      {},
    );
    expect(row(normalizeCoverages(rows), "dcpd").is_waived).toBe(true);
    const old = [{ ...row(rows, "dcpd"), notes: null }];
    expect(row(normalizeCoverages(old), "dcpd").is_waived).toBe(false);
  });

  it("remembers explicitly declined OPCF 20 through eligibility changes", () => {
    const memory: CoverageToggleMemory = {};
    let rows = newCatalogueCoverages(catalogue);
    for (const [code, included] of [
      ["comprehensive", true],
      ["loss_of_use", false],
      ["comprehensive", false],
      ["comprehensive", true],
    ] as const)
      rows = toggleCatalogueCoverage(rows, code, included, catalogue, "owned", memory);
    expect(row(rows, "loss_of_use").is_waived).toBe(true);
  });

  it("restores OPCF 20 after reopening and preserves legacy explicit declines", () => {
    let rows = toggleCatalogueCoverage(
      newCatalogueCoverages(catalogue),
      "collision",
      true,
      catalogue,
      "owned",
      {},
    );
    rows = toggleCatalogueCoverage(rows, "collision", false, catalogue, "owned", {});
    rows = toggleCatalogueCoverage(rows, "collision", true, catalogue, "owned", {});
    expect(row(rows, "loss_of_use").is_waived).toBe(false);
    rows = toggleCatalogueCoverage(rows, "collision", false, catalogue, "owned", {});
    row(rows, "loss_of_use").notes = "legacy";
    rows = toggleCatalogueCoverage(rows, "collision", true, catalogue, "owned", {});
    expect(row(rows, "loss_of_use").is_waived).toBe(true);
    expect(row(rows, "loss_of_use").notes).toBe("legacy");
  });

  it("selecting All Perils clears incompatible choices and locks them until released", () => {
    const memory = {};
    let rows = toggleCatalogueCoverage(
      newCatalogueCoverages(catalogue),
      "collision",
      true,
      catalogue,
      "owned",
      memory,
    );
    rows = toggleCatalogueCoverage(rows, "all_perils", true, catalogue, "owned", memory);
    expect(row(rows, "collision").is_waived).toBe(true);
    expect(coverageDisabledReason(rows, "collision", catalogue)).toBe("Included in All Perils");
    rows = toggleCatalogueCoverage(rows, "all_perils", false, catalogue, "owned", memory);
    expect(coverageDisabledReason(rows, "collision", catalogue)).toBe("");
  });

  it("prevents Comprehensive and Specified Perils from being included together", () => {
    const rows = toggleCatalogueCoverage(
      newCatalogueCoverages(catalogue),
      "comprehensive",
      true,
      catalogue,
      "owned",
      {},
    );
    expect(coverageDisabledReason(rows, "specified_perils", catalogue)).not.toBe("");
    expect(catalogueCoverageErrors(rows, catalogue)).toEqual([]);
  });

  it("validates depreciation duration and explicit recorded conflicts without altering rows", () => {
    const rows = newCatalogueCoverages(catalogue);
    row(rows, "opcf_43").is_waived = false;
    expect(catalogueCoverageErrors(rows, catalogue)).toContain(
      "Select a supported OPCF 43 duration.",
    );
    row(rows, "opcf_43").notes = "36";
    expect(catalogueCoverageErrors(rows, catalogue)).toEqual([]);
    row(rows, "dcpd").is_waived = true;
    row(rows, "collision").is_waived = false;
    const saved = structuredClone(rows);
    expect(
      catalogueCoverageErrors(rows, catalogue).some((error) => error.includes("OPCF 49")),
    ).toBe(true);
    expect(rows).toEqual(saved);
  });

  it("records the Family Protection limit basis explicitly and preserves old notes", () => {
    expect(
      familyProtectionFollowsLiability({
        ...newCatalogueCoverages(catalogue)[0]!,
        notes: "old text",
      }),
    ).toBe(false);
    expect(JSON.parse(familyProtectionNotes("old text", true))).toEqual({
      recorded_notes: "old text",
      catalogue_limit_basis: "liability",
    });
    expect(JSON.parse(familyProtectionNotes('{"source":"pdf"}', false))).toEqual({
      source: "pdf",
      catalogue_limit_basis: "fixed",
    });
  });
});
