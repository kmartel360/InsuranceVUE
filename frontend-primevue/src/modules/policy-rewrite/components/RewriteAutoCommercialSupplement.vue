<script setup lang="ts">
import { computed, useId } from "vue";
import Button from "primevue/button";
import Checkbox from "primevue/checkbox";
import InputNumber from "primevue/inputnumber";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import Select from "primevue/select";
import Textarea from "primevue/textarea";
import type {
  RewriteAutoCommercialVehicleSupplement,
  RewriteAutoCvsFiling,
  RewriteAutoCvsMountedEquipment,
  RewriteAutoCvsNonOwnedVehicle,
  RewriteAutoCvsOperationType,
} from "@/services/policyRewriteApi";

const props = defineProps<{
  modelValue: RewriteAutoCommercialVehicleSupplement;
  vehicles?: readonly {
    vehicle_key: string;
    year: number | null;
    make: string;
    model: string;
    gvw?: number | null;
  }[];
  readonly?: boolean;
}>();

const emit = defineEmits<{
  "update:modelValue": [value: RewriteAutoCommercialVehicleSupplement];
}>();

const id = useId();

const OPERATION_OPTIONS: ReadonlyArray<{ value: RewriteAutoCvsOperationType; label: string }> = [
  { value: "artisan", label: "Artisan / Tradesperson" },
  { value: "general_contractor", label: "General Contractor" },
  { value: "road_construction", label: "Road Construction" },
  { value: "private_carrier", label: "Private Carrier (Own Goods)" },
  { value: "contract_carrier", label: "Contract Carrier" },
  { value: "common_carrier", label: "Common Carrier" },
  { value: "courier", label: "Courier / Messenger" },
  { value: "wholesale_delivery", label: "Wholesale Delivery" },
  { value: "retail_delivery", label: "Retail Delivery" },
  { value: "pickup_customer_goods", label: "Pick Up / Deliver Customer Goods" },
  { value: "landscaping_snow", label: "Landscaping / Snow Removal" },
  { value: "towing", label: "Towing / Recovery" },
  { value: "farm", label: "Farm" },
  { value: "leased_to_others", label: "Leased / Rented to Others" },
  { value: "other", label: "Other" },
];

const SAFETY_RATING_OPTIONS = [
  { label: "Satisfactory", value: "satisfactory" },
  { label: "Satisfactory – Unaudited", value: "satisfactory_unaudited" },
  { label: "Conditional", value: "conditional" },
  { label: "Unsatisfactory", value: "unsatisfactory" },
  { label: "Not applicable (≤ 4,500 kg)", value: "not_applicable" },
];

const YES_NO_OPTIONS = [
  { label: "Yes", value: true },
  { label: "No", value: false },
];

const TRAILER_OWNERSHIP_OPTIONS = [
  { label: "Owned", value: "owned" },
  { label: "Non-owned", value: "non_owned" },
  { label: "Both owned & non-owned", value: "both" },
];

const PERMITTED_DRIVERS_OPTIONS = [
  { label: "Employees only", value: "employees_only" },
  { label: "Employees & family / personal use", value: "employees_and_family" },
  { label: "Other (explain below)", value: "other" },
];

const EQUIPMENT_OWNERSHIP_OPTIONS = [
  { label: "Owned", value: "owned" },
  { label: "Leased", value: "leased" },
];

const heavyVehicles = computed(() =>
  (props.vehicles ?? []).filter((v) => v.gvw != null && v.gvw > 4500),
);

const cvorRequiredWarning = computed(
  () => heavyVehicles.value.length > 0 && !props.modelValue.cvor_number?.trim(),
);

const selectedOperations = computed<RewriteAutoCvsOperationType[]>(
  () => props.modelValue.operation_types ?? [],
);

const isArtisan = computed(() => selectedOperations.value.includes("artisan"));
const isOtherOperation = computed(() => selectedOperations.value.includes("other"));

const radiusPctTotal = computed(() => {
  const parts = [
    props.modelValue.pct_trips_within_40km,
    props.modelValue.pct_trips_41_to_80km,
    props.modelValue.pct_trips_81_to_160km,
    props.modelValue.pct_trips_over_160km,
  ].filter((v) => v != null && v !== "");
  if (!parts.length) return null;
  return parts.reduce<number>((sum, v) => sum + Number(v), 0);
});

const mountedEquipment = computed<RewriteAutoCvsMountedEquipment[]>(
  () => props.modelValue.mounted_equipment ?? [],
);
const filings = computed<RewriteAutoCvsFiling[]>(() => props.modelValue.filings ?? []);
const nonOwnedVehicles = computed<RewriteAutoCvsNonOwnedVehicle[]>(
  () => props.modelValue.non_owned_vehicles ?? [],
);

const hasSpecialtyFlags = computed(() =>
  Boolean(
    props.modelValue.carries_passengers_for_hire ||
      props.modelValue.emergency_or_municipal_use ||
      props.modelValue.driving_school_use,
  ),
);

function numericValue(value: number | string | null | undefined): number | null {
  if (value == null || value === "") return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

function update<K extends keyof RewriteAutoCommercialVehicleSupplement>(
  key: K,
  value: RewriteAutoCommercialVehicleSupplement[K],
) {
  if (props.readonly) return;
  emit("update:modelValue", { ...props.modelValue, [key]: value });
}

function toggleOperationType(value: RewriteAutoCvsOperationType, checked: boolean) {
  if (props.readonly) return;
  const current = selectedOperations.value;
  const next = checked
    ? current.includes(value)
      ? current
      : [...current, value]
    : current.filter((item) => item !== value);
  update("operation_types", next);
}

function addEquipment() {
  if (props.readonly) return;
  update("mounted_equipment", [
    ...mountedEquipment.value,
    { description: "", ownership: "owned", value: null, opcf_30_excluded: false },
  ]);
}

function updateEquipment<K extends keyof RewriteAutoCvsMountedEquipment>(
  index: number,
  key: K,
  value: RewriteAutoCvsMountedEquipment[K],
) {
  if (props.readonly) return;
  update(
    "mounted_equipment",
    mountedEquipment.value.map((row, pos) => (pos === index ? { ...row, [key]: value } : row)),
  );
}

function removeEquipment(index: number) {
  if (props.readonly) return;
  update(
    "mounted_equipment",
    mountedEquipment.value.filter((_, pos) => pos !== index),
  );
}

function addFiling() {
  if (props.readonly) return;
  update("filings", [
    ...filings.value,
    { auto_no: null, jurisdiction: null, us_dot_number: null, docket_number: null, filing_type: null, filing_name: null },
  ]);
}

function updateFiling<K extends keyof RewriteAutoCvsFiling>(
  index: number,
  key: K,
  value: RewriteAutoCvsFiling[K],
) {
  if (props.readonly) return;
  update(
    "filings",
    filings.value.map((row, pos) => (pos === index ? { ...row, [key]: value } : row)),
  );
}

function removeFiling(index: number) {
  if (props.readonly) return;
  update("filings", filings.value.filter((_, pos) => pos !== index));
}

function addNonOwnedVehicle() {
  if (props.readonly) return;
  update("non_owned_vehicles", [
    ...nonOwnedVehicles.value,
    { vehicle_type: null, avg_count: null, avg_value: null, max_count: null, most_expensive_value: null },
  ]);
}

function updateNonOwnedVehicle<K extends keyof RewriteAutoCvsNonOwnedVehicle>(
  index: number,
  key: K,
  value: RewriteAutoCvsNonOwnedVehicle[K],
) {
  if (props.readonly) return;
  update(
    "non_owned_vehicles",
    nonOwnedVehicles.value.map((row, pos) => (pos === index ? { ...row, [key]: value } : row)),
  );
}

function removeNonOwnedVehicle(index: number) {
  if (props.readonly) return;
  update("non_owned_vehicles", nonOwnedVehicles.value.filter((_, pos) => pos !== index));
}
</script>

<template>
  <div class="space-y-5">
    <div class="flex flex-wrap items-start justify-between gap-2">
      <div>
        <h3 class="m-0 text-base font-semibold text-surface-900">
          Commercial Vehicle Supplement (CSIO CVS)
        </h3>
        <p class="m-0 mt-1 text-sm text-surface-500">
          Ontario IRCA commercial operations, CVOR compliance, travel radius, trailers, and mounted
          equipment. Saved fields are available to Policy Rewrite document templates.
        </p>
      </div>
    </div>

    <Message v-if="cvorRequiredWarning" severity="warn" :closable="false">
      {{ heavyVehicles.length }} vehicle(s) exceed 4,500 kg GVW ({{
        heavyVehicles
          .map((v) => `${v.year ?? ""} ${v.make} ${v.model} (${v.gvw?.toLocaleString()} kg)`.trim())
          .join(", ")
      }}). Under Ontario HTA rules, a valid CVOR number is required.
    </Message>

    <!-- 1. Business & Carrier Profile -->
    <section class="im-panel p-4 space-y-4">
      <h4 class="m-0 text-xs font-semibold uppercase tracking-wider text-surface-500">
        1. Business &amp; Carrier Profile
      </h4>
      <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div class="md:col-span-2 flex flex-col gap-1">
          <label
            :for="`cvs-nature-${id}`"
            class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Nature of business / operations</label
          >
          <InputText
            :id="`cvs-nature-${id}`"
            :model-value="modelValue.nature_of_business ?? ''"
            :disabled="readonly"
            placeholder="e.g., Electrical contractor servicing commercial & residential sites"
            class="w-full"
            @update:model-value="update('nature_of_business', $event || null)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label
            :for="`cvs-years-${id}`"
            class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Years in business</label
          >
          <InputNumber
            :id="`cvs-years-${id}`"
            :model-value="modelValue.years_in_business ?? null"
            :disabled="readonly"
            :min="0"
            :max="200"
            :use-grouping="false"
            fluid
            @update:model-value="update('years_in_business', $event ?? null)"
          />
        </div>
      </div>

      <div>
        <span class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2"
          >Business / Operation Categories</span
        >
        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2">
          <label
            v-for="opt in OPERATION_OPTIONS"
            :key="opt.value"
            class="flex items-center gap-2 text-sm text-surface-700"
            :class="readonly ? 'cursor-default' : 'cursor-pointer'"
          >
            <Checkbox
              :model-value="selectedOperations.includes(opt.value)"
              binary
              :disabled="readonly"
              @update:model-value="toggleOperationType(opt.value, Boolean($event))"
            />
            <span>{{ opt.label }}</span>
          </label>
        </div>
      </div>

      <div v-if="isOtherOperation" class="flex flex-col gap-1">
        <label
          :for="`cvs-other-op-${id}`"
          class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
          >Other operation details</label
        >
        <InputText
          :id="`cvs-other-op-${id}`"
          :model-value="modelValue.other_operation_details ?? ''"
          :disabled="readonly"
          class="w-full"
          @update:model-value="update('other_operation_details', $event || null)"
        />
      </div>

      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 pt-1">
        <div class="flex flex-col gap-1">
          <label
            :for="`cvs-cvor-${id}`"
            class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Ontario CVOR Number</label
          >
          <InputText
            :id="`cvs-cvor-${id}`"
            :model-value="modelValue.cvor_number ?? ''"
            :disabled="readonly"
            placeholder="9-digit CVOR"
            class="w-full"
            @update:model-value="update('cvor_number', $event || null)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label
            :for="`cvs-nsc-${id}`"
            class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >NSC Number</label
          >
          <InputText
            :id="`cvs-nsc-${id}`"
            :model-value="modelValue.nsc_number ?? ''"
            :disabled="readonly"
            placeholder="If interprovincial"
            class="w-full"
            @update:model-value="update('nsc_number', $event || null)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label
            :for="`cvs-rin-${id}`"
            class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Ontario R.I.N. #</label
          >
          <InputText
            :id="`cvs-rin-${id}`"
            :model-value="modelValue.rin_number ?? ''"
            :disabled="readonly"
            placeholder="Registrant ID #"
            class="w-full"
            @update:model-value="update('rin_number', $event || null)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label
            :for="`cvs-ibc-${id}`"
            class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >IBC Industry Code</label
          >
          <InputText
            :id="`cvs-ibc-${id}`"
            :model-value="modelValue.ibc_industry_code ?? ''"
            :disabled="readonly"
            placeholder="e.g., 1731"
            class="w-full"
            @update:model-value="update('ibc_industry_code', $event || null)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label
            :for="`cvs-yr-started-${id}`"
            class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Year Business Started</label
          >
          <InputNumber
            :id="`cvs-yr-started-${id}`"
            :model-value="modelValue.year_business_started ?? null"
            :disabled="readonly"
            :min="1800"
            :max="2100"
            :use-grouping="false"
            fluid
            @update:model-value="update('year_business_started', $event ?? null)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >CVOR Safety Rating</label
          >
          <Select
            :model-value="modelValue.cvor_safety_rating ?? null"
            :options="SAFETY_RATING_OPTIONS"
            option-label="label"
            option-value="value"
            :disabled="readonly"
            show-clear
            placeholder="Select rating"
            class="w-full"
            @update:model-value="update('cvor_safety_rating', $event ?? null)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label
            :for="`cvs-viol-${id}`"
            class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >CVOR Violation Rate %</label
          >
          <InputNumber
            :id="`cvs-viol-${id}`"
            :model-value="numericValue(modelValue.cvor_violation_rate_pct)"
            :disabled="readonly"
            :min="0"
            :max="100"
            :max-fraction-digits="2"
            suffix="%"
            fluid
            @update:model-value="update('cvor_violation_rate_pct', $event ?? null)"
          />
        </div>
      </div>
    </section>

    <!-- 2. Cargo, Commodities & Operational Exposures -->
    <section class="im-panel p-4 space-y-4">
      <h4 class="m-0 text-xs font-semibold uppercase tracking-wider text-surface-500">
        2. Cargo, Commodities &amp; Operational Exposures
      </h4>
      <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div class="md:col-span-2 flex flex-col gap-1">
          <label
            :for="`cvs-commodities-${id}`"
            class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Goods / Commodities / Tools Carried</label
          >
          <InputText
            :id="`cvs-commodities-${id}`"
            :model-value="modelValue.commodities_hauled ?? ''"
            :disabled="readonly"
            placeholder="e.g., Electrical supplies, hand tools, ladders"
            class="w-full"
            @update:model-value="update('commodities_hauled', $event || null)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label
            :for="`cvs-cargo-val-${id}`"
            class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Max Cargo Value</label
          >
          <InputNumber
            :id="`cvs-cargo-val-${id}`"
            :model-value="numericValue(modelValue.max_cargo_value)"
            :disabled="readonly"
            mode="currency"
            currency="CAD"
            locale="en-CA"
            :min="0"
            fluid
            @update:model-value="update('max_cargo_value', $event ?? null)"
          />
        </div>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div class="flex flex-col gap-2">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Hauling done for others (for compensation)?</label
          >
          <Select
            :model-value="modelValue.hauling_for_others ?? null"
            :options="YES_NO_OPTIONS"
            option-label="label"
            option-value="value"
            :disabled="readonly"
            show-clear
            placeholder="Select"
            class="w-full"
            @update:model-value="update('hauling_for_others', $event ?? null)"
          />
          <Textarea
            v-if="modelValue.hauling_for_others"
            :model-value="modelValue.hauling_for_others_details ?? ''"
            :disabled="readonly"
            rows="2"
            placeholder="Contract details, shippers, commodities hauled for hire"
            class="w-full"
            @update:model-value="update('hauling_for_others_details', $event || null)"
          />
        </div>

        <div class="flex flex-col gap-2">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Dangerous Goods / Hazmat (TDG Act)?</label
          >
          <Select
            :model-value="modelValue.dangerous_goods ?? null"
            :options="YES_NO_OPTIONS"
            option-label="label"
            option-value="value"
            :disabled="readonly"
            show-clear
            placeholder="Select"
            class="w-full"
            @update:model-value="update('dangerous_goods', $event ?? null)"
          />
          <div v-if="modelValue.dangerous_goods" class="space-y-2">
            <label class="flex items-center gap-2 text-sm text-surface-700">
              <Checkbox
                :model-value="Boolean(modelValue.explosives_or_radioactive)"
                binary
                :disabled="readonly"
                @update:model-value="update('explosives_or_radioactive', Boolean($event))"
              />
              <span>Includes explosives or radioactive materials</span>
            </label>
            <Textarea
              :model-value="modelValue.dangerous_goods_details ?? ''"
              :disabled="readonly"
              rows="2"
              placeholder="TDG classes, quantities, and safety controls"
              class="w-full"
              @update:model-value="update('dangerous_goods_details', $event || null)"
            />
          </div>
        </div>

        <div class="flex flex-col gap-2">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Snow Removal / Road Salting?</label
          >
          <Select
            :model-value="modelValue.snow_removal ?? null"
            :options="YES_NO_OPTIONS"
            option-label="label"
            option-value="value"
            :disabled="readonly"
            show-clear
            placeholder="Select"
            class="w-full"
            @update:model-value="update('snow_removal', $event ?? null)"
          />
          <Textarea
            v-if="modelValue.snow_removal"
            :model-value="modelValue.snow_removal_details ?? ''"
            :disabled="readonly"
            rows="2"
            placeholder="Residential vs. commercial lots, % of operations, salting/sanding"
            class="w-full"
            @update:model-value="update('snow_removal_details', $event || null)"
          />
        </div>

        <div class="flex flex-col gap-2">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Any Vehicle Leased or Rented to Others?</label
          >
          <Select
            :model-value="modelValue.leased_or_rented_to_others ?? null"
            :options="YES_NO_OPTIONS"
            option-label="label"
            option-value="value"
            :disabled="readonly"
            show-clear
            placeholder="Select"
            class="w-full"
            @update:model-value="update('leased_or_rented_to_others', $event ?? null)"
          />
          <Textarea
            v-if="modelValue.leased_or_rented_to_others"
            :model-value="modelValue.leased_or_rented_details ?? ''"
            :disabled="readonly"
            rows="2"
            placeholder="Lease terms, lessees, and contractual liability assumptions"
            class="w-full"
            @update:model-value="update('leased_or_rented_details', $event || null)"
          />
        </div>
      </div>

      <!-- Conditional Artisan Sub-section -->
      <div
        v-if="isArtisan"
        class="p-3 rounded-[2px] border border-surface-200 bg-surface-50 grid grid-cols-1 md:grid-cols-2 gap-4"
      >
        <div class="flex flex-col gap-1">
          <label
            :for="`cvs-artisan-sites-${id}`"
            class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Artisan: Average Customer Sites / Workday</label
          >
          <InputNumber
            :id="`cvs-artisan-sites-${id}`"
            :model-value="modelValue.artisan_sites_per_day ?? null"
            :disabled="readonly"
            :min="0"
            :max="200"
            :use-grouping="false"
            fluid
            @update:model-value="update('artisan_sites_per_day', $event ?? null)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Artisan: Used for Personal / Pleasure Driving?</label
          >
          <Select
            :model-value="modelValue.artisan_pleasure_use ?? null"
            :options="YES_NO_OPTIONS"
            option-label="label"
            option-value="value"
            :disabled="readonly"
            show-clear
            placeholder="Select"
            class="w-full"
            @update:model-value="update('artisan_pleasure_use', $event ?? null)"
          />
        </div>
      </div>
    </section>

    <!-- 3. Radius, Garaging & Cross-Border (U.S.) Travel -->
    <section class="im-panel p-4 space-y-4">
      <h4 class="m-0 text-xs font-semibold uppercase tracking-wider text-surface-500">
        3. Radius, Garaging &amp; Cross-Border Travel
      </h4>
      <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div class="flex flex-col gap-1">
          <label
            :for="`cvs-garaging-${id}`"
            class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Principal Garaging Locations</label
          >
          <InputText
            :id="`cvs-garaging-${id}`"
            :model-value="modelValue.garaging_locations ?? ''"
            :disabled="readonly"
            placeholder="City / province if different from mailing"
            class="w-full"
            @update:model-value="update('garaging_locations', $event || null)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label
            :for="`cvs-norm-rad-${id}`"
            class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Normal One-Way Radius (km)</label
          >
          <InputNumber
            :id="`cvs-norm-rad-${id}`"
            :model-value="modelValue.normal_radius_km ?? null"
            :disabled="readonly"
            :min="0"
            :use-grouping="false"
            fluid
            @update:model-value="update('normal_radius_km', $event ?? null)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label
            :for="`cvs-max-rad-${id}`"
            class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Maximum One-Way Radius (km)</label
          >
          <InputNumber
            :id="`cvs-max-rad-${id}`"
            :model-value="modelValue.max_radius_km ?? null"
            :disabled="readonly"
            :min="0"
            :use-grouping="false"
            fluid
            @update:model-value="update('max_radius_km', $event ?? null)"
          />
        </div>
      </div>

      <div>
        <div class="flex items-center justify-between mb-2">
          <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Percentage of Trips by One-Way Distance</span
          >
          <span
            v-if="radiusPctTotal != null"
            class="text-xs font-semibold tabular-nums"
            :class="radiusPctTotal === 100 ? 'text-emerald-700' : 'text-amber-700'"
          >
            Total: {{ radiusPctTotal }}%
          </span>
        </div>
        <div class="grid grid-cols-2 lg:grid-cols-4 gap-3">
          <div class="flex flex-col gap-1">
            <label class="text-xs text-surface-500">Within 40 km</label>
            <InputNumber
              :model-value="numericValue(modelValue.pct_trips_within_40km)"
              :disabled="readonly"
              :min="0"
              :max="100"
              suffix="%"
              fluid
              @update:model-value="update('pct_trips_within_40km', $event ?? null)"
            />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs text-surface-500">41 – 80 km</label>
            <InputNumber
              :model-value="numericValue(modelValue.pct_trips_41_to_80km)"
              :disabled="readonly"
              :min="0"
              :max="100"
              suffix="%"
              fluid
              @update:model-value="update('pct_trips_41_to_80km', $event ?? null)"
            />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs text-surface-500">81 – 160 km</label>
            <InputNumber
              :model-value="numericValue(modelValue.pct_trips_81_to_160km)"
              :disabled="readonly"
              :min="0"
              :max="100"
              suffix="%"
              fluid
              @update:model-value="update('pct_trips_81_to_160km', $event ?? null)"
            />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs text-surface-500">Over 160 km</label>
            <InputNumber
              :model-value="numericValue(modelValue.pct_trips_over_160km)"
              :disabled="readonly"
              :min="0"
              :max="100"
              suffix="%"
              fluid
              @update:model-value="update('pct_trips_over_160km', $event ?? null)"
            />
          </div>
        </div>
      </div>

      <div class="pt-1 space-y-3">
        <div class="max-w-xs flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Any Cross-Border / U.S. Travel?</label
          >
          <Select
            :model-value="modelValue.us_travel ?? null"
            :options="YES_NO_OPTIONS"
            option-label="label"
            option-value="value"
            :disabled="readonly"
            show-clear
            placeholder="Select"
            class="w-full"
            @update:model-value="update('us_travel', $event ?? null)"
          />
        </div>
        <div
          v-if="modelValue.us_travel"
          class="p-3 rounded-[2px] border border-surface-200 bg-surface-50 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3"
        >
          <div class="sm:col-span-2 flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >U.S. States / Cities Visited</label
            >
            <InputText
              :model-value="modelValue.us_destinations ?? ''"
              :disabled="readonly"
              placeholder="e.g., Buffalo NY, Detroit MI"
              class="w-full"
              @update:model-value="update('us_destinations', $event || null)"
            />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >U.S. Trips / Year</label
            >
            <InputNumber
              :model-value="modelValue.us_trips_per_year ?? null"
              :disabled="readonly"
              :min="0"
              :use-grouping="false"
              fluid
              @update:model-value="update('us_trips_per_year', $event ?? null)"
            />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >Max Distance from Border (km)</label
            >
            <InputNumber
              :model-value="modelValue.us_max_distance_from_border_km ?? null"
              :disabled="readonly"
              :min="0"
              :use-grouping="false"
              fluid
              @update:model-value="update('us_max_distance_from_border_km', $event ?? null)"
            />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >U.S. Filing Required?</label
            >
            <Select
              :model-value="modelValue.us_filing_required ?? null"
              :options="YES_NO_OPTIONS"
              option-label="label"
              option-value="value"
              :disabled="readonly"
              show-clear
              placeholder="Select"
              class="w-full"
              @update:model-value="update('us_filing_required', $event ?? null)"
            />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >U.S. DOT / MC / ICC #</label
            >
            <InputText
              :model-value="modelValue.us_dot_or_mc_number ?? ''"
              :disabled="readonly"
              class="w-full"
              @update:model-value="update('us_dot_or_mc_number', $event || null)"
            />
          </div>
        </div>
      </div>
    </section>

    <!-- 4. Trailers & Mounted Equipment -->
    <section class="im-panel p-4 space-y-4">
      <h4 class="m-0 text-xs font-semibold uppercase tracking-wider text-surface-500">
        4. Trailers &amp; Permanently Mounted Equipment
      </h4>
      <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Vehicles Pull Trailers?</label
          >
          <Select
            :model-value="modelValue.pulls_trailers ?? null"
            :options="YES_NO_OPTIONS"
            option-label="label"
            option-value="value"
            :disabled="readonly"
            show-clear
            placeholder="Select"
            class="w-full"
            @update:model-value="update('pulls_trailers', $event ?? null)"
          />
        </div>
        <template v-if="modelValue.pulls_trailers">
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >Trailer Ownership</label
            >
            <Select
              :model-value="modelValue.trailer_ownership ?? null"
              :options="TRAILER_OWNERSHIP_OPTIONS"
              option-label="label"
              option-value="value"
              :disabled="readonly"
              show-clear
              placeholder="Select"
              class="w-full"
              @update:model-value="update('trailer_ownership', $event ?? null)"
            />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >Max Trailer Capacity (Tonnes)</label
            >
            <InputNumber
              :model-value="modelValue.trailer_max_tonnage ?? null"
              :disabled="readonly"
              :min="0"
              :max-fraction-digits="2"
              fluid
              @update:model-value="update('trailer_max_tonnage', $event ?? null)"
            />
          </div>
        </template>
      </div>
      <div v-if="modelValue.pulls_trailers" class="space-y-2">
        <div class="flex flex-wrap gap-6">
          <label class="flex items-center gap-2 text-sm text-surface-700">
            <Checkbox
              :model-value="Boolean(modelValue.trailer_beyond_80km)"
              binary
              :disabled="readonly"
              @update:model-value="update('trailer_beyond_80km', Boolean($event))"
            />
            <span>Operated beyond 80 km radius</span>
          </label>
          <label class="flex items-center gap-2 text-sm text-surface-700">
            <Checkbox
              :model-value="Boolean(modelValue.trailer_train)"
              binary
              :disabled="readonly"
              @update:model-value="update('trailer_train', Boolean($event))"
            />
            <span>Part of a trailer train</span>
          </label>
        </div>
        <Textarea
          :model-value="modelValue.trailer_details ?? ''"
          :disabled="readonly"
          rows="2"
          placeholder="Trailer types, sizes, and usage details"
          class="w-full"
          @update:model-value="update('trailer_details', $event || null)"
        />
      </div>

      <!-- Mounted Equipment Schedule -->
      <div class="pt-2 space-y-2">
        <div class="flex items-center justify-between">
          <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Mounted / Permanently Attached Equipment ({{ mountedEquipment.length }})</span
          >
          <Button
            v-if="!readonly"
            label="Add Equipment"
            icon="pi pi-plus"
            severity="secondary"
            outlined
            size="small"
            @click="addEquipment"
          />
        </div>
        <p v-if="!mountedEquipment.length" class="m-0 text-sm text-surface-500">
          No permanently attached machinery or equipment listed (e.g., snowplow, crane, liftgate,
          compressor, shelving).
        </p>
        <div
          v-for="(item, index) in mountedEquipment"
          :key="index"
          class="p-3 rounded-[2px] border border-surface-200 bg-surface-50 grid grid-cols-1 md:grid-cols-[1fr_130px_140px_auto_auto] gap-3 items-end"
        >
          <div class="flex flex-col gap-1">
            <label class="text-xs text-surface-500">Description</label>
            <InputText
              :model-value="item.description ?? ''"
              :disabled="readonly"
              placeholder="e.g., Western 8ft snowplow"
              class="w-full"
              @update:model-value="updateEquipment(index, 'description', $event || null)"
            />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs text-surface-500">Ownership</label>
            <Select
              :model-value="item.ownership ?? null"
              :options="EQUIPMENT_OWNERSHIP_OPTIONS"
              option-label="label"
              option-value="value"
              :disabled="readonly"
              class="w-full"
              @update:model-value="updateEquipment(index, 'ownership', $event ?? null)"
            />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs text-surface-500">Value (CAD)</label>
            <InputNumber
              :model-value="numericValue(item.value)"
              :disabled="readonly"
              mode="currency"
              currency="CAD"
              locale="en-CA"
              :min="0"
              fluid
              @update:model-value="updateEquipment(index, 'value', $event ?? null)"
            />
          </div>
          <label class="flex items-center gap-2 text-xs text-surface-700 pb-2">
            <Checkbox
              :model-value="Boolean(item.opcf_30_excluded)"
              binary
              :disabled="readonly"
              @update:model-value="updateEquipment(index, 'opcf_30_excluded', Boolean($event))"
            />
            <span>OPCF 30</span>
          </label>
          <Button
            v-if="!readonly"
            icon="pi pi-trash"
            severity="danger"
            text
            size="small"
            aria-label="Remove equipment"
            @click="removeEquipment(index)"
          />
        </div>
      </div>
    </section>

    <!-- 5. Driver Controls, Non-Owned Auto & Prior History -->
    <section class="im-panel p-4 space-y-4">
      <h4 class="m-0 text-xs font-semibold uppercase tracking-wider text-surface-500">
        5. Driver Controls, Non-Owned Auto &amp; Prior History
      </h4>
      <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Who May Operate Vehicles</label
          >
          <Select
            :model-value="modelValue.permitted_drivers ?? null"
            :options="PERMITTED_DRIVERS_OPTIONS"
            option-label="label"
            option-value="value"
            :disabled="readonly"
            show-clear
            placeholder="Select"
            class="w-full"
            @update:model-value="update('permitted_drivers', $event ?? null)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >MVR / Abstract Checks Performed?</label
          >
          <Select
            :model-value="modelValue.mvr_checks_performed ?? null"
            :options="YES_NO_OPTIONS"
            option-label="label"
            option-value="value"
            :disabled="readonly"
            show-clear
            placeholder="Select"
            class="w-full"
            @update:model-value="update('mvr_checks_performed', $event ?? null)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Non-Owned Auto Exposure (OPCF 27B / SPF 6)?</label
          >
          <Select
            :model-value="modelValue.non_owned_auto_exposure ?? null"
            :options="YES_NO_OPTIONS"
            option-label="label"
            option-value="value"
            :disabled="readonly"
            show-clear
            placeholder="Select"
            class="w-full"
            @update:model-value="update('non_owned_auto_exposure', $event ?? null)"
          />
        </div>
      </div>

      <Textarea
        v-if="modelValue.non_owned_auto_exposure"
        :model-value="modelValue.non_owned_auto_details ?? ''"
        :disabled="readonly"
        rows="2"
        placeholder="Employees using personal vehicles, rentals, or hired autos"
        class="w-full"
        @update:model-value="update('non_owned_auto_details', $event || null)"
      />

      <!-- CSIO Section 4 & 5: Filings, Contractual Liability & Non-Owned Schedule -->
      <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Liability Assumed Under Contract / Agreement?</label
          >
          <Select
            :model-value="modelValue.liability_assumed_under_contract ?? null"
            :options="YES_NO_OPTIONS"
            option-label="label"
            option-value="value"
            :disabled="readonly"
            show-clear
            placeholder="Select"
            class="w-full"
            @update:model-value="update('liability_assumed_under_contract', $event ?? null)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Needs 27 / 27B Liability for Damage to Non-Owned Vehicles?</label
          >
          <Select
            :model-value="modelValue.needs_opcf_27b ?? null"
            :options="YES_NO_OPTIONS"
            option-label="label"
            option-value="value"
            :disabled="readonly"
            show-clear
            placeholder="Select"
            class="w-full"
            @update:model-value="update('needs_opcf_27b', $event ?? null)"
          />
        </div>
      </div>

      <div class="pt-1 space-y-2">
        <div class="flex items-center justify-between">
          <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >CSIO Section 4: Regulatory Filings ({{ filings.length }})</span
          >
          <Button
            v-if="!readonly"
            label="Add Filing"
            icon="pi pi-plus"
            severity="secondary"
            outlined
            size="small"
            @click="addFiling"
          />
        </div>
        <div
          v-for="(row, idx) in filings"
          :key="idx"
          class="p-3 rounded-[2px] border border-surface-200 bg-surface-50 grid grid-cols-1 md:grid-cols-[70px_1fr_110px_100px_110px_1fr_auto] gap-2 items-end"
        >
          <div class="flex flex-col gap-1">
            <label class="text-[11px] text-surface-500">Auto #</label>
            <InputText :model-value="row.auto_no ?? ''" :disabled="readonly" size="small" class="w-full" @update:model-value="updateFiling(idx, 'auto_no', $event || null)" />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-[11px] text-surface-500">City / Prov / State</label>
            <InputText :model-value="row.jurisdiction ?? ''" :disabled="readonly" size="small" class="w-full" @update:model-value="updateFiling(idx, 'jurisdiction', $event || null)" />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-[11px] text-surface-500">U.S. DOT #</label>
            <InputText :model-value="row.us_dot_number ?? ''" :disabled="readonly" size="small" class="w-full" @update:model-value="updateFiling(idx, 'us_dot_number', $event || null)" />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-[11px] text-surface-500">Docket #</label>
            <InputText :model-value="row.docket_number ?? ''" :disabled="readonly" size="small" class="w-full" @update:model-value="updateFiling(idx, 'docket_number', $event || null)" />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-[11px] text-surface-500">Filing Type</label>
            <InputText :model-value="row.filing_type ?? ''" :disabled="readonly" size="small" class="w-full" @update:model-value="updateFiling(idx, 'filing_type', $event || null)" />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-[11px] text-surface-500">Exact Name on Filing</label>
            <InputText :model-value="row.filing_name ?? ''" :disabled="readonly" size="small" class="w-full" @update:model-value="updateFiling(idx, 'filing_name', $event || null)" />
          </div>
          <Button v-if="!readonly" icon="pi pi-trash" severity="danger" text size="small" aria-label="Remove filing" @click="removeFiling(idx)" />
        </div>
      </div>

      <div class="pt-1 space-y-2">
        <div class="flex items-center justify-between">
          <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >CSIO Section 5: Non-Owned Vehicles / Trailers Schedule ({{ nonOwnedVehicles.length }})</span
          >
          <Button
            v-if="!readonly"
            label="Add Non-Owned Row"
            icon="pi pi-plus"
            severity="secondary"
            outlined
            size="small"
            @click="addNonOwnedVehicle"
          />
        </div>
        <div
          v-for="(row, idx) in nonOwnedVehicles"
          :key="idx"
          class="p-3 rounded-[2px] border border-surface-200 bg-surface-50 grid grid-cols-1 md:grid-cols-[1fr_90px_130px_90px_130px_auto] gap-2 items-end"
        >
          <div class="flex flex-col gap-1">
            <label class="text-[11px] text-surface-500">Type of Non-Owned Vehicle / Trailer</label>
            <InputText :model-value="row.vehicle_type ?? ''" :disabled="readonly" size="small" class="w-full" @update:model-value="updateNonOwnedVehicle(idx, 'vehicle_type', $event || null)" />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-[11px] text-surface-500">Avg #</label>
            <InputNumber :model-value="row.avg_count ?? null" :disabled="readonly" :min="0" :use-grouping="false" fluid size="small" @update:model-value="updateNonOwnedVehicle(idx, 'avg_count', $event ?? null)" />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-[11px] text-surface-500">Avg Value</label>
            <InputNumber :model-value="numericValue(row.avg_value)" :disabled="readonly" mode="currency" currency="CAD" locale="en-CA" :min="0" fluid size="small" @update:model-value="updateNonOwnedVehicle(idx, 'avg_value', $event ?? null)" />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-[11px] text-surface-500">Max # / Yr</label>
            <InputNumber :model-value="row.max_count ?? null" :disabled="readonly" :min="0" :use-grouping="false" fluid size="small" @update:model-value="updateNonOwnedVehicle(idx, 'max_count', $event ?? null)" />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-[11px] text-surface-500">Most Expensive</label>
            <InputNumber :model-value="numericValue(row.most_expensive_value)" :disabled="readonly" mode="currency" currency="CAD" locale="en-CA" :min="0" fluid size="small" @update:model-value="updateNonOwnedVehicle(idx, 'most_expensive_value', $event ?? null)" />
          </div>
          <Button v-if="!readonly" icon="pi pi-trash" severity="danger" text size="small" aria-label="Remove non-owned row" @click="removeNonOwnedVehicle(idx)" />
        </div>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div class="md:col-span-2 flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Prior Commercial Auto Insurer</label
          >
          <InputText
            :model-value="modelValue.prior_insurer ?? ''"
            :disabled="readonly"
            class="w-full"
            @update:model-value="update('prior_insurer', $event || null)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Years Continuously Insured</label
          >
          <InputNumber
            :model-value="modelValue.years_continuously_insured ?? null"
            :disabled="readonly"
            :min="0"
            :max="100"
            :use-grouping="false"
            fluid
            @update:model-value="update('years_continuously_insured', $event ?? null)"
          />
        </div>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Driver Hiring / Safety Controls</label
          >
          <Textarea
            :model-value="modelValue.driver_control_notes ?? ''"
            :disabled="readonly"
            rows="2"
            placeholder="Minimum experience, licence class, annual MVR reviews"
            class="w-full"
            @update:model-value="update('driver_control_notes', $event || null)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >5-Year Commercial Loss Summary</label
          >
          <Textarea
            :model-value="modelValue.five_year_loss_summary ?? ''"
            :disabled="readonly"
            rows="2"
            placeholder="Dates, descriptions, and paid/reserved amounts (or 'Loss-free')"
            class="w-full"
            @update:model-value="update('five_year_loss_summary', $event || null)"
          />
        </div>
      </div>

      <!-- Specialty Exposure Triggers -->
      <div class="pt-1 space-y-2">
        <span class="block text-xs font-semibold text-surface-500 uppercase tracking-wider"
          >Specialty Exposure Triggers</span
        >
        <div class="flex flex-wrap gap-6">
          <label class="flex items-center gap-2 text-sm text-surface-700">
            <Checkbox
              :model-value="Boolean(modelValue.carries_passengers_for_hire)"
              binary
              :disabled="readonly"
              @update:model-value="update('carries_passengers_for_hire', Boolean($event))"
            />
            <span>Carrying passengers for hire / bus / taxi / limo</span>
          </label>
          <label class="flex items-center gap-2 text-sm text-surface-700">
            <Checkbox
              :model-value="Boolean(modelValue.emergency_or_municipal_use)"
              binary
              :disabled="readonly"
              @update:model-value="update('emergency_or_municipal_use', Boolean($event))"
            />
            <span>Emergency / municipal / patrol / funeral</span>
          </label>
          <label class="flex items-center gap-2 text-sm text-surface-700">
            <Checkbox
              :model-value="Boolean(modelValue.driving_school_use)"
              binary
              :disabled="readonly"
              @update:model-value="update('driving_school_use', Boolean($event))"
            />
            <span>Driving school / dual controls</span>
          </label>
        </div>
        <Textarea
          v-if="hasSpecialtyFlags"
          :model-value="modelValue.specialty_use_details ?? ''"
          :disabled="readonly"
          rows="2"
          placeholder="Seating capacity, routes, dual controls, or municipal details"
          class="w-full"
          @update:model-value="update('specialty_use_details', $event || null)"
        />
      </div>

      <div class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
          >Additional Commercial Underwriting Notes</label
        >
        <Textarea
          :model-value="modelValue.additional_notes ?? ''"
          :disabled="readonly"
          rows="3"
          class="w-full"
          @update:model-value="update('additional_notes', $event || null)"
        />
      </div>
    </section>
  </div>
</template>
