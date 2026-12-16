<script setup lang="ts">
import { computed } from "vue";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import Tag from "primevue/tag";
import Message from "primevue/message";
import { formatCurrency, formatDate } from "@/utils/formatters";
import {
  normalizeRewriteHomeContract,
  type RewriteHomeContract,
  type RewriteHomeLocation,
} from "../services/homeReferenceApi";

const props = defineProps<{ contract: RewriteHomeContract }>();
const normalizedContract = computed(() => normalizeRewriteHomeContract(props.contract));
const OPTIONAL_ENDORSEMENTS_WITH_DEDUCTIBLES = new Set([
  "sewer_backup",
  "overland_water",
  "ground_water",
  "above_ground_water",
  "service_line",
  "bylaws",
  "SEWER_BU",
  "OVERLAND",
  "GROUND_WATER",
  "ABOVE_GROUND",
  "SERVICE_LINE",
  "BYLAWS",
]);
function propertyRows(location: RewriteHomeLocation) {
  return Object.entries(location.property).filter(
    (entry): entry is [string, string | number | boolean] =>
      (typeof entry[1] === "string" && entry[1] !== "") ||
      typeof entry[1] === "number" ||
      typeof entry[1] === "boolean",
  );
}

const CURRENCY_PROPERTY_KEYS = new Set([
  "detached_structures",
  "additional_living",
  "loss_assessment",
  "base_deductible",
  "water_damage_deductible",
  "all_peril_deductible",
  "contents_deductible",
]);

function isCurrencyPropertyKey(key: string) {
  return key.endsWith("_limit") || CURRENCY_PROPERTY_KEYS.has(key);
}

function fieldLabel(key: string) {
  return key
    .split("_")
    .filter(Boolean)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}

function propertyFieldLabel(location: RewriteHomeLocation, key: string) {
  if (key === "additional_living" && location.property.occupancy_type === "rental_property") {
    return "Rental Income";
  }
  return fieldLabel(key);
}

function coverageDisplayLabel(location: RewriteHomeLocation, code: string, label: string) {
  if (code === "additional_living") {
    if (location.property.occupancy_type === "rental_property") return "Rental Income";
    if (label === "Rental Income") return "Additional Living Expenses";
  }
  return label;
}

function propertyValue(key: string, value: string | number | boolean) {
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (typeof value === "number") {
    if (key === "year_built" || key === "roof_year") return String(value);
    if (key === "finished_basement_percent") return `${value}%`;
    return isCurrencyPropertyKey(key) ? formatCurrency(value) : value.toLocaleString("en-CA");
  }
  if (isCurrencyPropertyKey(key) && value.trim() !== "" && Number.isFinite(Number(value))) {
    return formatCurrency(value);
  }
  if (key === "dwelling_occupied_since") return formatDate(value);
  if (key === "occupancy_type") return fieldLabel(value);
  return value;
}

function coverageDeductible(
  location: RewriteHomeLocation,
  code: string,
  deductible: number | null,
) {
  if (deductible != null) return formatCurrency(deductible);
  const base =
    location.property.base_deductible ??
    location.property.all_peril_deductible ??
    location.property.contents_deductible;
  return OPTIONAL_ENDORSEMENTS_WITH_DEDUCTIBLES.has(code) && base != null
    ? `Base (${formatCurrency(base)})`
    : "—";
}

const selectionLabel = (status: string) =>
  status === "included" ? "Included" : status === "unavailable" ? "Not offered" : "Not determined";
const selectionSeverity = (status: string) =>
  status === "included" ? "success" : status === "unavailable" ? "secondary" : "warn";
</script>

<template>
  <div class="space-y-4">
    <Message v-if="!normalizedContract.locations.length" severity="info" :closable="false">
      Property and coverage details have not been recorded for this policy. An administrator can
      enter them using Edit assets.
    </Message>
    <section
      v-for="(location, index) in normalizedContract.locations"
      :key="location.location_id"
      class="im-panel overflow-hidden"
    >
      <div class="im-panel-header">
        <h3 class="m-0 text-sm font-semibold text-surface-900">
          Location {{ index + 1 }} · {{ fieldLabel(location.policy_type) }}
        </h3>
      </div>
      <div class="space-y-5 bg-surface-50 p-4">
        <section class="space-y-3">
          <dl
            v-if="propertyRows(location).length"
            class="m-0 grid grid-cols-1 gap-x-6 gap-y-3 rounded-[2px] border border-surface-200 bg-surface-0 p-4 sm:grid-cols-2 xl:grid-cols-3"
          >
            <div v-for="[key, value] in propertyRows(location)" :key="key" class="min-w-0">
              <dt class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
                {{ propertyFieldLabel(location, key) }}
              </dt>
              <dd class="m-0 mt-0.5 break-words text-sm tabular-nums text-surface-900">
                {{ propertyValue(key, value) }}
              </dd>
            </div>
          </dl>
          <p v-else class="m-0 text-sm text-surface-500">No property details were recorded.</p>
        </section>

        <section v-if="location.mortgages?.length" aria-label="Mortgage companies">
          <h4 class="m-0 mb-2 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Mortgage Companies
          </h4>
          <div
            class="divide-y divide-surface-100 overflow-hidden rounded-[2px] border border-surface-200"
          >
            <div
              v-for="(mortgage, mortgageIndex) in location.mortgages"
              :key="`${mortgage.name}-${mortgageIndex}`"
              class="bg-surface-0 px-4 py-3"
            >
              <p class="m-0 font-semibold text-surface-900">{{ mortgage.name }}</p>
              <p
                v-if="mortgage.address || mortgage.city || mortgage.province || mortgage.postal_code"
                class="m-0 mt-0.5 text-sm text-surface-700"
              >
                {{
                  [mortgage.address, mortgage.city, mortgage.province, mortgage.postal_code]
                    .filter(Boolean)
                    .join(", ")
                }}
              </p>
            </div>
          </div>
        </section>

        <section class="space-y-3">
          <div>
            <h3 class="m-0 text-sm font-semibold text-surface-900">Coverages &amp; Endorsements</h3>
            <p class="m-0 mt-0.5 text-xs text-surface-500">
              Selections recorded for this location in the saved contract snapshot.
            </p>
          </div>
          <div class="overflow-hidden rounded-[2px] border border-surface-200 bg-surface-0">
            <DataTable :value="location.coverages" data-key="code" size="small" class="text-sm">
              <template #empty>
                <span class="text-sm text-surface-700">No coverage selections were recorded.</span>
              </template>
              <Column header="Coverage" style="min-width: 180px">
                <template #body="{ data }">
                  <span class="font-semibold text-surface-900">{{
                    coverageDisplayLabel(location, data.code, data.label)
                  }}</span>
                  <span v-if="data.source_pages.length" class="ml-1 text-xs tabular-nums text-surface-500">
                    PDF p. {{ data.source_pages.join(", ") }}
                  </span>
                </template>
              </Column>
              <Column header="Selection" style="min-width: 130px">
                <template #body="{ data }">
                  <Tag
                    :value="selectionLabel(data.status)"
                    :severity="selectionSeverity(data.status)"
                  />
                </template>
              </Column>
              <Column
                header="Limit"
                style="min-width: 120px"
                header-class="text-right"
                body-class="text-right"
              >
                <template #body="{ data }">
                  <span class="text-sm tabular-nums text-surface-700">
                    {{ data.limit_amount == null ? "—" : formatCurrency(data.limit_amount) }}
                  </span>
                </template>
              </Column>
              <Column
                header="Deductible"
                style="min-width: 120px"
                header-class="text-right"
                body-class="text-right"
              >
                <template #body="{ data }">
                  <span class="text-sm tabular-nums text-surface-700">
                    {{ coverageDeductible(location, data.code, data.deductible) }}
                  </span>
                </template>
              </Column>
              <Column
                header="Quoted premium"
                style="min-width: 130px"
                header-class="text-right"
                body-class="text-right"
              >
                <template #body="{ data }">
                  <span class="text-sm font-semibold tabular-nums text-surface-900">
                    {{ data.premium == null ? "—" : formatCurrency(data.premium) }}
                  </span>
                </template>
              </Column>
            </DataTable>
          </div>
        </section>
      </div>
    </section>
  </div>
</template>
