<template>
  <div v-if="loading" class="flex justify-center py-20">
    <ProgressSpinner />
  </div>

  <div v-else-if="!policy" class="text-center py-20 text-surface-400">
    <i class="pi pi-exclamation-circle text-4xl mb-3 block" />
    <p class="text-sm m-0">Policy not found.</p>
    <Button label="Back" size="small" severity="secondary" class="mt-4" @click="router.back()" />
  </div>

  <div v-else>
    <!-- Header -->
    <div class="flex items-start justify-between mb-6">
      <div class="flex items-center gap-3">
        <Button
          icon="pi pi-arrow-left"
          text
          rounded
          severity="secondary"
          size="small"
          @click="router.push(`/auto-policies/${policy.id}`)"
        />
        <div>
          <h2 class="text-2xl font-bold text-surface-900 m-0">Make a Change</h2>
          <p class="text-sm text-surface-500 m-0 mt-0.5">
            {{ policy.policy_number }} — {{ policy.insured_name }}
          </p>
        </div>
      </div>
    </div>

    <!-- Effective date + notes bar -->
    <Card class="mb-6">
      <template #content>
        <div class="flex flex-wrap items-end gap-4">
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Effective Date *</label>
            <DatePicker
              v-model="effectiveDate"
              date-format="yy-mm-dd"
              placeholder="YYYY-MM-DD"
              style="width: 180px"
            />
          </div>
          <div class="flex flex-col gap-1 flex-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Change Notes</label>
            <InputText v-model="notes" placeholder="Describe the change…" fluid />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Requested By</label>
            <InputText v-model="requestedBy" placeholder="Broker name" style="width: 180px" />
          </div>
        </div>
      </template>
    </Card>

    <!-- Tabs: Vehicles / Drivers / Coverages -->
    <Tabs v-model:value="activeTab">
      <TabList>
        <Tab value="vehicles">
          <i class="pi pi-car mr-2" />Vehicles
          <span class="ml-1 text-xs text-surface-400">({{ vehicles.length }})</span>
        </Tab>
        <Tab value="drivers">
          <i class="pi pi-user mr-2" />Drivers
          <span class="ml-1 text-xs text-surface-400">({{ drivers.length }})</span>
        </Tab>
        <Tab value="coverages">
          <i class="pi pi-shield mr-2" />Coverages
        </Tab>
      </TabList>

      <TabPanels>
        <!-- Vehicles -->
        <TabPanel value="vehicles" class="pt-4">
          <div class="space-y-4">
            <VehicleCard
              v-for="(v, i) in vehicles"
              :key="v.vehicle_uuid ?? i"
              :model-value="v"
              :index="i"
              @update:model-value="vehicles[i] = $event"
              @remove="removeVehicle(i)"
            />
            <Button
              icon="pi pi-plus"
              label="Add Vehicle"
              severity="secondary"
              outlined
              size="small"
              @click="addVehicle"
            />
          </div>
        </TabPanel>

        <!-- Drivers -->
        <TabPanel value="drivers" class="pt-4">
          <div class="space-y-4">
            <DriverCard
              v-for="(d, i) in drivers"
              :key="d.id ?? i"
              :model-value="d"
              :index="i"
              :vehicles="vehicles"
              @update:model-value="drivers[i] = $event"
              @remove="removeDriver(i)"
            />
            <Button
              icon="pi pi-plus"
              label="Add Driver"
              severity="secondary"
              outlined
              size="small"
              @click="addDriver"
            />
          </div>
        </TabPanel>

        <!-- Coverages -->
        <TabPanel value="coverages" class="pt-4">
          <div v-if="vehicles.length === 0" class="text-center py-10 text-surface-400 text-sm">
            No vehicles on this policy.
          </div>
          <div v-else class="space-y-8">
            <VehicleCoverageGrid
              v-for="(v, i) in vehicles"
              :key="v.vehicle_uuid ?? i"
              :model-value="v.coverages"
              :vehicle="v"
              :vehicle-idx="i"
              @update:model-value="vehicles[i] = { ...vehicles[i], coverages: $event }"
              @update:vehicle="vehicles[i] = $event"
            />
          </div>
        </TabPanel>
      </TabPanels>
    </Tabs>

    <!-- Optional premium impact -->
    <Card class="mt-4">
      <template #title>
        <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">
          Premium Impact
          <span class="text-xs text-surface-400 font-normal ml-2 normal-case">optional — fill now or update later</span>
        </span>
      </template>
      <template #content>
        <div class="flex flex-wrap items-end gap-4">
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Type</label>
            <Select
              v-model="premiumType"
              :options="[...PREMIUM_TYPES]"
              option-label="label"
              option-value="value"
              placeholder="Select type…"
              style="width: 180px"
            />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Amount (+/-)</label>
            <InputNumber
              v-model="premiumChange"
              mode="currency"
              currency="CAD"
              locale="en-CA"
              :min-fraction-digits="2"
              placeholder="0.00"
              style="width: 160px"
            />
          </div>
          <div class="flex flex-col gap-1 flex-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Premium Notes</label>
            <InputText v-model="premiumNotes" placeholder="e.g. added Civic, Pembridge conf. #8821" fluid />
          </div>
        </div>
      </template>
    </Card>

    <!-- Commit footer -->
    <div class="flex items-center justify-between gap-3 pt-4 mt-4 border-t border-surface-200">
      <Button
        label="Cancel"
        severity="secondary"
        outlined
        size="small"
        :disabled="committing"
        @click="router.push(`/auto-policies/${policy.id}`)"
      />
      <Button
        label="Commit Change"
        icon="pi pi-check"
        icon-pos="right"
        size="small"
        :loading="committing"
        @click="commit"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import Button from "primevue/button";
import Card from "primevue/card";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import Select from "primevue/select";
import DatePicker from "primevue/datepicker";
import ProgressSpinner from "primevue/progressspinner";
import Tabs from "primevue/tabs";
import TabList from "primevue/tablist";
import Tab from "primevue/tab";
import TabPanels from "primevue/tabpanels";
import TabPanel from "primevue/tabpanel";
import VehicleCard from "../components/VehicleCard.vue";
import DriverCard from "../components/DriverCard.vue";
import VehicleCoverageGrid from "../components/VehicleCoverageGrid.vue";
import {
  autoApi,
  newVehicle,
  newDriver,
  defaultCoverages,
  PREMIUM_TYPES,
  type AutoPolicy,
  type AutoVehicle,
  type AutoDriver,
} from "@/services/autoApi";

const route = useRoute();
const router = useRouter();
const toast = useToast();

const policyId = Number(route.params.id);

const policy = ref<AutoPolicy | null>(null);
const loading = ref(true);
const committing = ref(false);
const activeTab = ref("vehicles");

const effectiveDate = ref<Date | null>(null);
const notes = ref("");
const requestedBy = ref("");
const premiumChange = ref<number | null>(null);
const premiumType = ref<string | null>(null);
const premiumNotes = ref("");

const vehicles = ref<AutoVehicle[]>([]);
const drivers = ref<AutoDriver[]>([]);

function toIso(d: Date): string {
  return d.toISOString().slice(0, 10);
}

function addVehicle() {
  vehicles.value.push(newVehicle());
}

function removeVehicle(i: number) {
  vehicles.value.splice(i, 1);
}

function addDriver() {
  drivers.value.push(newDriver());
}

function removeDriver(i: number) {
  drivers.value.splice(i, 1);
}

async function commit() {
  if (!effectiveDate.value) {
    toast.add({ severity: "warn", summary: "Effective date is required", life: 3000 });
    return;
  }

  committing.value = true;
  try {
    const payload: Parameters<typeof autoApi.commitChange>[1] = {
      after_state: { vehicles: vehicles.value, drivers: drivers.value },
      effective_date: toIso(effectiveDate.value),
      generate_document: true,
    };
    if (notes.value) payload.notes = notes.value;
    if (requestedBy.value) payload.requested_by = requestedBy.value;
    if (premiumChange.value != null) {
      payload.premium_change = premiumChange.value;
      if (premiumType.value) payload.premium_type = premiumType.value;
      if (premiumNotes.value) payload.premium_notes = premiumNotes.value;
    }
    await autoApi.commitChange(policyId, payload);
    toast.add({ severity: "success", summary: "Change committed", life: 3000 });
    router.push(`/auto-policies/${policyId}`);
  } catch (err: unknown) {
    const msg = (err as { response?: { data?: { error?: string } } })?.response?.data?.error ?? "Failed to commit change.";
    toast.add({ severity: "error", summary: msg, life: 5000 });
  } finally {
    committing.value = false;
  }
}

onMounted(async () => {
  try {
    // Load current state snapshot
    const [p, snapshot] = await Promise.all([
      autoApi.getPolicy(policyId),
      autoApi.startChange(policyId),
    ]);
    policy.value = p;
    vehicles.value = snapshot.vehicles.map((v) => ({
      ...v,
      coverages: v.coverages?.length ? v.coverages : defaultCoverages(),
    }));
    drivers.value = snapshot.drivers;
  } catch {
    toast.add({ severity: "error", summary: "Failed to load policy", life: 3000 });
  } finally {
    loading.value = false;
  }
});
</script>
