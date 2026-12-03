<template>
  <Card :class="{ 'vehicle-card-compact': compact }">
    <template #title>
      <div
        class="flex items-center justify-between cursor-pointer select-none"
        @click="collapsed = !collapsed"
      >
        <span
          class="text-sm font-semibold text-surface-500 uppercase tracking-wider flex items-center gap-2"
        >
          <i
            :class="collapsed ? 'pi pi-chevron-right' : 'pi pi-chevron-down'"
            class="text-xs text-surface-400"
          />
          <template v-if="compact && props.modelValue.make">
            {{ props.modelValue.year }} {{ props.modelValue.make }} {{ props.modelValue.model }}
          </template>
          <template v-else>Vehicle {{ index + 1 }}</template>
          <span
            v-if="
              !compact && props.modelValue.year && props.modelValue.make && props.modelValue.model
            "
            class="text-xs text-surface-400 font-normal"
          >
            {{ props.modelValue.year }} {{ props.modelValue.make }} {{ props.modelValue.model }}
          </span>
        </span>
        <div v-if="compact" class="vehicle-header-summary">
          <span>{{ props.modelValue.vin || "VIN not recorded" }}</span>
          <span>{{
            USE_CODES.find((option) => option.value === props.modelValue.use_code)?.label ||
            "Use not recorded"
          }}</span>
          <span>{{
            OWNERSHIP_OPTIONS.find((option) => option.value === props.modelValue.ownership)
              ?.label || "Ownership not recorded"
          }}</span>
        </div>
        <div class="flex items-center gap-1" @click.stop>
          <Button
            v-if="showSubstitute !== false"
            icon="pi pi-arrow-right-arrow-left"
            text
            severity="secondary"
            size="small"
            class="h-7! w-7!"
            aria-label="Substitute vehicle"
            v-tooltip="'Substitute vehicle'"
            @click="emit('substitute')"
          />
          <Button
            v-if="props.showRemove !== false"
            icon="pi pi-trash"
            text
            severity="danger"
            size="small"
            class="h-7! w-7!"
            aria-label="Remove vehicle"
            v-tooltip="'Remove vehicle'"
            @click="emit('remove')"
          />
        </div>
      </div>
    </template>
    <template #content>
      <div
        v-show="!collapsed"
        :class="{ 'vehicle-edit-columns': compact, 'bg-surface-50': compact }"
      >
        <section class="vehicle-details-pane min-w-0">
          <h4 v-if="compact" class="m-0 mb-3 text-xs font-semibold uppercase text-surface-500">
            Vehicle Details
          </h4>
          <!-- Identity -->
          <div class="grid grid-cols-2 gap-x-4 gap-y-3 md:grid-cols-4 mb-4">
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >Year *</label
              >
              <InputNumber
                :model-value="props.modelValue.year"
                :use-grouping="false"
                :min="1900"
                :max="2100"
                placeholder="2024"
                fluid
                @update:model-value="update('year', $event)"
              />
            </div>
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >Make *</label
              >
              <InputText
                :model-value="props.modelValue.make"
                aria-label="Vehicle make"
                placeholder="Honda"
                fluid
                @update:model-value="update('make', $event as string)"
              />
            </div>
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >Model *</label
              >
              <InputText
                :model-value="props.modelValue.model"
                aria-label="Vehicle model"
                placeholder="Civic"
                fluid
                @update:model-value="update('model', $event as string)"
              />
            </div>
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >VIN</label
              >
              <InputText
                :model-value="props.modelValue.vin ?? ''"
                placeholder="1HGBH41JXMN109186"
                :maxlength="17"
                fluid
                @update:model-value="update('vin', ($event as string).slice(0, 17) || null)"
              />
            </div>
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >Ownership</label
              >
              <Select
                :model-value="props.modelValue.ownership"
                :options="OWNERSHIP_OPTIONS"
                option-label="label"
                option-value="value"
                placeholder="Select"
                fluid
                @update:model-value="onOwnershipChange"
              />
            </div>
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >Purchase Price</label
              >
              <InputNumber
                :model-value="props.modelValue.purchase_price"
                mode="currency"
                currency="CAD"
                locale="en-CA"
                placeholder="$0.00"
                fluid
                @update:model-value="update('purchase_price', $event)"
              />
            </div>
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >Purchase Date</label
              >
              <DatePicker
                :model-value="purchaseDate"
                date-format="yy-mm-dd"
                fluid
                @update:model-value="onPurchaseDateChange"
              />
            </div>
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >Purchase Condition</label
              >
              <Select
                :model-value="props.modelValue.purchase_condition"
                :options="CONDITION_OPTIONS"
                option-label="label"
                option-value="value"
                placeholder="Select"
                fluid
                show-clear
                @update:model-value="update('purchase_condition', $event)"
              />
            </div>
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >KM at Purchase</label
              >
              <InputNumber
                :model-value="props.modelValue.km_at_purchase"
                :use-grouping="true"
                placeholder="45 000"
                fluid
                @update:model-value="update('km_at_purchase', $event)"
              />
            </div>
          </div>
          <slot name="additional-fields" />

          <!-- Use -->
          <div class="grid grid-cols-2 gap-x-4 gap-y-3 md:grid-cols-4 mb-4">
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >Vehicle Use</label
              >
              <Select
                :model-value="props.modelValue.use_code"
                :options="USE_CODES"
                option-label="label"
                option-value="value"
                placeholder="Select"
                fluid
                @update:model-value="update('use_code', $event)"
              />
            </div>
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >Annual KM</label
              >
              <InputNumber
                :model-value="props.modelValue.annual_km"
                :use-grouping="true"
                placeholder="20 000"
                fluid
                @update:model-value="update('annual_km', $event)"
              />
            </div>
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >KM One-Way to Work</label
              >
              <InputNumber
                :model-value="props.modelValue.km_one_way"
                :use-grouping="true"
                placeholder="25"
                fluid
                @update:model-value="update('km_one_way', $event)"
              />
            </div>
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >Business KM (Annual)</label
              >
              <InputNumber
                :model-value="props.modelValue.business_km ?? 0"
                :use-grouping="true"
                :min="0"
                :max-fraction-digits="0"
                placeholder="5 000"
                fluid
                @update:model-value="update('business_km', $event)"
              />
            </div>
            <div class="flex items-center gap-2 pt-5">
              <Checkbox
                :input-id="`comm-${uid}`"
                :model-value="props.modelValue.is_commercial ?? false"
                binary
                @update:model-value="update('is_commercial', $event)"
              />
              <label
                :for="`comm-${uid}`"
                class="text-sm text-surface-700 cursor-pointer select-none"
                >Commercial Vehicle</label
              >
            </div>
          </div>

          <!-- Commercial details -->
          <div
            v-if="props.modelValue.is_commercial"
            class="mb-4 p-3 rounded-[2px] border border-amber-200 border-l-[3px] border-l-amber-500 bg-amber-50 dark:border-amber-800/60 dark:bg-amber-950/40"
          >
            <p
              class="text-[11px] font-semibold text-amber-800 dark:text-amber-300 uppercase tracking-wider mb-3"
            >
              Commercial Details
            </p>
            <div class="grid grid-cols-2 gap-x-4 gap-y-3 md:grid-cols-3">
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Use / Class</label
                >
                <Select
                  :model-value="props.modelValue.use_class"
                  :options="USE_CLASS_OPTIONS"
                  option-label="label"
                  option-value="value"
                  placeholder="Select"
                  fluid
                  @update:model-value="update('use_class', $event)"
                />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Pleasure Use %</label
                >
                <InputNumber
                  :model-value="props.modelValue.pleasure_pct"
                  :min="0"
                  :max="100"
                  suffix="%"
                  fluid
                  @update:model-value="update('pleasure_pct', $event)"
                />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Business Use %</label
                >
                <InputNumber
                  :model-value="props.modelValue.business_pct"
                  :min="0"
                  :max="100"
                  suffix="%"
                  fluid
                  @update:model-value="update('business_pct', $event)"
                />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Normal Radius (km)</label
                >
                <InputNumber
                  :model-value="props.modelValue.normal_radius"
                  :use-grouping="false"
                  placeholder="50"
                  fluid
                  @update:model-value="update('normal_radius', $event)"
                />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Max Radius (km)</label
                >
                <InputNumber
                  :model-value="props.modelValue.max_radius"
                  :use-grouping="false"
                  placeholder="200"
                  fluid
                  @update:model-value="update('max_radius', $event)"
                />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >GVW (kg)</label
                >
                <InputNumber
                  :model-value="props.modelValue.gvw"
                  :use-grouping="true"
                  placeholder="3 500"
                  fluid
                  @update:model-value="update('gvw', $event)"
                />
                <small
                  v-if="props.modelValue.gvw != null && props.modelValue.gvw > 4500"
                  class="text-amber-700 dark:text-amber-300 text-xs font-medium"
                >
                  Over 4,500 kg — Ontario CVOR required (complete Commercial Supplement tab).
                </small>
              </div>
            </div>
          </div>

          <!-- Lienholder / Financing from additional interests -->
          <div class="mt-1">
            <button
              v-if="
                props.modelValue.ownership !== 'leased' && props.modelValue.ownership !== 'financed'
              "
              type="button"
              class="flex items-center gap-1 text-xs text-primary hover:underline mb-2"
              @click="showLienholder = !showLienholder"
            >
              <i
                :class="showLienholder ? 'pi pi-chevron-down' : 'pi pi-chevron-right'"
                class="text-xs"
              />
              Lienholder / Financing
            </button>
            <p v-else class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
              {{ props.modelValue.ownership === "leased" ? "Lessor" : "Lender" }} Details
            </p>
            <div
              v-if="
                showLienholder ||
                props.modelValue.ownership === 'leased' ||
                props.modelValue.ownership === 'financed'
              "
              class="pl-4 border-l-2 border-surface-200"
            >
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Name</label
                >
                <AutoComplete
                  :model-value="lienholderQuery"
                  :suggestions="lienholderSuggestions"
                  option-label="name"
                  placeholder="Search lender / lessor…"
                  fluid
                  @complete="searchLienholders"
                  @item-select="onLienholderSelect"
                  @clear="clearLienholder"
                  @update:model-value="onLienholderInput"
                />
              </div>
              <p
                v-if="props.modelValue.lienholder_address"
                class="text-xs text-surface-500 mt-1 ml-1"
              >
                {{ props.modelValue.lienholder_address }}
                <template v-if="props.modelValue.lienholder_city"
                  >, {{ props.modelValue.lienholder_city }}</template
                >
                <template v-if="props.modelValue.lienholder_province">
                  {{ props.modelValue.lienholder_province }}</template
                >
                <span v-if="props.modelValue.lienholder_postal">
                  · {{ props.modelValue.lienholder_postal }}</span
                >
              </p>
            </div>
          </div>
        </section>
        <section v-if="$slots.coverages" class="vehicle-coverages-pane min-w-0">
          <slot name="coverages" />
        </section>
      </div>
    </template>
  </Card>
</template>

<script setup lang="ts">
import { ref, computed } from "vue";
import Card from "primevue/card";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import Select from "primevue/select";
import Checkbox from "primevue/checkbox";
import AutoComplete from "primevue/autocomplete";
import DatePicker from "primevue/datepicker";
import { additionalInterestsApi } from "@/services/contactsApi";
import { useToast } from "primevue/usetoast";
import type { AutoVehicle } from "@/modules/policy-rewrite/services/autoEditor";
import { COVERAGE_META } from "@/modules/policy-rewrite/services/autoEditor";
import type { AutoCoverageCatalogue } from "@/modules/policy-rewrite/services/autoCoverageCatalogueApi";
import { applyOwnershipCoverageRequirements } from "@/modules/policy-rewrite/services/autoCoverageCompatibility";

const props = withDefaults(
  defineProps<{
    modelValue: AutoVehicle;
    index: number;
    showRemove?: boolean;
    showSubstitute?: boolean;
    manageCoverageRequirements?: boolean;
    compact?: boolean;
    catalogue?: AutoCoverageCatalogue | null | undefined;
  }>(),
  {
    showRemove: true,
    showSubstitute: true,
    manageCoverageRequirements: true,
    compact: false,
  },
);
const emit = defineEmits<{
  "update:modelValue": [v: AutoVehicle];
  remove: [];
  substitute: [];
}>();

const uid = Math.random().toString(36).slice(2, 8);
const toast = useToast();
const showLienholder = ref(!!props.modelValue.lienholder_name);
// Collapse vehicles that already have an identity by default — keep brand-new,
// still-blank entries expanded so the agent can fill them in right away.
const collapsed = ref(
  !props.compact && !!(props.modelValue.year && props.modelValue.make && props.modelValue.model),
);

interface LienholderOption {
  id: number;
  name: string;
  address1?: string | null;
  address2?: string | null;
  city?: string | null;
  province?: string | null;
  postal_code?: string | null;
}
const lienholderSuggestions = ref<LienholderOption[]>([]);

// Show the current lienholder name as the query value
const lienholderQuery = computed(() => props.modelValue.lienholder_name ?? "");

async function searchLienholders(event: { query: string }) {
  try {
    const result = await additionalInterestsApi.list({ search: event.query, per_page: 20 });
    lienholderSuggestions.value = result.data;
  } catch (error: unknown) {
    lienholderSuggestions.value = [];
    const response = error as { response?: { data?: { message?: string } } };
    toast.add({
      severity: "error",
      summary: "Could not load lenders or lessors",
      detail:
        response.response?.data?.message ?? "Try the search again or enter the name manually.",
      life: 5000,
    });
  }
}

function onLienholderSelect(event: { value: LienholderOption }) {
  const c = event.value;
  const addressParts = [c.address1, c.address2].filter(Boolean).join(", ");
  emit("update:modelValue", {
    ...props.modelValue,
    lienholder_name: c.name,
    lienholder_address: addressParts || null,
    lienholder_city: c.city ?? null,
    lienholder_province: c.province ?? null,
    lienholder_postal: c.postal_code ?? null,
  });
}

function clearLienholder() {
  emit("update:modelValue", {
    ...props.modelValue,
    lienholder_name: null,
    lienholder_address: null,
    lienholder_city: null,
    lienholder_province: null,
    lienholder_postal: null,
  });
}

function onLienholderInput(val: unknown) {
  // Allow free-text entry — clear stale address fields from a previously selected directory lender
  if (typeof val === "string") {
    const trimmed = val || null;
    const nameChanged = trimmed !== (props.modelValue.lienholder_name ?? null);
    emit("update:modelValue", {
      ...props.modelValue,
      lienholder_name: trimmed,
      ...(nameChanged
        ? {
            lienholder_address: null,
            lienholder_city: null,
            lienholder_province: null,
            lienholder_postal: null,
          }
        : {}),
    });
  }
}

const OWNERSHIP_OPTIONS = [
  { value: "owned", label: "Owned" },
  { value: "leased", label: "Leased" },
  { value: "financed", label: "Financed" },
];
const USE_CODES = [
  { value: "pleasure", label: "Pleasure" },
  { value: "commute", label: "Commute" },
  { value: "business", label: "Business" },
  { value: "farm", label: "Farm" },
];
const USE_CLASS_OPTIONS = [
  { value: 35, label: "Class 35" },
  { value: 36, label: "Class 36" },
  { value: 44, label: "Class 44" },
];
const CONDITION_OPTIONS = [
  { value: "new", label: "New" },
  { value: "used", label: "Used" },
  { value: "demo", label: "Demo" },
];

const purchaseDate = computed(() =>
  props.modelValue.purchase_date ? new Date(props.modelValue.purchase_date + "T00:00:00") : null,
);
function onPurchaseDateChange(val: unknown) {
  const iso =
    val instanceof Date
      ? `${val.getFullYear()}-${String(val.getMonth() + 1).padStart(2, "0")}-${String(val.getDate()).padStart(2, "0")}`
      : null;
  update("purchase_date", iso);
}

function update<K extends keyof AutoVehicle>(key: K, val: AutoVehicle[K]) {
  emit("update:modelValue", { ...props.modelValue, [key]: val });
}

function onOwnershipChange(val: string) {
  const updated = { ...props.modelValue, ownership: val };
  if (props.catalogue && props.manageCoverageRequirements !== false) {
    updated.coverages = applyOwnershipCoverageRequirements(updated.coverages, props.catalogue, val);
  } else if (props.manageCoverageRequirements !== false && updated.coverages) {
    updated.coverages = updated.coverages.map((c) => {
      const meta = COVERAGE_META.find((m) => m.code === c.coverage_code);
      if (meta?.autoRequiredWhen === val) return { ...c, is_waived: false };
      return c;
    });
  }
  emit("update:modelValue", updated);
  if (val !== "owned") showLienholder.value = true;
}
</script>

<style scoped>
.vehicle-card-compact :deep(.p-card-body) {
  padding: 0;
  gap: 0;
}
.vehicle-card-compact :deep(.p-card-title) {
  padding: 0.65rem 0.85rem;
}
.vehicle-card-compact :deep(.p-card-title > div) {
  gap: 1rem;
  flex-wrap: wrap;
}
.vehicle-card-compact :deep(.p-card-title > div > span) {
  text-transform: none;
  letter-spacing: 0;
  color: var(--p-text-color);
}
.vehicle-header-summary {
  display: flex;
  flex: 1 1 25rem;
  justify-content: space-around;
  flex-wrap: wrap;
  gap: 0.5rem 1rem;
  font-size: 0.8rem;
  font-weight: 400;
  color: var(--p-text-muted-color);
}
.vehicle-edit-columns {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 1.5rem;
  padding: 1rem;
}
.vehicle-card-compact .vehicle-details-pane > .grid {
  display: flex;
  flex-direction: column;
  gap: 0;
  overflow: hidden;
  border: 1px solid var(--p-content-border-color);
  border-radius: 2px;
  background: var(--p-content-background);
}
.vehicle-card-compact .vehicle-details-pane > .grid > div {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  padding: 0.4rem 0.65rem;
  min-height: 38px;
  border-bottom: 1px solid var(--p-content-border-color);
}
.vehicle-card-compact .vehicle-details-pane > .grid > div:last-child {
  border-bottom: 0;
}
.vehicle-card-compact .vehicle-details-pane > .grid > div > label {
  flex: 1;
  font-size: 0.8rem;
  text-transform: none;
  letter-spacing: 0;
  font-weight: 400;
  color: var(--p-text-color);
}
.vehicle-card-compact .vehicle-details-pane > .grid > div > :not(label) {
  flex: 0 1 58%;
  min-width: 0;
}
.vehicle-card-compact .vehicle-details-pane > .grid > div:has(> .p-checkbox) {
  flex-direction: row-reverse;
}
.vehicle-card-compact .vehicle-details-pane > .grid > div > .p-checkbox {
  flex: 0 0 auto;
}
.vehicle-card-compact :deep(.p-inputtext),
.vehicle-card-compact :deep(.p-select-label) {
  padding: 0.3rem 0.45rem;
  font-size: 0.8rem;
  min-width: 0;
}
.vehicle-card-compact :deep(.p-select-dropdown) {
  width: 1.8rem;
}
@media (min-width: 1280px) {
  .vehicle-edit-columns {
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  }
}
</style>
