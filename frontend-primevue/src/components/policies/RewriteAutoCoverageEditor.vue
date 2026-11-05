<script setup lang="ts">
import { computed, ref } from "vue";
import Button from "primevue/button";
import Checkbox from "primevue/checkbox";
import InputNumber from "primevue/inputnumber";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import Select from "primevue/select";
import Textarea from "primevue/textarea";
import AccidentBenefitsEditor from "@/modules/auto-policy/components/AccidentBenefitsEditor.vue";
import {
  COVERAGE_META,
  defaultAccidentBenefits,
  type AccidentBenefitsOptions,
} from "@/services/autoPolicyApi";
import {
  REWRITE_AUTO_COVERAGES,
  type RewriteAutoCoverage,
  type RewriteAutoVehicle,
} from "@/services/policyRewriteApi";

const props = defineProps<{ vehicle: RewriteAutoVehicle; index: number }>();
const emit = defineEmits<{ "update:vehicle": [vehicle: RewriteAutoVehicle] }>();
const collapsed = ref(false);
const states = [
  { label: "Not yet determined", value: "unknown" },
  { label: "Included", value: "included" },
  { label: "Not included", value: "excluded" },
];
const supportedCodes = new Set<string>(REWRITE_AUTO_COVERAGES.map(([code]) => code));
const mainRows = COVERAGE_META.filter((meta) => !meta.endorsement);
const endorsementRows = COVERAGE_META.filter((meta) => meta.endorsement);
const vehicleLabel = computed(
  () =>
    [props.vehicle.year || "", props.vehicle.make, props.vehicle.model].filter(Boolean).join(" ") ||
    `Vehicle ${props.index + 1}`,
);
const coverage = (code: string): RewriteAutoCoverage =>
  props.vehicle.coverages.find((item) => item.coverage_code === code) ?? {
    coverage_code: code,
    state: "unknown",
    limit_amount: null,
    deductible: null,
    endorsements: [],
    notes: null,
  };
const numeric = (value: string | number | null | undefined) =>
  value == null || value === "" ? null : Number(value);
const formatMoney = (value: number) =>
  value.toLocaleString("en-CA", {
    style: "currency",
    currency: "CAD",
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  });
function options(values: number[], current: number | null) {
  return [...new Set([...values, ...(current == null ? [] : [current])])]
    .sort((a, b) => a - b)
    .map((value) => ({ label: formatMoney(value), value }));
}
function update(code: string, patch: Partial<RewriteAutoCoverage>) {
  const updated = { ...coverage(code), ...patch };
  const others = props.vehicle.coverages.filter((item) => item.coverage_code !== code);
  if (patch.state === "included") {
    const excluded =
      code === "all_perils"
        ? ["collision", "comprehensive", "specified_perils"]
        : ["collision", "comprehensive", "specified_perils"].includes(code)
          ? [
              "all_perils",
              ...(code === "comprehensive" ? ["specified_perils"] : []),
              ...(code === "specified_perils" ? ["comprehensive"] : []),
            ]
          : [];
    for (const other of excluded) {
      const index = others.findIndex((item) => item.coverage_code === other);
      const next = { ...coverage(other), state: "excluded" as const };
      if (index < 0) others.push(next);
      else others[index] = next;
    }
  }
  emit("update:vehicle", { ...props.vehicle, coverages: [...others, updated] });
}
function setState(code: string, state: RewriteAutoCoverage["state"]) {
  update(code, { state });
}
function setPremium(value: number | null) {
  emit("update:vehicle", { ...props.vehicle, quoted_premium: value });
}
const benefits = computed(() => {
  const notes = coverage("accident_benefits").notes;
  if (!notes) return { value: null, error: "" };
  try {
    const parsed: unknown = JSON.parse(notes);
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      return { value: null, error: "Accident Benefits settings must be a JSON object." };
    }
    // Keep imported extensions intact when editing the standard benefit fields.
    const defaults = defaultAccidentBenefits();
    const choices: Record<string, readonly unknown[]> = {
      med_rehab_upgrade: ["none", "130k", "1m"],
      income_replacement: ["none", "400", "600", "800", "1000"],
      non_earner: ["none", "185"],
      caregiver: ["none", "250_50"],
      caregiver_condition: [null, "catastrophic_only", "impairment"],
      lost_education: ["none", "15k"],
      housekeeping: ["none", "100"],
      housekeeping_condition: [null, "catastrophic_only", "impairment"],
      death_benefit: ["none", "20k_10k", "50k_10k"],
      funeral: ["none", "6000", "8000"],
      dependant_care: ["none", "150"],
    };
    const invalid = Object.entries(parsed).some(([key, value]) => {
      const expected = Object.entries(defaults).find(([name]) => name === key);
      if (!expected) return false;
      return choices[key] ? !choices[key].includes(value) : typeof value !== typeof expected[1];
    });
    if (invalid)
      return {
        value: null,
        error: "The stored Accident Benefits settings contain unsupported values.",
      };
    const value = { ...defaults, ...parsed };
    return { value, error: "" };
  } catch (error) {
    if (!(error instanceof SyntaxError)) throw error;
    return { value: null, error: "The stored Accident Benefits notes are not valid JSON." };
  }
});
function updateBenefits(value: AccidentBenefitsOptions) {
  const notes = JSON.stringify({ ...benefits.value.value, ...value });
  if (notes !== coverage("accident_benefits").notes) update("accident_benefits", { notes });
}
function initializeBenefits() {
  update("accident_benefits", {
    state: "included",
    notes: JSON.stringify(defaultAccidentBenefits()),
  });
}
const endorsementCode = (code: string) => code.replace(/^opcf_?/i, "").toUpperCase();
function selectedEndorsement(code: string) {
  return props.vehicle.coverages
    .flatMap((item) => item.endorsements ?? [])
    .find((item) => endorsementCode(item.code ?? "") === endorsementCode(code));
}
function updateEndorsement(code: string, label: string, enabled: boolean, patch = {}) {
  const existing = selectedEndorsement(code);
  const coverages = props.vehicle.coverages.map((item) => ({
    ...item,
    endorsements: (item.endorsements ?? []).filter(
      (entry) => endorsementCode(entry.code ?? "") !== endorsementCode(code),
    ),
  }));
  if (enabled) {
    let target = coverages.find((item) => item.coverage_code === "tpl");
    if (!target) {
      target = { ...coverage("tpl"), endorsements: [] };
      coverages.push(target);
    }
    target.endorsements.push({
      ...existing,
      code: existing?.code ?? endorsementCode(code),
      label: existing?.label ?? label,
      ...patch,
    });
  }
  emit("update:vehicle", { ...props.vehicle, coverages });
}
function addCustomEndorsement(code: string) {
  update(code, { endorsements: [...(coverage(code).endorsements ?? []), { code: "", label: "" }] });
}
function editCustomEndorsement(code: string, index: number, patch: Record<string, string>) {
  update(code, {
    endorsements:
      coverage(code).endorsements?.map((item, i) => (i === index ? { ...item, ...patch } : item)) ??
      [],
  });
}
</script>

<template>
  <div class="border border-surface-200 rounded-lg overflow-hidden">
    <button
      type="button"
      class="flex items-center gap-2 w-full text-left px-3 py-2.5 bg-surface-50 cursor-pointer"
      :aria-expanded="!collapsed"
      @click="collapsed = !collapsed"
    >
      <i
        :class="collapsed ? 'pi pi-chevron-right' : 'pi pi-chevron-down'"
        class="text-xs text-surface-500"
      />
      <i class="pi pi-car text-sm text-surface-500" />
      <span class="text-sm font-semibold text-surface-900">{{ vehicleLabel }}</span>
    </button>
    <div v-show="!collapsed" class="p-3 space-y-4">
      <div
        class="flex flex-wrap items-center gap-4 px-3 py-2 bg-surface-50 rounded-lg border border-surface-200 text-sm text-surface-700"
      >
        <span
          >Class <strong>{{ vehicle.class_rating || "—" }}</strong></span
        >
        <span
          >Liability ★ <strong>{{ vehicle.liability_star || "—" }}</strong></span
        >
        <span
          >Collision ★ <strong>{{ vehicle.collision_star || "—" }}</strong></span
        >
        <label class="flex flex-wrap items-center gap-2">
          Vehicle total
          <InputNumber
            :model-value="numeric(vehicle.quoted_premium)"
            mode="currency"
            currency="CAD"
            locale="en-CA"
            :min="0"
            input-class="w-32 text-sm font-semibold text-primary text-right"
            :aria-label="`Vehicle ${index + 1} quoted premium`"
            @update:model-value="setPremium($event)"
          />
        </label>
      </div>
      <div class="border border-surface-200 rounded-lg overflow-hidden">
        <div
          class="hidden lg:grid coverage-columns bg-surface-50 border-b border-surface-200 px-3 py-2 gap-3"
        >
          <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Coverage</span
          >
          <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Limit</span>
          <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Deductible</span
          >
          <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Status</span
          >
        </div>
        <div
          v-for="meta in mainRows"
          :key="meta.code"
          class="border-b border-surface-100 last:border-b-0"
        >
          <div
            class="grid grid-cols-1 sm:grid-cols-2 lg:coverage-columns gap-3 px-3 py-3 items-center"
          >
            <div class="sm:col-span-2 lg:col-span-1">
              <span class="text-sm text-surface-700">{{ meta.label }}</span>
              <span v-if="meta.mandatory" class="block text-xs text-surface-500"
                >Mandatory at issue</span
              >
            </div>
            <div>
              <span class="block lg:hidden text-xs text-surface-500 mb-1">Limit</span>
              <Select
                v-if="meta.limitOptions"
                :model-value="numeric(coverage(meta.code).limit_amount)"
                :options="options(meta.limitOptions, numeric(coverage(meta.code).limit_amount))"
                option-label="label"
                option-value="value"
                placeholder="Select limit"
                :aria-label="`${meta.code} limit`"
                :disabled="coverage(meta.code).state === 'excluded'"
                class="w-full"
                show-clear
                @update:model-value="update(meta.code, { limit_amount: $event })"
              />
              <span v-else class="text-surface-300">—</span>
            </div>
            <div>
              <span class="block lg:hidden text-xs text-surface-500 mb-1">Deductible</span>
              <Select
                v-if="meta.deductibleOptions"
                :model-value="numeric(coverage(meta.code).deductible)"
                :options="options(meta.deductibleOptions, numeric(coverage(meta.code).deductible))"
                option-label="label"
                option-value="value"
                placeholder="Select deductible"
                :aria-label="`${meta.code} deductible`"
                :disabled="coverage(meta.code).state === 'excluded'"
                class="w-full"
                show-clear
                @update:model-value="update(meta.code, { deductible: $event })"
              />
              <span v-else class="text-surface-300">—</span>
            </div>
            <Select
              :model-value="coverage(meta.code).state"
              :options="states"
              option-label="label"
              option-value="value"
              :aria-label="`${meta.code} status`"
              class="w-full"
              @update:model-value="setState(meta.code, $event)"
            />
          </div>
          <div
            v-if="meta.code === 'accident_benefits' && coverage(meta.code).state === 'included'"
            class="px-3 pb-4"
          >
            <Message v-if="benefits.error" severity="error" :closable="false" class="mb-3"
              >{{ benefits.error }} Original notes are preserved below until you edit them or
              explicitly use standard benefits.</Message
            >
            <AccidentBenefitsEditor
              v-if="benefits.value"
              :model-value="benefits.value"
              @update:model-value="updateBenefits"
            />
            <div v-else class="flex flex-wrap items-center gap-3">
              <span class="text-sm text-surface-500"
                >Benefit limits and optional upgrades have not been confirmed.</span
              >
              <Button
                label="Use standard benefits"
                severity="secondary"
                outlined
                size="small"
                @click="initializeBenefits"
              />
            </div>
          </div>
        </div>
      </div>
      <div class="border border-surface-200 rounded-lg overflow-hidden">
        <div
          class="px-3 py-2 bg-surface-50 border-b border-surface-200 text-xs font-semibold text-surface-500 uppercase tracking-wider"
        >
          Endorsements
        </div>
        <div
          v-for="meta in endorsementRows"
          :key="meta.code"
          class="flex flex-wrap items-center gap-3 px-3 py-3 border-b border-surface-100 last:border-b-0"
        >
          <template v-if="supportedCodes.has(meta.code)">
            <span class="text-sm text-surface-700 flex-1 min-w-48">{{ meta.label }}</span>
            <Select
              :model-value="numeric(coverage(meta.code).limit_amount)"
              :options="options(meta.limitOptions ?? [], numeric(coverage(meta.code).limit_amount))"
              option-label="label"
              option-value="value"
              placeholder="Select limit"
              :aria-label="`${meta.code} limit`"
              :disabled="coverage(meta.code).state === 'excluded'"
              class="w-full sm:w-40"
              show-clear
              @update:model-value="update(meta.code, { limit_amount: $event })"
            />
            <Select
              :model-value="coverage(meta.code).state"
              :options="states"
              option-label="label"
              option-value="value"
              :aria-label="`${meta.code} status`"
              class="w-full sm:w-48"
              @update:model-value="setState(meta.code, $event)"
            />
          </template>
          <template v-else>
            <Checkbox
              :input-id="`rewrite-${vehicle.vehicle_key}-${meta.code}`"
              :model-value="!!selectedEndorsement(meta.code)"
              binary
              :disabled="
                meta.autoRequiredWhen === vehicle.ownership && !!selectedEndorsement(meta.code)
              "
              @update:model-value="updateEndorsement(meta.code, meta.label, $event)"
            />
            <label
              :for="`rewrite-${vehicle.vehicle_key}-${meta.code}`"
              class="text-sm text-surface-700 flex-1 min-w-48 cursor-pointer"
              >{{ meta.label
              }}<span
                v-if="meta.autoRequiredWhen === vehicle.ownership"
                class="block text-xs text-surface-500"
                >Required for {{ vehicle.ownership }} vehicles</span
              ></label
            >
            <Select
              v-if="meta.monthsOptions && selectedEndorsement(meta.code)"
              :model-value="numeric(selectedEndorsement(meta.code)?.months)"
              :options="meta.monthsOptions.map((value) => ({ label: `${value} months`, value }))"
              option-label="label"
              option-value="value"
              placeholder="Select months"
              :aria-label="`${meta.code} months`"
              class="w-full sm:w-40"
              @update:model-value="
                updateEndorsement(meta.code, meta.label, true, {
                  months: $event == null ? '' : String($event),
                })
              "
            />
          </template>
        </div>
      </div>
      <details class="text-sm text-surface-700">
        <summary class="cursor-pointer">Coverage notes and additional endorsements</summary>
        <div v-for="item in vehicle.coverages" :key="item.coverage_code" class="mt-4 space-y-2">
          <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider">{{
            COVERAGE_META.find((meta) => meta.code === item.coverage_code)?.label ??
            item.coverage_code
          }}</label>
          <Textarea
            :model-value="item.notes ?? ''"
            rows="2"
            class="w-full"
            :aria-label="`${item.coverage_code} notes`"
            @update:model-value="update(item.coverage_code, { notes: $event || null })"
          />
          <div
            v-for="(entry, entryIndex) in item.endorsements ?? []"
            :key="entryIndex"
            class="grid grid-cols-1 sm:grid-cols-[1fr_2fr_auto] gap-2"
          >
            <InputText
              :model-value="entry.code"
              placeholder="Endorsement code"
              @update:model-value="
                editCustomEndorsement(item.coverage_code, entryIndex, { code: $event ?? '' })
              "
            />
            <InputText
              :model-value="entry.label"
              placeholder="Endorsement description"
              @update:model-value="
                editCustomEndorsement(item.coverage_code, entryIndex, { label: $event ?? '' })
              "
            />
            <Button
              icon="pi pi-trash"
              aria-label="Remove endorsement"
              text
              rounded
              severity="danger"
              @click="
                update(item.coverage_code, {
                  endorsements: item.endorsements?.filter((_, i) => i !== entryIndex) ?? [],
                })
              "
            />
          </div>
          <Button
            label="Add endorsement"
            icon="pi pi-plus"
            text
            size="small"
            @click="addCustomEndorsement(item.coverage_code)"
          />
        </div>
      </details>
    </div>
  </div>
</template>

<style scoped>
@media (min-width: 1024px) {
  .coverage-columns,
  .lg\:coverage-columns {
    grid-template-columns: minmax(10rem, 1.4fr) minmax(7rem, 1fr) minmax(7rem, 1fr) minmax(
        11rem,
        1fr
      );
  }
}
</style>
