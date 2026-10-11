<template>
  <div class="space-y-4 p-3 sm:space-y-5 sm:p-4 md:p-5">
    <PageLoadState :loading="loading" :error="loadError" :on-retry="loadData">
      <div class="space-y-5 pb-10">
        <div class="flex items-start justify-between gap-4">
          <div>
            <h2 class="text-2xl font-bold text-surface-900 m-0">Commercial Coverage (v2)</h2>
            <p class="text-sm text-surface-500 m-0 mt-0.5">
              Schema-driven commercial coverage workspace.
            </p>
          </div>
          <div v-if="!isNew" class="flex items-center gap-2">
            <Button
              v-if="coverage.commercial_application_id"
              label="Pull from Application"
              icon="pi pi-file-import"
              severity="secondary"
              outlined
              :loading="pulling"
              @click="pullFromApplication"
            />
            <Button
              label="Make a Change"
              icon="pi pi-history"
              severity="secondary"
              outlined
              @click="router.push(`/commercial-coverage-v2/${coverage.id}/change`)"
            />
            <Button label="Save" icon="pi pi-save" :loading="saving" @click="save" />
          </div>
        </div>

        <Card class="detail-card">
          <template #title
            ><span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
              >Business Profile</span
            ></template
          >
          <template #content>
            <BusinessProfileFields v-model="businessProfile" />

            <div v-if="isNew" class="mt-4">
              <Button
                label="Create Coverage Record"
                icon="pi pi-plus"
                :loading="saving"
                @click="createNew"
              />
            </div>
          </template>
        </Card>

        <Tabs v-if="!isNew" v-model:value="activeTab" scrollable>
          <TabList>
            <Tab value="business_information">Business Information</Tab>
            <Tab value="operations">Operations &amp; Revenue</Tab>
            <Tab value="insurance_history">Insurance History</Tab>
            <Tab value="other_exposures">Other Exposures</Tab>
            <Tab value="location_premises">Location &amp; Premises</Tab>
            <Tab value="property">Property</Tab>
            <Tab value="liability">Liability</Tab>
            <Tab value="auto">Automobile</Tab>
            <Tab value="multi_peril">Multi-Peril</Tab>
            <Tab value="business_interruption">Business Interruption</Tab>
            <Tab value="equipment_breakdown">Equipment Breakdown</Tab>
            <Tab value="crime">Crime</Tab>
            <Tab value="cyber">Cyber</Tab>
            <Tab value="legal">Legal</Tab>
            <Tab value="additional_parties">Additional Parties</Tab>
            <Tab value="declarations">Declarations</Tab>
            <Tab value="custom">Additional / Custom</Tab>
          </TabList>
          <TabPanels>
            <TabPanel value="business_information">
              <div class="pt-2">
                <DynamicStep
                  :step-config="{ id: 25 }"
                  v-model="coverage.business_information_data"
                  card-wrap
                />
              </div>
            </TabPanel>
            <TabPanel value="operations">
              <div class="pt-2">
                <DynamicStep :step-config="{ id: 26 }" v-model="coverage.operations_data" card-wrap />
              </div>
            </TabPanel>
            <TabPanel value="insurance_history">
              <div class="pt-2">
                <DynamicStep
                  :step-config="{ id: 27 }"
                  v-model="coverage.insurance_history_data"
                  card-wrap
                />
              </div>
            </TabPanel>
            <TabPanel value="other_exposures">
              <div class="pt-2">
                <DynamicStep :step-config="{ id: 28 }" v-model="coverage.other_exposures_data" card-wrap />
              </div>
            </TabPanel>
            <TabPanel value="location_premises">
              <div class="pt-2">
                <DynamicStep
                  :step-config="{ id: 29 }"
                  v-model="coverage.location_premises_data"
                  card-wrap
                />
              </div>
            </TabPanel>
            <TabPanel value="property">
              <div class="flex flex-col gap-4 pt-2">
                <PropertyLocationCard
                  v-for="(loc, idx) in coverage.locations"
                  :key="loc.id ?? `new-${idx}`"
                  v-model="coverage.locations![idx]"
                  :index="idx"
                  @remove="removeLocation(idx)"
                />
                <Button label="Add Location" icon="pi pi-plus" outlined @click="addLocation" />
              </div>
            </TabPanel>
            <TabPanel value="liability">
              <div class="pt-2">
                <LiabilityCoverageSection v-model="coverage.liability_data" />
              </div>
            </TabPanel>
            <TabPanel value="auto">
              <div class="pt-2">
                <AutomobileLiabilitySection v-model="coverage.automobile_liability_data" />
              </div>
            </TabPanel>
            <TabPanel value="multi_peril">
              <div class="pt-2">
                <MultiPerilSection v-model="coverage.multi_peril_data" />
              </div>
            </TabPanel>
            <TabPanel value="business_interruption">
              <div class="pt-2">
                <BusinessInterruptionSection v-model="coverage.business_interruption_data" />
              </div>
            </TabPanel>
            <TabPanel value="equipment_breakdown">
              <div class="pt-2">
                <EquipmentBreakdownSection v-model="coverage.equipment_breakdown_data" />
              </div>
            </TabPanel>
            <TabPanel value="crime">
              <div class="pt-2">
                <CrimeSection v-model="coverage.crime_data" />
              </div>
            </TabPanel>
            <TabPanel value="cyber">
              <div class="pt-2">
                <CyberSection v-model="coverage.cyber_data" />
              </div>
            </TabPanel>
            <TabPanel value="legal">
              <div class="pt-2">
                <LegalSection v-model="coverage.legal_data" />
              </div>
            </TabPanel>
            <TabPanel value="additional_parties">
              <div class="pt-2">
                <DynamicStep
                  :step-config="{ id: 30 }"
                  v-model="coverage.additional_parties_data"
                  card-wrap
                />
              </div>
            </TabPanel>
            <TabPanel value="declarations">
              <div class="pt-2">
                <DynamicStep :step-config="{ id: 31 }" v-model="coverage.declarations_data" card-wrap />
              </div>
            </TabPanel>
            <TabPanel value="custom">
              <div class="pt-2">
                <CustomCoveragesSection v-model="coverage.custom_coverages" />
              </div>
            </TabPanel>
          </TabPanels>
        </Tabs>
      </div>
    </PageLoadState>

    <Dialog
      v-model:visible="showMappingResult"
      header="Pull from Application — Summary"
      :style="{ width: '650px' }"
      modal
    >
      <div class="space-y-4">
        <div>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
            >Mapped ({{ mappingResult?.mapped.length ?? 0 }})</span
          >
          <ul class="mt-2 max-h-56 overflow-y-auto divide-y divide-surface-200">
            <li
              v-for="(entry, i) in mappingResult?.mapped ?? []"
              :key="`mapped-${i}`"
              class="py-1.5 flex items-center justify-between gap-3"
            >
              <span class="text-sm text-surface-700">{{ entry.section }} — {{ entry.field }}</span>
              <span class="text-sm font-semibold text-surface-900">{{ entry.value }}</span>
            </li>
          </ul>
        </div>
        <div>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
            >Left as Default ({{ mappingResult?.left_default.length ?? 0 }})</span
          >
          <ul class="mt-2 max-h-56 overflow-y-auto divide-y divide-surface-200">
            <li v-for="(entry, i) in mappingResult?.left_default ?? []" :key="`default-${i}`" class="py-1.5">
              <div class="text-sm text-surface-700">{{ entry.section }} — {{ entry.field }}</div>
              <div v-if="entry.note" class="text-xs text-surface-400">{{ entry.note }}</div>
            </li>
          </ul>
        </div>
      </div>
      <template #footer>
        <Button label="Done" @click="showMappingResult = false" />
      </template>
    </Dialog>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref, computed, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import Card from "primevue/card";
import Button from "primevue/button";
import Dialog from "primevue/dialog";
import Tabs from "primevue/tabs";
import TabList from "primevue/tablist";
import Tab from "primevue/tab";
import TabPanels from "primevue/tabpanels";
import TabPanel from "primevue/tabpanel";
import PageLoadState from "@/components/ui/PageLoadState.vue";
import DynamicStep from "@/components/wizard/DynamicStep.vue";
import BusinessProfileFields from "../components/BusinessProfileFields.vue";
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
import {
  commercialCoverageV2Api,
  type CommercialPolicyCoverageV2,
  type ApplicationMappingResult,
} from "@/services/commercialCoverageV2Api";

const route = useRoute();
const router = useRouter();
const toast = useToast();

const routeId = route.params.id as string | undefined;
const isNew = ref(routeId === undefined || routeId === "new");
const policyIdFromQuery = computed(() => {
  const q = route.query.policyId;
  return q ? Number(q) : null;
});

const loading = ref(!isNew.value || !!policyIdFromQuery.value);
const saving = ref(false);
const pulling = ref(false);
const loadError = ref<string | null>(null);
const activeTab = ref("business_information");
const showMappingResult = ref(false);
const mappingResult = ref<ApplicationMappingResult | null>(null);

function emptyCoverage(): CommercialPolicyCoverageV2 {
  return {
    id: 0,
    policy_id: null,
    client_customer_code: null,
    commercial_application_id: null,
    status: "draft",
    description_of_operations: null,
    construction_type: null,
    year_built: null,
    square_footage: null,
    number_of_employees: null,
    occupancy_type: null,
    sprinklered: false,
    liability_data: {},
    automobile_liability_data: {},
    multi_peril_data: {},
    business_interruption_data: {},
    equipment_breakdown_data: {},
    crime_data: {},
    cyber_data: {},
    legal_data: {},
    additional_coverages: {},
    custom_coverages: {},
    business_information_data: {},
    operations_data: {},
    insurance_history_data: {},
    other_exposures_data: {},
    location_premises_data: {},
    additional_parties_data: {},
    declarations_data: {},
    insurance_company_id: null,
    created_at: "",
    updated_at: "",
    locations: [],
  };
}

const coverage = reactive<CommercialPolicyCoverageV2>(emptyCoverage());

const businessProfile = computed({
  get: () => ({
    description_of_operations: coverage.description_of_operations,
    construction_type: coverage.construction_type,
    year_built: coverage.year_built,
    square_footage: coverage.square_footage,
    number_of_employees: coverage.number_of_employees,
    occupancy_type: coverage.occupancy_type,
    sprinklered: coverage.sprinklered,
  }),
  set: (v: Record<string, any>) => Object.assign(coverage, v),
});

async function loadData() {
  if (isNew.value) {
    if (policyIdFromQuery.value) {
      loading.value = true;
      loadError.value = null;
      try {
        const existing = await commercialCoverageV2Api.getCoverageByPolicy(policyIdFromQuery.value);
        if (existing) {
          router.replace({ name: "commercial-coverage-v2-detail", params: { id: existing.id } });
          return;
        }
        coverage.policy_id = policyIdFromQuery.value;
      } catch (e: any) {
        loadError.value = e?.response?.data?.message ?? "Failed to look up existing coverage record";
      } finally {
        loading.value = false;
      }
    } else {
      loading.value = false;
    }
    return;
  }
  loading.value = true;
  loadError.value = null;
  try {
    const data = await commercialCoverageV2Api.getCoverage(Number(routeId));
    Object.assign(coverage, data);
    if (!coverage.locations) coverage.locations = [];
  } catch (e: any) {
    loadError.value = e?.response?.data?.message ?? "Failed to load coverage record";
  } finally {
    loading.value = false;
  }
}

async function createNew() {
  saving.value = true;
  try {
    const created = await commercialCoverageV2Api.createCoverage({
      status: "draft",
      policy_id: coverage.policy_id ?? policyIdFromQuery.value,
      description_of_operations: coverage.description_of_operations,
      construction_type: coverage.construction_type,
      year_built: coverage.year_built,
      square_footage: coverage.square_footage,
      number_of_employees: coverage.number_of_employees,
      occupancy_type: coverage.occupancy_type,
      sprinklered: coverage.sprinklered,
    });
    Object.assign(coverage, created);
    coverage.locations = created.locations ?? [];
    isNew.value = false;
    router.replace({ name: "commercial-coverage-v2-detail", params: { id: created.id } });
    toast.add({ severity: "success", summary: "Created", detail: "Coverage record created", life: 3000 });
  } catch (e: any) {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: e?.response?.data?.message ?? "Failed to create coverage record",
      life: 4000,
    });
  } finally {
    saving.value = false;
  }
}

async function save() {
  saving.value = true;
  try {
    const updated = await commercialCoverageV2Api.updateCoverage(coverage.id, {
      description_of_operations: coverage.description_of_operations,
      construction_type: coverage.construction_type,
      year_built: coverage.year_built,
      square_footage: coverage.square_footage,
      number_of_employees: coverage.number_of_employees,
      occupancy_type: coverage.occupancy_type,
      sprinklered: coverage.sprinklered,
      liability_data: coverage.liability_data,
      automobile_liability_data: coverage.automobile_liability_data,
      multi_peril_data: coverage.multi_peril_data,
      business_interruption_data: coverage.business_interruption_data,
      equipment_breakdown_data: coverage.equipment_breakdown_data,
      crime_data: coverage.crime_data,
      cyber_data: coverage.cyber_data,
      legal_data: coverage.legal_data,
      custom_coverages: coverage.custom_coverages,
      business_information_data: coverage.business_information_data,
      operations_data: coverage.operations_data,
      insurance_history_data: coverage.insurance_history_data,
      other_exposures_data: coverage.other_exposures_data,
      location_premises_data: coverage.location_premises_data,
      additional_parties_data: coverage.additional_parties_data,
      declarations_data: coverage.declarations_data,
    });
    Object.assign(coverage, updated);
    toast.add({ severity: "success", summary: "Saved", detail: "Coverage record updated", life: 3000 });
  } catch (e: any) {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: e?.response?.data?.message ?? "Failed to save coverage record",
      life: 4000,
    });
  } finally {
    saving.value = false;
  }
}

async function addLocation() {
  try {
    const created = await commercialCoverageV2Api.addLocation(coverage.id, {
      order_position: coverage.locations?.length ?? 0,
    });
    coverage.locations = [...(coverage.locations ?? []), created];
  } catch (e: any) {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: e?.response?.data?.message ?? "Failed to add location",
      life: 4000,
    });
  }
}

async function removeLocation(idx: number) {
  const loc = coverage.locations?.[idx];
  if (!loc) return;
  try {
    if (loc.id) await commercialCoverageV2Api.deleteLocation(coverage.id, loc.id);
    coverage.locations = (coverage.locations ?? []).filter((_, i) => i !== idx);
  } catch (e: any) {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: e?.response?.data?.message ?? "Failed to remove location",
      life: 4000,
    });
  }
}

async function pullFromApplication() {
  if (!coverage.commercial_application_id) return;
  pulling.value = true;
  try {
    const result = await commercialCoverageV2Api.pullFromApplication(
      coverage.id,
      coverage.commercial_application_id,
    );
    mappingResult.value = result;
    showMappingResult.value = true;
    await loadData();
    toast.add({
      severity: "success",
      summary: "Applied",
      detail: `${result.mapped.length} field(s) mapped from application`,
      life: 3000,
    });
  } catch (e: any) {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: e?.response?.data?.message ?? "Failed to pull from application",
      life: 4000,
    });
  } finally {
    pulling.value = false;
  }
}

onMounted(loadData);
</script>
