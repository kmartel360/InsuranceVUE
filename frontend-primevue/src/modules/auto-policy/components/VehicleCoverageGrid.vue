<template>
  <div class="border border-surface-200 rounded-lg overflow-hidden">
    <div
      class="flex items-center justify-between px-3 py-2.5 bg-surface-50 cursor-pointer select-none"
      @click="collapsed = !collapsed"
    >
      <h3 class="text-sm font-semibold text-surface-900 m-0 flex items-center gap-2">
        <i
          :class="collapsed ? 'pi pi-chevron-right' : 'pi pi-chevron-down'"
          class="text-xs text-surface-400"
        />
        <i class="pi pi-car text-sm text-surface-500" />
        {{ vehicleLabel }}
        <span v-if="collapsed" class="text-xs text-surface-400 font-normal">{{
          activeCoverageSummary
        }}</span>
      </h3>
      <label :for="`pdf-import-${vehicleIdx}`" class="cursor-pointer" @click.stop>
        <Button
          label="Import from Applied PDF"
          icon="pi pi-upload"
          size="small"
          severity="secondary"
          text
          as="span"
        />
        <input
          :id="`pdf-import-${vehicleIdx}`"
          type="file"
          accept=".pdf"
          class="hidden"
          @change="onImportFile"
        />
      </label>
    </div>

    <div v-show="!collapsed" class="p-3 overflow-x-auto">
      <!-- Applied quote bar -->
      <div
        v-if="vehicle.class_rating || vehicle.liability_star || vehicle.quoted_premium != null"
        class="flex flex-wrap items-center gap-4 mb-3 px-3 py-1.5 bg-surface-50 rounded-lg border border-surface-200 text-xs text-surface-700"
      >
        <template v-if="vehicle.class_rating || vehicle.liability_star">
          <i class="pi pi-star-fill text-amber-500 text-xs" />
          <span
            >Class <strong class="text-surface-900">{{ vehicle.class_rating ?? "—" }}</strong></span
          >
          <span class="text-surface-300">|</span>
          <span
            >Liability ★
            <strong class="text-surface-900">{{ vehicle.liability_star ?? "—" }}</strong></span
          >
          <span class="text-surface-300">|</span>
          <span
            >Collision ★
            <strong class="text-surface-900">{{ vehicle.collision_star ?? "—" }}</strong></span
          >
          <span class="text-surface-300">|</span>
        </template>
        <span class="flex items-center gap-1.5">
          <i class="pi pi-dollar text-surface-400 text-xs" />
          <span>Vehicle total</span>
          <InputNumber
            :model-value="vehicle.quoted_premium ?? null"
            mode="currency"
            currency="CAD"
            locale="en-CA"
            :min="0"
            input-class="text-right w-28 text-xs font-semibold text-primary h-6 px-1.5"
            placeholder="—"
            @update:model-value="
              emit('update:vehicle', { ...vehicle, quoted_premium: $event ?? null })
            "
          />
        </span>
      </div>

      <!-- Main coverages -->
      <div class="border border-surface-200 rounded-lg overflow-hidden mb-4 min-w-[620px]">
        <div
          class="grid grid-cols-[200px_1fr_1fr_80px] gap-0 bg-surface-50 border-b border-surface-200 px-3 py-2"
        >
          <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Coverage</span
          >
          <span
            class="text-xs font-semibold text-surface-500 uppercase tracking-wider text-right pr-3"
            >Limit</span
          >
          <span
            class="text-xs font-semibold text-surface-500 uppercase tracking-wider text-right pr-3"
            >Deductible</span
          >
          <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider text-center"
            >Active</span
          >
        </div>

        <template v-for="(row, idx) in mainRows" :key="row.coverage_code">
          <!-- Accident Benefits: full-width editor -->
          <div v-if="row.coverage_code === 'accident_benefits'" class="border-b border-surface-100">
            <div class="flex items-center gap-3 px-3 py-2">
              <span class="text-sm text-surface-700 w-[200px] shrink-0">{{ row.meta.label }}</span>
              <span class="text-xs text-surface-400"
                >Mandatory — base benefits always included</span
              >
            </div>
            <div class="px-3 pb-4">
              <Message v-if="abNotesError" severity="error" :closable="false" class="mb-3">
                {{ abNotesError }} The original settings are preserved.
                <Button
                  label="Use standard benefits"
                  severity="secondary"
                  size="small"
                  class="ml-2"
                  @click="updateAbOptions(defaultAccidentBenefits())"
                />
              </Message>
              <AccidentBenefitsEditor
                v-else
                :model-value="abOptions"
                @update:model-value="updateAbOptions"
              />
            </div>
          </div>

          <div
            v-else
            :class="[
              'grid grid-cols-[200px_1fr_1fr_80px] gap-0 px-3 py-2 items-start border-b border-surface-100 last:border-b-0',
              row.is_waived ? 'opacity-50' : '',
            ]"
          >
            <div class="flex flex-col justify-center min-h-[32px]">
              <span
                :class="[
                  'text-sm',
                  row.is_waived ? 'text-surface-400 line-through' : 'text-surface-700',
                ]"
                >{{ row.meta.label }}</span
              >
              <span v-if="row.meta.mandatory" class="text-xs text-surface-400">Mandatory</span>
              <span
                v-else-if="isDisabledByAllPerils(row.coverage_code)"
                class="text-xs text-surface-400"
                >Included in All Perils</span
              >
            </div>

            <!-- Limit -->
            <div class="flex justify-end pr-3">
              <Select
                v-if="row.meta.limitOptions"
                :model-value="row.limit_amount"
                :options="amountOptions(row.meta.limitOptions, row.limit_amount)"
                option-label="label"
                option-value="value"
                input-class="text-right text-sm w-36"
                @update:model-value="updateRow(row.coverage_code, 'limit_amount', $event)"
              />
              <InputNumber
                v-else-if="row.meta.hasLimit"
                :model-value="row.limit_amount"
                mode="currency"
                currency="CAD"
                locale="en-CA"
                :min="0"
                input-class="text-right w-32 text-sm"
                @update:model-value="updateRow(row.coverage_code, 'limit_amount', $event)"
              />
              <span v-else class="text-surface-300 text-sm self-center">—</span>
            </div>

            <!-- Deductible -->
            <div class="flex justify-end pr-3">
              <Select
                v-if="row.meta.deductibleOptions"
                :model-value="row.deductible"
                :options="
                  amounts(row.meta.deductibleOptions, row.deductible).map((v) => ({
                    label: v === 0 ? '$0' : '$' + v.toLocaleString(),
                    value: v,
                  }))
                "
                option-label="label"
                option-value="value"
                input-class="text-right text-sm w-28"
                @update:model-value="updateRow(row.coverage_code, 'deductible', $event)"
              />
              <InputNumber
                v-else-if="row.meta.hasDeductible"
                :model-value="row.deductible"
                mode="currency"
                currency="CAD"
                locale="en-CA"
                :min="0"
                input-class="text-right w-28 text-sm"
                @update:model-value="updateRow(row.coverage_code, 'deductible', $event)"
              />
              <span v-else class="text-surface-300 text-sm self-center">—</span>
            </div>

            <!-- Active toggle -->
            <div class="flex justify-center items-start pt-1.5">
              <Checkbox
                :input-id="`active-${vehicleIdx}-${idx}`"
                :model-value="!row.is_waived"
                :binary="true"
                :aria-label="row.meta.label"
                :disabled="row.meta.mandatory"
                v-tooltip="row.meta.mandatory ? 'Mandatory' : ''"
                @update:model-value="onToggleCoverage(row.coverage_code, !($event as boolean))"
              />
            </div>
          </div>
        </template>
      </div>

      <!-- Endorsements -->
      <div class="border border-surface-200 rounded-lg overflow-hidden min-w-[620px]">
        <div class="bg-surface-50 border-b border-surface-200 px-3 py-2">
          <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Endorsements</span
          >
        </div>
        <div
          v-for="row in endorsementRows"
          :key="row.coverage_code"
          class="flex items-center gap-3 px-3 py-2 border-b border-surface-100 last:border-b-0"
        >
          <Checkbox
            :input-id="`end-${vehicleIdx}-${row.coverage_code}`"
            :model-value="!row.is_waived"
            :binary="true"
            :aria-label="row.meta.label"
            :disabled="row.meta.autoRequiredWhen === vehicle.ownership"
            v-tooltip="
              row.meta.autoRequiredWhen === vehicle.ownership
                ? 'Required for ' + row.meta.autoRequiredWhen + ' vehicles'
                : ''
            "
            @update:model-value="updateRow(row.coverage_code, 'is_waived', !($event as boolean))"
          />
          <label
            :for="`end-${vehicleIdx}-${row.coverage_code}`"
            class="text-sm text-surface-700 cursor-pointer flex-1"
          >
            {{ row.meta.label }}
          </label>
          <!-- OPCF 43 months -->
          <Select
            v-if="!row.is_waived && row.meta.monthsOptions"
            :model-value="row.notes ? parseInt(row.notes) || null : null"
            :options="row.meta.monthsOptions.map((m) => ({ label: m + ' months', value: m }))"
            option-label="label"
            option-value="value"
            placeholder="Select months"
            class="w-36"
            @update:model-value="
              updateRow(row.coverage_code, 'notes', $event ? String($event) : null)
            "
          />
          <!-- OPCF 20 limit -->
          <Select
            v-else-if="!row.is_waived && row.meta.limitOptions"
            :model-value="row.limit_amount"
            :options="amountOptions(row.meta.limitOptions, row.limit_amount)"
            option-label="label"
            option-value="value"
            class="w-36"
            @update:model-value="updateRow(row.coverage_code, 'limit_amount', $event)"
          />
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from "vue";
import Button from "primevue/button";
import InputNumber from "primevue/inputnumber";
import Select from "primevue/select";
import Checkbox from "primevue/checkbox";
import Message from "primevue/message";
import AccidentBenefitsEditor from "./AccidentBenefitsEditor.vue";
import {
  COVERAGE_META,
  defaultAccidentBenefits,
  autoApi,
  type AutoVehicleCoverage,
  type AutoVehicle,
  type AccidentBenefitsOptions,
} from "@/services/autoPolicyApi";
import { useToast } from "primevue/usetoast";

const props = defineProps<{
  modelValue: AutoVehicleCoverage[];
  vehicle: AutoVehicle;
  vehicleIdx: number;
  importFile?: (file: File) => Promise<void>;
}>();

const emit = defineEmits<{
  "update:modelValue": [coverages: AutoVehicleCoverage[]];
  "update:vehicle": [vehicle: AutoVehicle];
}>();

const toast = useToast();

const vehicleLabel = computed(() =>
  props.vehicle.year && props.vehicle.make
    ? `${props.vehicle.year} ${props.vehicle.make} ${props.vehicle.model ?? ""}`.trim()
    : `Vehicle ${props.vehicleIdx + 1}`,
);

// Collapse vehicles that already have an identity by default — keep brand-new,
// still-blank entries expanded so the agent can fill coverages in right away.
const collapsed = ref(!!(props.vehicle.year && props.vehicle.make && props.vehicle.model));
const activeCoverageSummary = computed(() => {
  const activeMain = mainRows.value.filter((r) => !r.is_waived).length;
  const activeEndorsements = endorsementRows.value.filter((r) => !r.is_waived).length;
  return `${activeMain} coverage${activeMain === 1 ? "" : "s"}, ${activeEndorsements} endorsement${activeEndorsements === 1 ? "" : "s"}`;
});

type RowData = AutoVehicleCoverage & { meta: (typeof COVERAGE_META)[number] };

const rows = computed<RowData[]>(() =>
  COVERAGE_META.map((meta) => {
    const isAutoRequired =
      !!meta.autoRequiredWhen && meta.autoRequiredWhen === props.vehicle.ownership;
    const existing = props.modelValue.find((c) => c.coverage_code === meta.code);
    if (existing) {
      const deductible =
        meta.code === "dcpd" && existing.deductible == null ? 0 : existing.deductible;
      const limit_amount =
        meta.code === "tpl" && existing.limit_amount == null ? 1_000_000 : existing.limit_amount;
      // Mandatory coverages can never legally be waived — guard against stale/legacy
      // data that left is_waived=true with no limit/deductible set. Ownership-required
      // endorsements (OPCF 5A leased, OPCF 23A financed) are likewise forced active.
      const is_waived = meta.mandatory || isAutoRequired ? false : existing.is_waived;
      return { ...existing, deductible, limit_amount, is_waived, meta };
    }
    return {
      coverage_code: meta.code,
      limit_amount: meta.code === "tpl" ? 1_000_000 : null,
      deductible: meta.code === "dcpd" ? 0 : null,
      is_waived: !meta.mandatory && !isAutoRequired,
      endorsements: [],
      notes: null,
      meta,
    };
  }),
);

const mainRows = computed(() => rows.value.filter((r) => !r.meta.endorsement));
const endorsementRows = computed(() => rows.value.filter((r) => r.meta.endorsement));

const allPerilsActive = computed(() => {
  const ap = rows.value.find((r) => r.coverage_code === "all_perils");
  return ap ? !ap.is_waived : false;
});

function isDisabledByAllPerils(code: string) {
  return allPerilsActive.value && ["collision", "comprehensive", "specified_perils"].includes(code);
}

function fmtLimit(v: number) {
  return v >= 1_000_000
    ? `$${v / 1_000_000}M`
    : v >= 1000
      ? `$${(v / 1000).toLocaleString()}k`
      : `$${v}`;
}
function amounts(values: number[], current: number | null) {
  return [...new Set([...values, ...(current == null ? [] : [current])])].sort((a, b) => a - b);
}
function amountOptions(values: number[], current: number | null) {
  return amounts(values, current).map((value) => ({ label: fmtLimit(value), value }));
}

const abNotesError = computed(() => {
  const notes = props.modelValue.find((row) => row.coverage_code === "accident_benefits")?.notes;
  if (!notes) return "";
  try {
    const parsed: unknown = JSON.parse(notes);
    if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) return "";
  } catch {
    return "Accident Benefits settings are not valid JSON.";
  }
  return "Accident Benefits settings must be an object.";
});
const abOptions = computed<AccidentBenefitsOptions>(() => {
  const abRow = props.modelValue.find((c) => c.coverage_code === "accident_benefits");
  if (abRow?.notes && !abNotesError.value) {
    return { ...defaultAccidentBenefits(), ...JSON.parse(abRow.notes) };
  }
  return defaultAccidentBenefits();
});

function updateAbOptions(opts: AccidentBenefitsOptions) {
  const updated = props.modelValue.map((c) =>
    c.coverage_code === "accident_benefits" ? { ...c, notes: JSON.stringify(opts) } : c,
  );
  emit("update:modelValue", updated);
}

function updateRow(code: string, field: keyof AutoVehicleCoverage, value: unknown) {
  const updated = rows.value.map((r) => (r.coverage_code === code ? { ...r, [field]: value } : r));
  emit(
    "update:modelValue",
    updated.map(({ meta: _meta, ...c }) => c),
  );
}

function onToggleCoverage(code: string, waivedValue: boolean) {
  let updated = rows.value.map((r) => ({ ...r }));

  if (code === "all_perils" && !waivedValue) {
    // activating all_perils → waive collision/comprehensive/specified
    updated = updated.map((r) => {
      if (["collision", "comprehensive", "specified_perils"].includes(r.coverage_code)) {
        return { ...r, is_waived: true };
      }
      return r;
    });
  }

  if (["collision", "comprehensive", "specified_perils"].includes(code) && !waivedValue) {
    // activating collision/comprehensive/specified while All Perils is on → waive All Perils
    // so the user can elect just one of these instead (e.g. comprehensive-only coverage).
    updated = updated.map((r) =>
      r.coverage_code === "all_perils" ? { ...r, is_waived: true } : r,
    );
  }
  if (!waivedValue && (code === "comprehensive" || code === "specified_perils")) {
    const other = code === "comprehensive" ? "specified_perils" : "comprehensive";
    updated = updated.map((row) =>
      row.coverage_code === other ? { ...row, is_waived: true } : row,
    );
  }

  updated = updated.map((r) => (r.coverage_code === code ? { ...r, is_waived: waivedValue } : r));
  emit(
    "update:modelValue",
    updated.map(({ meta: _meta, ...c }) => c),
  );
}

async function onImportFile(event: Event) {
  const input = event.target as HTMLInputElement;
  if (!input.files?.length) return;
  try {
    if (props.importFile) {
      await props.importFile(input.files[0]);
      return;
    }
    const result = await autoApi.parseQuote(input.files[0]);
    // pick the matching vehicle by index
    const qv = result.vehicles[props.vehicleIdx] ?? result.vehicles[0];
    if (qv?.coverages) emit("update:modelValue", qv.coverages as AutoVehicleCoverage[]);
    if (qv) {
      emit("update:vehicle", {
        ...props.vehicle,
        class_rating: qv.class_rating,
        liability_star: qv.liability_star,
        collision_star: qv.collision_star,
        quoted_premium: qv.vehicle_premium,
      });
    }
    toast.add({ severity: "success", summary: "Coverage imported", life: 3000 });
  } catch {
    toast.add({ severity: "error", summary: "Import failed", life: 3000 });
  } finally {
    input.value = "";
  }
}
</script>
