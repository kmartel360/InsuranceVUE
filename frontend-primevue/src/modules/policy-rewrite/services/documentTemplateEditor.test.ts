import { describe, expect, it } from "vite-plus/test";
import type {
  RewriteDocumentCatalogueField,
  RewriteDocumentFieldScope,
  RewriteDocumentFieldType,
  RewriteDocumentInputField,
} from "@/services/policyRewriteDocumentsApi";
import {
  allowedSources,
  buildInputFormBlocks,
  buildMappedPath,
  importTemplateConfiguration,
  indexCount,
  indexLabels,
  importReviewedMappings,
  inputFieldProblems,
  mappingOptionGroups,
  mappingSuggestions,
  mappingRows,
  mappingsFromRows,
  moveInputBlock,
  moveInputFieldToTopLevel,
  newInputField,
  parseMappedPath,
  rowStatus,
  scopeFromValue,
  scopeHelp,
  scopeLabel,
  scopeOptions,
  scopeValue,
  suggestInputKey,
  withInputType,
  withItem,
  withSource,
  type MappingRow,
  type MappingOptionGroup,
} from "./documentTemplateEditor";

it("roundtrips structured rules and imports only compatible empty fields without overwriting mappings", () => {
  const mappings = {
    day: { source: "contract.rows[1].date", format: "day" as const, blank_if_missing: true },
  };
  const rows = mappingRows("pdf_form", ["day", "existing"], mappings);
  expect(mappingsFromRows(rows)).toEqual(mappings);
  rows[1] = { target: "existing", source: "policy.policy_number", items: [], unused: false };
  const result = importReviewedMappings(
    {
      field_mappings: { existing: "policy.other", day: "policy.other", missing: "policy.other" },
    },
    rows,
    new Set(["policy.other", "policy.policy_number", "contract.rows[].date"]),
  );
  expect(result.added).toBe(0);
  expect(result.skipped).toBe(3);
  const empty = mappingRows("pdf_form", ["day"], {});
  const imported = importReviewedMappings(
    { field_mappings: mappings },
    empty,
    new Set(["contract.rows[].date"]),
  );
  expect(imported.added).toBe(1);
  expect(mappingsFromRows(imported.rows)).toEqual(mappings);
  expect(() =>
    importReviewedMappings(
      { field_mappings: { day: { source: "policy.date", format: "javascript" } } },
      empty,
      new Set(),
    ),
  ).toThrow("invalid mapping rule");
});

it("resets incompatible output rules when changing sources and defaults canonical date and coverage boxes", () => {
  const [row] = mappingRows("pdf_form", ["credit_consent_date_of_birth_day"], {
    credit_consent_date_of_birth_day: {
      source: "policy.policy_number",
      option_map: { example: "On" },
      when: "contract.consent",
    },
  });
  expect(withSource(row!, "contract.credit_consent.date_of_birth").rules).toEqual({
    format: "day",
  });
  expect(withSource(row!, "policy.effective_date").rules).toBeUndefined();
  expect(withSource(row!, null).rules).toBeUndefined();
  expect(
    withSource(
      { ...row!, target: "cgl_occurrence" },
      "contract.liability.commercial_liability_type",
    ).rules,
  ).toEqual({ contains: "occurrence" });
});

describe("safe fuzzy mapping suggestions", () => {
  const groups: MappingOptionGroup[] = [
    {
      label: "Selected vehicle",
      items: [
        { path: "selected_vehicle.vin", label: "VIN", type: "string" },
        {
          path: "selected_vehicle.year_make_model",
          label: "Year Make Model (helper)",
          type: "string",
        },
        { path: "contract.drivers[].first_name", label: "First name", type: "string" },
      ],
    },
    {
      label: "Policy",
      items: [
        {
          path: "policy.named_insureds_display",
          label: "Named Insureds - Combined Names (helper)",
          type: "string",
        },
      ],
    },
  ];
  it("reuses insurance-name matching within the supplied catalogue without choosing list indices", () => {
    expect(mappingSuggestions("VIN", groups)[0]?.path).toBe("selected_vehicle.vin");
    expect(mappingSuggestions("vehicle_insured", groups)[0]?.path).toBe(
      "selected_vehicle.year_make_model",
    );
    expect(mappingSuggestions("client_name", groups)[0]?.path).toBe(
      "policy.named_insureds_display",
    );
    expect(
      mappingSuggestions("first_name", groups).some((field) => field.path.includes("[]")),
    ).toBe(false);
  });
  it("does not invent matches for meaningless PDF names or unavailable fields", () => {
    expect(mappingSuggestions("undefined_42", groups)).toEqual([]);
    expect(mappingSuggestions("VIN", [])).toEqual([]);
  });
});

const line = (
  id: number,
  name: string,
  coverage_type: string | null,
  coverage_template_id: number | null = null,
) => ({ id, name, coverage_type, coverage_template_id });

describe("template scope", () => {
  it("keeps a published form distinct from prebuilt Commercial on the same line", () => {
    const forms = [
      {
        id: 8,
        name: "Application",
        versions: [
          { number: 2, name: "Published application", published_at: "", published_by: "" },
        ],
      },
    ];
    const groups = scopeOptions(
      [
        {
          ...line(3, "Package", "commercial"),
          business_segment: "commercial",
          coverage_builder_rewrite_form_id: 8,
        },
      ],
      undefined,
      forms,
    );
    const values = groups.flatMap((group) => group.items.map((item) => item.value));
    expect(values).toContain("form:8:2");
    expect(values).toContain("type:commercial:line:3");
    for (const value of ["form:8:2", "type:commercial:line:3"])
      expect(scopeValue(scopeFromValue(value))).toBe(value);
  });

  it("round-trips every scope through its select value", () => {
    const scopes = [
      { contract_type: null, line_of_business_id: null },
      { contract_type: "home" as const, line_of_business_id: null },
      { contract_type: null, line_of_business_id: 12 },
    ];
    expect(scopes.map(scopeValue)).toEqual(["all", "type:home", "line:12"]);
    expect(scopes.map((scope) => scopeFromValue(scopeValue(scope)))).toEqual(scopes);
  });

  it("falls back to every policy for a value it does not know", () => {
    const everything = { contract_type: null, line_of_business_id: null };
    expect(scopeFromValue("")).toEqual(everything);
    expect(scopeFromValue("type:boat")).toEqual(everything);
    expect(scopeFromValue("line:abc")).toEqual(everything);
    expect(scopeFromValue("line:0")).toEqual(everything);
  });

  it("offers every policy, each contract type and only the lines the rewrite supports", () => {
    const groups = scopeOptions([
      line(1, "Personal Auto", "auto"),
      line(2, "Commercial Package", "commercial"),
      line(3, "Farm", null, 9),
    ]);
    expect(groups.map((group) => group.label)).toEqual([
      "Shared",
      "Prebuilt sources",
      "Forms · published versions",
      "Legacy source",
      "Line of business",
    ]);
    expect(groups[0].items).toEqual([{ label: "Shared / all sources", value: "all" }]);
    expect(groups[1].items.map((item) => item.value)).toEqual([
      "type:commercial",
      "type:auto",
      "type:home",
      "type:garage_auto",
    ]);
    expect(groups[4].items).toEqual([
      { label: "Auto (prebuilt) · Personal Auto", value: "type:auto:line:1" },
      { label: "Legacy coverage-template lines · Farm", value: "type:template:line:3" },
    ]);
  });

  it("keeps the template's current line selectable when the line list no longer offers it", () => {
    const groups = scopeOptions([line(1, "Personal Auto", "auto")], {
      scope: { contract_type: null, line_of_business_id: 40 },
      lineName: "Retired line",
    });
    expect(groups.flatMap((group) => group.items)).toContainEqual({
      label: "Retired line",
      value: "line:40",
    });
  });

  it("omits the line group when no line is offered", () => {
    expect(scopeOptions([]).map((group) => group.label)).toEqual([
      "Shared",
      "Prebuilt sources",
      "Forms · published versions",
      "Legacy source",
    ]);
  });

  it("labels a scope for display", () => {
    expect(scopeLabel({ contract_type: null, line_of_business_id: null }, null)).toBe(
      "Shared / all sources",
    );
    expect(scopeLabel({ contract_type: "template", line_of_business_id: null }, null)).toBe(
      "Legacy coverage-template lines",
    );
    expect(scopeLabel({ contract_type: null, line_of_business_id: 5 }, "Farm")).toBe("Farm");
    expect(scopeLabel({ contract_type: null, line_of_business_id: 5 }, null)).toBe("Line #5");
  });

  it("explains what a scope means for mapping fields", () => {
    expect(scopeHelp("all")).toBe(
      "Usable across all sources. Common policy, insured, insurer and mailing-address fields are available.",
    );
    expect(scopeHelp("type:auto")).toBe(
      "Common fields are always available, plus fields from this source. Forms match the selected published version.",
    );
    expect(scopeHelp("line:3")).toBe(scopeHelp("type:auto"));
  });
});

describe("indexed mapping paths", () => {
  it("counts and names the repeated items in a catalogue path", () => {
    const source = "contract.drivers[].claims[].date";
    expect(indexCount(source)).toBe(2);
    expect(indexLabels(source)).toEqual(["Drivers", "Claims"]);
    expect(indexCount("policy.premium")).toBe(0);
    expect(indexLabels("policy.premium")).toEqual([]);
  });

  it("builds a stored path from one-based item numbers", () => {
    expect(buildMappedPath("contract.drivers[].claims[].date", [1, 3])).toBe(
      "contract.drivers[0].claims[2].date",
    );
    expect(buildMappedPath("policy.premium", [])).toBe("policy.premium");
  });

  it.each([
    ["contract.drivers[].first_name", []],
    ["contract.drivers[].first_name", [null]],
    ["contract.drivers[].first_name", [0]],
    ["contract.drivers[].first_name", [1.5]],
    ["contract.drivers[].first_name", [1, 2]],
  ])("refuses to build %s from items %j", (source, items) => {
    expect(buildMappedPath(source, items)).toBeNull();
  });

  it("splits a stored path back into its catalogue path and one-based item numbers", () => {
    expect(parseMappedPath("contract.drivers[0].claims[2].date")).toEqual({
      source: "contract.drivers[].claims[].date",
      items: [1, 3],
    });
    expect(parseMappedPath("input.holder.name")).toEqual({
      source: "input.holder.name",
      items: [],
    });
  });
});

const field = (
  path: string,
  label: string,
  type: RewriteDocumentFieldType = "string",
  scope: RewriteDocumentFieldScope = "policy",
): RewriteDocumentCatalogueField => ({ path, label, type, scope });

const catalogue: RewriteDocumentCatalogueField[] = [
  field("addresses.mailing.city", "Mailing City"),
  field("cancellation.reason", "Cancellation Reason", "string", "cancellation"),
  field("change.notes", "Change Notes", "string", "change"),
  field("company.name", "Insurance Company"),
  field("contract.drivers", "Drivers", "array"),
  field("contract.drivers[].claims", "Claims", "array"),
  field("contract.drivers[].claims[].date", "Date", "date"),
  field("contract.drivers[].first_name", "First Name"),
  field("contract.schema_version", "Schema Version", "number"),
  field("contract.values.building[].limit", "Limit", "currency"),
  field("insureds", "Named Insureds", "array"),
  field("insureds[].first_name", "Insured First Name"),
  field("line.name", "Line Of Business"),
  field("policy.policy_number", "Policy Number"),
  field("policy.premium", "Premium", "currency"),
];

const inputs = (overrides: Partial<RewriteDocumentInputField>[]): RewriteDocumentInputField[] =>
  overrides.map((override) => ({ ...newInputField(), ...override }));

describe("mappingOptionGroups", () => {
  it("groups the catalogue, hides lists and keeps each field's catalogue order", () => {
    const groups = mappingOptionGroups(catalogue, "insurer_form", []);
    expect(groups.map((group) => group.label)).toEqual([
      "Policy",
      "Named insureds",
      "Addresses",
      "Insurer & line",
      "Drivers",
      "Contract",
      "Building",
    ]);
    expect(groups[0].items.map((item) => item.path)).toEqual([
      "policy.policy_number",
      "policy.premium",
    ]);
    const everyType = groups.flatMap((group) => group.items.map((item) => item.type));
    expect(everyType).not.toContain("array");
  });

  it("names a nested field after the list it sits in", () => {
    const drivers = mappingOptionGroups(catalogue, "insurer_form", []).find(
      (group) => group.label === "Drivers",
    )!;
    expect(drivers.items.map((item) => [item.path, item.label])).toEqual([
      ["contract.drivers[].claims[].date", "Claims › Date"],
      ["contract.drivers[].first_name", "First Name"],
    ]);
  });

  it("offers change fields only on change letters and cancellation fields only on cancellation letters", () => {
    const labels = (purpose: Parameters<typeof mappingOptionGroups>[1]) =>
      mappingOptionGroups(catalogue, purpose, []).map((group) => group.label);
    expect(labels("insurer_form")).not.toContain("Policy change");
    expect(labels("insurer_form")).not.toContain("Cancellation");
    expect(labels("change_letter")).toContain("Policy change");
    expect(labels("change_letter")).not.toContain("Cancellation");
    expect(labels("cancellation_letter")).toContain("Cancellation");
    expect(labels("cancellation_letter")).not.toContain("Policy change");
  });

  it("adds the template's own one-off inputs, with a contact input split into its parts", () => {
    const groups = mappingOptionGroups(
      catalogue,
      "certificate",
      inputs([
        { key: "bank", label: "Bank", type: "text" },
        { key: "effective", label: "Start", type: "date" },
        { key: "count", label: "Count", type: "number" },
        { key: "agreed", label: "Agreed", type: "checkbox" },
        { key: "holder", label: "Certificate holder", type: "entity" },
      ]),
    );
    const oneOff = groups[groups.length - 1];
    expect(oneOff.label).toBe("One-off inputs");
    expect(oneOff.items.map((item) => [item.path, item.label, item.type])).toEqual([
      ["input.bank", "Bank", "string"],
      ["input.effective", "Start", "date"],
      ["input.count", "Count", "number"],
      ["input.agreed", "Agreed", "boolean"],
      ["input.holder.name", "Certificate holder › Name", "string"],
      ["input.holder.address1", "Certificate holder › Address 1", "string"],
      ["input.holder.address2", "Certificate holder › Address 2", "string"],
      ["input.holder.city", "Certificate holder › City", "string"],
      ["input.holder.province", "Certificate holder › Province", "string"],
      ["input.holder.city_province", "Certificate holder › City, Province (combined)", "string"],
      ["input.holder.postal_code", "Certificate holder › Postal Code", "string"],
    ]);
  });

  it("skips inputs that have no key yet", () => {
    const groups = mappingOptionGroups(
      [],
      "certificate",
      inputs([{ key: "", label: "Draft", type: "text" }]),
    );
    expect(groups).toEqual([]);
  });

  it("lists every offered path for the status check", () => {
    const groups = mappingOptionGroups(
      catalogue,
      "insurer_form",
      inputs([{ key: "bank", label: "Bank", type: "text" }]),
    );
    const allowed = allowedSources(groups);
    expect(allowed.has("policy.premium")).toBe(true);
    expect(allowed.has("input.bank")).toBe(true);
    expect(allowed.has("change.notes")).toBe(false);
    expect(allowed.has("contract.drivers")).toBe(false);
  });
});

describe("mapping rows", () => {
  it("lists only the Word variables that are not context namespaces", () => {
    const rows = mappingRows(
      "docx",
      ["policy", "input", "premium_alias", "contract", "holder"],
      {},
    );
    expect(rows.map((row) => row.target)).toEqual(["premium_alias", "holder"]);
  });

  it("lists every field of a fillable PDF", () => {
    const rows = mappingRows("pdf_form", ["policy", "Name", "Date"], {});
    expect(rows.map((row) => row.target)).toEqual(["policy", "Name", "Date"]);
  });

  it("reads saved mappings back as a catalogue path and one-based item numbers", () => {
    const rows = mappingRows("pdf_form", ["Claim", "Premium", "Blank"], {
      Claim: "contract.drivers[1].claims[0].date",
      Premium: "policy.premium",
    });
    expect(rows).toEqual([
      {
        target: "Claim",
        source: "contract.drivers[].claims[].date",
        items: [2, 1],
        unused: false,
      },
      { target: "Premium", source: "policy.premium", items: [], unused: false },
      { target: "Blank", source: null, items: [], unused: false },
    ]);
  });

  it("keeps a saved mapping the file no longer has, after the file's own fields", () => {
    const rows = mappingRows("docx", ["alpha"], {
      alpha: "policy.premium",
      gone: "policy.policy_number",
    });
    expect(rows.map((row) => [row.target, row.unused])).toEqual([
      ["alpha", false],
      ["gone", true],
    ]);
  });

  it("saves complete rows only, as zero-based paths, and drops unused ones", () => {
    const rows: MappingRow[] = [
      { target: "Claim", source: "contract.drivers[].claims[].date", items: [2, 1], unused: false },
      { target: "Premium", source: "policy.premium", items: [], unused: false },
      { target: "Blank", source: null, items: [], unused: false },
      { target: "Half", source: "contract.drivers[].first_name", items: [null], unused: false },
      { target: "Gone", source: "policy.policy_number", items: [], unused: true },
    ];
    expect(mappingsFromRows(rows)).toEqual({
      Claim: "contract.drivers[1].claims[0].date",
      Premium: "policy.premium",
    });
  });

  it("starts an indexed field on the first item and clears the numbers with the field", () => {
    const blank: MappingRow = { target: "Name", source: null, items: [], unused: false };
    const chosen = withSource(blank, "contract.drivers[].claims[].date");
    expect(chosen).toMatchObject({ source: "contract.drivers[].claims[].date", items: [1, 1] });
    expect(withItem(chosen, 1, 4).items).toEqual([1, 4]);
    expect(withItem(chosen, 0, null).items).toEqual([null, 1]);
    expect(withSource(chosen, null)).toMatchObject({ source: null, items: [] });
    expect(chosen.items).toEqual([1, 1]);
  });

  it("reports what each row still needs", () => {
    const allowed = new Set(["policy.premium", "contract.drivers[].first_name"]);
    const row = (overrides: Partial<MappingRow>): MappingRow => ({
      target: "Field",
      source: "policy.premium",
      items: [],
      unused: false,
      ...overrides,
    });
    expect(rowStatus(row({}), allowed)).toBe("ok");
    expect(rowStatus(row({ source: null }), allowed)).toBe("unmapped");
    expect(rowStatus(row({ source: "change.notes" }), allowed)).toBe("unavailable");
    expect(
      rowStatus(row({ source: "contract.drivers[].first_name", items: [null] }), allowed),
    ).toBe("incomplete");
    expect(rowStatus(row({ source: "contract.drivers[].first_name", items: [2] }), allowed)).toBe(
      "ok",
    );
    expect(rowStatus(row({ source: "change.notes", unused: true }), allowed)).toBe("unused");
  });
});

describe("one-off input fields", () => {
  it("starts a new input as an optional text field", () => {
    expect(newInputField()).toEqual({
      key: "",
      label: "",
      type: "text",
      required: false,
      sensitive: false,
      entity_type: null,
      multiple: false,
    });
  });

  it("suggests a unique key from the label", () => {
    expect(suggestInputKey("Bank account #", [])).toBe("bank_account");
    expect(suggestInputKey("  Transit / Branch  ", [])).toBe("transit_branch");
    expect(suggestInputKey("2nd holder", [])).toBe("field_2nd_holder");
    expect(suggestInputKey("Bank", ["bank"])).toBe("bank_2");
    expect(suggestInputKey("Bank", ["bank", "bank_2"])).toBe("bank_3");
    expect(suggestInputKey("   ", [])).toBe("");
    expect(suggestInputKey("a".repeat(100), [])).toHaveLength(64);
  });

  it("keeps the type-specific settings consistent when the type changes", () => {
    const secret = { ...newInputField(), type: "text" as const, sensitive: true };
    expect(withInputType(secret, "entity")).toMatchObject({
      type: "entity",
      entity_type: "additional_interest",
      sensitive: false,
      multiple: false,
    });
    expect(withInputType(secret, "date")).toMatchObject({
      type: "date",
      entity_type: null,
      sensitive: false,
    });
    const holder = withInputType(secret, "entity");
    expect(withInputType(holder, "text")).toMatchObject({ entity_type: null, type: "text" });
    expect(withInputType({ ...secret, type: "number" }, "text").sensitive).toBe(true);
  });

  it("flags a missing or malformed label and key, and repeated keys", () => {
    const problems = inputFieldProblems(
      inputs([
        { key: "bank", label: "Bank" },
        { key: "bank", label: "Bank again" },
        { key: "", label: "" },
        { key: "9lives", label: "Nine" },
        { key: "has space", label: "Spaced" },
        { key: "a".repeat(65), label: "Long key" },
        { key: "long_label", label: "x".repeat(161) },
      ]),
    );
    expect(problems[0]).toEqual({});
    expect(problems[1].key).toMatch(/unique/i);
    expect(problems[2]).toEqual({ key: "Enter a key.", label: "Enter a label." });
    expect(problems[3].key).toMatch(/letter/i);
    expect(problems[4].key).toMatch(/letter/i);
    expect(problems[5].key).toMatch(/letter/i);
    expect(problems[6].label).toMatch(/160/);
  });

  it("imports a full template JSON package with questions, mappings, and blank fields without overwriting existing work", () => {
    const rows = mappingRows(
      "pdf_form",
      ["policy_number", "bank_number", "authorization_signature_1"],
      { policy_number: "policy.policy_number" },
    );
    const result = importTemplateConfiguration(
      {
        field_mappings: {
          policy_number: "policy.effective_date",
          bank_number: "input.bank_number",
        },
        input_fields: [
          {
            key: "bank_number",
            label: "Bank # (3 digits)",
            type: "text",
            required: false,
            sensitive: true,
            section: "Bank account",
            width: "third",
          },
        ],
        blank_fields: ["authorization_signature_1"],
      },
      rows,
      [],
      [],
      catalogue,
      "insurer_form",
      "pdf_form",
    );

    expect(result.addedInputs).toBe(1);
    expect(result.addedMappings).toBe(1);
    expect(result.skippedMappings).toBe(1);
    expect(result.addedBlanks).toBe(1);
    expect(result.rows.find((r) => r.target === "policy_number")?.source).toBe("policy.policy_number");
    expect(result.rows.find((r) => r.target === "bank_number")?.source).toBe("input.bank_number");
    expect(result.blankFields).toEqual(["authorization_signature_1"]);
    expect(result.inputs[0]).toMatchObject({
      key: "bank_number",
      sensitive: true,
      section: "Bank account",
      width: "third",
    });
  });

  it("keeps standalone fields above, between, and below sections without forcing them into a single group", () => {
    const list = inputs([
      { key: "top", label: "Top standalone" },
      { key: "a", label: "A", section: "Payment" },
      { key: "b", label: "B", section: "Payment" },
      { key: "mid", label: "Middle standalone" },
      { key: "c", label: "C", section: "Bank" },
    ]);

    const blocks = buildInputFormBlocks(list);
    expect(blocks.map((block) => (block.kind === "field" ? block.field.key : `[${block.section}]`))).toEqual([
      "top",
      "[Payment]",
      "mid",
      "[Bank]",
    ]);

    // Move "c" out of "Bank" into slot 0 (above "top") as a standalone field
    const movedTop = moveInputFieldToTopLevel(list, 4, 0);
    expect(movedTop.map((f) => [f.key, f.section ?? ""])).toEqual([
      ["c", ""],
      ["top", ""],
      ["a", "Payment"],
      ["b", "Payment"],
      ["mid", ""],
    ]);

    // Move the entire "Payment" section above "top"
    const reorderedSection = moveInputBlock(list, 1, 0);
    expect(reorderedSection.map((f) => f.key)).toEqual(["a", "b", "top", "mid", "c"]);
  });
});
