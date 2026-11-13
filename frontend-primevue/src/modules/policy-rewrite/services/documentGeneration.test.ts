import { describe, expect, it } from "vite-plus/test";
import type { AdditionalInterest } from "@/services/contactsApi";
import type {
  PolicyRewriteChangeLetters,
  PolicyRewriteRevision,
  RewriteCancellation,
  RewriteContractSnapshot,
} from "@/services/policyRewriteApi";
import type {
  RewriteDocumentInputField,
  RewriteDocumentPurpose,
  RewriteDocumentTemplate,
} from "@/services/policyRewriteDocumentsApi";
import { formatDate } from "@/utils/formatters";
import {
  buildInputValues,
  changeLetterOutcome,
  defaultSource,
  documentErrorMessage,
  documentFileIcon,
  documentSources,
  groupTemplatesByPurpose,
  initialInputDrafts,
  missingRequiredInputs,
  missingSourceMessage,
  sourcesForPurpose,
} from "./documentGeneration";

const field = (overrides: Partial<RewriteDocumentInputField>): RewriteDocumentInputField => ({
  key: "value",
  label: "Value",
  type: "text",
  required: false,
  sensitive: false,
  entity_type: null,
  multiple: false,
  ...overrides,
});

const baseSnapshot = { quote_id: 9, policy_number: "POL-9" } as unknown as RewriteContractSnapshot;

const revision = (
  id: number,
  overrides: Partial<PolicyRewriteRevision> = {},
  effectiveAt?: string,
): PolicyRewriteRevision => ({
  id,
  quote_version: 1,
  revision_type: "issue",
  change_id: null,
  change_status: null,
  created_at: "2026-01-01T10:00:00",
  created_by_user_id: 1,
  contract_snapshot: effectiveAt
    ? {
        ...baseSnapshot,
        _change: {
          id: 4,
          effective_at: effectiveAt,
          premium: null,
          notes: null,
          source_change_id: null,
        },
      }
    : baseSnapshot,
  ...overrides,
});

const cancellation = (
  id: number,
  overrides: Partial<RewriteCancellation> = {},
): RewriteCancellation => ({
  id,
  cancellation_type: "ordinary",
  effective_at: "2026-05-01",
  bound_at: "2026-04-20",
  reason: null,
  restored_at: null,
  restoration_type: null,
  affected_change_ids: [],
  invalidated_draft_ids: [],
  ...overrides,
});

const issue = revision(1);
const change = revision(
  3,
  {
    revision_type: "change_issue",
    change_id: 4,
    change_status: "issued",
    created_at: "2026-03-02T09:00:00",
  },
  "2026-03-01",
);
const reversedChange = revision(
  5,
  {
    revision_type: "change_issue",
    change_id: 6,
    change_status: "reversed",
    created_at: "2026-04-02T09:00:00",
  },
  "2026-04-01",
);

describe("documentSources", () => {
  it("offers only issued revisions and active cancellations, newest first", () => {
    const sources = documentSources(
      [
        revision(2, { revision_type: "review", created_at: "2026-01-01T09:00:00" }),
        issue,
        revision(4, { revision_type: "change_review", change_id: 4 }),
        change,
      ],
      [cancellation(7), cancellation(8, { restored_at: "2026-05-05T00:00:00" })],
    );

    expect(sources.map((source) => source.key)).toEqual([
      "revision:3",
      "revision:1",
      "cancellation:7",
    ]);
    expect(sources.map((source) => [source.kind, source.id])).toEqual([
      ["revision", 3],
      ["revision", 1],
      ["cancellation", 7],
    ]);
  });

  it("orders revisions by time even when the API order differs, breaking ties by id", () => {
    const sameInstant = { created_at: "2026-02-01T00:00:00" };
    const sources = documentSources(
      [
        revision(10, sameInstant),
        revision(
          12,
          { revision_type: "change_issue", change_id: 4, change_status: "issued", ...sameInstant },
          "2026-02-01",
        ),
        issue,
      ],
      [],
    );

    expect(sources.map((source) => source.id)).toEqual([12, 10, 1]);
  });

  it("describes each source so the user can pick the right snapshot", () => {
    const sources = documentSources(
      [issue, change, reversedChange],
      [cancellation(7), cancellation(9, { cancellation_type: "renewal" })],
    );
    const label = (key: string) => sources.find((source) => source.key === key)?.label;

    expect(label("revision:1")).toBe(`Issued policy · ${formatDate("2026-01-01T10:00:00")}`);
    expect(label("revision:3")).toBe(`Policy change #4 · effective ${formatDate("2026-03-01")}`);
    expect(label("revision:5")).toBe(
      `Policy change #6 · effective ${formatDate("2026-04-01")} · Reversed`,
    );
    expect(label("cancellation:7")).toBe(`Cancellation · effective ${formatDate("2026-05-01")}`);
    expect(label("cancellation:9")).toBe(
      `Renewal cancellation · effective ${formatDate("2026-05-01")}`,
    );
  });

  it("falls back to the revision date when a change snapshot has no effective date", () => {
    const [source] = documentSources(
      [
        revision(3, {
          revision_type: "change_issue",
          change_id: 4,
          change_status: "issued",
          created_at: "2026-03-02T09:00:00",
        }),
      ],
      [],
    );

    expect(source?.label).toBe(`Policy change #4 · ${formatDate("2026-03-02T09:00:00")}`);
  });

  it("flags which sources describe a policy change or a reversed change", () => {
    const sources = documentSources([issue, change, reversedChange], []);
    const flags = Object.fromEntries(
      sources.map((source) => [source.key, [source.changeIssue, source.reversed]]),
    );

    expect(flags).toEqual({
      "revision:1": [false, false],
      "revision:3": [true, false],
      "revision:5": [true, true],
    });
  });
});

describe("sourcesForPurpose", () => {
  const sources = documentSources([issue, change], [cancellation(7)]);
  const keys = (purpose: RewriteDocumentPurpose) =>
    sourcesForPurpose(sources, purpose).map((source) => source.key);

  it("uses only a cancellation for a cancellation letter", () => {
    expect(keys("cancellation_letter")).toEqual(["cancellation:7"]);
  });

  it("uses only an issued policy change for a change letter", () => {
    expect(keys("change_letter")).toEqual(["revision:3"]);
  });

  it("uses issued revisions, never a cancellation, for every other document", () => {
    for (const purpose of [
      "declarations",
      "renewal_letter",
      "pink_card",
      "certificate",
      "insurer_form",
      "other",
    ] as const) {
      expect(keys(purpose), purpose).toEqual(["revision:3", "revision:1"]);
    }
  });
});

describe("defaultSource", () => {
  it("prefers the newest source that is still in effect", () => {
    const sources = documentSources([issue, change, reversedChange], []);

    expect(defaultSource(sources)?.key).toBe("revision:3");
  });

  it("falls back to the first source when every one is reversed", () => {
    const sources = documentSources([reversedChange], []);

    expect(defaultSource(sources)?.key).toBe("revision:5");
  });

  it("returns null when nothing can be generated from", () => {
    expect(defaultSource([])).toBeNull();
  });
});

describe("missingSourceMessage", () => {
  it("explains why nothing can be generated", () => {
    expect(missingSourceMessage("cancellation_letter")).toMatch(/no active cancellation/i);
    expect(missingSourceMessage("change_letter")).toMatch(/no issued policy change/i);
    expect(missingSourceMessage("certificate")).toMatch(/no issued revision/i);
  });
});

describe("initialInputDrafts", () => {
  it("starts each input empty, with checkboxes unticked", () => {
    expect(
      initialInputDrafts([
        field({ key: "note", type: "text" }),
        field({ key: "start", type: "date" }),
        field({ key: "amount", type: "number" }),
        field({ key: "agree", type: "checkbox" }),
        field({ key: "holder", type: "entity", entity_type: "additional_interest" }),
      ]),
    ).toEqual({ note: "", start: null, amount: null, agree: false, holder: null });
  });
});

describe("missingRequiredInputs", () => {
  const fields = [
    field({ key: "note", label: "Note", type: "text", required: true }),
    field({ key: "start", label: "Start", type: "date", required: true }),
    field({ key: "amount", label: "Amount", type: "number", required: true }),
    field({ key: "agree", label: "Agree", type: "checkbox", required: true }),
    field({
      key: "holder",
      label: "Holder",
      type: "entity",
      entity_type: "additional_interest",
      required: true,
    }),
    field({ key: "extra", label: "Extra", type: "text" }),
  ];

  it("lists every required input that is still empty, in template order", () => {
    expect(missingRequiredInputs(fields, { ...initialInputDrafts(fields), note: "   " })).toEqual([
      "Note",
      "Start",
      "Amount",
      "Holder",
    ]);
  });

  it("accepts a zero amount and an unticked required checkbox", () => {
    const contact = { id: 5, name: "Bank" } as AdditionalInterest;

    expect(
      missingRequiredInputs(fields, {
        note: "x",
        start: new Date(2026, 6, 1),
        amount: 0,
        agree: false,
        holder: contact,
        extra: "",
      }),
    ).toEqual([]);
  });

  it("treats a number that is not finite as missing", () => {
    const only = [field({ key: "amount", label: "Amount", type: "number", required: true })];

    expect(missingRequiredInputs(only, { amount: Number.NaN })).toEqual(["Amount"]);
  });
});

describe("buildInputValues", () => {
  it("preserves exact PDF choice exports and leading zeroes in banking text", () => {
    const fields = [
      field({ key: "product", type: "choice", options: [{ label: "Auto", value: "Auto Plan " }] }),
      field({ key: "bank", type: "text" }),
    ];
    expect(buildInputValues(fields, { product: "Auto Plan ", bank: "001" })).toEqual({
      product: "Auto Plan ",
      bank: "001",
    });
  });

  it("sends only the template's inputs, converted to what the server expects", () => {
    const fields = [
      field({ key: "note", type: "text" }),
      field({ key: "start", type: "date" }),
      field({ key: "amount", type: "number" }),
      field({ key: "agree", type: "checkbox" }),
      field({ key: "holder", type: "entity", entity_type: "additional_interest" }),
    ];
    const contact = { id: 42, name: "Holder Inc", city: "Ottawa" } as AdditionalInterest;

    expect(
      buildInputValues(fields, {
        note: "  hello  ",
        start: new Date(2026, 6, 1, 23, 59),
        amount: 12.5,
        agree: true,
        holder: contact,
        stale: "left over from another template",
      }),
    ).toEqual({
      note: "hello",
      start: "2026-07-01",
      amount: 12.5,
      agree: true,
      holder: 42,
    });
  });

  it("sends null for empty inputs and keeps a zero amount", () => {
    const fields = [
      field({ key: "note", type: "text" }),
      field({ key: "start", type: "date" }),
      field({ key: "amount", type: "number" }),
      field({ key: "zero", type: "number" }),
      field({ key: "agree", type: "checkbox" }),
      field({ key: "holder", type: "entity", entity_type: "additional_interest" }),
    ];

    expect(
      buildInputValues(fields, {
        note: "   ",
        start: null,
        amount: Number.NaN,
        zero: 0,
        agree: false,
        holder: null,
      }),
    ).toEqual({
      note: null,
      start: null,
      amount: null,
      zero: 0,
      agree: false,
      holder: null,
    });
  });

  it("treats a missing or mismatched draft as empty rather than guessing", () => {
    const fields = [
      field({ key: "note", type: "text" }),
      field({ key: "agree", type: "checkbox" }),
      field({ key: "holder", type: "entity", entity_type: "additional_interest" }),
    ];

    expect(buildInputValues(fields, { agree: "yes", holder: "7" })).toEqual({
      note: null,
      agree: false,
      holder: null,
    });
  });

  it("does not send an invalid date", () => {
    expect(
      buildInputValues([field({ key: "start", type: "date" })], { start: new Date("nope") }),
    ).toEqual({ start: null });
  });
});

describe("documentErrorMessage", () => {
  it("reads the server's message from an API error", () => {
    expect(
      documentErrorMessage({ response: { data: { message: "Invalid inputs: Holder." } } }, "x"),
    ).toBe("Invalid inputs: Holder.");
  });

  it("reads the message of a conflict, which the API client rejects without a response", () => {
    expect(
      documentErrorMessage(
        { type: "VERSION_CONFLICT", success: false, message: "Quote must be issued." },
        "x",
      ),
    ).toBe("Quote must be issued.");
  });

  it("falls back when there is no usable message", () => {
    expect(documentErrorMessage({ response: { data: { message: 5 } } }, "Fallback")).toBe(
      "Fallback",
    );
    expect(documentErrorMessage(null, "Fallback")).toBe("Fallback");
    expect(documentErrorMessage(new Error(""), "Fallback")).toBe("Fallback");
  });

  it("uses the message of a plain Error", () => {
    expect(documentErrorMessage(new Error("Network Error"), "Fallback")).toBe("Network Error");
  });
});

describe("groupTemplatesByPurpose", () => {
  const template = (
    id: number,
    name: string,
    purpose: RewriteDocumentPurpose,
  ): RewriteDocumentTemplate => ({
    id,
    name,
    description: null,
    purpose,
    contract_type: null,
    line_of_business_id: null,
    line_of_business_name: null,
    document_category_id: 1,
    document_category_name: null,
    original_filename: "form.docx",
    file_type: "docx",
    field_mappings: {},
    input_fields: [],
    is_builtin: false,
    replaces_template_id: null,
    is_active: true,
    uploaded_by: null,
    created_at: null,
    updated_at: null,
  });

  it("groups templates under their purpose in the standard order, keeping their own order", () => {
    expect(
      groupTemplatesByPurpose([
        template(4, "Certificate of liability", "certificate"),
        template(1, "Auto declarations", "declarations"),
        template(3, "Pink card", "pink_card"),
        template(2, "Home declarations", "declarations"),
      ]),
    ).toEqual([
      {
        label: "Declarations",
        items: [
          { label: "Auto declarations", value: 1 },
          { label: "Home declarations", value: 2 },
        ],
      },
      { label: "Pink card", items: [{ label: "Pink card", value: 3 }] },
      { label: "Certificate", items: [{ label: "Certificate of liability", value: 4 }] },
    ]);
  });

  it("offers no groups when there are no templates", () => {
    expect(groupTemplatesByPurpose([])).toEqual([]);
  });
});

describe("documentFileIcon", () => {
  it("picks an icon from the file extension, ignoring case", () => {
    expect(documentFileIcon("Declarations_POL-9.pdf")).toBe("pi pi-file-pdf");
    expect(documentFileIcon("Letter.DOCX")).toBe("pi pi-file-word");
    expect(documentFileIcon("old.doc")).toBe("pi pi-file-word");
  });

  it("falls back to a plain file icon", () => {
    expect(documentFileIcon("notes.txt")).toBe("pi pi-file");
    expect(documentFileIcon("no-extension")).toBe("pi pi-file");
  });
});

describe("changeLetterOutcome", () => {
  const letters = (overrides: Partial<PolicyRewriteChangeLetters>): PolicyRewriteChangeLetters => ({
    generated: [],
    skipped: [],
    failed: [],
    ...overrides,
  });

  it("says nothing when no letters apply or the response carries no documents", () => {
    expect(changeLetterOutcome(undefined)).toEqual({ added: null, attention: [] });
    expect(changeLetterOutcome(letters({}))).toEqual({ added: null, attention: [] });
  });

  it("names a single generated letter", () => {
    expect(
      changeLetterOutcome(
        letters({ generated: [{ template_id: 1, name: "Change letter", document_id: 7 }] }),
      ),
    ).toEqual({
      added: `Change letter "Change letter" was added to the policy's Documents.`,
      attention: [],
    });
  });

  it("counts several generated letters", () => {
    const generated = [
      { template_id: 1, name: "A", document_id: 7 },
      { template_id: 2, name: "B", document_id: 8 },
      { template_id: 3, name: "C", document_id: 9 },
    ];
    expect(changeLetterOutcome(letters({ generated })).added).toBe(
      "3 change letters were added to the policy's Documents.",
    );
  });

  it("explains each skipped letter and each failure, skipped first", () => {
    const outcome = changeLetterOutcome(
      letters({
        generated: [{ template_id: 1, name: "Change letter", document_id: 7 }],
        skipped: [
          { template_id: 2, name: "Needs a reason", reason: "requires_inputs" },
          { template_id: 3, name: "Late letter", reason: "time_limit" },
        ],
        failed: [
          {
            template_id: 4,
            name: "Broken letter",
            message: "The document could not be generated.",
          },
          { template_id: null, name: null, message: "The document could not be generated." },
        ],
      }),
    );
    expect(outcome.added).toBe(
      `Change letter "Change letter" was added to the policy's Documents.`,
    );
    expect(outcome.attention).toEqual([
      `"Needs a reason" needs details entered for each letter, so it was not generated automatically.`,
      `"Late letter" was not generated because earlier letters took too long.`,
      `Could not generate "Broken letter": The document could not be generated.`,
      "Could not generate change letters: The document could not be generated.",
    ]);
  });

  it("still reports problems when nothing was generated", () => {
    expect(
      changeLetterOutcome(
        letters({
          skipped: [{ template_id: 2, name: "Needs a reason", reason: "requires_inputs" }],
        }),
      ),
    ).toEqual({
      added: null,
      attention: [
        `"Needs a reason" needs details entered for each letter, so it was not generated automatically.`,
      ],
    });
  });
});
