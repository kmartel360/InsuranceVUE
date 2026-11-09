import { describe, expect, it } from "vite-plus/test";

const owned = {
  ...import.meta.glob("./**/*.{vue,ts}", { query: "?raw", import: "default", eager: true }),
  ...import.meta.glob("../../components/policies/PolicyRewriteAutoQuoteForm.vue", {
    query: "?raw",
    import: "default",
    eager: true,
  }),
  ...import.meta.glob("../../services/policyRewriteApi.ts", {
    query: "?raw",
    import: "default",
    eager: true,
  }),
  ...import.meta.glob("../../services/policyRewriteDocumentsApi.ts", {
    query: "?raw",
    import: "default",
    eager: true,
  }),
};
const legacy = {
  ...import.meta.glob("../auto-policy/**/*.{vue,ts}", {
    query: "?raw",
    import: "default",
    eager: true,
  }),
  ...import.meta.glob("../../services/auto*.ts", {
    query: "?raw",
    import: "default",
    eager: true,
  }),
};

describe("Auto lifecycle ownership boundary", () => {
  it("does not import legacy Auto code or call legacy Auto endpoints from rewrite code", () => {
    for (const [path, source] of Object.entries(owned)) {
      if (path.endsWith(".test.ts")) continue;
      expect(typeof source, path).toBe("string");
      expect(source, path).not.toMatch(
        /(?:@\/modules\/auto-policy\/|@\/services\/(?:autoPolicyApi|autoDriverAssignments|autoCoverageCompatibility|autoCoverageCatalogueApi|autoQuoteImport|policiesApi)|["'`]\/auto-policy\/)/,
      );
    }
  });

  it("does not import rewrite implementations from legacy Auto code", () => {
    for (const [path, source] of Object.entries(legacy)) {
      if (path.endsWith(".test.ts")) continue;
      expect(source, path).not.toMatch(
        /(?:policy-rewrite\/|policyRewriteApi|PolicyRewriteAutoQuote)/,
      );
    }
  });
});
