<template>
  <Dialog
    v-model:visible="visible"
    header="Substitute Vehicle"
    :style="{ width: '940px' }"
    modal
    @hide="reset"
  >
    <!-- Info banner showing what's being replaced -->
    <div
      class="flex items-center gap-2 mb-4 px-3 py-2 bg-amber-50 border border-amber-200 rounded-lg"
    >
      <i class="pi pi-arrow-right-arrow-left text-amber-600 text-sm" />
      <span class="text-sm text-amber-700">
        Replacing <strong>{{ outLabel }}</strong> — enter the new vehicle details below. Coverages
        are pre-filled from the old vehicle; adjust on the Coverages tab as needed.
      </span>
    </div>

    <Tabs v-model:value="activeTab">
      <TabList>
        <Tab value="details"><i class="pi pi-car mr-2" />New Vehicle Details</Tab>
        <Tab value="coverages"><i class="pi pi-shield mr-2" />Coverages</Tab>
      </TabList>

      <TabPanels>
        <TabPanel value="details" class="pt-4">
          <VehicleCard
            :model-value="draft"
            :index="0"
            :show-remove="false"
            @update:model-value="draft = $event"
            @substitute="() => {}"
          />
        </TabPanel>

        <TabPanel value="coverages" class="pt-4">
          <VehicleCoverageGrid
            :model-value="draft.coverages"
            :vehicle="draft"
            :vehicle-idx="0"
            @update:model-value="draft = { ...draft, coverages: $event }"
            @update:vehicle="draft = $event"
          />
        </TabPanel>
      </TabPanels>
    </Tabs>

    <template #footer>
      <div class="flex items-center justify-between w-full">
        <Button label="Cancel" severity="secondary" text @click="visible = false" />
        <div class="flex gap-2">
          <Button
            v-if="activeTab === 'details'"
            label="Next: Coverages"
            icon="pi pi-arrow-right"
            icon-pos="right"
            :disabled="!canProceed"
            @click="activeTab = 'coverages'"
          />
          <template v-else>
            <Button
              label="Back"
              severity="secondary"
              icon="pi pi-arrow-left"
              @click="activeTab = 'details'"
            />
            <Button
              label="Confirm Substitution"
              icon="pi pi-check"
              :disabled="!canProceed"
              @click="confirm"
            />
          </template>
        </div>
      </div>
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, computed, watch } from "vue";
import Dialog from "primevue/dialog";
import Tabs from "primevue/tabs";
import TabList from "primevue/tablist";
import Tab from "primevue/tab";
import TabPanels from "primevue/tabpanels";
import TabPanel from "primevue/tabpanel";
import Button from "primevue/button";
import VehicleCard from "./VehicleCard.vue";
import VehicleCoverageGrid from "./VehicleCoverageGrid.vue";
import { newVehicle, normalizeCoverages, type AutoVehicle } from "@/services/autoPolicyApi";

const props = defineProps<{ modelValue: boolean; oldVehicle: AutoVehicle | null }>();
const emit = defineEmits<{
  "update:modelValue": [v: boolean];
  substitute: [newVehicle: AutoVehicle];
}>();

const visible = computed({
  get: () => props.modelValue,
  set: (v) => emit("update:modelValue", v),
});

const activeTab = ref("details");
const draft = ref<AutoVehicle>(newVehicle());

// When dialog opens, seed coverages + usage/commercial details from the old
// vehicle (fresh UUID = new vehicle identity; year/make/model/VIN/plate stay blank)
watch(
  () => props.modelValue,
  (open) => {
    if (open && props.oldVehicle) {
      const base = newVehicle();
      const old = props.oldVehicle;
      draft.value = {
        ...base,
        use_code: old.use_code ?? null,
        annual_km: old.annual_km ?? null,
        km_one_way: old.km_one_way ?? null,
        business_km: old.business_km ?? 0,
        is_commercial: old.is_commercial ?? false,
        use_class: old.use_class ?? null,
        pleasure_pct: old.pleasure_pct ?? null,
        business_pct: old.business_pct ?? null,
        normal_radius: old.normal_radius ?? null,
        max_radius: old.max_radius ?? null,
        gvw: old.gvw ?? null,
        coverages: normalizeCoverages(JSON.parse(JSON.stringify(old.coverages)), base.ownership), // deep clone
      };
      activeTab.value = "details";
    }
  },
);

const outLabel = computed(() => {
  const v = props.oldVehicle;
  if (!v) return "";
  return [v.year, v.make, v.model, v.trim].filter(Boolean).join(" ");
});

const canProceed = computed(() => !!draft.value.year && !!draft.value.make && !!draft.value.model);

function confirm() {
  emit("substitute", { ...draft.value });
  visible.value = false;
}

function reset() {
  activeTab.value = "details";
}
</script>
