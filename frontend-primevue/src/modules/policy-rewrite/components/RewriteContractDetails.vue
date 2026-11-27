<script setup lang="ts">
import { ref, watch } from "vue";
import Tabs from "primevue/tabs";
import TabList from "primevue/tablist";
import Tab from "primevue/tab";
import TabPanels from "primevue/tabpanels";
import TabPanel from "primevue/tabpanel";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import type { RewriteContractSnapshot } from "@/services/policyRewriteApi";
import { formatDate } from "@/utils/formatters";
import {
  driverIdentity,
  driverName,
  driverDetails,
  driverAssignments,
} from "../services/driverPresentation";
import RewriteSnapshotFields from "./RewriteSnapshotFields.vue";
import RewriteAutoVehicleDetails from "./RewriteAutoVehicleDetails.vue";
import RewritePolicyInformationSnapshot from "./RewritePolicyInformationSnapshot.vue";

const props = defineProps<{ snapshot: RewriteContractSnapshot; initialTab?: string }>();
const activeTab = ref(props.initialTab ?? "policy-information");
watch(
  () => props.initialTab,
  (value) => {
    if (value) activeTab.value = value;
  },
);
const expandedDrivers = ref<Record<string, boolean>>({});
const expandedVehicles = ref<Record<string, boolean>>({});
watch(
  () => props.snapshot,
  () => {
    expandedDrivers.value = {};
    expandedVehicles.value = {};
  },
);
</script>

<template>
  <Tabs v-model:value="activeTab">
    <TabList>
      <Tab value="policy-information">Policy Information</Tab>
      <Tab value="drivers">Drivers ({{ snapshot.contract_data.drivers.length }})</Tab>
      <Tab value="vehicles"
        >Vehicles &amp; Coverages ({{ snapshot.contract_data.vehicles.length }})</Tab
      >
      <Tab v-if="$slots.changes" value="changes">Changes</Tab>
      <Tab v-if="$slots.financials" value="financials">Financials</Tab>
    </TabList>
    <TabPanels>
      <TabPanel value="policy-information" class="pt-4">
        <RewritePolicyInformationSnapshot :snapshot="snapshot" />
      </TabPanel>
      <TabPanel value="drivers" class="pt-4">
        <DataTable
          :value="snapshot.contract_data.drivers"
          v-model:expanded-rows="expandedDrivers"
          data-key="member_id"
          size="small"
        >
          <template #empty
            ><span class="text-sm text-surface-500">No drivers recorded.</span></template
          >
          <Column expander style="width: 40px" />
          <Column header="Name"
            ><template #body="{ data }"
              ><span class="text-sm font-semibold text-surface-900">{{
                driverName(data)
              }}</span></template
            ></Column
          >
          <Column header="DOB"
            ><template #body="{ data }"
              ><span class="text-sm tabular-nums text-surface-700">{{
                driverIdentity(data).date_of_birth
                  ? formatDate(driverIdentity(data).date_of_birth)
                  : "-"
              }}</span></template
            ></Column
          >
          <Column header="Licence"
            ><template #body="{ data }"
              ><span class="text-sm text-surface-700">{{
                [data.licence_class, data.licence_province].filter(Boolean).join(" · ") || "-"
              }}</span></template
            ></Column
          >
          <Column header="Licence #"
            ><template #body="{ data }"
              ><span class="text-sm tabular-nums text-surface-700">{{
                data.licence_number || "-"
              }}</span></template
            ></Column
          >
          <Column header="Role"
            ><template #body="{ data }"
              ><span class="text-sm text-surface-700">{{ data.role || "-" }}</span></template
            ></Column
          >
          <template #expansion="{ data: driver }">
            <div class="contract-columns bg-surface-50 p-4">
              <section class="min-w-0 space-y-4">
                <h4 class="m-0 text-base font-semibold text-surface-900">
                  {{ driverName(driver) }}
                </h4>
                <section
                  v-for="group in driverDetails(driver, snapshot.start_date)"
                  :key="group.title"
                  :aria-label="group.title"
                >
                  <h5 class="m-0 mb-2 text-sm font-semibold text-surface-700">{{ group.title }}</h5>
                  <div class="white-panel">
                    <RewriteSnapshotFields :value="group.value" compact missing-value="-" />
                  </div>
                </section>
                <section aria-label="Vehicle assignments">
                  <h5 class="m-0 mb-2 text-sm font-semibold text-surface-700">
                    Vehicle assignments
                  </h5>
                  <div class="white-panel">
                    <RewriteSnapshotFields
                      v-for="(assignment, index) in driverAssignments(
                        driver,
                        snapshot.contract_data.vehicles,
                      )"
                      :key="index"
                      :value="assignment"
                      compact
                      missing-value="-"
                    />
                    <p
                      v-if="!driverAssignments(driver, snapshot.contract_data.vehicles).length"
                      class="m-0 p-3 text-sm text-surface-700"
                    >
                      -
                    </p>
                  </div>
                </section>
              </section>
              <section class="min-w-0 space-y-4" aria-label="Saved driving history">
                <div
                  v-for="field in ['convictions', 'claims', 'suspensions', 'lapses'] as const"
                  :key="field"
                  class="white-panel p-3"
                >
                  <RewriteSnapshotFields
                    :value="{ [field]: driver[field] }"
                    compact
                    missing-value="-"
                  />
                </div>
              </section>
            </div>
          </template>
        </DataTable>
      </TabPanel>
      <TabPanel value="vehicles" class="pt-4">
        <DataTable
          :value="snapshot.contract_data.vehicles"
          v-model:expanded-rows="expandedVehicles"
          data-key="vehicle_key"
          size="small"
        >
          <template #empty
            ><span class="text-sm text-surface-500">No vehicles recorded.</span></template
          >
          <Column expander style="width: 40px" />
          <Column header="Vehicle"
            ><template #body="{ data }"
              ><span class="text-sm font-semibold tabular-nums text-surface-900">{{
                [data.year, data.make, data.model].filter(Boolean).join(" ")
              }}</span></template
            ></Column
          >
          <Column header="VIN"
            ><template #body="{ data }"
              ><span class="text-sm tabular-nums text-surface-700">{{
                data.vin || "-"
              }}</span></template
            ></Column
          >
          <Column header="Use"
            ><template #body="{ data }"
              ><span class="text-sm text-surface-700">{{ data.use_code || "-" }}</span></template
            ></Column
          >
          <Column header="Ownership"
            ><template #body="{ data }"
              ><span class="text-sm text-surface-700">{{ data.ownership || "-" }}</span></template
            ></Column
          >
          <template #expansion="{ data }"><RewriteAutoVehicleDetails :vehicle="data" /></template>
        </DataTable>
      </TabPanel>
      <TabPanel v-if="$slots.changes" value="changes" class="pt-4"
        ><slot name="changes"
      /></TabPanel>
      <TabPanel v-if="$slots.financials" value="financials" class="pt-4"
        ><slot name="financials"
      /></TabPanel>
    </TabPanels>
  </Tabs>
</template>

<style scoped>
.white-panel {
  border: 1px solid var(--p-content-border-color);
  border-radius: 2px;
  background: var(--p-content-background);
}
.contract-columns {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 1.5rem;
}
@media (min-width: 1280px) {
  .contract-columns {
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  }
}
</style>
