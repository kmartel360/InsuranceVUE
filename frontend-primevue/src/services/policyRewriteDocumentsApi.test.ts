import { afterEach, describe, expect, it, vi } from "vite-plus/test";
import {
  REWRITE_DOCUMENT_PURPOSES,
  catalogueScopesForPurpose,
  policyRewriteDocumentsApi,
  rewriteDocumentDisplayName,
  rewriteDocumentFileTypeLabel,
  rewriteDocumentPurposeLabel,
  type RewriteDocumentFileType,
  type RewriteDocumentPurpose,
  type RewriteDocumentTemplateSettings,
} from "./policyRewriteDocumentsApi";

const mocks = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn(), put: vi.fn() }));
vi.mock("@/services/api", () => ({
  api: { get: mocks.get, post: mocks.post, put: mocks.put },
}));
afterEach(() => vi.resetAllMocks());

const ok = <T>(data: T) => ({ data: { success: true, data } });

describe("document templates", () => {
  it("lists templates with the filters it was given", async () => {
    const templates = [{ id: 3, name: "Pink card", purpose: "pink_card" }];
    mocks.get.mockResolvedValue(ok(templates));

    const query = {
      purpose: "pink_card" as const,
      contract_type: "auto" as const,
      line_of_business_id: 2,
    };
    expect(await policyRewriteDocumentsApi.listTemplates(query)).toBe(templates);
    expect(mocks.get).toHaveBeenCalledExactlyOnceWith("/policy-rewrite/document-templates", {
      params: query,
    });
  });

  it("lists every template when no filter is given", async () => {
    mocks.get.mockResolvedValue(ok([]));

    await policyRewriteDocumentsApi.listTemplates();
    expect(mocks.get).toHaveBeenCalledExactlyOnceWith("/policy-rewrite/document-templates", {
      params: {},
    });
  });

  it("loads one template with its detected template fields", async () => {
    const detail = { id: 5, template_fields: ["policy", "Note"] };
    mocks.get.mockResolvedValue(ok(detail));

    expect(await policyRewriteDocumentsApi.getTemplate(5)).toBe(detail);
    expect(mocks.get).toHaveBeenCalledExactlyOnceWith("/policy-rewrite/document-templates/5");
  });

  it("uploads the file and its settings as one multipart request", async () => {
    const created = { id: 9, name: "Certificate" };
    mocks.post.mockResolvedValue(ok(created));
    const file = new File(["template"], "certificate.docx", {
      type: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    });
    const settings: RewriteDocumentTemplateSettings = {
      name: "Certificate",
      purpose: "certificate",
      contract_type: "home",
      document_category_id: 4,
      field_mappings: { PolicyNumber: "policy.policy_number" },
      input_fields: [
        {
          key: "holder",
          label: "Certificate holder",
          type: "entity",
          required: true,
          sensitive: false,
          entity_type: "additional_interest",
          multiple: false,
        },
      ],
    };

    expect(await policyRewriteDocumentsApi.createTemplate(file, settings)).toBe(created);

    expect(mocks.post).toHaveBeenCalledTimes(1);
    const [url, body, ...rest] = mocks.post.mock.calls[0]!;
    expect(url).toBe("/policy-rewrite/document-templates");
    expect(rest).toEqual([]);
    expect(body).toBeInstanceOf(FormData);
    const form = body as FormData;
    expect((form.get("file") as File).name).toBe("certificate.docx");
    expect(JSON.parse(form.get("metadata") as string)).toEqual(settings);
  });

  it("updates a template's settings and active flag", async () => {
    const updated = { id: 5, is_active: false };
    mocks.put.mockResolvedValue(ok(updated));
    const payload = { name: "Renamed", is_active: false };

    expect(await policyRewriteDocumentsApi.updateTemplate(5, payload)).toBe(updated);
    expect(mocks.put).toHaveBeenCalledExactlyOnceWith(
      "/policy-rewrite/document-templates/5",
      payload,
    );
  });

  it("downloads the uploaded template source as a blob", async () => {
    const blob = new Blob(["docx"]);
    mocks.get.mockResolvedValue({ data: blob });

    expect(await policyRewriteDocumentsApi.downloadTemplateFile(5)).toBe(blob);
    expect(mocks.get).toHaveBeenCalledExactlyOnceWith("/policy-rewrite/document-templates/5/file", {
      responseType: "blob",
    });
  });

  it("loads the field catalogue for a contract type and line", async () => {
    const catalogue = {
      contract_type: "commercial",
      line_of_business_id: 7,
      fields: [{ path: "contract.values.fleet[].unit", label: "Unit", type: "string" }],
    };
    mocks.get.mockResolvedValue(ok(catalogue));

    const query = { contract_type: "commercial" as const, line_of_business_id: 7 };
    expect(await policyRewriteDocumentsApi.getFieldCatalogue(query)).toBe(catalogue);
    expect(mocks.get).toHaveBeenCalledExactlyOnceWith("/policy-rewrite/document-field-catalogue", {
      params: query,
    });
  });
});

describe("generated documents", () => {
  it("lists the documents generated for one policy", async () => {
    const documents = [{ id: 11, filename: "Pink card_POL1_0123456789ab.pdf" }];
    mocks.get.mockResolvedValue(ok(documents));

    expect(await policyRewriteDocumentsApi.listPolicyDocuments("251860", 42)).toBe(documents);
    expect(mocks.get).toHaveBeenCalledExactlyOnceWith(
      "/accounts/251860/policy-rewrite/quotes/42/documents",
    );
  });

  it("generates from an issued revision and sends only the template and typed inputs", async () => {
    const result = { document: { id: 12 }, download_url: "/api/documents/12/download" };
    mocks.post.mockResolvedValue(ok(result));
    const payload = {
      template_id: 3,
      inputs: { holder: 77, effective: "2026-07-01", amount: 12.5, agree: true, note: null },
    };

    expect(await policyRewriteDocumentsApi.generateFromRevision("251860", 42, 8, payload)).toBe(
      result,
    );
    expect(mocks.post).toHaveBeenCalledExactlyOnceWith(
      "/accounts/251860/policy-rewrite/quotes/42/revisions/8/documents",
      payload,
    );
  });

  it("generates from a cancellation", async () => {
    const result = { document: { id: 13 }, download_url: "/api/documents/13/download" };
    mocks.post.mockResolvedValue(ok(result));
    const payload = { template_id: 4, inputs: {} };

    expect(await policyRewriteDocumentsApi.generateFromCancellation("251860", 42, 6, payload)).toBe(
      result,
    );
    expect(mocks.post).toHaveBeenCalledExactlyOnceWith(
      "/accounts/251860/policy-rewrite/quotes/42/cancellations/6/documents",
      payload,
    );
  });

  it("views and downloads a generated document as a blob", async () => {
    const view = new Blob(["view"]);
    const download = new Blob(["download"]);
    mocks.get.mockResolvedValueOnce({ data: view }).mockResolvedValueOnce({ data: download });

    expect(await policyRewriteDocumentsApi.viewDocument(12)).toBe(view);
    expect(await policyRewriteDocumentsApi.downloadDocument(12)).toBe(download);
    expect(mocks.get.mock.calls).toEqual([
      ["/documents/12/view", { responseType: "blob" }],
      ["/documents/12/download", { responseType: "blob" }],
    ]);
  });
});

describe("helpers", () => {
  it("offers change fields only to change letters and cancellation fields only to cancellation letters", () => {
    expect(catalogueScopesForPurpose("change_letter")).toEqual(["policy", "change"]);
    expect(catalogueScopesForPurpose("cancellation_letter")).toEqual(["policy", "cancellation"]);

    const others = REWRITE_DOCUMENT_PURPOSES.map((item) => item.value).filter(
      (purpose) => purpose !== "change_letter" && purpose !== "cancellation_letter",
    );
    for (const purpose of others) {
      expect(catalogueScopesForPurpose(purpose)).toEqual(["policy"]);
    }
  });

  it("labels each purpose and falls back to the raw value", () => {
    expect(rewriteDocumentPurposeLabel("pink_card")).toBe("Pink card");
    expect(rewriteDocumentPurposeLabel("insurer_form")).toBe("Insurer form");
    expect(rewriteDocumentPurposeLabel("mystery" as RewriteDocumentPurpose)).toBe("mystery");
  });

  it("names each template file format", () => {
    expect(rewriteDocumentFileTypeLabel("docx")).toBe("Word document");
    expect(rewriteDocumentFileTypeLabel("pdf_form")).toBe("Fillable PDF");
    expect(rewriteDocumentFileTypeLabel("odt" as RewriteDocumentFileType)).toBe("odt");
  });

  it("hides the unique suffix of a generated filename", () => {
    expect(rewriteDocumentDisplayName("Pink card_POL-1001_0123456789ab.pdf")).toBe(
      "Pink card_POL-1001.pdf",
    );
    expect(rewriteDocumentDisplayName("Change letter_POL-1_a1b2c3d4e5f6.docx")).toBe(
      "Change letter_POL-1.docx",
    );
  });

  it("leaves other filenames untouched", () => {
    expect(rewriteDocumentDisplayName("Declarations.pdf")).toBe("Declarations.pdf");
    expect(rewriteDocumentDisplayName("Note_0123456789a.pdf")).toBe("Note_0123456789a.pdf");
    expect(rewriteDocumentDisplayName("Note_0123456789abc.pdf")).toBe("Note_0123456789abc.pdf");
    expect(rewriteDocumentDisplayName("Note_0123456789ab_final.pdf")).toBe(
      "Note_0123456789ab_final.pdf",
    );
  });
});
