<template>
  <div v-if="loading" class="flex justify-center py-20"><ProgressSpinner /></div>

  <div v-else-if="!policy" class="text-center py-20 text-surface-400">
    <i class="pi pi-exclamation-circle text-4xl mb-3 block" />
    <p class="text-sm m-0">Policy not found.</p>
    <Button label="Back" size="small" severity="secondary" class="mt-4" @click="router.back()" />
  </div>

  <div v-else>
    <!-- Header -->
    <div class="flex items-start justify-between mb-6">
      <div>
        <div class="flex items-center gap-3">
          <Button
            icon="pi pi-arrow-left"
            text
            rounded
            severity="secondary"
            size="small"
            @click="router.back()"
          />
          <div>
            <h2 class="text-2xl font-bold text-surface-900 m-0">Edit Assets</h2>
            <p class="text-sm text-surface-500 m-0 mt-0.5">
              {{ policy.policy_number }} · {{ policy.insured_name }}
            </p>
          </div>
        </div>
        <p class="text-sm text-surface-400 m-0 mt-2 ml-11">
          Changes here update the policy's vehicles and drivers directly —
          {{
            policy.policy_status === "quote"
              ? "no change log is created (issue the policy when ready)."
              : "no change log or transaction is created."
          }}
        </p>
      </div>
      <div class="flex items-center gap-2">
        <input
          ref="importFileInput"
          type="file"
          accept=".pdf"
          class="hidden"
          @change="onImportFileSelected"
        />
        <Button
          label="Import from PDF"
          icon="pi pi-upload"
          severity="secondary"
          outlined
          size="small"
          :loading="importing"
          @click="importFileInput?.click()"
        />
        <Button
          v-if="policy.policy_status === 'quote'"
          label="Issue Policy"
          icon="pi pi-check-circle"
          severity="secondary"
          outlined
          size="small"
          @click="router.push(`/auto-policies/${policyId}`)"
        />
        <Button label="Save" icon="pi pi-check" :loading="saving" @click="save" />
      </div>
    </div>

    <!-- Tabs -->
    <Tabs v-model:value="activeTab">
      <TabList>
        <Tab value="policy-information">Policy Information</Tab>
        <Tab value="drivers">
          Drivers
          <span class="ml-1 text-xs text-surface-400">({{ drivers.length }})</span>
        </Tab>
        <Tab value="vehicles">
          Vehicles
          <span class="ml-1 text-xs text-surface-400">({{ vehicles.length }})</span>
        </Tab>
        <Tab value="coverages">Coverages</Tab>
      </TabList>

      <TabPanels>
        <!-- Policy Information tab -->
        <TabPanel value="policy-information" class="pt-4">
          <PolicyInformationPanel
            ref="policyInfoPanelRef"
            :policy="mainPolicy"
            :account="account"
            :members="members"
            :line-of-business-id="mainPolicy?.line_of_business_id ?? null"
            @saved="mainPolicy = $event"
          />
        </TabPanel>

        <!-- Vehicles tab -->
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
          </div>
          <Button
            label="Add Vehicle"
            icon="pi pi-plus"
            severity="secondary"
            outlined
            size="small"
            class="mt-4"
            @click="addVehicle"
          />
        </TabPanel>

        <!-- Drivers tab -->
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
          </div>
          <Button
            label="Add Driver"
            icon="pi pi-plus"
            severity="secondary"
            outlined
            size="small"
            class="mt-4"
            @click="openAddDriverFinder"
          />
        </TabPanel>

        <!-- Coverages tab -->
        <TabPanel value="coverages" class="pt-4">
          <div v-if="vehicles.length === 0" class="text-center py-10 text-surface-400 text-sm">
            No vehicles on this policy. Add a vehicle first.
          </div>
          <div v-else class="space-y-4">
            <VehicleCoverageGrid
              v-for="(v, i) in vehicles"
              :key="v.vehicle_uuid ?? i"
              :vehicle="v"
              :vehicle-idx="i"
              :model-value="v.coverages"
              @update:model-value="vehicles[i] = { ...vehicles[i], coverages: $event }"
              @update:vehicle="vehicles[i] = $event"
            />
          </div>
        </TabPanel>
      </TabPanels>
    </Tabs>
  </div>

  <MemberFinderDialog
    v-model="showAddDriverFinder"
    title="Add driver"
    :allow-create="false"
    @select="onAddDriverMemberSelected"
  />
</template>

<script setup lang="ts">
import { ref, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import Button from "primevue/button";
import ProgressSpinner from "primevue/progressspinner";
import Tabs from "primevue/tabs";
import TabList from "primevue/tablist";
import Tab from "primevue/tab";
import TabPanels from "primevue/tabpanels";
import TabPanel from "primevue/tabpanel";
import VehicleCard from "../components/VehicleCard.vue";
import DriverCard from "../components/DriverCard.vue";
import VehicleCoverageGrid from "../components/VehicleCoverageGrid.vue";
import PolicyInformationPanel from "@/components/policies/PolicyInformationPanel.vue";
import MemberFinderDialog from "@/components/members/MemberFinderDialog.vue";
import { useAddDriverViaMemberFinder } from "../composables/useAddDriverViaMemberFinder";
import {
  autoApi,
  newVehicle,
  newDriver,
  normalizeCoverages,
  type AutoPolicy,
  type AutoVehicle,
  type AutoDriver,
} from "@/services/autoPolicyApi";
import { accountsApi, type Account, type AccountMember } from "@/services/accountsApi";
import { policiesApi, type Policy } from "@/services/policiesApi";
import { membersApi } from "@/services/membersApi";

const route = useRoute();
const router = useRouter();
const toast = useToast();

const policyId = Number(route.params.id);
const policy = ref<AutoPolicy | null>(null);
const mainPolicy = ref<Policy | null>(null);
const account = ref<Account | null>(null);
const members = ref<AccountMember[]>([]);
const loading = ref(true);
const saving = ref(false);
const activeTab = ref("policy-information");
const policyInfoPanelRef = ref<InstanceType<typeof PolicyInformationPanel> | null>(null);

const vehicles = ref<AutoVehicle[]>([]);
const drivers = ref<AutoDriver[]>([]);

function addVehicle() {
  vehicles.value.push(newVehicle());
}
function removeVehicle(i: number) {
  vehicles.value.splice(i, 1);
}
const {
  showFinder: showAddDriverFinder,
  openFinder: openAddDriverFinder,
  onMemberSelected: onAddDriverMemberSelected,
} = useAddDriverViaMemberFinder((d) => drivers.value.push(d));
function removeDriver(i: number) {
  drivers.value.splice(i, 1);
}

const importing = ref(false);
const importFileInput = ref<HTMLInputElement | null>(null);

function onImportFileSelected(event: Event) {
  const input = event.target as HTMLInputElement;
  const file = input.files?.[0];
  if (!file) return;
  void importFromPdf(file);
  if (importFileInput.value) importFileInput.value.value = "";
}

async function importFromPdf(file: File) {
  const customerCode = policy.value?.client_customer_code;
  if (!customerCode) {
    toast.add({ severity: "error", summary: "No client linked to this policy", life: 4000 });
    return;
  }
  importing.value = true;
  try {
    const preview = await accountsApi.importQuotePreview(customerCode, file, "auto");
    const mappedVehicles = (preview.mapped_vehicles ?? []) as Partial<AutoVehicle>[];
    const mappedDrivers = (preview.mapped_drivers ?? []) as Partial<AutoDriver>[];

    for (const mv of mappedVehicles) {
      const base = newVehicle();
      const coverages = base.coverages.map((dc) => {
        const found = mv.coverages?.find((c) => c.coverage_code === dc.coverage_code);
        return found ? { ...dc, ...found } : dc;
      });
      vehicles.value.push({ ...base, ...mv, vehicle_uuid: crypto.randomUUID(), coverages });
    }
    for (const md of mappedDrivers) {
      drivers.value.push({ ...newDriver(), ...md });
    }

    toast.add({
      severity: "success",
      summary: "Imported from PDF",
      detail: `${mappedVehicles.length} vehicle(s), ${mappedDrivers.length} driver(s) added — review and Save.`,
      life: 5000,
    });
  } catch (err: unknown) {
    const resp = (err as { response?: { data?: { error?: string; message?: string } } })?.response
      ?.data;
    toast.add({
      severity: "error",
      summary: "Import failed",
      detail: resp?.error ?? resp?.message ?? "Unable to import PDF.",
      life: 5000,
    });
  } finally {
    importing.value = false;
  }
}

async function save() {
  saving.value = true;
  try {
    // Named insureds / policy info live on a separate save button — persist them too
    await policyInfoPanelRef.value?.save();
    const updated = await autoApi.updateAssets(policyId, vehicles.value, drivers.value);
    policy.value = updated;
    vehicles.value =
      updated.vehicles?.map((v) => ({
        ...v,
        coverages: normalizeCoverages(v.coverages, v.ownership),
      })) ?? [];
    drivers.value = updated.drivers ?? [];
    toast.add({ severity: "success", summary: "Assets saved", life: 3000 });
    router.push(`/auto-policies/${policyId}`);
  } catch (err: unknown) {
    const msg =
      (err as { response?: { data?: { error?: string } } })?.response?.data?.error ??
      "Failed to save.";
    toast.add({ severity: "error", summary: msg, life: 5000 });
  } finally {
    saving.value = false;
  }
}

onMounted(async () => {
  try {
    const p = await autoApi.getPolicy(policyId);
    policy.value = p;
    vehicles.value =
      p.vehicles?.map((v) => ({
        ...v,
        coverages: normalizeCoverages(v.coverages, v.ownership),
      })) ?? [];
    drivers.value = p.drivers ?? [];
  } catch {
    toast.add({ severity: "error", summary: "Policy not found", life: 3000 });
  } finally {
    loading.value = false;
  }

  if (policy.value?.linked_policy_id) {
    try {
      mainPolicy.value = await policiesApi.get(policy.value.linked_policy_id);
    } catch {
      /* non-fatal */
    }
  }
  if (policy.value?.client_customer_code) {
    try {
      account.value = await accountsApi.get(policy.value.client_customer_code);
    } catch {
      /* non-fatal */
    }
    try {
      members.value = await membersApi.listForAccount(policy.value.client_customer_code);
    } catch {
      /* non-fatal */
    }
  }
});
</script>
