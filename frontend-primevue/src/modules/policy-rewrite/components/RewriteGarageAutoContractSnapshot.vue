<script setup lang="ts">
import { computed } from "vue";
import Tag from "primevue/tag";
import { formatCurrency, formatDate } from "@/utils/formatters";
import {
  GARAGE_BUSINESS_TYPE_OPTIONS,
  GARAGE_MED_REHAB_OPTIONS,
  GARAGE_SECTION_5_RATING_BASIS_OPTIONS,
  garageLocationLetter,
  normalizeGarageAutoContract,
  type RewriteGarageAutoContract,
} from "../services/garageAutoContract";

const props = defineProps<{ contract: RewriteGarageAutoContract }>();
const data = computed(() => normalizeGarageAutoContract(props.contract));

const businessTypeLabels = computed(() =>
  data.value.business.business_types.map(
    (code) => GARAGE_BUSINESS_TYPE_OPTIONS.find((opt) => opt.value === code)?.label ?? code,
  ),
);

const medRehabLabel = computed(() => {
  const opt = data.value.section_2_accident_benefits.medical_rehab_attendant_care.option;
  return GARAGE_MED_REHAB_OPTIONS.find((row) => row.value === opt)?.label ?? opt;
});

const section5BasisLabel = computed(() => {
  const basis = data.value.section_5_owned_automobiles.rating_basis;
  if (!basis) return "—";
  if (basis === "other") {
    return data.value.section_5_owned_automobiles.rating_basis_other || "Other";
  }
  return GARAGE_SECTION_5_RATING_BASIS_OPTIONS.find((row) => row.value === basis)?.label ?? basis;
});

function conditionLabel(value: string | null) {
  if (value === "catastrophic_only") return "Catastrophic Only";
  if (value === "an_impairment") return "All Impairments";
  return "";
}

const activeOptionalBenefits = computed(() => {
  const ab = data.value.section_2_accident_benefits;
  const rows: Array<{ label: string; detail: string }> = [];

  if (ab.medical_rehab_attendant_care.option !== "standard") {
    rows.push({
      label: "Medical, Rehab & Attendant Care",
      detail: medRehabLabel.value,
    });
  }
  if (ab.optional_catastrophic_impairment.included) {
    rows.push({
      label: "Additional Catastrophic Impairment",
      detail:
        ab.optional_catastrophic_impairment.limit != null
          ? `+${formatCurrency(ab.optional_catastrophic_impairment.limit)}`
          : "+$1,000,000",
    });
  }
  if (ab.income_replacement.included) {
    rows.push({
      label: "Income Replacement",
      detail:
        ab.income_replacement.weekly_limit != null
          ? `${formatCurrency(ab.income_replacement.weekly_limit)} / week`
          : "Included",
    });
  }
  if (ab.non_earner.included) {
    rows.push({
      label: "Non-Earner Benefit",
      detail: ab.non_earner.limit != null ? `${formatCurrency(ab.non_earner.limit)} / week` : "$185 / week",
    });
  }
  if (ab.caregiver.included) {
    rows.push({
      label: "Caregiver",
      detail: ["$250 / week (+ $50)", conditionLabel(ab.caregiver.condition)]
        .filter(Boolean)
        .join(" · "),
    });
  }
  if (ab.lost_educational_expenses.included) {
    rows.push({
      label: "Lost Educational Expenses",
      detail:
        ab.lost_educational_expenses.limit != null
          ? formatCurrency(ab.lost_educational_expenses.limit)
          : "$15,000",
    });
  }
  if (ab.expenses_of_visitors.included) {
    rows.push({ label: "Expenses of Visitors", detail: "Included" });
  }
  if (ab.housekeeping_home_maintenance.included) {
    rows.push({
      label: "Housekeeping & Home Maintenance",
      detail: ["$100 / week", conditionLabel(ab.housekeeping_home_maintenance.condition)]
        .filter(Boolean)
        .join(" · "),
    });
  }
  if (ab.damage_to_personal_items.included) {
    rows.push({ label: "Damage to Personal Items", detail: "Included" });
  }
  if (ab.death.included) {
    rows.push({
      label: "Death Benefit",
      detail: ab.death.limit === 50_000 ? "$50,000 / $20,000" : "$25,000 / $10,000",
    });
  }
  if (ab.funeral.included) {
    rows.push({
      label: "Funeral Expense",
      detail: ab.funeral.limit != null ? formatCurrency(ab.funeral.limit) : "$6,000",
    });
  }
  if (ab.dependant_care.included) {
    rows.push({
      label: "Dependant Care",
      detail: "$75 first + $25 additional (up to $150 / week)",
    });
  }
  if (ab.indexation.included) {
    rows.push({ label: "Indexation (CPI)", detail: "Included" });
  }
  return rows;
});

function locationLabel(locationId: string) {
  const idx = data.value.locations.findIndex((loc) => loc.location_id === locationId);
  if (idx < 0) return locationId;
  const loc = data.value.locations[idx]!;
  const addr = [loc.address1, loc.city].filter(Boolean).join(", ");
  return addr ? `(${garageLocationLetter(idx)}) ${addr}` : `(${garageLocationLetter(idx)})`;
}

function moneyOrDash(value: number | null | undefined) {
  return value == null ? "—" : formatCurrency(value);
}

const hasLienholder = computed(() =>
  Boolean(
    data.value.lienholder.name ||
      data.value.lienholder.address ||
      data.value.lienholder.city ||
      data.value.lienholder.province ||
      data.value.lienholder.postal_code,
  ),
);
</script>

<template>
  <div class="space-y-4">
    <!-- Application & Business Overview -->
    <section class="rounded-[2px] border border-surface-200 bg-surface-0 overflow-hidden">
      <div
        class="flex flex-wrap items-center justify-between gap-2 border-b border-surface-200 bg-surface-50 px-4 py-2.5"
      >
        <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Application, Premises &amp; Business Operations (OAF 4)
        </h3>
        <div class="flex flex-wrap gap-1.5">
          <Tag
            :value="data.application.new_policy ? 'New Policy' : 'Replacing / Renewal'"
            severity="info"
          />
          <Tag
            v-if="data.application.language_preferred"
            :value="data.application.language_preferred === 'french' ? 'French' : 'English'"
            severity="secondary"
          />
        </div>
      </div>

      <div class="p-4 space-y-4">
        <dl class="m-0 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 text-sm">
          <div v-if="data.application.replacing_policy_number">
            <dt class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Replacing Policy No.
            </dt>
            <dd class="m-0 mt-0.5 text-surface-900 tabular-nums">
              {{ data.application.replacing_policy_number }}
            </dd>
          </div>
          <div>
            <dt class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Effective Time
            </dt>
            <dd class="m-0 mt-0.5 text-surface-900 tabular-nums">
              {{ data.application.from_time || "12:01" }}
              {{ (data.application.from_meridiem || "am").toUpperCase() }} to
              {{ data.application.to_time || "12:01 am" }}
            </dd>
          </div>
          <div>
            <dt class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Estimated Total Payroll
            </dt>
            <dd class="m-0 mt-0.5 font-semibold text-surface-900 tabular-nums">
              {{ moneyOrDash(data.business.estimated_total_payroll) }}
            </dd>
          </div>
          <div>
            <dt class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Employees (FT / PT)
            </dt>
            <dd class="m-0 mt-0.5 text-surface-900 tabular-nums">
              {{ data.business.full_time_employees ?? "—" }} Full-Time ·
              {{ data.business.part_time_employees ?? "—" }} Part-Time
            </dd>
          </div>
        </dl>

        <div
          v-if="businessTypeLabels.length || data.business.description"
          class="border-t border-surface-100 pt-3 space-y-2"
        >
          <div v-if="businessTypeLabels.length" class="flex flex-wrap gap-1.5">
            <Tag v-for="label in businessTypeLabels" :key="label" :value="label" severity="secondary" />
          </div>
          <p v-if="data.business.description" class="m-0 text-sm text-surface-700 whitespace-pre-line">
            {{ data.business.description }}
          </p>
        </div>

        <!-- Premises Locations -->
        <div class="border-t border-surface-100 pt-3 space-y-2">
          <h4 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Item 1 — Business Premises Locations
          </h4>
          <div class="divide-y divide-surface-100 border border-surface-200 rounded-[2px]">
            <div
              v-for="(loc, idx) in data.locations"
              :key="loc.location_id"
              class="flex flex-wrap items-center justify-between gap-2 px-3 py-2 text-sm"
            >
              <div>
                <span class="font-semibold text-surface-900 mr-2">
                  ({{ garageLocationLetter(idx) }})
                </span>
                <span class="text-surface-700">
                  {{
                    [loc.address1, loc.address2, loc.city, loc.province, loc.postal_code]
                      .filter(Boolean)
                      .join(", ") || "Address not recorded"
                  }}
                </span>
              </div>
              <div class="flex items-center gap-1.5">
                <Tag v-if="loc.building" value="Building" severity="info" />
                <Tag v-if="loc.lot" value="Lot" severity="warn" />
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- Sections 1–4 Insuring Agreements -->
    <section class="rounded-[2px] border border-surface-200 bg-surface-0 overflow-hidden">
      <div class="border-b border-surface-200 bg-surface-50 px-4 py-2.5">
        <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Sections 1–4 — Liability, Accident Benefits, Uninsured Auto &amp; DC-PD
        </h3>
      </div>

      <div class="p-4 space-y-4">
        <div
          class="grid grid-cols-2 gap-px border border-surface-200 bg-surface-200 lg:grid-cols-4 rounded-[2px] overflow-hidden text-sm"
        >
          <div class="bg-surface-0 px-4 py-3 space-y-1">
            <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Sec. 1 Third Party Liability
            </div>
            <div class="font-semibold text-surface-900 tabular-nums">
              {{ moneyOrDash(data.section_1_liability.inclusive_limit) }}
            </div>
          </div>

          <div class="bg-surface-0 px-4 py-3 space-y-1">
            <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Sec. 2 Accident Benefits
            </div>
            <div class="font-semibold text-surface-900">Standard Included</div>
          </div>

          <div class="bg-surface-0 px-4 py-3 space-y-1">
            <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Sec. 3 Uninsured Auto
            </div>
            <div class="font-semibold text-surface-900">Statutory Limits</div>
          </div>

          <div class="bg-surface-0 px-4 py-3 space-y-1">
            <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Sec. 4 DC-PD
            </div>
            <div class="font-semibold text-surface-900 tabular-nums">
              Deductible {{ moneyOrDash(data.section_4_dcpd.deductible) }}
            </div>
          </div>
        </div>

        <div v-if="activeOptionalBenefits.length" class="space-y-2">
          <h4 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Optional &amp; Increased Accident Benefits Selected
          </h4>
          <div class="overflow-x-auto border border-surface-200 rounded-[2px]">
            <table class="w-full border-collapse text-sm">
              <thead>
                <tr class="bg-surface-50 border-b border-surface-200 text-left">
                  <th
                    class="px-3.5 py-2 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                  >
                    Benefit
                  </th>
                  <th
                    class="px-3.5 py-2 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                  >
                    Selection / Limit
                  </th>
                </tr>
              </thead>
              <tbody class="divide-y divide-surface-100">
                <tr v-for="row in activeOptionalBenefits" :key="row.label">
                  <td class="px-3.5 py-2 font-medium text-surface-900">{{ row.label }}</td>
                  <td class="px-3.5 py-2 text-surface-700 tabular-nums">{{ row.detail }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </section>

    <!-- Sections 5 & 6 + Endorsements -->
    <section class="rounded-[2px] border border-surface-200 bg-surface-0 overflow-hidden">
      <div
        class="flex flex-wrap items-center justify-between gap-2 border-b border-surface-200 bg-surface-50 px-4 py-2.5"
      >
        <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Sections 5 &amp; 6 — Owned &amp; Customers' Automobiles
        </h3>
        <span class="text-xs text-surface-500">Sec. 5 Rating Basis: {{ section5BasisLabel }}</span>
      </div>

      <div class="p-4 space-y-4">
        <div class="text-sm text-surface-700 flex flex-wrap gap-4 tabular-nums">
          <span>
            <strong class="text-surface-900">5.1.1 Collision or Upset:</strong>
            {{ data.section_5_owned_automobiles.collision_upset.included ? "Included" : "Not Included" }}
          </span>
          <span v-if="data.section_5_owned_automobiles.collision_upset.included">
            Deductible: {{ moneyOrDash(data.section_5_owned_automobiles.collision_upset.deductible) }}
          </span>
        </div>

        <div class="overflow-x-auto border border-surface-200 rounded-[2px]">
          <table class="w-full border-collapse text-sm">
            <thead>
              <tr class="bg-surface-50 border-b border-surface-200 text-left">
                <th
                  class="px-3.5 py-2 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                >
                  Location
                </th>
                <th
                  class="px-3.5 py-2 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                >
                  Subsections
                </th>
                <th
                  class="px-3.5 py-2 text-[11px] font-semibold uppercase tracking-wider text-surface-500 text-right"
                >
                  Limit
                </th>
                <th
                  class="px-3.5 py-2 text-[11px] font-semibold uppercase tracking-wider text-surface-500 text-right"
                >
                  Deductible
                </th>
              </tr>
            </thead>
            <tbody class="divide-y divide-surface-100">
              <tr
                v-for="row in data.section_5_owned_automobiles.location_coverages"
                :key="row.location_id"
              >
                <td class="px-3.5 py-2 font-medium text-surface-900">
                  {{ locationLabel(row.location_id) }}
                </td>
                <td class="px-3.5 py-2 text-surface-700">
                  {{ row.subsections_insured.length ? row.subsections_insured.join(", ") : "—" }}
                </td>
                <td class="px-3.5 py-2 text-right text-surface-700 tabular-nums">
                  {{ moneyOrDash(row.limit_of_liability) }}
                </td>
                <td class="px-3.5 py-2 text-right text-surface-700 tabular-nums">
                  {{ moneyOrDash(row.deductible) }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <div class="border-t border-surface-200 pt-4 space-y-3">
          <h4 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Section 6 — Liability for Damage to a Customer's Automobile
          </h4>
          <div class="text-sm text-surface-700 flex flex-wrap gap-4 tabular-nums">
            <span>
              <strong class="text-surface-900">6.1 Collision or Upset:</strong>
              {{
                data.section_6_customers_automobiles.collision_upset.included
                  ? "Included"
                  : "Not Included"
              }}
            </span>
            <span v-if="data.section_6_customers_automobiles.collision_upset.included">
              Limit/Auto:
              {{
                moneyOrDash(data.section_6_customers_automobiles.collision_upset.limit_per_automobile)
              }}
            </span>
            <span v-if="data.section_6_customers_automobiles.collision_upset.included">
              Deductible:
              {{ moneyOrDash(data.section_6_customers_automobiles.collision_upset.deductible) }}
            </span>
          </div>

          <div class="overflow-x-auto border border-surface-200 rounded-[2px]">
            <table class="w-full border-collapse text-sm">
              <thead>
                <tr class="bg-surface-50 border-b border-surface-200 text-left">
                  <th
                    class="px-3.5 py-2 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                  >
                    Location
                  </th>
                  <th
                    class="px-3.5 py-2 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                  >
                    6.4 Spec. Perils
                  </th>
                  <th
                    class="px-3.5 py-2 text-[11px] font-semibold uppercase tracking-wider text-surface-500 text-right"
                  >
                    Max Autos
                  </th>
                  <th
                    class="px-3.5 py-2 text-[11px] font-semibold uppercase tracking-wider text-surface-500 text-right"
                  >
                    Limit / Occurrence
                  </th>
                  <th
                    class="px-3.5 py-2 text-[11px] font-semibold uppercase tracking-wider text-surface-500 text-right"
                  >
                    Deductible
                  </th>
                </tr>
              </thead>
              <tbody class="divide-y divide-surface-100">
                <tr
                  v-for="row in data.section_6_customers_automobiles.specified_perils_locations"
                  :key="row.location_id"
                >
                  <td class="px-3.5 py-2 font-medium text-surface-900">
                    {{ locationLabel(row.location_id) }}
                  </td>
                  <td class="px-3.5 py-2">
                    <Tag
                      :value="row.included ? 'Included' : 'Not Included'"
                      :severity="row.included ? 'success' : 'secondary'"
                    />
                  </td>
                  <td class="px-3.5 py-2 text-right text-surface-700 tabular-nums">
                    {{ row.max_customers_automobiles ?? "—" }}
                  </td>
                  <td class="px-3.5 py-2 text-right text-surface-700 tabular-nums">
                    {{ moneyOrDash(row.limit_any_one_occurrence) }}
                  </td>
                  <td class="px-3.5 py-2 text-right text-surface-700 tabular-nums">
                    {{ moneyOrDash(row.deductible) }}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <!-- Endorsements (O.E.F. 71, 77, 81) & Lienholder -->
        <div class="border-t border-surface-200 pt-4 grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
          <div class="space-y-2">
            <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Garage Endorsements
            </div>
            <div>
              <div class="font-medium text-surface-900">
                O.E.F. 71 — Excluding Owned Automobiles:
                <span class="font-normal text-surface-700">
                  {{ data.endorsements.oef_71_included ? "Selected" : "Not selected" }}
                </span>
              </div>
            </div>
            <div>
              <div class="font-medium text-surface-900">
                O.E.F. 77 — Comprehensive (Customer's Auto):
                <span class="font-normal text-surface-700">
                  {{ data.endorsements.oef_77_included ? "Selected" : "Not selected" }}
                </span>
              </div>
              <div
                v-if="
                  data.endorsements.oef_77_included &&
                  (data.endorsements.oef_77_limit != null ||
                    data.endorsements.oef_77_deductible != null)
                "
                class="text-xs text-surface-500 tabular-nums"
              >
                Limit {{ moneyOrDash(data.endorsements.oef_77_limit) }} · Ded.
                {{ moneyOrDash(data.endorsements.oef_77_deductible) }}
              </div>
            </div>
            <div>
              <div class="font-medium text-surface-900 tabular-nums">
                O.E.F. 81 — Garage Family Protection:
                <span class="font-normal text-surface-700">
                  <template v-if="data.endorsements.oef_81_included">
                    Included ({{
                      data.endorsements.oef_81_same_as_section_1
                        ? "Same as Section 1"
                        : moneyOrDash(data.endorsements.oef_81_limit)
                    }})
                  </template>
                  <template v-else-if="data.endorsements.oef_81_included === false">
                    Declined
                  </template>
                  <template v-else>Not recorded</template>
                </span>
              </div>
            </div>
          </div>

          <div>
            <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Lienholder / Mortgagee
            </div>
            <template v-if="hasLienholder">
              <div class="mt-1 font-medium text-surface-900">{{ data.lienholder.name || "—" }}</div>
              <div class="text-xs text-surface-500">
                {{
                  [
                    data.lienholder.address,
                    data.lienholder.city,
                    data.lienholder.province,
                    data.lienholder.postal_code,
                  ]
                    .filter(Boolean)
                    .join(", ")
                }}
              </div>
            </template>
            <div v-else class="mt-1 text-surface-500">None recorded</div>
          </div>
        </div>
      </div>
    </section>

    <!-- Items 6–8: History, Losses & Remarks -->
    <section class="rounded-[2px] border border-surface-200 bg-surface-0 overflow-hidden">
      <div class="border-b border-surface-200 bg-surface-50 px-4 py-2.5">
        <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Items 6–8 — Prior Insurance, 6-Year Losses &amp; Remarks
        </h3>
      </div>

      <div class="p-4 space-y-4">
        <div class="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
          <div>
            <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Item 6 — Prior Cancellation / Declination (3 Years)
            </div>
            <div class="mt-1 text-surface-900">
              {{
                data.prior_insurance_history.cancelled_declined_refused === true
                  ? "Yes"
                  : data.prior_insurance_history.cancelled_declined_refused === false
                    ? "No"
                    : "Not recorded"
              }}
            </div>
            <div
              v-if="data.prior_insurance_history.cancelled_declined_refused"
              class="mt-1 text-xs text-surface-500"
            >
              {{
                [
                  data.prior_insurance_history.insurer_name,
                  data.prior_insurance_history.policy_number,
                  data.prior_insurance_history.details,
                ]
                  .filter(Boolean)
                  .join(" · ")
              }}
            </div>
          </div>

          <div>
            <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Item 8 — Most Recent Auto Insurance
            </div>
            <div class="mt-1 text-surface-900 tabular-nums">
              {{
                [
                  data.recent_auto_insurance.insurer,
                  data.recent_auto_insurance.policy_number
                    ? `Policy #${data.recent_auto_insurance.policy_number}`
                    : null,
                  data.recent_auto_insurance.expiry_date
                    ? `Exp. ${formatDate(data.recent_auto_insurance.expiry_date)}`
                    : null,
                ]
                  .filter(Boolean)
                  .join(" · ") || "Not recorded"
              }}
            </div>
          </div>
        </div>

        <div v-if="data.losses.length" class="space-y-2">
          <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Item 7 — 6-Year Losses ({{ data.losses.length }})
          </div>
          <div class="overflow-x-auto border border-surface-200 rounded-[2px]">
            <table class="w-full border-collapse text-xs">
              <thead>
                <tr class="bg-surface-50 border-b border-surface-200 text-left">
                  <th class="px-2.5 py-2 text-[11px] font-semibold uppercase text-surface-500">
                    Date
                  </th>
                  <th
                    class="px-2.5 py-2 text-[11px] font-semibold uppercase text-surface-500 text-right"
                  >
                    BI
                  </th>
                  <th
                    class="px-2.5 py-2 text-[11px] font-semibold uppercase text-surface-500 text-right"
                  >
                    PD
                  </th>
                  <th
                    class="px-2.5 py-2 text-[11px] font-semibold uppercase text-surface-500 text-right"
                  >
                    AB
                  </th>
                  <th
                    class="px-2.5 py-2 text-[11px] font-semibold uppercase text-surface-500 text-right"
                  >
                    DC-PD
                  </th>
                  <th
                    class="px-2.5 py-2 text-[11px] font-semibold uppercase text-surface-500 text-right"
                  >
                    UA
                  </th>
                  <th
                    class="px-2.5 py-2 text-[11px] font-semibold uppercase text-surface-500 text-right"
                  >
                    Coll Owned
                  </th>
                  <th
                    class="px-2.5 py-2 text-[11px] font-semibold uppercase text-surface-500 text-right"
                  >
                    Coll Cust.
                  </th>
                  <th
                    class="px-2.5 py-2 text-[11px] font-semibold uppercase text-surface-500 text-right"
                  >
                    Comp/SP Owned
                  </th>
                  <th
                    class="px-2.5 py-2 text-[11px] font-semibold uppercase text-surface-500 text-right"
                  >
                    Comp/SP Cust.
                  </th>
                  <th class="px-2.5 py-2 text-[11px] font-semibold uppercase text-surface-500">
                    Particulars
                  </th>
                </tr>
              </thead>
              <tbody class="divide-y divide-surface-100 tabular-nums">
                <tr v-for="loss in data.losses" :key="loss.id">
                  <td class="px-2.5 py-2 text-surface-900">
                    {{ loss.loss_date ? formatDate(loss.loss_date) : "—" }}
                  </td>
                  <td class="px-2.5 py-2 text-right">{{ moneyOrDash(loss.bi_amount) }}</td>
                  <td class="px-2.5 py-2 text-right">{{ moneyOrDash(loss.pd_amount) }}</td>
                  <td class="px-2.5 py-2 text-right">{{ moneyOrDash(loss.ab_amount) }}</td>
                  <td class="px-2.5 py-2 text-right">{{ moneyOrDash(loss.dcpd_amount) }}</td>
                  <td class="px-2.5 py-2 text-right">{{ moneyOrDash(loss.ua_amount) }}</td>
                  <td class="px-2.5 py-2 text-right">{{ moneyOrDash(loss.coll_owned_amount) }}</td>
                  <td class="px-2.5 py-2 text-right">
                    {{ moneyOrDash(loss.coll_customer_amount) }}
                  </td>
                  <td class="px-2.5 py-2 text-right">
                    {{ moneyOrDash(loss.comp_sp_owned_amount) }}
                  </td>
                  <td class="px-2.5 py-2 text-right">
                    {{ moneyOrDash(loss.comp_sp_customer_amount) }}
                  </td>
                  <td class="px-2.5 py-2 text-surface-700">{{ loss.details || "—" }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <div v-if="data.remarks.length" class="space-y-1.5">
          <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Remarks
          </div>
          <div class="divide-y divide-surface-100 border border-surface-200 rounded-[2px] text-sm">
            <div v-for="remark in data.remarks" :key="remark.id" class="flex gap-3 px-3 py-2">
              <span v-if="remark.item_no" class="font-semibold text-surface-500 shrink-0">
                Item {{ remark.item_no }}:
              </span>
              <span class="text-surface-700 whitespace-pre-line">{{ remark.text || "—" }}</span>
            </div>
          </div>
        </div>
      </div>
    </section>
  </div>
</template>
