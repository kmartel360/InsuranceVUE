import { describe, expect, it } from "vite-plus/test";
import {
  exportFleetVehiclesCsv,
  fleetScheduleCsvTemplate,
  parseFleetVehiclesCsv,
} from "./fleetCsv";

describe("fleetCsv", () => {
  it("parses the built-in CSV template cleanly", () => {
    const parsed = parseFleetVehiclesCsv(fleetScheduleCsvTemplate());
    expect(parsed.errors).toEqual([]);
    expect(parsed.warnings).toEqual([]);
    expect(parsed.vehicles).toHaveLength(1);
    expect(parsed.vehicles[0]).toMatchObject({
      year: 2024,
      make: "Ford",
      model: "F-550",
      vin: "1FDUF5HT5RDA12345",
      gvw: 8845,
      purchase_price: 92000,
      ownership: "financed",
      use_code: "business",
      is_commercial: true,
    });
  });

  it("roundtrips exported vehicles and detects duplicate VINs and invalid rows", () => {
    const csv = exportFleetVehiclesCsv([
      {
        year: 2023,
        make: "Isuzu",
        model: "NPR-HD",
        vin: "JALC4W163P7001111",
        gvw: 6577,
        purchase_price: 78000,
        ownership: "owned",
        use_code: "business",
        is_commercial: true,
      },
      {
        year: 2025,
        make: "Freightliner",
        model: "M2 106",
        vin: "1FVACWFC0SHAA2222",
        gvw: 11793,
        purchase_price: 145000,
        ownership: "leased",
        use_code: "business",
        is_commercial: true,
      },
    ]);
    const parsed = parseFleetVehiclesCsv(csv, new Set(["JALC4W163P7001111"]));
    expect(parsed.errors).toEqual([]);
    expect(parsed.vehicles).toHaveLength(2);
    expect(parsed.warnings.some((w) => w.includes("duplicate VIN"))).toBe(true);

    const invalid = parseFleetVehiclesCsv("year,make,model\nabc,Ford,F-350\n2024,,F-350\n");
    expect(invalid.vehicles).toHaveLength(0);
    expect(invalid.errors).toHaveLength(2);
  });

  it("neutralizes spreadsheet formula prefixes on export and warns on invalid numeric cells", () => {
    const csv = exportFleetVehiclesCsv([
      {
        year: 2024,
        make: "=CMD|' /C calc'!A0",
        model: "+SUM(A1:A2)",
        trim: "-1+1",
        lienholder_name: "@HYPERLINK(\"https://evil.test\")",
      },
    ]);
    expect(csv).toContain("'=CMD|' /C calc'!A0");
    expect(csv).toContain("'+SUM(A1:A2)");
    expect(csv).toContain("'-1+1");
    expect(csv).toContain("\"'@HYPERLINK(\"\"https://evil.test\"\")\"");

    const badNums = parseFleetVehiclesCsv(
      "year,make,model,gvw,purchase_price,annual_km\n2024,Ford,F-350,-100,not-a-num,-50\n",
    );
    expect(badNums.errors).toEqual([]);
    expect(badNums.vehicles).toHaveLength(1);
    expect(badNums.vehicles[0]!.gvw).toBeNull();
    expect(badNums.vehicles[0]!.purchase_price).toBeNull();
    expect(badNums.vehicles[0]!.annual_km).toBeNull();
    expect(badNums.warnings).toHaveLength(3);
  });

  it("rejects CSV uploads exceeding the row limit", () => {
    const rows = ["year,make,model"];
    for (let i = 0; i < 501; i++) rows.push("2024,Ford,F-350");
    const parsed = parseFleetVehiclesCsv(rows.join("\n"));
    expect(parsed.vehicles).toHaveLength(0);
    expect(parsed.errors[0]).toContain("500");
  });
});
