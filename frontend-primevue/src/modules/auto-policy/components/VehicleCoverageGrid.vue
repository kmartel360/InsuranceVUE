<template>
  <div>
    <h3 class="text-sm font-semibold text-surface-900 mb-3">
      <i class="pi pi-car text-sm mr-1 text-surface-500" />
      {{ vehicleLabel }}
    </h3>

    <div class="border border-surface-200 rounded-lg overflow-hidden">
      <!-- Header row -->
      <div class="grid grid-cols-[220px_1fr_1fr_100px_1fr] gap-0 bg-surface-50 border-b border-surface-200 px-3 py-2">
        <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Coverage</span>
        <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider text-right pr-3">Limit</span>
        <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider text-right pr-3">Deductible</span>
        <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider text-center">Waived</span>
        <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider pl-3">OPCFs</span>
      </div>

      <!-- Coverage rows -->
      <div
        v-for="(row, idx) in rows"
        :key="row.coverage_code"
        :class="[
          'grid grid-cols-[220px_1fr_1fr_100px_1fr] gap-0 px-3 py-2 items-start border-b border-surface-100 last:border-b-0',
          row.is_waived ? 'opacity-50' : '',
        ]"
      >
        <!-- Coverage name -->
        <div class="flex flex-col justify-center min-h-[32px]">
          <span :class="['text-sm', row.is_waived ? 'text-surface-400 line-through' : 'text-surface-700']">
            {{ row.meta.label }}
          </span>
          <span v-if="row.meta.mandatory" class="text-xs text-surface-400">Mandatory</span>
        </div>

        <!-- Limit -->
        <div class="flex justify-end pr-3">
          <InputNumber
            v-if="row.meta.hasLimit"
            :model-value="row.limit_amount"
            mode="currency"
            currency="CAD"
            locale="en-CA"
            :min="0"
            input-class="text-right w-32 text-sm"
            :disabled="row.is_waived"
            @update:model-value="updateRow(idx, 'limit_amount', $event)"
          />
          <span v-else class="text-surface-300 text-sm self-center">—</span>
        </div>

        <!-- Deductible -->
        <div class="flex justify-end pr-3">
          <InputNumber
            v-if="row.meta.hasDeductible"
            :model-value="row.deductible"
            mode="currency"
            currency="CAD"
            locale="en-CA"
            :min="0"
            input-class="text-right w-28 text-sm"
            :disabled="row.is_waived"
            @update:model-value="updateRow(idx, 'deductible', $event)"
          />
          <span v-else class="text-surface-300 text-sm self-center">—</span>
        </div>

        <!-- Waived toggle -->
        <div class="flex justify-center items-start pt-1.5">
          <Checkbox
            :input-id="`waived-${vehicleIdx}-${idx}`"
            :model-value="row.is_waived"
            :binary="true"
            :disabled="row.meta.mandatory"
            v-tooltip="row.meta.mandatory ? 'Mandatory — cannot waive' : 'Exclude from policy'"
            @update:model-value="updateRow(idx, 'is_waived', $event as boolean)"
          />
        </div>

        <!-- OPCFs -->
        <div class="pl-3">
          <OpcfSelector
            v-if="!row.is_waived"
            :coverage-code="row.coverage_code"
            :model-value="row.endorsements"
            @update:model-value="updateRow(idx, 'endorsements', $event)"
          />
          <span v-else class="text-surface-300 text-xs">—</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";
import InputNumber from "primevue/inputnumber";
import Checkbox from "primevue/checkbox";
import OpcfSelector from "./OpcfSelector.vue";
import { COVERAGE_META, type AutoVehicleCoverage, type AutoVehicle } from "@/services/autoApi";

const props = defineProps<{
  modelValue: AutoVehicleCoverage[];
  vehicle: AutoVehicle;
  vehicleIdx: number;
}>();

const emit = defineEmits<{
  "update:modelValue": [coverages: AutoVehicleCoverage[]];
}>();

const vehicleLabel = computed(() => {
  const v = props.vehicle;
  if (v.year && v.make && v.model) return `${v.year} ${v.make} ${v.model}`;
  return `Vehicle ${props.vehicleIdx + 1}`;
});

// merge coverages from modelValue with COVERAGE_META for display
const rows = computed(() => {
  const byCode = Object.fromEntries(props.modelValue.map((c) => [c.coverage_code, c]));
  return COVERAGE_META.map((m) => ({
    ...((byCode[m.code] ?? {
      coverage_code: m.code,
      limit_amount: null,
      deductible: null,
      is_waived: !m.mandatory,
      endorsements: [],
      notes: null,
    }) as AutoVehicleCoverage),
    meta: m,
  }));
});

function updateRow<K extends keyof AutoVehicleCoverage>(idx: number, key: K, val: AutoVehicleCoverage[K]) {
  const updated = rows.value.map((r, i) =>
    i === idx ? { ...r, [key]: val } : r,
  );
  emit(
    "update:modelValue",
    // strip the injected `meta` field before emitting
    updated.map(({ meta: _meta, ...rest }) => rest as AutoVehicleCoverage),
  );
}
</script>
