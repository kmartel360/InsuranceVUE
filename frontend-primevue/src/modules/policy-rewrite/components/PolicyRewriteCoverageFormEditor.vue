<script setup lang="ts">
import { computed } from "vue";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import Select from "primevue/select";
import type { SourceContext } from "@/modules/coverage-builder-rewrite/services/coverageBuilderApi";
import CoverageRewriteFormPreview from "@/modules/coverage-builder-rewrite/components/CoverageRewriteFormPreview.vue";
import type {
  PolicyRewriteFormContract,
  PolicyRewriteFormDefinition,
} from "@/services/policyRewriteApi";

const props = withDefaults(
  defineProps<{
    form: PolicyRewriteFormDefinition;
    modelValue: PolicyRewriteFormContract;
    sourceContext: SourceContext;
    readonly?: boolean;
  }>(),
  { readonly: false },
);
const emit = defineEmits<{
  "update:modelValue": [value: PolicyRewriteFormContract];
}>();

const provinces = [
  { label: "Alberta", value: "AB" },
  { label: "British Columbia", value: "BC" },
  { label: "Manitoba", value: "MB" },
  { label: "New Brunswick", value: "NB" },
  { label: "Newfoundland and Labrador", value: "NL" },
  { label: "Northwest Territories", value: "NT" },
  { label: "Nova Scotia", value: "NS" },
  { label: "Nunavut", value: "NU" },
  { label: "Ontario", value: "ON" },
  { label: "Prince Edward Island", value: "PE" },
  { label: "Quebec", value: "QC" },
  { label: "Saskatchewan", value: "SK" },
  { label: "Yukon", value: "YT" },
];
const policyPages = computed(() => props.form.pages.filter((page) => page.scope === "policy"));
const policySpecialty = computed(() =>
  props.form.specialty_pages.filter((page) => page.scope === "policy"),
);
const locationPages = computed(() => props.form.pages.filter((page) => page.scope === "location"));
const locationSpecialty = computed(() =>
  props.form.specialty_pages.filter((page) => page.scope === "location"),
);

function updatePolicyAnswers(policy_answers: PolicyRewriteFormContract["policy_answers"]) {
  if (props.readonly) return;
  emit("update:modelValue", { ...props.modelValue, policy_answers });
}
function updatePolicySpecialty(policy_specialty_pages: string[]) {
  if (props.readonly) return;
  emit("update:modelValue", { ...props.modelValue, policy_specialty_pages });
}
function deepCloneRaw<T>(value: T): T {
  return JSON.parse(JSON.stringify(value)) as T;
}

function updateLocation(
  locationId: string,
  update: (location: PolicyRewriteFormContract["locations"][number]) => void,
) {
  if (props.readonly) return;
  const locations = props.modelValue.locations.map((location) => {
    if (location.location_id !== locationId) return location;
    const changed = deepCloneRaw(location);
    update(changed);
    return changed;
  });
  emit("update:modelValue", { ...props.modelValue, locations });
}
function updateLocationAnswers(
  locationId: string,
  answers: PolicyRewriteFormContract["locations"][number]["answers"],
) {
  updateLocation(locationId, (location) => {
    location.answers = answers;
  });
}
function updateLocationSpecialty(locationId: string, specialty_pages: string[]) {
  updateLocation(locationId, (location) => {
    location.specialty_pages = specialty_pages;
  });
}
function addLocation() {
  if (props.readonly) return;
  const location: PolicyRewriteFormContract["locations"][number] = {
    location_id: crypto.randomUUID(),
    address: {
      address1: null,
      address2: null,
      city: null,
      province: null,
      postal_code: null,
    },
    answers: {},
    specialty_pages: [],
  };
  emit("update:modelValue", {
    ...props.modelValue,
    locations: [...props.modelValue.locations, location],
  });
}
function removeLocation(locationId: string) {
  if (props.readonly) return;
  emit("update:modelValue", {
    ...props.modelValue,
    locations: props.modelValue.locations.filter(
      (location) => location.location_id !== locationId,
    ),
  });
}
function hasAccountAddress(): boolean {
  const addr = props.sourceContext.account.address;
  return Boolean(addr && Object.values(addr).some((v) => typeof v === "string" && v.trim() !== ""));
}

function copyAccountAddress(locationId: string) {
  if (props.readonly) return;
  const source = props.sourceContext.account.address;
  updateLocation(locationId, (location) => {
    location.address = {
      address1: source?.address1 ?? null,
      address2: source?.address2 ?? null,
      city: source?.city ?? null,
      province: source?.province ?? null,
      postal_code: source?.postal_code ?? null,
    };
  });
}
function updateAddress(
  locationId: string,
  field: keyof PolicyRewriteFormContract["locations"][number]["address"],
  value: string | null,
) {
  if (props.readonly) return;
  updateLocation(locationId, (location) => {
    location.address[field] = value;
  });
}
</script>

<template>
  <div class="space-y-8">
    <section v-if="policyPages.length || policySpecialty.length" aria-labelledby="policy-form-title">
      <div class="mb-3">
        <h3 id="policy-form-title" class="text-lg font-semibold text-surface-900 m-0">
          Policy-wide information
        </h3>
        <p class="text-sm text-surface-500 m-0 mt-1">
          These answers apply to the entire policy.
        </p>
      </div>
      <CoverageRewriteFormPreview
        :pages="policyPages"
        :specialty="policySpecialty"
        :model-value="modelValue.policy_answers"
        :locked-answers="modelValue.policy_locked_answers ?? {}"
        :specialty-page-ids="modelValue.policy_specialty_pages"
        :context="sourceContext"
        :readonly="readonly"
        mode="policy"
        @update:model-value="updatePolicyAnswers"
        @update:specialty-page-ids="updatePolicySpecialty"
      />
    </section>

    <section aria-labelledby="locations-title">
      <div class="flex flex-wrap items-end justify-between gap-3 mb-4">
        <div>
          <h3 id="locations-title" class="text-lg font-semibold text-surface-900 m-0">
            Locations
          </h3>
          <p class="text-sm text-surface-500 m-0 mt-1">
            Each address is a separate building location. Location details and coverage stay with
            that address.
          </p>
        </div>
        <Button
          v-if="!readonly"
          label="Add location"
          icon="pi pi-plus"
          size="small"
          @click="addLocation"
        />
      </div>

      <p v-if="!modelValue.locations.length" class="text-sm text-surface-500 m-0">
        No locations have been recorded. Add one when location information is available.
      </p>
      <div v-else class="space-y-6">
        <section
          v-for="(location, index) in modelValue.locations"
          :key="location.location_id"
          class="rounded-[2px] border border-surface-200 p-4 sm:p-5"
          :aria-labelledby="`location-title-${location.location_id}`"
        >
          <div class="flex flex-wrap items-center justify-between gap-2 mb-4">
            <h4
              :id="`location-title-${location.location_id}`"
              class="text-base font-semibold text-surface-900 m-0"
            >
              Location {{ index + 1 }}
            </h4>
            <div v-if="!readonly" class="flex items-center gap-2">
              <Button
                label="Copy account address"
                icon="pi pi-copy"
                text
                size="small"
                :disabled="!hasAccountAddress()"
                @click="copyAccountAddress(location.location_id)"
              />
              <Button
                label="Remove"
                icon="pi pi-trash"
                text
                severity="danger"
                size="small"
                @click="removeLocation(location.location_id)"
              />
            </div>
          </div>

          <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div class="flex flex-col gap-1 sm:col-span-2">
              <label
                :for="`location-address1-${location.location_id}`"
                class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >Street address</label
              >
              <InputText
                :id="`location-address1-${location.location_id}`"
                :model-value="location.address.address1"
                :readonly="readonly"
                class="w-full"
                @update:model-value="
                  updateAddress(location.location_id, 'address1', $event ?? null)
                "
              />
            </div>
            <div class="flex flex-col gap-1 sm:col-span-2">
              <label
                :for="`location-address2-${location.location_id}`"
                class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >Unit or additional address</label
              >
              <InputText
                :id="`location-address2-${location.location_id}`"
                :model-value="location.address.address2"
                :readonly="readonly"
                class="w-full"
                @update:model-value="
                  updateAddress(location.location_id, 'address2', $event ?? null)
                "
              />
            </div>
            <div class="flex flex-col gap-1">
              <label
                :for="`location-city-${location.location_id}`"
                class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >City</label
              >
              <InputText
                :id="`location-city-${location.location_id}`"
                :model-value="location.address.city"
                :readonly="readonly"
                class="w-full"
                @update:model-value="updateAddress(location.location_id, 'city', $event ?? null)"
              />
            </div>
            <div class="flex flex-col gap-1">
              <label
                :for="`location-province-${location.location_id}`"
                class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >Province or territory</label
              >
              <Select
                :input-id="`location-province-${location.location_id}`"
                :model-value="location.address.province"
                :options="provinces"
                option-label="label"
                option-value="value"
                show-clear
                class="w-full"
                :disabled="readonly"
                @update:model-value="
                  updateAddress(location.location_id, 'province', $event ?? null)
                "
              />
            </div>
            <div class="flex flex-col gap-1">
              <label
                :for="`location-postal-${location.location_id}`"
                class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >Postal code</label
              >
              <InputText
                :id="`location-postal-${location.location_id}`"
                :model-value="location.address.postal_code"
                :readonly="readonly"
                class="w-full"
                @update:model-value="
                  updateAddress(location.location_id, 'postal_code', $event ?? null)
                "
              />
            </div>
          </div>

          <div v-if="locationPages.length || locationSpecialty.length" class="mt-6">
            <h5 class="text-sm font-semibold text-surface-700 m-0 mb-2">
              Building and location coverages
            </h5>
            <CoverageRewriteFormPreview
              :pages="locationPages"
              :specialty="locationSpecialty"
              :model-value="location.answers"
              :locked-answers="location.locked_answers ?? {}"
              :specialty-page-ids="location.specialty_pages"
              :context="sourceContext"
              :readonly="readonly"
              mode="policy"
              @update:model-value="updateLocationAnswers(location.location_id, $event)"
              @update:specialty-page-ids="
                updateLocationSpecialty(location.location_id, $event)
              "
            />
          </div>
        </section>
      </div>
    </section>
  </div>
</template>
