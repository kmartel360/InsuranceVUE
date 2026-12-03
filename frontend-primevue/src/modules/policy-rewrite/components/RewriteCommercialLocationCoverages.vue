<script setup lang="ts">
import { useId } from "vue";
import Checkbox from "primevue/checkbox";
import InputNumber from "primevue/inputnumber";
import InputText from "primevue/inputtext";
import type {
  RewriteCommercialLocationCoverage,
  RewriteCommercialLocationCoverageKey,
  RewriteCommercialLocationCoverages,
} from "@/services/policyRewriteApi";

const props = defineProps<{
  modelValue: RewriteCommercialLocationCoverages;
  readonly?: boolean;
}>();
const emit = defineEmits<{
  "update:modelValue": [value: RewriteCommercialLocationCoverages];
}>();
const id = useId();

type Row =
  | {
      kind: "coverage";
      key: RewriteCommercialLocationCoverageKey;
      label: string;
      checkbox: boolean;
      amounts: boolean;
    }
  | { kind: "label"; label: string }
  | { kind: "spacer" }
  | { kind: "laptop"; key: "laptop_count" | "laptop_value"; label: string };

function row(
  key: RewriteCommercialLocationCoverageKey,
  label: string,
  options: { checkbox?: boolean; amounts?: boolean } = {},
): Row {
  return {
    kind: "coverage",
    key,
    label,
    checkbox: options.checkbox ?? true,
    amounts: options.amounts ?? true,
  };
}

const groups: Array<{ key: string; title: string; coInsuranceLabel?: string; rows: Row[] }> = [
  {
    key: "building",
    title: "Building Coverages",
    coInsuranceLabel: "Co Insurance",
    rows: [
      row("broad_form", "Building, Equipment and Stock - Broad Form/All Risk", {
        amounts: false,
      }),
      row("named_perils", "Building, Equipment and Stock - Named Perils/Fire & EC", {
        amounts: false,
      }),
      row("building", "Building"),
      row("contents", "Contents"),
      row("equipment", "Equipment", { checkbox: false }),
      row("tenants_improvements", "Tenants Improvements", { checkbox: false }),
      row("stock", "Stock", { checkbox: false }),
      row("customers_goods", "Customers' Goods/Bailees - $", { checkbox: false }),
      { kind: "label", label: "Basis of Loss Settlement:" },
      row("actual_cash_value", "Actual Cash Value", { amounts: false }),
      row("replacement_cost", "Replacement Cost (Excluding Stock)", { amounts: false }),
      row("delete_same_site_clause", "Delete Same Site/Adjacent Site Clause (Building)", {
        amounts: false,
      }),
      row("sewer_backup", "Sewer Back-Up", { amounts: false }),
      row("flood", "Flood", { amounts: false }),
      row("earthquake", "Earthquake", { amounts: false }),
      { kind: "spacer" },
      row("blanket_coverage", "Blanket Coverage Required"),
      row("stated_amount", "Stated Amount/Waiver of Co-Insurance"),
      row("bylaws", "By-Laws (Building)"),
      row("extension_endorsement", "Extension Endorsement - Include Broadest Extensions"),
      { kind: "spacer" },
    ],
  },
  {
    key: "condo",
    title: "Condo Coverages",
    rows: [
      row("condo_unit_owners", "Commercial Condominium Unit Owners", { amounts: false }),
      row("condo_contingent_unit", "Coverage A - Contingent Condominium Unit"),
      row("condo_loss_assessments", "Coverage B - Loss Assessments"),
      row("condo_betterments", "Coverage C - Betterments & Improvements"),
    ],
  },
  {
    key: "electronic",
    title: "Electronic Data Processing Systems (Including Breakdown Coverage)",
    rows: [
      row(
        "electronic_data_processing",
        "Electronic Data Processing Systems (Including Breakdown Coverage)",
      ),
      row("off_premises_laptops", "Coverage Required For Off Premises Laptops"),
      { kind: "laptop", key: "laptop_count", label: "Number of Laptops" },
      {
        kind: "laptop",
        key: "laptop_value",
        label: "Value of Laptop(s) - Included in above Equipment Limit $",
      },
    ],
  },
  {
    key: "other",
    title: "Coverages",
    rows: [row("sign_floater", "Sign Floater")],
  },
];

const checkboxRowKeys = new Set(
  groups.flatMap((group) =>
    group.rows
      .filter((item): item is Extract<typeof item, { kind: "coverage" }> => item.kind === "coverage" && item.checkbox)
      .map((item) => item.key),
  ),
);

function updateCoverage(
  key: RewriteCommercialLocationCoverageKey,
  changes: Partial<RewriteCommercialLocationCoverage>,
) {
  if (props.readonly) return;
  if (
    changes.included === undefined &&
    checkboxRowKeys.has(key) &&
    !props.modelValue.coverages[key]?.included
  ) {
    return;
  }
  emit("update:modelValue", {
    ...props.modelValue,
    coverages: {
      ...props.modelValue.coverages,
      [key]: { ...props.modelValue.coverages[key], ...changes },
    },
  });
}

function updateLaptop(key: "laptop_count" | "laptop_value", value: number | null) {
  if (!props.readonly) emit("update:modelValue", { ...props.modelValue, [key]: value });
}
</script>

<template>
  <div class="commercial-location-coverages">
    <section
      v-for="group in groups"
      :key="group.key"
      :aria-labelledby="`${id}-${group.key}-title`"
      class="coverage-group"
    >
      <h3 :id="`${id}-${group.key}-title`" class="coverage-group-title m-0 text-sm font-semibold">
        {{ group.title }}
      </h3>
      <div role="table" :aria-label="group.title" class="coverage-table">
        <div role="row" class="coverage-row coverage-head">
          <span role="columnheader">Coverage</span>
          <span role="columnheader">Deductible</span>
          <span role="columnheader">{{ group.coInsuranceLabel ?? "Co-Insurance" }}</span>
          <span role="columnheader">Limit</span>
        </div>
        <template v-for="(item, index) in group.rows" :key="index">
          <div
            v-if="item.kind === 'spacer'"
            aria-hidden="true"
            class="coverage-row coverage-spacer"
          >
            <span></span>
          </div>
          <div v-else-if="item.kind === 'label'" role="row" class="coverage-row">
            <span role="rowheader" class="coverage-label text-sm text-surface-700">
              <span class="included-placeholder" aria-hidden="true"></span>
              <span>{{ item.label }}</span>
            </span>
            <span
              v-for="column in ['Deductible', 'Co-Insurance', 'Limit']"
              :key="column"
              role="cell"
              class="coverage-cell"
            >
              <span class="cell-label" aria-hidden="true">{{ column }}</span>
              <span class="coverage-static"
                ><span aria-hidden="true" class="text-surface-300">—</span
                ><span class="sr-only">Not applicable</span></span
              >
            </span>
          </div>
          <div v-else-if="item.kind === 'laptop'" role="row" class="coverage-row">
            <span role="rowheader" class="coverage-label text-sm text-surface-700">
              <span class="included-placeholder" aria-hidden="true"></span>
              <label :for="`${id}-${item.key}`">{{ item.label }}</label>
            </span>
            <div role="cell" aria-colspan="3" class="coverage-cell laptop-cell">
              <InputNumber
                :input-id="`${id}-${item.key}`"
                :model-value="modelValue[item.key]"
                :readonly="readonly"
                :min="0"
                :max-fraction-digits="item.key === 'laptop_count' ? 0 : 2"
                :mode="item.key === 'laptop_value' ? 'currency' : 'decimal'"
                currency="CAD"
                locale="en-CA"
                size="small"
                class="w-full max-w-60"
                fluid
                @update:model-value="updateLaptop(item.key, $event)"
              />
            </div>
          </div>
          <div
            v-else
            role="row"
            class="coverage-row"
            :class="{
              'coverage-row--declined': item.checkbox && !modelValue.coverages[item.key]?.included,
            }"
          >
            <span role="rowheader" class="coverage-label text-sm text-surface-700">
              <Checkbox
                v-if="item.checkbox"
                :input-id="`${id}-${item.key}-included`"
                :model-value="modelValue.coverages[item.key]?.included ?? false"
                binary
                :disabled="readonly"
                class="coverage-checkbox"
                @update:model-value="updateCoverage(item.key, { included: $event })"
              />
              <span v-else class="included-placeholder" aria-hidden="true"></span>
              <label v-if="item.checkbox" class="coverage-name" :for="`${id}-${item.key}-included`">
                {{ item.label }}
              </label>
              <span v-else class="coverage-name">{{ item.label }}</span>
            </span>
            <template v-if="item.amounts">
              <div role="cell" class="coverage-cell">
                <span class="cell-label" aria-hidden="true">Deductible</span>
                <InputNumber
                  :model-value="modelValue.coverages[item.key]?.deductible ?? null"
                  :aria-label="`${item.label} deductible`"
                  :readonly="readonly"
                  :disabled="item.checkbox && !modelValue.coverages[item.key]?.included"
                  :min="0"
                  :max-fraction-digits="2"
                  mode="currency"
                  currency="CAD"
                  locale="en-CA"
                  size="small"
                  fluid
                  @update:model-value="updateCoverage(item.key, { deductible: $event })"
                />
              </div>
              <div role="cell" class="coverage-cell">
                <span class="cell-label" aria-hidden="true">Co-Insurance</span>
                <InputText
                  :model-value="modelValue.coverages[item.key]?.co_insurance ?? null"
                  :aria-label="`${item.label} co-insurance`"
                  :readonly="readonly"
                  :disabled="item.checkbox && !modelValue.coverages[item.key]?.included"
                  size="small"
                  class="w-full"
                  @update:model-value="updateCoverage(item.key, { co_insurance: $event || null })"
                />
              </div>
              <div role="cell" class="coverage-cell">
                <span class="cell-label" aria-hidden="true">Limit</span>
                <InputNumber
                  :model-value="modelValue.coverages[item.key]?.limit ?? null"
                  :aria-label="`${item.label} limit`"
                  :readonly="readonly"
                  :disabled="item.checkbox && !modelValue.coverages[item.key]?.included"
                  :min="0"
                  :max-fraction-digits="2"
                  mode="currency"
                  currency="CAD"
                  locale="en-CA"
                  size="small"
                  fluid
                  @update:model-value="updateCoverage(item.key, { limit: $event })"
                />
              </div>
            </template>
            <template v-else>
              <span
                v-for="column in ['Deductible', 'Co-Insurance', 'Limit']"
                :key="column"
                role="cell"
                class="coverage-cell"
              >
                <span class="cell-label" aria-hidden="true">{{ column }}</span>
                <span class="coverage-static"
                  ><span aria-hidden="true" class="text-surface-300">—</span
                  ><span class="sr-only">Not applicable</span></span
                >
              </span>
            </template>
          </div>
        </template>
      </div>
    </section>
  </div>
</template>

<style scoped>
.commercial-location-coverages {
  --control-height: calc(
    var(--p-form-field-sm-font-size) * 1.5 + var(--p-form-field-sm-padding-y) * 2 + 2px
  );
  --row-pad-x: 0.85rem;
  --row-pad-y: 0.5rem;
  --band-pad-y: calc(var(--row-pad-y) + (var(--control-height) - 1.25rem) / 2);
  display: grid;
  gap: 1rem;
  min-width: 0;
}
.coverage-group {
  --group-line: var(--p-content-border-color);
  --group-head-text: var(--p-text-color);
  min-width: 0;
  border: 1px solid var(--group-line);
  border-radius: 2px;
  background: var(--p-content-background);
  box-shadow: var(--im-panel-shadow);
  overflow-wrap: anywhere;
}
.coverage-group-title {
  padding: var(--band-pad-y) var(--row-pad-x);
  line-height: 1.25rem;
  color: var(--group-head-text);
  background: color-mix(in srgb, var(--p-primary-color) 5%, var(--p-content-background));
  border-bottom: 1px solid var(--group-line);
  border-radius: 2px 2px 0 0;
}
.coverage-table {
  container: commercial-coverage-table / inline-size;
}
.coverage-row {
  display: grid;
  grid-template-columns: minmax(8rem, 1.6fr) repeat(3, minmax(0, 1fr));
  gap: 0.5rem;
  align-items: start;
  padding: var(--row-pad-y) var(--row-pad-x);
}
.coverage-row + .coverage-row {
  border-top: 1px solid var(--group-line);
}
.coverage-head {
  padding-block: var(--band-pad-y);
  font-size: 0.875rem;
  line-height: 1.25rem;
  font-weight: 600;
  color: var(--group-head-text);
}
.coverage-label,
.coverage-static {
  display: flex;
  align-items: center;
  min-height: var(--control-height);
}
.coverage-label {
  gap: 0.5rem;
  min-width: 0;
  line-height: calc(var(--control-height) / 2);
}
.coverage-checkbox,
.included-placeholder {
  flex: none;
}
.coverage-name {
  min-width: 0;
}
.coverage-checkbox + label {
  cursor: pointer;
}
.included-placeholder {
  width: var(--p-checkbox-width);
}
.coverage-cell {
  min-width: 0;
}
.coverage-cell :deep(.p-inputnumber-input) {
  width: 100%;
  min-width: 0;
}
.cell-label {
  display: none;
  margin-bottom: 0.15rem;
  font-size: 0.75rem;
  line-height: 1rem;
  color: color-mix(in srgb, var(--p-text-muted-color) 80%, var(--p-text-color));
}
.coverage-spacer > span {
  grid-column: 1 / -1;
  min-height: var(--control-height);
}
.laptop-cell {
  grid-column: 2 / -1;
}
.coverage-row--declined .coverage-name {
  color: color-mix(in srgb, var(--p-text-muted-color) 80%, var(--p-text-color));
}
.coverage-row--declined .coverage-cell {
  opacity: 0.55;
}
@container commercial-coverage-table (max-width: 43rem) {
  .coverage-head {
    display: none;
  }
  .coverage-row {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    row-gap: 0.4rem;
  }
  .coverage-label {
    grid-column: 1 / -1;
    min-height: auto;
    font-weight: 600;
  }
  .cell-label {
    display: block;
  }
  .laptop-cell {
    grid-column: 1 / -1;
  }
}
</style>
