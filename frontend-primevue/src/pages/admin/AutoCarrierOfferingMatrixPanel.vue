<template>
  <section class="space-y-5" aria-labelledby="auto-offerings-title">
    <header class="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
      <div>
        <h3 id="auto-offerings-title" class="text-lg font-semibold text-surface-900 m-0">
          Auto endorsements and protections
        </h3>
        <p class="text-sm text-surface-500 m-0 mt-1">
          Explore how this insurer’s optional offerings and available choices could be managed.
          Standard coverages are intentionally excluded.
        </p>
      </div>
      <Button
        label="Reset prototype"
        icon="pi pi-refresh"
        severity="secondary"
        outlined
        size="small"
        :disabled="!hasChanges"
        @click="resetPrototype"
      />
    </header>

    <Message severity="warn" :closable="false">
      <strong>Prototype only.</strong> Changes are temporary, are not saved to the insurer, and do
      not affect quote behavior.
    </Message>

    <div class="flex flex-wrap gap-x-5 gap-y-2" aria-label="Offering status totals">
      <span class="text-sm text-surface-700">
        <span class="font-semibold text-surface-900">{{ statusCounts.available }}</span> available
      </span>
      <span class="text-sm text-surface-700">
        <span class="font-semibold text-surface-900">{{ statusCounts.unavailable }}</span>
        unavailable
      </span>
      <span class="text-sm text-surface-700">
        <span class="font-semibold text-surface-900">{{ statusCounts.unverified }}</span>
        unverified
      </span>
    </div>

    <Message v-if="error" severity="error" :closable="false">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <span>{{ error }}</span>
        <Button label="Retry" size="small" text @click="loadCatalogue" />
      </div>
    </Message>

    <div v-if="loading" class="space-y-3" role="status" aria-label="Loading coverage definitions">
      <Skeleton v-for="row in 5" :key="row" height="3.25rem" />
    </div>

    <template v-else-if="catalogue">
      <div class="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div class="relative w-full sm:max-w-sm">
          <i
            class="pi pi-search absolute left-3 top-1/2 -translate-y-1/2 text-surface-500 text-sm pointer-events-none"
          />
          <InputText
            v-model="search"
            class="w-full pl-9"
            size="small"
            placeholder="Search endorsements and protections"
            aria-label="Search endorsements and protections"
          />
        </div>
        <Select
          v-model="statusFilter"
          :options="filterOptions"
          option-label="label"
          option-value="value"
          class="w-full sm:w-48"
          size="small"
          aria-label="Filter by offering status"
        />
      </div>

      <DataTable
        :value="filteredRows"
        data-key="code"
        size="small"
        row-hover
        striped-rows
        responsive-layout="scroll"
        :loading="false"
      >
        <template #empty>
          <span class="sr-only">No offerings match these filters.</span>
        </template>
        <Column header="Offering" style="min-width: 16rem">
          <template #body="{ data }: { data: OfferingRow }">
            <div class="min-w-0">
              <p class="text-sm font-semibold text-surface-900 m-0">{{ data.label }}</p>
              <p class="text-xs text-surface-500 m-0 mt-0.5">
                {{ data.group === "protection" ? "Optional protection" : "Endorsement" }}
                <span aria-hidden="true"> · </span>
                <span class="font-medium">{{ data.code.toUpperCase() }}</span>
              </p>
            </div>
          </template>
        </Column>

        <Column header="Offering status" style="width: 14rem">
          <template #body="{ data }: { data: OfferingRow }">
            <Select
              :model-value="statuses[data.code]"
              :options="statusOptions"
              option-label="label"
              option-value="value"
              class="w-full"
              size="small"
              :aria-label="`${data.label} offering status`"
              @update:model-value="setStatus(data.code, $event)"
            >
              <template #value="{ value }">
                <Tag v-if="value" :value="statusLabel(value)" :severity="statusSeverity(value)" />
              </template>
              <template #option="{ option }">
                <span class="flex items-center gap-2">
                  <i :class="statusIcon(option.value)" aria-hidden="true" />
                  {{ option.label }}
                </span>
              </template>
            </Select>
          </template>
        </Column>

        <Column header="Carrier-specific options" style="min-width: 23rem">
          <template #body="{ data }: { data: OfferingRow }">
            <div v-if="statuses[data.code] !== 'available'" class="text-sm text-surface-500">
              Set to Available to explore option limits
            </div>
            <div v-else-if="hasOptionPresets(data)" class="grid gap-2">
              <div v-if="data.limit_presets.length" class="flex flex-col gap-1">
                <label :for="`limits-${data.code}`" class="text-xs font-medium text-surface-700">
                  Allowed limits
                </label>
                <MultiSelect
                  :input-id="`limits-${data.code}`"
                  :model-value="optionLimits[data.code] ?? []"
                  :options="data.limit_presets"
                  :max-selected-labels="2"
                  :selected-items-label="'{0} limits selected'"
                  :placeholder="allOptionsPlaceholder"
                  class="w-full"
                  size="small"
                  @update:model-value="setOptions(data.code, 'limits', $event)"
                >
                  <template #option="{ option }">{{ formatCurrency(option) }}</template>
                  <template #value="{ value, placeholder }">
                    <span v-if="value?.length">
                      {{ value.map(formatCurrency).join(", ") }}
                    </span>
                    <span v-else>{{ placeholder }}</span>
                  </template>
                </MultiSelect>
              </div>
              <div v-if="data.deductible_presets.length" class="flex flex-col gap-1">
                <label
                  :for="`deductibles-${data.code}`"
                  class="text-xs font-medium text-surface-700"
                >
                  Allowed deductibles
                </label>
                <MultiSelect
                  :input-id="`deductibles-${data.code}`"
                  :model-value="optionDeductibles[data.code] ?? []"
                  :options="data.deductible_presets"
                  :max-selected-labels="2"
                  :selected-items-label="'{0} deductibles selected'"
                  :placeholder="allOptionsPlaceholder"
                  class="w-full"
                  size="small"
                  @update:model-value="setOptions(data.code, 'deductibles', $event)"
                >
                  <template #option="{ option }">{{ formatCurrency(option) }}</template>
                  <template #value="{ value, placeholder }">
                    <span v-if="value?.length">
                      {{ value.map(formatCurrency).join(", ") }}
                    </span>
                    <span v-else>{{ placeholder }}</span>
                  </template>
                </MultiSelect>
              </div>
              <div v-if="data.duration_month_presets.length" class="flex flex-col gap-1">
                <label :for="`durations-${data.code}`" class="text-xs font-medium text-surface-700">
                  Allowed durations
                </label>
                <MultiSelect
                  :input-id="`durations-${data.code}`"
                  :model-value="optionDurations[data.code] ?? []"
                  :options="data.duration_month_presets"
                  :max-selected-labels="2"
                  :selected-items-label="'{0} durations selected'"
                  :placeholder="allOptionsPlaceholder"
                  class="w-full"
                  size="small"
                  @update:model-value="setOptions(data.code, 'durations', $event)"
                >
                  <template #option="{ option }">{{ option }} months</template>
                  <template #value="{ value, placeholder }">
                    <span v-if="value?.length">{{
                      value.map((item: number) => `${item} months`).join(", ")
                    }}</span>
                    <span v-else>{{ placeholder }}</span>
                  </template>
                </MultiSelect>
              </div>
              <p class="text-xs text-surface-500 m-0">
                Leave a field empty to allow every catalogue option.
              </p>
            </div>
            <span v-else class="text-sm text-surface-500"
              >No selectable options in the catalogue</span
            >
          </template>
        </Column>
      </DataTable>

      <p v-if="!filteredRows.length" class="text-sm text-surface-500 text-center py-8 m-0">
        No offerings match these filters.
      </p>

      <p class="text-xs text-surface-500 m-0">
        The shared catalogue defines coverage names and standard choices. This prototype explores
        carrier-specific availability and option restrictions for endorsements and optional
        protections only; it does not determine coverage for a quote.
      </p>
    </template>
  </section>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import Button from "primevue/button";
import Column from "primevue/column";
import DataTable from "primevue/datatable";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import MultiSelect from "primevue/multiselect";
import Select from "primevue/select";
import Skeleton from "primevue/skeleton";
import Tag from "primevue/tag";
import {
  autoCoverageCatalogueApi,
  type AutoCoverageCatalogue,
  type AutoCoverageDefinition,
} from "@/modules/policy-rewrite/services/autoCoverageCatalogueApi";

type OfferingStatus = "available" | "unavailable" | "unverified";
type OptionKind = "limits" | "deductibles" | "durations";
type OfferingRow = AutoCoverageDefinition & {
  group: "endorsement" | "protection";
};

const props = defineProps<{ companyId: number }>();
const statusOptions: Array<{ label: string; value: OfferingStatus }> = [
  { label: "Available", value: "available" },
  { label: "Unavailable", value: "unavailable" },
  { label: "Unverified", value: "unverified" },
];
const filterOptions = [{ label: "All statuses", value: "all" }, ...statusOptions];
const allOptionsPlaceholder = "All catalogue options";

const catalogue = ref<AutoCoverageCatalogue | null>(null);
const loading = ref(false);
const error = ref("");
const search = ref("");
const statusFilter = ref<"all" | OfferingStatus>("all");
const statuses = ref<Record<string, OfferingStatus>>({});
const optionLimits = ref<Record<string, number[]>>({});
const optionDeductibles = ref<Record<string, number[]>>({});
const optionDurations = ref<Record<string, number[]>>({});
const hasChanges = ref(false);
let loadSequence = 0;

const rows = computed<OfferingRow[]>(() =>
  (catalogue.value?.coverages ?? [])
    .filter(
      (item): item is OfferingRow => item.group === "endorsement" || item.group === "protection",
    )
    .map((item) => ({ ...item })),
);

const statusCounts = computed(() => ({
  available: rows.value.filter((row) => statuses.value[row.code] === "available").length,
  unavailable: rows.value.filter((row) => statuses.value[row.code] === "unavailable").length,
  unverified: rows.value.filter((row) => statuses.value[row.code] === "unverified").length,
}));

const filteredRows = computed(() => {
  const query = search.value.trim().toLocaleLowerCase();
  return rows.value.filter((row) => {
    const matchesText =
      !query ||
      row.label.toLocaleLowerCase().includes(query) ||
      row.code.toLocaleLowerCase().includes(query);
    const matchesStatus =
      statusFilter.value === "all" || statuses.value[row.code] === statusFilter.value;
    return matchesText && matchesStatus;
  });
});

watch(
  () => props.companyId,
  () => void loadCatalogue(),
  { immediate: true },
);

async function loadCatalogue() {
  const request = ++loadSequence;
  catalogue.value = null;
  loading.value = true;
  error.value = "";
  try {
    const coverageDate = new Intl.DateTimeFormat("en-CA", {
      timeZone: "America/Toronto",
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
    })
      .formatToParts(new Date())
      .reduce<Record<string, string>>((parts, part) => {
        if (part.type !== "literal") parts[part.type] = part.value;
        return parts;
      }, {});
    const date = `${coverageDate.year}-${coverageDate.month}-${coverageDate.day}`;
    const result = await autoCoverageCatalogueApi.get(date);
    if (request === loadSequence) {
      catalogue.value = result;
      resetPrototype();
    }
  } catch {
    if (request === loadSequence) {
      error.value = "Could not load the shared coverage definitions. Retry to try again.";
    }
  } finally {
    if (request === loadSequence) loading.value = false;
  }
}

function resetPrototype() {
  statuses.value = Object.fromEntries(rows.value.map((row) => [row.code, "unverified"]));
  optionLimits.value = {};
  optionDeductibles.value = {};
  optionDurations.value = {};
  search.value = "";
  statusFilter.value = "all";
  hasChanges.value = false;
}

function setStatus(code: string, value: OfferingStatus) {
  statuses.value[code] = value;
  hasChanges.value = true;
}

function setOptions(code: string, kind: OptionKind, value: number[] | null) {
  const selected = value ?? [];
  if (kind === "limits") optionLimits.value[code] = selected;
  if (kind === "deductibles") optionDeductibles.value[code] = selected;
  if (kind === "durations") optionDurations.value[code] = selected;
  hasChanges.value = true;
}

function hasOptionPresets(row: OfferingRow) {
  return (
    row.limit_presets.length > 0 ||
    row.deductible_presets.length > 0 ||
    row.duration_month_presets.length > 0
  );
}

function statusLabel(status: OfferingStatus) {
  return statusOptions.find((option) => option.value === status)?.label ?? "Unverified";
}

function statusSeverity(status: OfferingStatus) {
  if (status === "available") return "success";
  if (status === "unavailable") return "danger";
  return "warn";
}

function statusIcon(status: OfferingStatus) {
  if (status === "available") return "pi pi-check-circle text-emerald-600";
  if (status === "unavailable") return "pi pi-times-circle text-red-600";
  return "pi pi-question-circle text-amber-600";
}

function formatCurrency(value: number) {
  return new Intl.NumberFormat("en-CA", {
    style: "currency",
    currency: "CAD",
    maximumFractionDigits: 0,
  }).format(value);
}
</script>
