<script setup lang="ts">
import { computed, useId } from "vue";
import Button from "primevue/button";
import InputNumber from "primevue/inputnumber";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import Select from "primevue/select";
import Tag from "primevue/tag";
import Textarea from "primevue/textarea";
import { todayAppDateIso } from "@/utils/datetime";
import type {
  RewriteAutoFleetAdjustmentBasis,
  RewriteAutoFleetDriverReviewFrequency,
  RewriteAutoFleetEndorsementBasis,
  RewriteAutoFleetLossYear,
  RewriteAutoFleetSchedule,
} from "@/services/policyRewriteApi";

const props = defineProps<{
  modelValue: RewriteAutoFleetSchedule;
  vehicles?: readonly {
    vehicle_key: string;
    year: number | null;
    make: string;
    model: string;
    gvw?: number | null;
    purchase_price?: number | string | null;
  }[];
  readonly?: boolean;
}>();

const emit = defineEmits<{
  "update:modelValue": [value: RewriteAutoFleetSchedule];
  "apply-blanket": [schedule: RewriteAutoFleetSchedule];
}>();

const id = useId();

const ENDORSEMENT_BASIS_OPTIONS: Array<{
  label: string;
  value: RewriteAutoFleetEndorsementBasis;
}> = [
  { label: "OPCF 21B – Blanket Basis Fleet", value: "opcf_21b_blanket" },
  { label: "OPCF 21A – Monthly Reporting Basis Fleet", value: "opcf_21a_monthly_reporting" },
  { label: "Scheduled Commercial Fleet (No OPCF 21)", value: "scheduled" },
];

const ADJUSTMENT_BASIS_OPTIONS: Array<{
  label: string;
  value: RewriteAutoFleetAdjustmentBasis;
}> = [
  { label: "Unit Count (Pro-Rata / 50-50 Audit)", value: "unit_count" },
  { label: "Annual Mileage / Kilometres", value: "mileage" },
  { label: "Gross Receipts / Revenue", value: "gross_receipts" },
  { label: "Driver Payroll", value: "payroll" },
  { label: "Flat / Non-Adjustable", value: "flat" },
];

const DRIVER_REVIEW_OPTIONS: Array<{
  label: string;
  value: RewriteAutoFleetDriverReviewFrequency;
}> = [
  { label: "Quarterly", value: "quarterly" },
  { label: "Semi-Annual", value: "semi_annual" },
  { label: "Annual", value: "annual" },
  { label: "At Hire Only", value: "hire_only" },
  { label: "None", value: "none" },
];

const YES_NO_OPTIONS = [
  { label: "Yes", value: true },
  { label: "No", value: false },
];

const TPL_PRESETS = [
  { label: "$1,000,000", value: 1_000_000 },
  { label: "$2,000,000", value: 2_000_000 },
  { label: "$3,000,000", value: 3_000_000 },
  { label: "$5,000,000", value: 5_000_000 },
  { label: "$10,000,000", value: 10_000_000 },
];

const DEDUCTIBLE_PRESETS = [
  { label: "$500", value: 500 },
  { label: "$1,000", value: 1000 },
  { label: "$1,500", value: 1500 },
  { label: "$2,000", value: 2000 },
  { label: "$2,500", value: 2500 },
  { label: "$5,000", value: 5000 },
  { label: "$10,000", value: 10000 },
];

function num(value: number | string | null | undefined): number | null {
  if (value == null || value === "") return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

const totalUnits = computed(() => props.vehicles?.length ?? 0);
const heavyUnits = computed(
  () => (props.vehicles ?? []).filter((v) => v.gvw != null && v.gvw > 4500).length,
);
const totalScheduledValue = computed(() =>
  (props.vehicles ?? []).reduce((sum, v) => sum + (num(v.purchase_price) ?? 0), 0),
);
const belowOntarioFleetThreshold = computed(() => totalUnits.value > 0 && totalUnits.value < 5);

const lossRows = computed<RewriteAutoFleetLossYear[]>(() => props.modelValue.loss_experience ?? []);

const lossTotals = computed(() => {
  let earned = 0;
  let incurred = 0;
  let claims = 0;
  for (const row of lossRows.value) {
    earned += num(row.earned_premium) ?? 0;
    incurred += num(row.incurred_losses) ?? 0;
    claims += row.claims_count ?? 0;
  }
  const ratio = earned > 0 ? Math.round((incurred / earned) * 10000) / 100 : null;
  return { earned, incurred, claims, ratio };
});

const canApplyBlanket = computed(
  () =>
    !props.readonly &&
    totalUnits.value > 0 &&
    Boolean(
      props.modelValue.endorsement_basis ||
        props.modelValue.blanket_tpl_limit != null ||
        props.modelValue.blanket_all_perils_deductible != null ||
        props.modelValue.blanket_collision_deductible != null ||
        props.modelValue.blanket_comprehensive_deductible != null,
    ),
);

function rowLossRatio(row: RewriteAutoFleetLossYear): string {
  const earned = num(row.earned_premium);
  const incurred = num(row.incurred_losses);
  if (!earned || earned <= 0 || incurred == null) return "—";
  return `${((incurred / earned) * 100).toFixed(1)}%`;
}

function update<K extends keyof RewriteAutoFleetSchedule>(
  key: K,
  value: RewriteAutoFleetSchedule[K],
) {
  if (props.readonly) return;
  emit("update:modelValue", { ...props.modelValue, [key]: value });
}

function addLossYear() {
  if (props.readonly) return;
  const currentYear = Number(todayAppDateIso().slice(0, 4));
  const nextYear = `${currentYear - lossRows.value.length - 1}-${currentYear - lossRows.value.length}`;
  update("loss_experience", [
    ...lossRows.value,
    {
      policy_year: nextYear,
      insurer: null,
      power_units: totalUnits.value || null,
      earned_premium: null,
      claims_count: 0,
      incurred_losses: 0,
      notes: null,
    },
  ]);
}

function updateLossYear<K extends keyof RewriteAutoFleetLossYear>(
  index: number,
  key: K,
  value: RewriteAutoFleetLossYear[K],
) {
  if (props.readonly) return;
  update(
    "loss_experience",
    lossRows.value.map((row, pos) => (pos === index ? { ...row, [key]: value } : row)),
  );
}

function removeLossYear(index: number) {
  if (props.readonly) return;
  update(
    "loss_experience",
    lossRows.value.filter((_, pos) => pos !== index),
  );
}

function formatCad(amount: number): string {
  return new Intl.NumberFormat("en-CA", {
    style: "currency",
    currency: "CAD",
    maximumFractionDigits: 0,
  }).format(amount);
}
</script>

<template>
  <div class="space-y-5">
    <div class="flex flex-wrap items-start justify-between gap-2">
      <div>
        <h3 class="m-0 text-base font-semibold text-surface-900">
          Coded Commercial Fleet Schedule (OPCF 21B / 21A)
        </h3>
        <p class="m-0 mt-1 text-sm text-surface-500">
          Ontario blanket fleet endorsement terms, automatic acquisition limits, multi-year
          aggregate loss experience, and fleet safety controls.
        </p>
      </div>
      <Button
        v-if="!readonly"
        label="Apply Blanket Coverages to All Vehicles"
        icon="pi pi-check-square"
        size="small"
        severity="secondary"
        outlined
        :disabled="!canApplyBlanket"
        @click="emit('apply-blanket', modelValue)"
      />
    </div>

    <!-- Live Fleet KPI Strip -->
    <div class="grid grid-cols-2 lg:grid-cols-4 gap-3">
      <div class="im-panel px-3.5 py-2.5">
        <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Scheduled Units
        </div>
        <div class="mt-0.5 flex items-center gap-2">
          <span class="text-lg font-semibold tabular-nums text-surface-900">{{ totalUnits }}</span>
          <Tag
            :value="totalUnits >= 5 ? '5+ Fleet Qualified' : '< 5 Units'"
            :severity="totalUnits >= 5 ? 'success' : 'warn'"
            class="text-[10px]"
          />
        </div>
      </div>
      <div class="im-panel px-3.5 py-2.5">
        <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Heavy Units (&gt;4,500 kg)
        </div>
        <div class="mt-0.5 text-lg font-semibold tabular-nums text-surface-900">
          {{ heavyUnits }}
        </div>
      </div>
      <div class="im-panel px-3.5 py-2.5">
        <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Total Scheduled Value
        </div>
        <div class="mt-0.5 text-lg font-semibold tabular-nums text-surface-900">
          {{ totalScheduledValue > 0 ? formatCad(totalScheduledValue) : "—" }}
        </div>
      </div>
      <div class="im-panel px-3.5 py-2.5">
        <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Aggregate Loss Ratio
        </div>
        <div
          class="mt-0.5 text-lg font-semibold tabular-nums"
          :class="
            lossTotals.ratio == null
              ? 'text-surface-900'
              : lossTotals.ratio <= 50
                ? 'text-emerald-700'
                : lossTotals.ratio <= 75
                  ? 'text-amber-700'
                  : 'text-red-700'
          "
        >
          {{ lossTotals.ratio != null ? `${lossTotals.ratio.toFixed(1)}%` : "—" }}
        </div>
      </div>
    </div>

    <Message v-if="belowOntarioFleetThreshold" severity="info" :closable="false">
      Ontario FSRA/IBC fleet rating typically requires at least 5 vehicles under common ownership
      and management (currently {{ totalUnits }} scheduled). You can still record fleet terms or
      bulk-import additional units via CSV on the Vehicles tab.
    </Message>

    <!-- 1. OPCF 21B / 21A Blanket Fleet Basis & Audit Terms -->
    <section class="im-panel p-4 space-y-4">
      <h4 class="m-0 text-xs font-semibold uppercase tracking-wider text-surface-500">
        1. Fleet Endorsement Basis &amp; Blanket Coverages
      </h4>
      <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Fleet Endorsement Basis</label
          >
          <Select
            :model-value="modelValue.endorsement_basis ?? null"
            :options="ENDORSEMENT_BASIS_OPTIONS"
            option-label="label"
            option-value="value"
            :disabled="readonly"
            show-clear
            placeholder="Select OPCF 21B / 21A"
            class="w-full"
            @update:model-value="update('endorsement_basis', $event ?? null)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Fleet Experience Rating Applied?</label
          >
          <Select
            :model-value="modelValue.fleet_rating_applied ?? null"
            :options="YES_NO_OPTIONS"
            option-label="label"
            option-value="value"
            :disabled="readonly"
            show-clear
            placeholder="Select"
            class="w-full"
            @update:model-value="update('fleet_rating_applied', $event ?? null)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Annual Adjustment / Audit Basis</label
          >
          <Select
            :model-value="modelValue.annual_adjustment_basis ?? null"
            :options="ADJUSTMENT_BASIS_OPTIONS"
            option-label="label"
            option-value="value"
            :disabled="readonly"
            show-clear
            placeholder="Select basis"
            class="w-full"
            @update:model-value="update('annual_adjustment_basis', $event ?? null)"
          />
        </div>
      </div>

      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div class="flex flex-col gap-1">
          <label
            :for="`fleet-exp-${id}`"
            class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Estimated Annual Exposure</label
          >
          <InputNumber
            :id="`fleet-exp-${id}`"
            :model-value="num(modelValue.estimated_annual_exposure)"
            :disabled="readonly"
            :min="0"
            fluid
            @update:model-value="update('estimated_annual_exposure', $event ?? null)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label
            :for="`fleet-dep-${id}`"
            class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Deposit Premium %</label
          >
          <InputNumber
            :id="`fleet-dep-${id}`"
            :model-value="num(modelValue.deposit_premium_pct)"
            :disabled="readonly"
            :min="0"
            :max="100"
            suffix="%"
            fluid
            @update:model-value="update('deposit_premium_pct', $event ?? null)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label
            :for="`fleet-acq-${id}`"
            class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Auto Acquisition Limit</label
          >
          <InputNumber
            :id="`fleet-acq-${id}`"
            :model-value="num(modelValue.automatic_acquisition_limit)"
            :disabled="readonly"
            mode="currency"
            currency="CAD"
            locale="en-CA"
            :min="0"
            fluid
            @update:model-value="update('automatic_acquisition_limit', $event ?? null)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label
            :for="`fleet-days-${id}`"
            class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Reporting Window (Days)</label
          >
          <InputNumber
            :id="`fleet-days-${id}`"
            :model-value="modelValue.automatic_acquisition_days ?? null"
            :disabled="readonly"
            :min="0"
            :max="365"
            :use-grouping="false"
            placeholder="e.g. 30"
            fluid
            @update:model-value="update('automatic_acquisition_days', $event ?? null)"
          />
        </div>
      </div>

      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 pt-1">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Blanket Liability Limit</label
          >
          <Select
            :model-value="num(modelValue.blanket_tpl_limit)"
            :options="TPL_PRESETS"
            option-label="label"
            option-value="value"
            :disabled="readonly"
            show-clear
            placeholder="Select limit"
            class="w-full"
            @update:model-value="update('blanket_tpl_limit', $event ?? null)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Blanket All Perils Deductible</label
          >
          <Select
            :model-value="num(modelValue.blanket_all_perils_deductible)"
            :options="DEDUCTIBLE_PRESETS"
            option-label="label"
            option-value="value"
            :disabled="readonly"
            show-clear
            placeholder="Select"
            class="w-full"
            @update:model-value="update('blanket_all_perils_deductible', $event ?? null)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Blanket Collision Deductible</label
          >
          <Select
            :model-value="num(modelValue.blanket_collision_deductible)"
            :options="DEDUCTIBLE_PRESETS"
            option-label="label"
            option-value="value"
            :disabled="readonly"
            show-clear
            placeholder="Select"
            class="w-full"
            @update:model-value="update('blanket_collision_deductible', $event ?? null)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Blanket Comprehensive Deductible</label
          >
          <Select
            :model-value="num(modelValue.blanket_comprehensive_deductible)"
            :options="DEDUCTIBLE_PRESETS"
            option-label="label"
            option-value="value"
            :disabled="readonly"
            show-clear
            placeholder="Select"
            class="w-full"
            @update:model-value="update('blanket_comprehensive_deductible', $event ?? null)"
          />
        </div>
      </div>
    </section>

    <!-- 2. Multi-Year Aggregate Fleet Loss Experience -->
    <section class="im-panel p-4 space-y-3">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <h4 class="m-0 text-xs font-semibold uppercase tracking-wider text-surface-500">
          2. Multi-Year Aggregate Fleet Loss Experience ({{ lossRows.length }} yr)
        </h4>
        <Button
          v-if="!readonly"
          label="Add Experience Year"
          icon="pi pi-plus"
          severity="secondary"
          outlined
          size="small"
          @click="addLossYear"
        />
      </div>

      <p v-if="!lossRows.length" class="m-0 text-sm text-surface-500">
        No multi-year fleet loss experience recorded yet. Add 3–5 years of earned premium, claims
        count, and incurred losses to compute aggregate fleet loss ratio.
      </p>

      <div v-else class="space-y-2">
        <div
          v-for="(row, idx) in lossRows"
          :key="idx"
          class="p-3 rounded-[2px] border border-surface-200 bg-surface-50 grid grid-cols-1 md:grid-cols-[110px_1fr_80px_130px_80px_130px_70px_auto] gap-2.5 items-end"
        >
          <div class="flex flex-col gap-1">
            <label class="text-[11px] text-surface-500">Policy Year</label>
            <InputText
              :model-value="row.policy_year ?? ''"
              :disabled="readonly"
              placeholder="2024-2025"
              class="w-full"
              size="small"
              @update:model-value="updateLossYear(idx, 'policy_year', $event || null)"
            />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-[11px] text-surface-500">Insurer</label>
            <InputText
              :model-value="row.insurer ?? ''"
              :disabled="readonly"
              placeholder="Carrier name"
              class="w-full"
              size="small"
              @update:model-value="updateLossYear(idx, 'insurer', $event || null)"
            />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-[11px] text-surface-500">Units</label>
            <InputNumber
              :model-value="row.power_units ?? null"
              :disabled="readonly"
              :min="0"
              :use-grouping="false"
              fluid
              size="small"
              @update:model-value="updateLossYear(idx, 'power_units', $event ?? null)"
            />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-[11px] text-surface-500">Earned Premium</label>
            <InputNumber
              :model-value="num(row.earned_premium)"
              :disabled="readonly"
              mode="currency"
              currency="CAD"
              locale="en-CA"
              :min="0"
              fluid
              size="small"
              @update:model-value="updateLossYear(idx, 'earned_premium', $event ?? null)"
            />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-[11px] text-surface-500">Claims #</label>
            <InputNumber
              :model-value="row.claims_count ?? null"
              :disabled="readonly"
              :min="0"
              :use-grouping="false"
              fluid
              size="small"
              @update:model-value="updateLossYear(idx, 'claims_count', $event ?? null)"
            />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-[11px] text-surface-500">Incurred Losses</label>
            <InputNumber
              :model-value="num(row.incurred_losses)"
              :disabled="readonly"
              mode="currency"
              currency="CAD"
              locale="en-CA"
              :min="0"
              fluid
              size="small"
              @update:model-value="updateLossYear(idx, 'incurred_losses', $event ?? null)"
            />
          </div>
          <div class="flex flex-col gap-1 pb-1.5">
            <span class="text-[11px] text-surface-500">Loss Ratio</span>
            <span class="text-xs font-semibold tabular-nums text-surface-900">{{
              rowLossRatio(row)
            }}</span>
          </div>
          <Button
            v-if="!readonly"
            icon="pi pi-trash"
            severity="danger"
            text
            size="small"
            aria-label="Remove experience year"
            @click="removeLossYear(idx)"
          />
        </div>

        <div
          class="flex flex-wrap items-center justify-between gap-3 px-3 py-2 rounded-[2px] border border-surface-200 bg-surface-100 text-xs font-semibold tabular-nums text-surface-800"
        >
          <span>Cumulative ({{ lossRows.length }} yr)</span>
          <div class="flex flex-wrap gap-4">
            <span>Earned: {{ formatCad(lossTotals.earned) }}</span>
            <span>Claims: {{ lossTotals.claims }}</span>
            <span>Incurred: {{ formatCad(lossTotals.incurred) }}</span>
            <span
              >Overall LR:
              {{ lossTotals.ratio != null ? `${lossTotals.ratio.toFixed(1)}%` : "—" }}</span
            >
          </div>
        </div>
      </div>
    </section>

    <!-- 3. Fleet Safety, Maintenance & Risk Management -->
    <section class="im-panel p-4 space-y-4">
      <h4 class="m-0 text-xs font-semibold uppercase tracking-wider text-surface-500">
        3. Fleet Safety, Maintenance &amp; Risk Management
      </h4>
      <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Written Fleet Safety Program?</label
          >
          <Select
            :model-value="modelValue.has_written_safety_program ?? null"
            :options="YES_NO_OPTIONS"
            option-label="label"
            option-value="value"
            :disabled="readonly"
            show-clear
            placeholder="Select"
            class="w-full"
            @update:model-value="update('has_written_safety_program', $event ?? null)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Driver Abstract / MVR Review Cadence</label
          >
          <Select
            :model-value="modelValue.driver_abstract_review_frequency ?? null"
            :options="DRIVER_REVIEW_OPTIONS"
            option-label="label"
            option-value="value"
            :disabled="readonly"
            show-clear
            placeholder="Select frequency"
            class="w-full"
            @update:model-value="update('driver_abstract_review_frequency', $event ?? null)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Telematics / GPS / Dashcams?</label
          >
          <Select
            :model-value="modelValue.telematics_or_dashcams ?? null"
            :options="YES_NO_OPTIONS"
            option-label="label"
            option-value="value"
            :disabled="readonly"
            show-clear
            placeholder="Select"
            class="w-full"
            @update:model-value="update('telematics_or_dashcams', $event ?? null)"
          />
        </div>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div v-if="modelValue.telematics_or_dashcams" class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Telematics / Camera Provider</label
          >
          <InputText
            :model-value="modelValue.telematics_provider ?? ''"
            :disabled="readonly"
            placeholder="e.g., Geotab, Samsara, Motive"
            class="w-full"
            @update:model-value="update('telematics_provider', $event || null)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Fleet Manager / Safety Contact</label
          >
          <InputText
            :model-value="modelValue.fleet_manager_name ?? ''"
            :disabled="readonly"
            placeholder="Name"
            class="w-full"
            @update:model-value="update('fleet_manager_name', $event || null)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Fleet Manager Phone / Email</label
          >
          <InputText
            :model-value="modelValue.fleet_manager_contact ?? ''"
            :disabled="readonly"
            placeholder="Phone or email"
            class="w-full"
            @update:model-value="update('fleet_manager_contact', $event || null)"
          />
        </div>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Preventative Maintenance Program</label
          >
          <InputText
            :model-value="modelValue.maintenance_program ?? ''"
            :disabled="readonly"
            placeholder="e.g., In-house shop, annual MTO safeties, 10,000 km PM intervals"
            class="w-full"
            @update:model-value="update('maintenance_program', $event || null)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Fleet Underwriting Notes</label
          >
          <Textarea
            :model-value="modelValue.notes ?? ''"
            :disabled="readonly"
            rows="2"
            placeholder="Fleet rating credits/debits, driver hiring rules, exclusions"
            class="w-full"
            @update:model-value="update('notes', $event || null)"
          />
        </div>
      </div>
    </section>
  </div>
</template>
