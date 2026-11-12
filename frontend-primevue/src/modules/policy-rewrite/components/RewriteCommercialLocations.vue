<script setup lang="ts">
import { computed, useId } from "vue";
import Button from "primevue/button";
import Select from "primevue/select";
import { useConfirm } from "primevue/useconfirm";
import {
  defaultCommercialLocation,
  type RewriteCommercialContract,
  type RewriteCommercialLocation,
} from "@/services/policyRewriteApi";
import RewriteCommercialLocationInformation from "./RewriteCommercialLocationInformation.vue";
import RewriteCommercialLocationCoverages from "./RewriteCommercialLocationCoverages.vue";

const props = withDefaults(
  defineProps<{
    modelValue: RewriteCommercialContract;
    mode?: "information" | "coverage" | "both";
    readonly?: boolean;
  }>(),
  { mode: "both" },
);
const emit = defineEmits<{ "update:modelValue": [value: RewriteCommercialContract] }>();
const selection = defineModel<string | null>("selection", { default: null });
const id = useId();
const confirm = useConfirm();
const locations = computed(() => props.modelValue.locations ?? []);
const selected = computed(
  () =>
    locations.value.find((location) => location.location_id === selection.value) ??
    locations.value[0],
);
const choices = computed(() =>
  locations.value.map((location, index) => ({
    value: location.location_id,
    label: `Location ${index + 1}${location.address.address1 ? ` - ${location.address.address1}` : ""}`,
  })),
);

function updateLocation(value: RewriteCommercialLocation) {
  if (props.readonly) return;
  emit("update:modelValue", {
    ...props.modelValue,
    locations: locations.value.map((location) =>
      location.location_id === value.location_id ? value : location,
    ),
  });
}
function add() {
  if (props.readonly) return;
  const location = defaultCommercialLocation();
  emit("update:modelValue", { ...props.modelValue, locations: [...locations.value, location] });
  selection.value = location.location_id;
}
function remove() {
  if (props.readonly || !selected.value) return;
  const locationId = selected.value.location_id;
  confirm.require({
    header: "Remove location?",
    message:
      "This removes the selected location and all of its recorded information and coverage from this draft.",
    icon: "pi pi-exclamation-triangle",
    acceptLabel: "Remove location",
    rejectLabel: "Keep location",
    acceptProps: { severity: "danger" },
    accept: () => {
      if (props.readonly) return;
      const index = locations.value.findIndex((location) => location.location_id === locationId);
      const remaining = locations.value.filter((location) => location.location_id !== locationId);
      emit("update:modelValue", { ...props.modelValue, locations: remaining });
      selection.value =
        (remaining[index] ?? remaining[index - 1] ?? remaining[0])?.location_id ?? null;
    },
  });
}
</script>

<template>
  <section class="space-y-4" aria-label="Commercial locations">
    <div class="flex flex-wrap items-end justify-between gap-3">
      <div v-if="locations.length" class="flex min-w-0 flex-col gap-1">
        <label :for="id" class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
          >Location</label
        >
        <Select
          :input-id="id"
          aria-label="Location"
          :model-value="selected?.location_id"
          :options="choices"
          option-label="label"
          option-value="value"
          class="w-full sm:min-w-72"
          @update:model-value="selection = $event"
        />
      </div>
      <div v-if="!readonly" class="flex flex-wrap gap-2">
        <Button label="Add location" icon="pi pi-plus" size="small" @click="add" />
        <Button
          v-if="selected"
          label="Remove location"
          icon="pi pi-trash"
          severity="danger"
          text
          size="small"
          @click="remove"
        />
      </div>
    </div>
    <p v-if="!selected" class="m-0 text-sm text-surface-500">
      No locations have been recorded. Each building's information and coverage are saved
      separately.
    </p>
    <template v-else>
      <template v-for="location in [selected]" :key="location.location_id">
        <template v-if="mode !== 'coverage'">
          <h3 v-if="mode === 'both'" class="m-0 text-sm font-semibold text-surface-900">
            Location Information
          </h3>
          <RewriteCommercialLocationInformation
            :model-value="location"
            :readonly="readonly"
            @update:model-value="updateLocation"
          />
        </template>
        <template v-if="mode !== 'information'">
          <h3 v-if="mode === 'both'" class="m-0 text-sm font-semibold text-surface-900">
            Location Coverage
          </h3>
          <RewriteCommercialLocationCoverages
            :model-value="location.coverages"
            :readonly="readonly"
            @update:model-value="updateLocation({ ...location, coverages: $event })"
          />
        </template>
      </template>
    </template>
  </section>
</template>
