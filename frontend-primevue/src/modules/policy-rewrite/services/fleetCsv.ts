export interface FleetCsvVehicleRow {
  year: number;
  make: string;
  model: string;
  trim: string | null;
  vin: string | null;
  plate: string | null;
  use_code: "pleasure" | "commute" | "business" | "farm";
  ownership: "owned" | "leased" | "financed";
  purchase_price: number | null;
  gvw: number | null;
  normal_radius: number | null;
  max_radius: number | null;
  annual_km: number | null;
  is_commercial: boolean;
  lienholder_name: string | null;
}

export interface FleetCsvParseResult {
  vehicles: FleetCsvVehicleRow[];
  errors: string[];
  warnings: string[];
}

const HEADERS = [
  "year",
  "make",
  "model",
  "trim",
  "vin",
  "plate",
  "gvw",
  "purchase_price",
  "ownership",
  "use_code",
  "normal_radius",
  "max_radius",
  "annual_km",
  "is_commercial",
  "lienholder_name",
] as const;

const HEADER_ALIASES: Record<string, (typeof HEADERS)[number]> = {
  year: "year",
  yr: "year",
  model_year: "year",
  make: "make",
  manufacturer: "make",
  model: "model",
  trim: "trim",
  body_type: "trim",
  vin: "vin",
  serial: "vin",
  serial_number: "vin",
  plate: "plate",
  licence_plate: "plate",
  license_plate: "plate",
  gvw: "gvw",
  gvw_kg: "gvw",
  gross_vehicle_weight: "gvw",
  purchase_price: "purchase_price",
  list_price: "purchase_price",
  list_price_new: "purchase_price",
  value: "purchase_price",
  cost_new: "purchase_price",
  ownership: "ownership",
  use_code: "use_code",
  use: "use_code",
  normal_radius: "normal_radius",
  radius: "normal_radius",
  max_radius: "max_radius",
  annual_km: "annual_km",
  is_commercial: "is_commercial",
  commercial: "is_commercial",
  lienholder: "lienholder_name",
  lienholder_name: "lienholder_name",
  lessor: "lienholder_name",
};

const MAX_FLEET_CSV_ROWS = 500;

function escapeCsvCell(value: unknown): string {
  if (value == null) return "";
  const str = String(value);
  const safe = /^[\t\r ]*[=+\-@]/.test(str) ? `'${str}` : str;
  if (/[",\r\n]/.test(safe)) {
    return `"${safe.replace(/"/g, '""')}"`;
  }
  return safe;
}

function parseCsvRows(text: string): string[][] {
  const rows: string[][] = [];
  let row: string[] = [];
  let cell = "";
  let inQuotes = false;

  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (inQuotes) {
      if (ch === '"') {
        if (text[i + 1] === '"') {
          cell += '"';
          i++;
        } else {
          inQuotes = false;
        }
      } else {
        cell += ch;
      }
    } else if (ch === '"') {
      inQuotes = true;
    } else if (ch === ",") {
      row.push(cell.trim());
      cell = "";
    } else if (ch === "\r" || ch === "\n") {
      if (ch === "\r" && text[i + 1] === "\n") i++;
      row.push(cell.trim());
      if (row.some((v) => v.length > 0)) rows.push(row);
      row = [];
      cell = "";
    } else {
      cell += ch;
    }
  }
  row.push(cell.trim());
  if (row.some((v) => v.length > 0)) rows.push(row);
  return rows;
}

function parseOptionalInt(raw: string): number | null {
  if (!raw) return null;
  const cleaned = raw.replace(/[$,\s]/g, "");
  const num = Number(cleaned);
  return Number.isFinite(num) && num >= 0 ? Math.round(num) : null;
}

function parseOptionalNumber(raw: string): number | null {
  if (!raw) return null;
  const cleaned = raw.replace(/[$,\s]/g, "");
  const num = Number(cleaned);
  return Number.isFinite(num) && num >= 0 ? num : null;
}

export function fleetScheduleCsvTemplate(): string {
  const header = HEADERS.join(",");
  const sample = [
    "2024",
    "Ford",
    "F-550",
    "Chassis Cab",
    "1FDUF5HT5RDA12345",
    "BK12345",
    "8845",
    "92000",
    "financed",
    "business",
    "80",
    "160",
    "35000",
    "true",
    "Ford Credit Canada",
  ].join(",");
  return `${header}\n${sample}\n`;
}

export interface FleetCsvExportableVehicle {
  year?: number | null;
  make?: string | null;
  model?: string | null;
  trim?: string | null;
  vin?: string | null;
  plate?: string | null;
  gvw?: number | null;
  purchase_price?: number | string | null;
  ownership?: string | null;
  use_code?: string | null;
  normal_radius?: number | null;
  max_radius?: number | null;
  annual_km?: number | null;
  is_commercial?: boolean | null;
  lienholder_name?: string | null;
}

export function exportFleetVehiclesCsv(
  vehicles: ReadonlyArray<FleetCsvExportableVehicle>,
): string {
  const lines = [HEADERS.join(",")];
  for (const v of vehicles) {
    const row = [
      v.year ?? "",
      v.make ?? "",
      v.model ?? "",
      v.trim ?? "",
      v.vin ?? "",
      v.plate ?? "",
      v.gvw ?? "",
      v.purchase_price ?? "",
      v.ownership ?? "owned",
      v.use_code ?? "business",
      v.normal_radius ?? "",
      v.max_radius ?? "",
      v.annual_km ?? "",
      v.is_commercial ?? true,
      v.lienholder_name ?? "",
    ];
    lines.push(row.map(escapeCsvCell).join(","));
  }
  return `${lines.join("\n")}\n`;
}

export function parseFleetVehiclesCsv(
  csvText: string,
  existingVins: ReadonlySet<string> = new Set(),
): FleetCsvParseResult {
  const rows = parseCsvRows(csvText.replace(/^\uFEFF/, ""));
  if (rows.length < 2) {
    return {
      vehicles: [],
      errors: ["CSV must contain a header row and at least one vehicle row."],
      warnings: [],
    };
  }
  if (rows.length - 1 > MAX_FLEET_CSV_ROWS) {
    return {
      vehicles: [],
      errors: [`CSV exceeds the maximum of ${MAX_FLEET_CSV_ROWS} vehicle rows.`],
      warnings: [],
    };
  }

  const colMap = new Map<(typeof HEADERS)[number], number>();
  rows[0].forEach((rawHeader, idx) => {
    const normalized = rawHeader.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "");
    const mapped = HEADER_ALIASES[normalized];
    if (mapped && !colMap.has(mapped)) colMap.set(mapped, idx);
  });

  if (!colMap.has("year") || !colMap.has("make") || !colMap.has("model")) {
    return {
      vehicles: [],
      errors: ["CSV header must include at least 'year', 'make', and 'model' columns."],
      warnings: [],
    };
  }

  const vehicles: FleetCsvVehicleRow[] = [];
  const errors: string[] = [];
  const warnings: string[] = [];
  const seenVins = new Set(
    Array.from(existingVins)
      .map((v) => v.trim().toUpperCase())
      .filter(Boolean),
  );

  for (let i = 1; i < rows.length; i++) {
    const row = rows[i];
    const rowNum = i + 1;
    const get = (key: (typeof HEADERS)[number]) => {
      const idx = colMap.get(key);
      return idx !== undefined ? (row[idx] ?? "").trim() : "";
    };

    const yearRaw = get("year");
    const year = Number(yearRaw);
    const make = get("make");
    const model = get("model");

    if (!Number.isInteger(year) || year < 1900 || year > 2100) {
      errors.push(`Row ${rowNum}: invalid year "${yearRaw}".`);
      continue;
    }
    if (!make || !model) {
      errors.push(`Row ${rowNum}: make and model are required.`);
      continue;
    }

    const vinRaw = get("vin").toUpperCase().replace(/\s+/g, "");
    let vin: string | null = vinRaw || null;
    if (vin && vin.length > 17) {
      warnings.push(`Row ${rowNum}: VIN "${vin}" truncated to 17 characters.`);
      vin = vin.slice(0, 17);
    }
    if (vin) {
      if (seenVins.has(vin)) {
        warnings.push(`Row ${rowNum}: duplicate VIN "${vin}" already exists in the schedule.`);
      }
      seenVins.add(vin);
    }

    const ownRaw = get("ownership").toLowerCase();
    const ownership: "owned" | "leased" | "financed" =
      ownRaw === "leased" || ownRaw === "lease"
        ? "leased"
        : ownRaw === "financed" || ownRaw === "finance"
          ? "financed"
          : "owned";

    const useRaw = get("use_code").toLowerCase();
    const use_code: "pleasure" | "commute" | "business" | "farm" =
      useRaw === "pleasure" || useRaw === "commute" || useRaw === "farm" ? useRaw : "business";

    const commRaw = get("is_commercial").toLowerCase();
    const is_commercial = commRaw ? !["false", "no", "0", "n"].includes(commRaw) : true;

    const parseWarnInt = (raw: string, fieldLabel: string): number | null => {
      if (!raw) return null;
      const parsed = parseOptionalInt(raw);
      if (parsed === null) {
        warnings.push(`Row ${rowNum}: ignored invalid ${fieldLabel} "${raw}".`);
      }
      return parsed;
    };
    const parseWarnNumber = (raw: string, fieldLabel: string): number | null => {
      if (!raw) return null;
      const parsed = parseOptionalNumber(raw);
      if (parsed === null) {
        warnings.push(`Row ${rowNum}: ignored invalid ${fieldLabel} "${raw}".`);
      }
      return parsed;
    };

    vehicles.push({
      year,
      make: make.slice(0, 100),
      model: model.slice(0, 100),
      trim: get("trim").slice(0, 100) || null,
      vin,
      plate: get("plate").toUpperCase().slice(0, 15) || null,
      gvw: parseWarnInt(get("gvw"), "GVW"),
      purchase_price: parseWarnNumber(get("purchase_price"), "purchase price"),
      ownership,
      use_code,
      normal_radius: parseWarnInt(get("normal_radius"), "normal radius"),
      max_radius: parseWarnInt(get("max_radius"), "max radius"),
      annual_km: parseWarnInt(get("annual_km"), "annual km"),
      is_commercial,
      lienholder_name: get("lienholder_name").slice(0, 255) || null,
    });
  }

  return { vehicles, errors, warnings };
}
