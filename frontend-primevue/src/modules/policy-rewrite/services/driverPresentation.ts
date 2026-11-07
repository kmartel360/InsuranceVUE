import type { RewriteAutoDriver, RewriteAutoVehicle } from "@/services/policyRewriteApi";

export function driverIdentity(driver: RewriteAutoDriver) {
  return {
    first_name: driver.first_name?.trim() || driver.member_snapshot?.first_name || null,
    last_name: driver.last_name?.trim() || driver.member_snapshot?.last_name || null,
    date_of_birth: driver.date_of_birth || driver.member_snapshot?.date_of_birth || null,
  };
}

export function driverName(driver: RewriteAutoDriver) {
  const identity = driverIdentity(driver);
  return [identity.first_name, identity.last_name].filter(Boolean).join(" ") || "-";
}

function licensedYears(driver: RewriteAutoDriver, effective: string | null | undefined) {
  if (driver.years_licensed != null) return driver.years_licensed;
  const start = driver.g2_date;
  if (!start || !effective) return null;
  const validDate = (value: string) => {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
    const date = new Date(`${value}T00:00:00Z`);
    return Number.isFinite(date.getTime()) && date.toISOString().slice(0, 10) === value;
  };
  if (!validDate(start) || !validDate(effective) || effective < start) return null;
  return (
    Number(effective.slice(0, 4)) -
    Number(start.slice(0, 4)) -
    (effective.slice(5) < start.slice(5) ? 1 : 0)
  );
}

export function driverAssignments(driver: RewriteAutoDriver, vehicles: RewriteAutoVehicle[]) {
  const vehicleName = (key: string) => {
    const vehicle = vehicles.find((item) => item.vehicle_key === key);
    return vehicle
      ? [vehicle.year, vehicle.make, vehicle.model].filter(Boolean).join(" ")
      : "Vehicle";
  };
  return (
    driver.vehicle_assignments?.map((row) => ({
      vehicle: vehicleName(row.vehicle_key),
      role: row.role,
    })) ??
    (driver.principal_vehicle_key
      ? [{ vehicle: vehicleName(driver.principal_vehicle_key), role: driver.role }]
      : [])
  );
}

export function driverDetails(driver: RewriteAutoDriver, effective: string | null | undefined) {
  const identity = driverIdentity(driver);
  return [
    {
      title: "Identity",
      value: {
        first_name: identity.first_name,
        last_name: identity.last_name,
        gender: driver.gender,
        date_of_birth: identity.date_of_birth,
        marital_status: driver.marital_status,
        relationship: driver.relationship,
        retired: driver.retired,
        occupation: driver.occupation,
      },
    },
    {
      title: "Licence Information",
      value: {
        licence_number: driver.licence_number,
        licence_province: driver.licence_province,
        licence_class: driver.licence_class,
        years_licensed: licensedYears(driver, effective),
        g1_date: driver.g1_date,
        g2_date: driver.g2_date,
        g_date: driver.g_date,
        drivers_training: driver.drivers_training,
      },
    },
    {
      title: "Insurance Information",
      value: {
        continuously_insured_since: driver.continuously_insured_since,
        current_carrier: driver.current_carrier,
        current_company_since: driver.current_company_since,
      },
    },
  ];
}
