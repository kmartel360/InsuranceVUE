// Lightweight fuzzy matcher for suggesting field mappings for unmapped
// template variables. No external dependency — bigram (Dice coefficient) +
// token-overlap scoring, plus a small insurance/CRM synonym map for terms
// plain string similarity won't catch (e.g. "eff_date" -> "effective_date").

export const SUGGESTION_THRESHOLD = 0.55;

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
  const bareKey = fieldName.includes(".")
    ? fieldName.slice(fieldName.lastIndexOf(".") + 1)
    : fieldName;

  const varNorm = tokenize(variableName).join("_");
  const fieldNorm = tokenize(bareKey).join("_");
  const labelNorm = tokenize(fieldLabel).join("_");

  const varTokens = expandTokens(tokenize(variableName));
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

  if (sortedTokenKey(variableName) === sortedTokenKey(bareKey)) return 1;

  return diceScore * 0.35 + tokenScore * 0.65;
}
