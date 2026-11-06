import { describe, expect, it, vi } from "vite-plus/test";
import { importedAutoDrivers, importedAutoVehicles } from "./autoQuoteImport";
import { mapRewriteAutoPdf } from "./policyRewriteApi";
import { autoApi, type AppliedQuoteResult } from "./autoPolicyApi";

const mocks = vi.hoisted(() => ({ put: vi.fn(), post: vi.fn(), get: vi.fn() }));
vi.mock("@/services/api", () => ({ api: mocks }));

const preview: AppliedQuoteResult = {
  schema_version: 2,
  premium: 0,
  insured_name: "Sample Applicant",
  carrier: "Test Carrier",
  effective_date: "2026-11-05",
  vehicles: [
    {
      year: 2020,
      make: "Honda",
      model: "Civic",
      trim: null,
      vin: null,
      use_code: null,
      annual_km: null,
      business_km: 6000,
      class_rating: null,
      liability_star: null,
      collision_star: null,
      vehicle_premium: null,
      driver_roles: [],
      coverages: [
        {
          coverage_code: "tpl",
          is_waived: false,
          limit_amount: 2000000,
          deductible: 0,
          endorsements: [],
        },
        { coverage_code: "collision", is_waived: true, is_unrecorded: true, endorsements: [] },
        { coverage_code: "opcf48", is_waived: false, endorsements: [] },
      ],
    },
  ],
  drivers: [
    {
      first_name: "Sample",
      last_name: "Applicant",
      date_of_birth: null,
      gender: null,
      marital_status: null,
      licence_number: null,
      licence_class: null,
      licence_province: null,
      g_date: null,
      g2_date: null,
      g1_date: null,
      role: null,
      claims: [
        {
          at_fault: null,
          description: "Glass",
          source_charge: null,
          payments: { collision: 0, tp_bi: null },
        },
      ],
      lapses: [
        {
          id: "local-only",
          date: "2025-01-01",
          description: "Non-payment",
          duration_months: 1,
          reinstate_date: "2025-02-01",
        },
      ],
      suspensions: [
        {
          date: "2025-01-01",
          description: "Administrative",
          reinstate_date: null,
          duration_months: null,
        },
      ],
    },
  ],
  warnings: [],
};

describe("canonical PDF import adapters", () => {
  it("preserves recorded vehicle use without coercing commute to an absent value", () => {
    expect(
      importedAutoVehicles({
        ...preview,
        vehicles: preview.vehicles.map((vehicle) => ({ ...vehicle, use_code: "commute" })),
      })[0]!.use_code,
    ).toBe("commute");
  });
  it("preserves business kilometres, including an explicit zero, for production and rewrite imports", () => {
    expect(importedAutoVehicles(preview)[0]!.business_km).toBe(6000);
    expect(mapRewriteAutoPdf(preview, []).vehicles[0]!.business_km).toBe(6000);

    const missingKmPreview = {
      ...preview,
      vehicles: preview.vehicles.map((vehicle) => ({ ...vehicle, business_km: null })),
    };
    expect(importedAutoVehicles(missingKmPreview)[0]!.business_km).toBe(0);
    expect(mapRewriteAutoPdf(missingKmPreview, []).vehicles[0]!.business_km).toBe(0);

    const zeroKmPreview = {
      ...preview,
      vehicles: preview.vehicles.map((vehicle) => ({ ...vehicle, business_km: 0 })),
    };
    expect(importedAutoVehicles(zeroKmPreview)[0]!.business_km).toBe(0);
    expect(mapRewriteAutoPdf(zeroKmPreview, []).vehicles[0]!.business_km).toBe(0);
  });
  it("omits editor-only unknown selections at the production persistence boundary", async () => {
    mocks.put.mockResolvedValue({ data: { data: {} } });
    const vehicles = importedAutoVehicles({
      ...preview,
      vehicles: preview.vehicles.map((vehicle) => ({ ...vehicle, business_km: null })),
    });
    vehicles[0]!.coverages.push({
      coverage_code: "collision",
      is_unrecorded: true,
      is_waived: true,
      limit_amount: null,
      deductible: 1000,
      endorsements: [],
    });
    await autoApi.updateAssets(1, vehicles, []);
    const saved = mocks.put.mock.calls[0]![1].vehicles[0].coverages;
    expect(mocks.put.mock.calls[0]![1].vehicles[0].business_km).toBe(0);
    expect(saved).not.toContainEqual(expect.objectContaining({ coverage_code: "collision" }));
    expect(saved.every((row: object) => !("is_unrecorded" in row))).toBe(true);
    expect(vehicles[0]!.coverages.at(-1)!.is_unrecorded).toBe(true);
  });
  it("does not turn absent coverage, role, use, licence or per-car premium into defaults", () => {
    const [vehicle] = importedAutoVehicles(preview);
    expect(vehicle).toMatchObject({
      use_code: null,
      ownership: null,
      annual_km: null,
      business_km: 6000,
      quoted_premium: null,
    });
    expect(vehicle!.coverages.map((row) => row.coverage_code)).toEqual(["tpl", "opcf48"]);
    expect(importedAutoDrivers(preview)[0]).toMatchObject({
      role: null,
      licence_class: null,
      licence_province: null,
      principal_vehicle_id: null,
      claims: [{ at_fault: null, source_charge: null, payments: { collision: 0, tp_bi: null } }],
    });
    expect(importedAutoDrivers(preview)[0]!.suspensions).toEqual(preview.drivers[0]!.suspensions);
  });

  it("preserves unknown rewrite states, standalone OPCF48 and zero overall premium", () => {
    const mapped = mapRewriteAutoPdf(preview, []);
    expect(mapped.premium).toBe(0);
    expect(mapped.vehicles[0]!.quoted_premium).toBeNull();
    expect(mapped.vehicles[0]!.coverages).toEqual(
      expect.arrayContaining([
        expect.objectContaining({ coverage_code: "collision", state: "unknown" }),
        expect.objectContaining({ coverage_code: "opcf48", state: "included" }),
      ]),
    );
    expect(mapped.unmatchedDrivers[0]!.details).toMatchObject({
      role: null,
      claims: [{ at_fault: null, source_charge: null }],
    });
    expect(mapped.unmatchedDrivers[0]!.details.lapses?.[0]).not.toHaveProperty("id");
    expect(mapped.unmatchedDrivers[0]!.details.suspensions).toEqual(
      preview.drivers[0]!.suspensions,
    );
  });

  it("never substitutes a sum or first-car premium for an absent canonical total", () => {
    const mapped = mapRewriteAutoPdf(
      {
        ...preview,
        premium: null,
        vehicles: preview.vehicles.map((vehicle) => ({ ...vehicle, vehicle_premium: 1200 })),
      },
      [],
    );
    expect(mapped.premium).toBeNull();
  });
  it("retains one driver's principal assignments on two cars in both adapters without warnings", () => {
    const source = structuredClone(preview);
    source.vehicles.push(structuredClone(source.vehicles[0]!));
    source.drivers[0]!.role = "principal";
    source.drivers[0]!.suspensions![0]!.duration_months = 0;
    for (const vehicle of source.vehicles)
      vehicle.driver_roles = [{ name: "Sample Applicant", role: "principal" }];
    const vehicles = importedAutoVehicles(source);
    const driver = importedAutoDrivers(source, vehicles)[0]!;
    expect(driver.vehicle_assignments).toEqual(
      vehicles.map((vehicle) => ({ vehicle_key: vehicle.vehicle_uuid, role: "principal" })),
    );
    expect(driver.suspensions![0]!.duration_months).toBe(0);
    const rewrite = mapRewriteAutoPdf(source, []);
    expect(rewrite.unmatchedDrivers[0]!.details.vehicle_assignments).toHaveLength(2);
    expect(rewrite.warnings.join(" ")).not.toMatch(/principal vehicle|suspensions/i);
  });
  it("remaps temporary assignment keys during creation without mutating caller state", async () => {
    const vehicles = importedAutoVehicles(preview);
    const drivers = importedAutoDrivers(preview, vehicles);
    drivers[0]!.member_id = 1;
    drivers[0]!.vehicle_assignments = [
      { vehicle_key: vehicles[0]!.vehicle_uuid!, role: "principal" },
    ];
    const before = structuredClone(drivers);
    mocks.post
      .mockReset()
      .mockResolvedValueOnce({ data: { data: { id: 8 } } })
      .mockResolvedValueOnce({ data: { data: { id: 55, vehicle_uuid: "server-car" } } })
      .mockResolvedValueOnce({ data: { data: { id: 99 } } });
    mocks.get.mockResolvedValue({ data: { data: { id: 8 } } });
    await autoApi.createFull(
      { insured_name: "Sample", policy_number: "QUOTE", start_date: "2026-11-05" },
      vehicles,
      drivers,
    );
    expect(mocks.post.mock.calls[2]![1].vehicle_assignments).toEqual([
      { vehicle_key: "server-car", role: "principal" },
    ]);
    expect(drivers).toEqual(before);
  });
});
