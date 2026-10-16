<template>
  <div class="space-y-4 p-3 sm:space-y-5 sm:p-4 md:p-5">
    <div>
      <h2 class="text-2xl font-bold text-surface-900 m-0">Legacy Coverage Sections (Reference)</h2>
      <p class="text-sm text-surface-500 m-0 mt-0.5">
        Original hardcoded coverage layouts, kept for visual reference only. Not wired to any policy
        or record — nothing here is saved.
      </p>
    </div>

    <div
      class="flex items-center gap-2 rounded-lg border border-surface-200 bg-surface-50 px-4 py-2.5"
    >
      <i class="pi pi-info-circle text-surface-400" />
      <p class="text-sm text-surface-500 m-0">
        Live coverage editing now happens on the schema-driven
        <RouterLink
          class="text-primary hover:underline"
          :to="{ name: 'commercial-coverage-v2-new' }"
          >Commercial Coverage (v2)</RouterLink
        >
        page. This page only renders the original hardcoded section components for comparison.
      </p>
    </div>

    <Tabs v-model:value="activeTab" scrollable>
      <TabList>
        <Tab value="property">Property</Tab>
        <Tab value="liability">Liability</Tab>
        <Tab value="auto">Automobile</Tab>
        <Tab value="multi_peril">Multi-Peril</Tab>
        <Tab value="business_interruption">Business Interruption</Tab>
        <Tab value="equipment_breakdown">Equipment Breakdown</Tab>
        <Tab value="crime">Crime</Tab>
        <Tab value="cyber">Cyber</Tab>
        <Tab value="legal">Legal</Tab>
        <Tab value="custom">Additional / Custom</Tab>
      </TabList>
      <TabPanels>
        <TabPanel value="property">
          <div class="flex flex-col gap-4 pt-2">
            <PropertyLocationCard
              v-for="(_loc, idx) in locations"
              :key="idx"
              v-model="locations[idx]"
              :index="idx"
              @remove="removeLocation(idx)"
            />
            <Button label="Add Location" icon="pi pi-plus" outlined @click="addLocation" />
          </div>
        </TabPanel>
        <TabPanel value="liability">
          <div class="pt-2">
            <LiabilityCoverageSection v-model="data.liability" />
          </div>
        </TabPanel>
        <TabPanel value="auto">
          <div class="pt-2">
            <AutomobileLiabilitySection v-model="data.automobile_liability" />
          </div>
        </TabPanel>
        <TabPanel value="multi_peril">
          <div class="pt-2">
            <MultiPerilSection v-model="data.multi_peril" />
          </div>
        </TabPanel>
        <TabPanel value="business_interruption">
          <div class="pt-2">
            <BusinessInterruptionSection v-model="data.business_interruption" />
          </div>
        </TabPanel>
        <TabPanel value="equipment_breakdown">
          <div class="pt-2">
            <EquipmentBreakdownSection v-model="data.equipment_breakdown" />
          </div>
        </TabPanel>
        <TabPanel value="crime">
          <div class="pt-2">
            <CrimeSection v-model="data.crime" />
          </div>
        </TabPanel>
        <TabPanel value="cyber">
          <div class="pt-2">
            <CyberSection v-model="data.cyber" />
          </div>
        </TabPanel>
        <TabPanel value="legal">
          <div class="pt-2">
            <LegalSection v-model="data.legal" />
          </div>
        </TabPanel>
        <TabPanel value="custom">
          <div class="pt-2">
            <CustomCoveragesSection v-model="data.custom" />
          </div>
        </TabPanel>
      </TabPanels>
    </Tabs>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref } from "vue";
import Tabs from "primevue/tabs";
import TabList from "primevue/tablist";
import Tab from "primevue/tab";
import TabPanels from "primevue/tabpanels";
import TabPanel from "primevue/tabpanel";
import Button from "primevue/button";
import PropertyLocationCard from "../components/PropertyLocationCard.vue";
import LiabilityCoverageSection from "../components/LiabilityCoverageSection.vue";
import AutomobileLiabilitySection from "../components/AutomobileLiabilitySection.vue";
import MultiPerilSection from "../components/MultiPerilSection.vue";
import BusinessInterruptionSection from "../components/BusinessInterruptionSection.vue";
import EquipmentBreakdownSection from "../components/EquipmentBreakdownSection.vue";
import CrimeSection from "../components/CrimeSection.vue";
import CyberSection from "../components/CyberSection.vue";
import LegalSection from "../components/LegalSection.vue";
import CustomCoveragesSection from "../components/CustomCoveragesSection.vue";

const activeTab = ref("property");

// Each section keeps its own in-memory object — nothing here is persisted.
const data = reactive<Record<string, Record<string, any>>>({
  liability: {},
  automobile_liability: {},
  multi_peril: {},
  business_interruption: {},
  equipment_breakdown: {},
  crime: {},
  cyber: {},
  legal: {},
  custom: {},
});

const locations = ref<Record<string, any>[]>([{}]);
function addLocation() {
  locations.value.push({});
}
function removeLocation(idx: number) {
  locations.value.splice(idx, 1);
}
</script>
