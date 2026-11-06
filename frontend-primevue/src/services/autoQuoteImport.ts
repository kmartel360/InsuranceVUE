import {
  newVehicle,
  newDriver,
  type AppliedQuoteResult,
  type AutoVehicle,
  type AutoDriver,
} from "./autoPolicyApi";
import { DRIVER_ROLE_OPTIONS, validateDriverAssignments } from "./autoDriverAssignments";

export type AutoQuoteImportMode = "append" | "replace";

export function importedAutoVehicles(preview: AppliedQuoteResult): AutoVehicle[] {
  return preview.vehicles.map((vehicle) => ({
    ...newVehicle(),
    year: vehicle.year,
    make: vehicle.make ?? "",
    model: vehicle.model ?? "",
    trim: vehicle.trim,
    vin: vehicle.vin,
    ownership: vehicle.ownership ?? null,
    purchase_date: vehicle.purchase_date ?? null,
    purchase_condition: vehicle.purchase_condition ?? null,
    km_at_purchase: vehicle.km_at_purchase ?? null,
    use_code: vehicle.use_code ?? null,
    annual_km: vehicle.annual_km,
    km_one_way: vehicle.km_one_way ?? null,
    business_km: vehicle.business_km ?? 0,
    class_rating: vehicle.class_rating,
    liability_star: vehicle.liability_star,
    collision_star: vehicle.collision_star,
    quoted_premium: vehicle.vehicle_premium,
    coverages: vehicle.coverages
      .filter((row) => !row.is_unrecorded)
      .map((row) => ({
        coverage_code: row.coverage_code,
        limit_amount: row.limit_amount ?? null,
        deductible: row.deductible ?? null,
        is_waived: row.is_waived,
        endorsements: row.endorsements.map((entry) => {
          if (
            !entry ||
            typeof entry !== "object" ||
            !("code" in entry) ||
            !("label" in entry) ||
            typeof entry.code !== "string" ||
            typeof entry.label !== "string"
          ) {
            throw new Error("An imported endorsement is invalid. No draft changes were applied.");
          }
          return { ...entry, code: entry.code, label: entry.label };
        }),
        notes: row.notes ?? null,
      })),
  }));
}

export function importedAutoDrivers(
  preview: AppliedQuoteResult,
  vehicles: AutoVehicle[] = importedAutoVehicles(preview),
): AutoDriver[] {
  const drivers = preview.drivers.map((source) => {
    const { ...driver } = source;
    const name = `${source.first_name} ${source.last_name}`.trim().toLocaleLowerCase();
    return {
      ...newDriver(),
      ...driver,
      role: source.role ?? null,
      licence_class: source.licence_class ?? null,
      licence_province: source.licence_province ?? null,
      principal_vehicle_id: null,
      suspensions: source.suspensions?.map((entry) => ({ ...entry })) ?? [],
      vehicle_assignments: preview.vehicles.flatMap((vehicle, index) =>
        vehicle.driver_roles
          .filter((entry) => entry.name.trim().toLocaleLowerCase() === name)
          .map((entry) => {
            const role = DRIVER_ROLE_OPTIONS.find((option) => option.value === entry.role)?.value;
            const key = vehicles[index]?.vehicle_uuid;
            if (!role || !key)
              throw new Error(
                "An imported driver assignment is invalid. No draft changes were applied.",
              );
            return { vehicle_key: key, role };
          }),
      ),
    };
  });
  validateDriverAssignments(vehicles, drivers);
  return drivers;
}
