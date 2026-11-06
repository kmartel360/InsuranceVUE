import type {
  AutoDriver,
  AutoDriverAssignment,
  AutoDriverRole,
  AutoVehicle,
} from "./autoPolicyApi";

export const DRIVER_ROLE_OPTIONS = [
  { value: "principal", label: "Principal" },
  { value: "secondary", label: "Secondary" },
  { value: "occasional", label: "Occasional" },
  { value: "excluded", label: "Excluded (OPCF 28A)" },
] satisfies Array<{ value: AutoDriverRole; label: string }>;

type AssignmentDriver = Pick<AutoDriver, "vehicle_assignments" | "principal_vehicle_id" | "role">;
type AssignmentVehicle = Pick<AutoVehicle, "id" | "vehicle_uuid">;

export function driverAssignments(
  driver: AssignmentDriver,
  vehicles: AssignmentVehicle[],
): AutoDriverAssignment[] {
  if (driver.vehicle_assignments != null)
    return driver.vehicle_assignments.map((entry) => ({ ...entry }));
  const vehicle = vehicles.find((row) => row.id != null && row.id === driver.principal_vehicle_id);
  if (vehicle?.vehicle_uuid && DRIVER_ROLE_OPTIONS.some((option) => option.value === driver.role)) {
    const role = DRIVER_ROLE_OPTIONS.find((option) => option.value === driver.role)!.value;
    return [{ vehicle_key: vehicle.vehicle_uuid, role }];
  }
  return [];
}

export function validateDriverAssignments(
  vehicles: AssignmentVehicle[],
  drivers: AssignmentDriver[],
): void {
  const keys = new Set(vehicles.map((vehicle) => vehicle.vehicle_uuid));
  const principals = new Set<string>();
  for (const driver of drivers) {
    const seen = new Set<string>();
    for (const assignment of driverAssignments(driver, vehicles)) {
      if (!DRIVER_ROLE_OPTIONS.some((option) => option.value === assignment.role))
        throw new Error("A driver assignment has an unsupported role.");
      if (!keys.has(assignment.vehicle_key))
        throw new Error("A driver assignment refers to a vehicle no longer on this policy.");
      if (seen.has(assignment.vehicle_key))
        throw new Error("A driver can have only one role on each vehicle.");
      seen.add(assignment.vehicle_key);
      if (assignment.role === "principal") {
        if (principals.has(assignment.vehicle_key))
          throw new Error("A vehicle can have at most one principal driver.");
        principals.add(assignment.vehicle_key);
      }
    }
  }
}

export function suggestedDriverRole(
  dob: string | null | undefined,
  effective: string | null | undefined,
): "secondary" | "occasional" | null {
  if (
    !dob ||
    !effective ||
    !/^\d{4}-\d{2}-\d{2}$/.test(dob) ||
    !/^\d{4}-\d{2}-\d{2}$/.test(effective)
  )
    return null;
  const birth = new Date(`${dob}T00:00:00Z`);
  const start = new Date(`${effective}T00:00:00Z`);
  if (
    !Number.isFinite(birth.valueOf()) ||
    !Number.isFinite(start.valueOf()) ||
    birth.toISOString().slice(0, 10) !== dob ||
    start.toISOString().slice(0, 10) !== effective ||
    birth > start
  )
    return null;
  const birthdayPassed = effective.slice(5) >= dob.slice(5);
  const age = start.getUTCFullYear() - birth.getUTCFullYear() - (birthdayPassed ? 0 : 1);
  return age >= 25 ? "secondary" : "occasional";
}

export function removeVehicleAssignments(
  drivers: AutoDriver[],
  vehicles: AutoVehicle[],
  removedKey: string,
): AutoDriver[] {
  return drivers.map((driver) =>
    driverAssignments(driver, vehicles).some((entry) => entry.vehicle_key === removedKey)
      ? {
          ...driver,
          vehicle_assignments: driverAssignments(driver, vehicles).filter(
            (entry) => entry.vehicle_key !== removedKey,
          ),
          principal_vehicle_id:
            vehicles.find((vehicle) => vehicle.vehicle_uuid === removedKey)?.id ===
            driver.principal_vehicle_id
              ? null
              : (driver.principal_vehicle_id ?? null),
        }
      : driver,
  );
}
