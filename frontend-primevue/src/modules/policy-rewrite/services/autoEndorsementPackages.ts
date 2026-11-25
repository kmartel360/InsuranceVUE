export interface AutoEndorsementPackage {
  code: string;
  label?: string | null;
  items: string[];
  coverage_codes: string[];
  quoted_premium?: number | null;
}

export const PAK_DEFINITIONS: Record<string, readonly (readonly string[])[]> = {
  PAK1: [
    ["20", "35", "43"],
    ["20", "35", "43A"],
    ["20", "35", "43R"],
  ],
  PAK2: [
    ["27", "35", "43"],
    ["27", "35", "43A"],
    ["27", "35", "43R"],
  ],
  PAK3: [
    ["20", "43"],
    ["20", "43A"],
    ["20", "43R"],
  ],
  PAK4: [["20", "35"]],
  PAK5: [
    ["20", "27", "43"],
    ["20", "27", "43A"],
    ["20", "27", "43R"],
  ],
  PAK6: [["20", "27"]],
  PAK7: [
    ["20", "27", "34"],
    ["20", "27", "35"],
  ],
  PAK8: [
    ["20", "27", "35", "43"],
    ["20", "27", "35", "43A"],
    ["20", "27", "35", "43R"],
  ],
  PAK9: [
    ["20", "27", "35"],
    ["20", "27", "35", "45"],
  ],
  PAK10: [
    ["2", "20", "43"],
    ["2", "20", "43A"],
    ["2", "20", "43R"],
  ],
  PAK11: [
    ["2", "20A", "27", "34"],
    ["2", "20", "27", "34"],
  ],
  PAK12: [["2", "20", "27", "34"]],
  PAK13: [["2", "20", "27"]],
  PAK14: [
    ["2", "20", "27", "43"],
    ["2", "20", "27", "43A"],
    ["2", "20", "27", "43R"],
  ],
  PAKC1: [["ACCW", "20", "26"]],
  PAKC2: [["ACCW", "33"]],
  EVP: [["2", "27", "35"]],
};

export const PAK_ITEM_TO_COVERAGE_CODE: Record<string, string> = {
  "20": "loss_of_use",
  "20A": "loss_of_use",
  "27": "opcf27",
  "43": "opcf_43",
  "43A": "opcf_43",
  "43R": "opcf_43",
  ACCW: "accident_forgiveness",
};

export const PAK_ITEM_LABELS: Record<string, string> = {
  "2": "OPCF 2",
  "20": "OPCF 20 (Loss of Use)",
  "20A": "OPCF 20A (Loss of Use)",
  "26": "#26",
  "27": "OPCF 27 (Non-Owned Auto)",
  "33": "#33",
  "34": "#34",
  "35": "OPCF 35 (Emergency Service)",
  "43": "OPCF 43 (Waiver of Depreciation)",
  "43A": "OPCF 43A (Waiver of Depreciation)",
  "43R": "OPCF 43R (Waiver of Depreciation)",
  "45": "#45",
  ACCW: "Accident Waiver",
};

export function coverageCodesForPakItems(items: readonly string[]): string[] {
  const codes: string[] = [];
  for (const item of items) {
    const mapped = PAK_ITEM_TO_COVERAGE_CODE[item.toUpperCase()];
    if (mapped && !codes.includes(mapped)) codes.push(mapped);
  }
  return codes;
}

export function formatPakItem(item: string): string {
  const upper = item.toUpperCase();
  return PAK_ITEM_LABELS[upper] ?? `#${upper}`;
}

export function formatPakItems(items: readonly string[]): string {
  return items.map(formatPakItem).join(", ");
}

export function formatPakTitle(pack: { code: string; label?: string | null }): string {
  const label = pack.label?.trim();
  if (!label || label.toUpperCase() === pack.code.toUpperCase()) return pack.code;
  return `${pack.code} — ${label}`;
}

export function packageForCoverage<
  T extends { code: string; coverage_codes?: readonly string[] },
>(packages: readonly T[] | undefined | null, coverageCode: string): T | undefined {
  return packages?.find((pack) => pack.coverage_codes?.includes(coverageCode));
}

export interface PakOption {
  code: string;
  label: string;
  defaultItems: string[];
  coverageCodes: string[];
}

export const PAK_OPTIONS: PakOption[] = Object.entries(PAK_DEFINITIONS).map(([code, combos]) => {
  const defaultItems = [...combos[0]!];
  const comboSummary = combos.map((combo) => combo.join("/")).join(" or ");
  return {
    code,
    label: `${code} (${comboSummary})`,
    defaultItems,
    coverageCodes: coverageCodesForPakItems(defaultItems),
  };
});
