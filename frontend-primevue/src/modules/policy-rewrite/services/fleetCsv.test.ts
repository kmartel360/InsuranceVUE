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
});
