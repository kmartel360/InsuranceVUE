<script setup lang="ts">
import Button from "primevue/button";
import Message from "primevue/message";
import Tabs from "primevue/tabs";
import Tab from "primevue/tab";
import TabList from "primevue/tablist";
import TabPanels from "primevue/tabpanels";
import TabPanel from "primevue/tabpanel";
import VehicleCard from "./VehicleCard.vue";
import DriverCard from "./DriverCard.vue";
import VehicleCoverageGrid from "./VehicleCoverageGrid.vue";
import type { AutoDriver, AutoVehicle } from "@/services/autoPolicyApi";
import type { AutoCoverageCatalogue } from "@/services/autoCoverageCatalogueApi";

withDefaults(
  defineProps<{
    activeTab: string;
    vehicles: AutoVehicle[];
    drivers: AutoDriver[];
    effectiveDate: string | null;
    catalogue?: AutoCoverageCatalogue | null;
    loadingCatalogue?: boolean;
    coverageReady?: boolean;
  }>(),
  { catalogue: null, loadingCatalogue: false, coverageReady: true },
);
const emit = defineEmits<{
  "update:activeTab": [value: string];
  "update:vehicles": [value: AutoVehicle[]];
  "update:drivers": [value: AutoDriver[]];
  "add-vehicle": [];
  "remove-vehicle": [index: number];
  "add-driver": [];
  "remove-driver": [index: number];
}>();
</script>

<template>
  <Tabs :value="activeTab" @update:value="emit('update:activeTab', String($event))">
    <TabList>
      <Tab value="policy-information">Policy Information</Tab>
      <Tab value="drivers"
        >Drivers <span class="ml-1 text-xs text-surface-400">({{ drivers.length }})</span></Tab
      >
      <Tab value="vehicles"
        >Vehicles &amp; Coverages
        <span class="ml-1 text-xs text-surface-400">({{ vehicles.length }})</span></Tab
      >
    </TabList>
    <TabPanels>
      <TabPanel value="policy-information" class="pt-4"
        ><slot name="policy-information"
      /></TabPanel>
      <TabPanel value="drivers" class="pt-4">
        <div class="space-y-4">
          <DriverCard
            v-for="(driver, index) in drivers"
            :key="driver.id ?? index"
            :model-value="driver"
            :index="index"
            :vehicles="vehicles"
            :effective-date="effectiveDate"
            compact
            @update:model-value="
              emit(
                'update:drivers',
                drivers.map((row, position) => (position === index ? $event : row)),
              )
            "
            @remove="emit('remove-driver', index)"
          />
        </div>
        <Button
          label="Add Driver"
          icon="pi pi-plus"
          severity="secondary"
          outlined
          size="small"
          class="mt-4"
          @click="emit('add-driver')"
        />
      </TabPanel>
      <TabPanel value="vehicles" class="pt-4">
        <Message v-if="loadingCatalogue" severity="info" :closable="false" class="mb-4"
          >Loading coverage definitions...</Message
        >
        <p v-if="!vehicles.length" class="py-6 text-center text-sm text-surface-500">
          No vehicles on this policy. Add a vehicle first.
        </p>
        <div class="space-y-4">
          <VehicleCard
            v-for="(vehicle, index) in vehicles"
            :key="vehicle.vehicle_uuid ?? index"
            :model-value="vehicle"
            :index="index"
            :catalogue="catalogue"
            :show-substitute="false"
            compact
            @update:model-value="
              emit(
                'update:vehicles',
                vehicles.map((row, position) => (position === index ? $event : row)),
              )
            "
            @remove="emit('remove-vehicle', index)"
          >
            <template #coverages>
              <VehicleCoverageGrid
                v-if="coverageReady"
                :vehicle="vehicle"
                :vehicle-idx="index"
                :drivers="drivers"
                :model-value="vehicle.coverages"
                :catalogue="catalogue"
                embedded
                @update:model-value="
                  emit(
                    'update:vehicles',
                    vehicles.map((row, position) =>
                      position === index ? { ...row, coverages: $event } : row,
                    ),
                  )
                "
                @update:vehicle="
                  emit(
                    'update:vehicles',
                    vehicles.map((row, position) => (position === index ? $event : row)),
                  )
                "
              />
            </template>
          </VehicleCard>
        </div>
        <Button
          label="Add Vehicle"
          icon="pi pi-plus"
          severity="secondary"
          outlined
          size="small"
          class="mt-4"
          @click="emit('add-vehicle')"
        />
      </TabPanel>
    </TabPanels>
  </Tabs>
</template>
