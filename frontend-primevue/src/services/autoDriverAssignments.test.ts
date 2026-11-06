import { describe, expect, it } from "vite-plus/test";
import { newDriver, newVehicle } from "./autoPolicyApi";
import {
  driverAssignments,
  removeVehicleAssignments,
  suggestedDriverRole,
  validateDriverAssignments,
} from "./autoDriverAssignments";

describe("per-vehicle driver assignments", () => {
  const vehicles = [
    { ...newVehicle(), id: 1, vehicle_uuid: "one" },
    { ...newVehicle(), id: 2, vehicle_uuid: "two" },
  ];
  it("suggests age-appropriate roles at effective date, without changing selected roles", () => {
    const driver = {
      ...newDriver(),
      date_of_birth: "2001-11-05",
      vehicle_assignments: [{ vehicle_key: "one", role: "occasional" as const }],
    };
    expect(suggestedDriverRole(driver.date_of_birth, "2026-11-04")).toBe("occasional");
    expect(suggestedDriverRole(driver.date_of_birth, "2026-11-05")).toBe("secondary");
    expect(driver.vehicle_assignments[0]!.role).toBe("occasional");
    expect(suggestedDriverRole(null, "2026-11-05")).toBeNull();
    expect(suggestedDriverRole("2001-02-29", "2026-11-05")).toBeNull();
    expect(suggestedDriverRole("2027-01-01", "2026-11-05")).toBeNull();
  });
  it("does not infer pairings, resurrect explicit clears or require a principal", () => {
    expect(
      driverAssignments({ ...newDriver(), role: "principal", vehicle_assignments: null }, vehicles),
    ).toEqual([]);
    expect(
      driverAssignments(
        { ...newDriver(), role: "principal", principal_vehicle_id: 1, vehicle_assignments: null },
        vehicles,
      ),
    ).toEqual([{ vehicle_key: "one", role: "principal" }]);
    expect(
      driverAssignments({ ...newDriver(), role: "principal", principal_vehicle_id: 1 }, vehicles),
    ).toEqual([]);
    expect(() => validateDriverAssignments(vehicles, [newDriver()])).not.toThrow();
  });
  it("allows one driver principal on multiple cars and many secondary/occasional drivers", () => {
    const principal = {
      ...newDriver(),
      vehicle_assignments: vehicles.map((vehicle) => ({
        vehicle_key: vehicle.vehicle_uuid,
        role: "principal" as const,
      })),
    };
    const others = ["secondary", "occasional", "secondary", "occasional"].map((role) => ({
      ...newDriver(),
      vehicle_assignments: [{ vehicle_key: "one", role: role as "secondary" | "occasional" }],
    }));
    expect(() => validateDriverAssignments(vehicles, [principal, ...others])).not.toThrow();
    expect(() => validateDriverAssignments(vehicles, [principal, principal])).toThrow(
      "at most one",
    );
    expect(() =>
      validateDriverAssignments(vehicles, [
        {
          ...newDriver(),
          vehicle_assignments: [
            { vehicle_key: "one", role: "excluded" },
            { vehicle_key: "one", role: "occasional" },
          ],
        },
      ]),
    ).toThrow("only one role");
  });
  it("removes outgoing assignments only and leaves replacement unrecorded", () => {
    const driver = {
      ...newDriver(),
      principal_vehicle_id: 1,
      vehicle_assignments: [
        { vehicle_key: "one", role: "principal" as const },
        { vehicle_key: "two", role: "secondary" as const },
      ],
    };
    const result = removeVehicleAssignments([driver], vehicles, "one");
    expect(result[0]!.vehicle_assignments).toEqual([{ vehicle_key: "two", role: "secondary" }]);
    expect(result[0]!.principal_vehicle_id).toBeNull();
    expect(driver.vehicle_assignments).toHaveLength(2);
    expect(() => validateDriverAssignments([vehicles[1]!], [driver])).toThrow(
      "no longer on this policy",
    );
  });
});
