// Lightweight fuzzy matcher for suggesting source_table/source_field mappings
// for unmapped template variables. No external dependency — bigram (Dice
// coefficient) + token-overlap scoring, plus a small insurance/CRM synonym map
// for terms plain string similarity won't catch (e.g. "eff_date" -> "effective_date").
//
// suggestFieldMatches() below runs entirely client-side against the tables/fields
// already loaded into the page. suggestFieldMatchesRemote() calls the backend's
// FieldResolver.suggest_mappings (rapidfuzz-based, searches every table including
// internal-scope fields) and is preferred — see TemplateFieldMappingPage.vue.

import { api } from "@/services/api";

export const SUGGESTION_THRESHOLD = 0.55;

export interface MatchCandidate {
  table: string;
  tableLabel: string;
  field: string;
  fieldLabel: string;
  score: number;
}

export interface TableFieldsIndex {
  [tableName: string]: { name: string; label: string }[];
}

const SYNONYMS: Record<string, string[]> = {
  cert_holder: ["contact"],
  certificate_holder: ["contact"],
  holder: ["contact"],
  insured: ["account_member", "client"],
  named_insured: ["account_member"],
  eff_date: ["effective_date"],
  effdate: ["effective_date"],
  exp_date: ["expiration_date"],
  expdate: ["expiration_date"],
  expiry_date: ["expiration_date"],
  expiry: ["expiration_date"],
  policy_no: ["policy_number"],
  policy_num: ["policy_number"],
  dob: ["date_of_birth"],
  birthdate: ["date_of_birth"],
  phone_no: ["phone"],
  tel: ["phone"],
  postal: ["postal_code"],
  zip: ["postal_code"],
  prov: ["province"],
  addr: ["address"],
  insurer: ["insurance_company"],
  carrier: ["insurance_company"],
  lob: ["line_of_business"],
  dba: ["company_name"],
};

function tokenize(s: string): string[] {
  return s
    .replace(/([a-z])([A-Z])/g, "$1_$2")
    .toLowerCase()
    .split(/[^a-z0-9]+/)
    .filter(Boolean);
}

function expandTokens(tokens: string[]): Set<string> {
  const expanded = new Set(tokens);
  for (const t of tokens) {
    if (SYNONYMS[t]) SYNONYMS[t].forEach((s) => expanded.add(s));
  }
  return expanded;
}

function bigrams(s: string): Set<string> {
  const padded = `_${s}_`;
  const grams = new Set<string>();
  for (let i = 0; i < padded.length - 1; i++) grams.add(padded.slice(i, i + 2));
  return grams;
}

function diceCoefficient(a: string, b: string): number {
  if (!a || !b) return 0;
  if (a === b) return 1;
  const setA = bigrams(a);
  const setB = bigrams(b);
  let overlap = 0;
  for (const g of setA) if (setB.has(g)) overlap++;
  return (2 * overlap) / (setA.size + setB.size);
}

function tokenOverlapScore(a: Set<string>, b: Set<string>): number {
  if (a.size === 0 || b.size === 0) return 0;
  let shared = 0;
  for (const t of a) if (b.has(t)) shared++;
  // Divide by the smaller set, not the larger — a short field like "city" fully
  // contained in "client_city" is a strong signal and should score near 1, not
  // get diluted just because the variable has more qualifying tokens.
  return shared / Math.min(a.size, b.size);
}

function sortedTokenKey(s: string): string {
  return tokenize(s).sort().join("_");
}

export function scoreVariableAgainstField(
  variableName: string,
  fieldName: string,
  fieldLabel: string,
  tableLabel = "",
): number {
  // Dotted catalog paths are 'category.key' — the bare key (last segment) is
  // what a docx author would actually type; tokenizing the dotted prefix too
  // would pollute matching with unrelated component-code words.
  const bareKey = fieldName.includes(".")
    ? fieldName.slice(fieldName.lastIndexOf(".") + 1)
    : fieldName;

  const varNorm = tokenize(variableName).join("_");
  const fieldNorm = tokenize(bareKey).join("_");
  const labelNorm = tokenize(fieldLabel).join("_");

  const varTokens = expandTokens(tokenize(variableName));
  // Include the table's own label tokens (e.g. the 'contact' table's label is
  // "Certificate Holder") — a bare attribute name like "name"/"city" is ambiguous
  // across many tables; it's which ENTITY the variable refers to (via these
  // table-identity tokens) that actually disambiguates the match.
  const fieldTokens = expandTokens([
    ...tokenize(bareKey),
    ...tokenize(fieldLabel),
    ...tokenize(tableLabel),
  ]);

  const diceScore = Math.max(
    diceCoefficient(varNorm, fieldNorm),
    diceCoefficient(varNorm, labelNorm),
  );
  const tokenScore = tokenOverlapScore(varTokens, fieldTokens);

  // A normalized exact match on the bare key is a certain match, not a fuzzy one.
  if (sortedTokenKey(variableName) === sortedTokenKey(bareKey)) return 1;

  // Real token containment (tokenScore) is a far stronger signal than raw
  // character similarity (diceScore) — char-only matching lets unrelated
  // fields like "lienholder_city" outrank "city" for variable "client_city"
  // just because "client" and "lienholder" happen to share the substring "lien".
  return diceScore * 0.35 + tokenScore * 0.65;
}

/** Top N candidate {table, field} matches for a single unmapped variable name, best first. */
export function suggestFieldMatches(
  variableName: string,
  tables: { name: string; label: string }[],
  fieldsByTable: TableFieldsIndex,
  topN = 3,
): MatchCandidate[] {
  const candidates: MatchCandidate[] = [];
  for (const t of tables) {
    for (const f of fieldsByTable[t.name] ?? []) {
      let score = scoreVariableAgainstField(variableName, f.name, f.label, t.label);
      // Legacy 'commercial_coverage' is slated for retirement in favour of the
      // schema-driven v2 'commercial_policy_coverage' — break near-ties in v2's
      // favour so it isn't shadowed by stable-sort table order (mirrors the
      // backend tie-break in FieldResolver.suggest_mappings()).
      if (t.name === "commercial_coverage") score -= 1e-3;
      if (score > 0) {
        candidates.push({
          table: t.name,
          tableLabel: t.label,
          field: f.name,
          fieldLabel: f.label,
          score,
        });
      }
    }
  }
  candidates.sort((a, b) => b.score - a.score);
  return candidates.slice(0, topN);
}

interface RemoteCandidate {
  table: string;
  table_label: string;
  field: string;
  field_label: string;
  score: number;
}

function toMatchCandidate(c: RemoteCandidate): MatchCandidate {
  return {
    table: c.table,
    tableLabel: c.table_label,
    field: c.field,
    fieldLabel: c.field_label,
    score: c.score,
  };
}

/**
 * Backend-powered suggestions (rapidfuzz) for one or more variables at once.
 * Preferred over suggestFieldMatches() — searches every table/field server-side,
 * including internal-scope fields the client never loads. Pass documentTemplateId
 * to scope 'commercial_policy_coverage' candidates to that template's assigned
 * CoverageTemplate. Throws on network failure; callers should fall back to
 * suggestFieldMatches().
 */
export async function suggestFieldMatchesRemote(
  variableNames: string[],
  topN = 5,
  documentTemplateId?: number,
): Promise<Record<string, MatchCandidate[]>> {
  const { data } = await api.post("/template-fields/suggest", {
    variables: variableNames,
    top_n: topN,
    ...(documentTemplateId ? { document_template_id: documentTemplateId } : {}),
  });
  const suggestions = (data as any).suggestions as Record<string, RemoteCandidate[]>;
  const result: Record<string, MatchCandidate[]> = {};
  for (const [variable, candidates] of Object.entries(suggestions ?? {})) {
    result[variable] = candidates.map(toMatchCandidate);
  }
  return result;
}
