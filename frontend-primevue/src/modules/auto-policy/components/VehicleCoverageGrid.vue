<template>
  <div>
    <div class="flex items-center justify-between mb-3">
      <h3 class="text-sm font-semibold text-surface-900 m-0">
        <i class="pi pi-car text-sm mr-1 text-surface-500" />
        {{ vehicleLabel }}
      </h3>
      <!-- Applied quote import -->
      <label :for="`pdf-import-${vehicleIdx}`" class="cursor-pointer">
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

    <!-- Rating + quoted premium bar — shown after import -->
    <div
      v-if="vehicle.class_rating || vehicle.liability_star || vehicle.quoted_premium != null"
      class="flex items-center gap-4 mb-3 px-3 py-1.5 bg-surface-50 rounded-lg border border-surface-200 text-xs text-surface-600"
    >
      <template v-if="vehicle.class_rating || vehicle.liability_star">
        <i class="pi pi-star-fill text-amber-500 text-xs" />
        <span>Class <strong class="text-surface-900">{{ vehicle.class_rating ?? '—' }}</strong></span>
        <span class="text-surface-300">|</span>
        <span>Liability ★ <strong class="text-surface-900">{{ vehicle.liability_star ?? '—' }}</strong></span>
        <span class="text-surface-300">|</span>
        <span>Collision ★ <strong class="text-surface-900">{{ vehicle.collision_star ?? '—' }}</strong></span>
        <span class="text-surface-300">|</span>
      </template>
      <!-- Editable quoted premium -->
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
          @update:model-value="emit('update:vehicle', { ...vehicle, quoted_premium: $event ?? null })"
        />
      </span>
    </div>

    <div class="border border-surface-200 rounded-lg overflow-hidden">
      <!-- Header row -->
      <div class="grid grid-cols-[220px_1fr_1fr_80px_1fr] gap-0 bg-surface-50 border-b border-surface-200 px-3 py-2">
        <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Coverage</span>
        <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider text-right pr-3">Limit</span>
        <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider text-right pr-3">Deductible</span>
        <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider text-center">Waived</span>
        <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider pl-3">OPCFs</span>
      </div>

      <!-- Coverage rows -->
      <template v-for="(row, idx) in rows" :key="row.coverage_code">
        <!-- Accident Benefits: full-width editor instead of standard columns -->
        <div v-if="row.coverage_code === 'accident_benefits'" class="border-b border-surface-100">
          <div class="flex items-center gap-3 px-3 py-2">
            <span class="text-sm text-surface-700 w-[220px] shrink-0">{{ row.meta.label }}</span>
            <span class="text-xs text-surface-400">Mandatory — base benefits always included</span>
          </div>
          <div class="px-3 pb-4">
            <AccidentBenefitsEditor :model-value="abOptions" @update:model-value="updateAbOptions" />
          </div>
        </div>

        <!-- All other coverages: standard 5-column row -->
        <div
          v-else
          :class="[
            'grid grid-cols-[220px_1fr_1fr_80px_1fr] gap-0 px-3 py-2 items-start border-b border-surface-100 last:border-b-0',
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
      </template>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";
import Button from "primevue/button";
import InputNumber from "primevue/inputnumber";
import Checkbox from "primevue/checkbox";
import OpcfSelector from "./OpcfSelector.vue";
import AccidentBenefitsEditor from "./AccidentBenefitsEditor.vue";
import { COVERAGE_META, defaultAccidentBenefits, autoApi, type AutoVehicleCoverage, type AutoVehicle, type AccidentBenefitsOptions } from "@/services/autoApi";
import { useToast } from "primevue/usetoast";

const props = defineProps<{
  modelValue: AutoVehicleCoverage[];
  vehicle: AutoVehicle;
  vehicleIdx: number;
}>();

const emit = defineEmits<{
  "update:modelValue": [coverages: AutoVehicleCoverage[]];
  "update:vehicle": [vehicle: AutoVehicle];
}>();

const toast = useToast();

const vehicleLabel = computed(() => {
  const v = props.vehicle;
  if (v.year && v.make && v.model) return `${v.year} ${v.make} ${v.model}`;
  return `Vehicle ${props.vehicleIdx + 1}`;
});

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

const abOptions = computed<AccidentBenefitsOptions>(() => {
  const abRow = props.modelValue.find((c) => c.coverage_code === "accident_benefits");
  if (!abRow?.notes) return defaultAccidentBenefits();
  try {
    return JSON.parse(abRow.notes as string) as AccidentBenefitsOptions;
  } catch {
    return defaultAccidentBenefits();
  }
});

function updateAbOptions(opts: AccidentBenefitsOptions) {
  const updated = props.modelValue.map((c) =>
    c.coverage_code === "accident_benefits" ? { ...c, notes: JSON.stringify(opts) } : c,
  );
  emit("update:modelValue", updated);
}

async function onImportFile(evt: Event) {
  const file = (evt.target as HTMLInputElement).files?.[0];
  if (!file) return;
  (evt.target as HTMLInputElement).value = "";
  try {
    const result = await autoApi.parseQuote(file);
    const veh = result.vehicles[0];
    if (!veh) {
      toast.add({ severity: "warn", summary: "No vehicle data found in the PDF", life: 4000 });
      return;
    }
    const updatedVehicle: AutoVehicle = { ...props.vehicle };
    if (veh.class_rating) updatedVehicle.class_rating = veh.class_rating;
    if (veh.liability_star) updatedVehicle.liability_star = veh.liability_star;
    if (veh.collision_star) updatedVehicle.collision_star = veh.collision_star;
    if (veh.vehicle_premium != null) updatedVehicle.quoted_premium = veh.vehicle_premium;
    emit("update:vehicle", updatedVehicle);
    toast.add({ severity: "success", summary: "Rating imported", detail: result.carrier ?? undefined, life: 4000 });
  } catch {
    toast.add({ severity: "error", summary: "Failed to parse quote PDF", life: 4000 });
  }
}
</script>
