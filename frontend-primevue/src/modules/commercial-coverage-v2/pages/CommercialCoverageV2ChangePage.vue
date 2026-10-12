<template>
  <div class="space-y-4 p-3 sm:space-y-5 sm:p-4 md:p-5">
    <PageLoadState :loading="loading" :error="loadError" :on-retry="loadData">
      <div class="space-y-5 pb-10">
        <div class="flex items-center gap-3">
          <Button
            icon="pi pi-arrow-left"
            text
            rounded
            severity="secondary"
            size="small"
            @click="router.push(`/commercial-coverage-v2/${coverageId}`)"
          />
          <div>
            <h2 class="text-2xl font-bold text-surface-900 m-0">Make a Change</h2>
            <p class="text-sm text-surface-500 m-0 mt-0.5">Coverage #{{ coverageId }}</p>
          </div>
        </div>

        <div class="grid grid-cols-12 gap-5">
          <div class="col-span-12 space-y-5 lg:col-span-8">
            <Card class="detail-card">
              <template #title
                ><span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
                  >Business Profile</span
                ></template
              >
              <template #content>
                <BusinessProfileFields v-model="afterState.business_profile" />
              </template>
            </Card>

            <Tabs v-model:value="activeTab" scrollable>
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
                    <DynamicStep :step-config="{ id: 25 }" v-model="afterState.business_information_data" card-wrap />
                  </div>
                </TabPanel>
                <TabPanel value="operations">
                  <div class="pt-2">
                    <DynamicStep :step-config="{ id: 26 }" v-model="afterState.operations_data" card-wrap />
                  </div>
                </TabPanel>
                <TabPanel value="insurance_history">
                  <div class="pt-2">
                    <DynamicStep :step-config="{ id: 27 }" v-model="afterState.insurance_history_data" card-wrap />
                  </div>
                </TabPanel>
                <TabPanel value="other_exposures">
                  <div class="pt-2">
                    <DynamicStep :step-config="{ id: 28 }" v-model="afterState.other_exposures_data" card-wrap />
                  </div>
                </TabPanel>
                <TabPanel value="location_premises">
                  <div class="pt-2">
                    <DynamicStep :step-config="{ id: 29 }" v-model="afterState.location_premises_data" card-wrap />
                  </div>
                </TabPanel>
                <TabPanel value="property">
                  <div class="flex flex-col gap-4 pt-2">
                    <PropertyLocationCard
                      v-for="(loc, idx) in afterState.locations"
                      :key="loc.id ?? `new-${idx}`"
                      v-model="afterState.locations[idx]"
                      :index="idx"
                      @remove="removeLocation(idx)"
                    />
                    <Button label="Add Location" icon="pi pi-plus" outlined @click="addLocation" />
                  </div>
                </TabPanel>
                <TabPanel value="liability">
                  <div class="pt-2">
                    <LiabilityCoverageSection v-model="afterState.liability_data" />
                  </div>
                </TabPanel>
                <TabPanel value="auto">
                  <div class="pt-2">
                    <AutomobileLiabilitySection v-model="afterState.automobile_liability_data" />
                  </div>
                </TabPanel>
                <TabPanel value="multi_peril">
                  <div class="pt-2">
                    <MultiPerilSection v-model="afterState.multi_peril_data" />
                  </div>
                </TabPanel>
                <TabPanel value="business_interruption">
                  <div class="pt-2">
                    <BusinessInterruptionSection v-model="afterState.business_interruption_data" />
                  </div>
                </TabPanel>
                <TabPanel value="equipment_breakdown">
                  <div class="pt-2">
                    <EquipmentBreakdownSection v-model="afterState.equipment_breakdown_data" />
                  </div>
                </TabPanel>
                <TabPanel value="crime">
                  <div class="pt-2">
                    <CrimeSection v-model="afterState.crime_data" />
                  </div>
                </TabPanel>
                <TabPanel value="cyber">
                  <div class="pt-2">
                    <CyberSection v-model="afterState.cyber_data" />
                  </div>
                </TabPanel>
                <TabPanel value="legal">
                  <div class="pt-2">
                    <LegalSection v-model="afterState.legal_data" />
                  </div>
                </TabPanel>
                <TabPanel value="additional_parties">
                  <div class="pt-2">
                    <DynamicStep :step-config="{ id: 30 }" v-model="afterState.additional_parties_data" card-wrap />
                  </div>
                </TabPanel>
                <TabPanel value="declarations">
                  <div class="pt-2">
                    <DynamicStep :step-config="{ id: 31 }" v-model="afterState.declarations_data" card-wrap />
                  </div>
                </TabPanel>
                <TabPanel value="custom">
                  <div class="pt-2">
                    <CustomCoveragesSection v-model="afterState.custom_coverages" />
                  </div>
                </TabPanel>
              </TabPanels>
            </Tabs>
          </div>

          <div class="col-span-12 lg:col-span-4">
            <div class="lg:sticky lg:top-4">
              <ChangeSessionPanel :entries="diffEntries" @commit="showCommitDialog = true" />
            </div>
          </div>
        </div>
      </div>
    </PageLoadState>

    <!-- Commit dialog -->
    <Dialog v-model:visible="showCommitDialog" header="Commit Change" :style="{ width: '480px' }" modal>
      <div class="space-y-4 pt-1">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Effective Date *</label
          >
          <DatePicker
            v-model="effectiveDate"
            date-format="yy-mm-dd"
            placeholder="YYYY-MM-DD"
            class="w-full"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Notes</label>
          <Textarea v-model="notes" rows="2" class="w-full" placeholder="Describe the change…" />
        </div>
        <div class="flex items-center gap-2">
          <Checkbox v-model="generateDocument" binary inputId="gen-doc" />
          <label for="gen-doc" class="text-sm text-surface-700 cursor-pointer"
            >Generate change letter</label
          >
        </div>
      </div>
      <template #footer>
        <Button label="Cancel" severity="secondary" outlined @click="showCommitDialog = false" />
        <Button
          label="Commit"
          icon="pi pi-check"
          :loading="committing"
          :disabled="!effectiveDate"
          @click="commit"
        />
      </template>
    </Dialog>

    <!-- Success dialog -->
    <Dialog
      v-model:visible="showSuccessDialog"
      header="Change Committed"
      :style="{ width: '520px' }"
      modal
      :closable="false"
    >
      <div class="space-y-3 pt-1">
        <p class="text-sm text-surface-700 m-0">The change has been recorded.</p>
        <div
          v-if="committedLog && committedLog.change_summary.length"
          class="flex flex-col divide-y divide-surface-200 rounded-lg border border-surface-200"
        >
          <div v-for="(e, i) in committedLog.change_summary" :key="i" class="px-3 py-2">
            <p class="text-xs text-surface-400 m-0">{{ e.section }}</p>
            <p class="text-sm font-semibold text-surface-900 m-0">{{ e.field }}</p>
            <p class="text-sm text-surface-700 m-0">{{ e.before }} → {{ e.after }}</p>
          </div>
        </div>
      </div>
      <template #footer>
        <Button
          v-if="committedLog?.change_document_id"
          label="View Letter"
          icon="pi pi-file"
          severity="secondary"
          @click="openDocument(committedLog!.change_document_id!)"
        />
        <Button label="Done" icon="pi pi-check" @click="finish" />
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
import Textarea from "primevue/textarea";
import Checkbox from "primevue/checkbox";
import DatePicker from "primevue/datepicker";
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
import ChangeSessionPanel from "../components/ChangeSessionPanel.vue";
import { diffSnapshots } from "../utils/diffSnapshot";
import {
  commercialCoverageV2Api,
  type CommercialCoverageSnapshotV2,
  type CommercialCoverageChangeLogV2,
} from "@/services/commercialCoverageV2Api";

const route = useRoute();
const router = useRouter();
const toast = useToast();

const coverageId = Number(route.params.id);

const loading = ref(true);
const loadError = ref<string | null>(null);
const activeTab = ref("business_information");

function emptySnapshot(): CommercialCoverageSnapshotV2 {
  return {
    business_profile: {},
    locations: [],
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
  };
}

let beforeSnapshot: CommercialCoverageSnapshotV2 = emptySnapshot();
const afterState = reactive<CommercialCoverageSnapshotV2>(emptySnapshot());

const diffEntries = computed(() => diffSnapshots(beforeSnapshot, afterState));

async function loadData() {
  loading.value = true;
  loadError.value = null;
  try {
    const snapshot = await commercialCoverageV2Api.startChange(coverageId);
    beforeSnapshot = JSON.parse(JSON.stringify(snapshot));
    Object.assign(afterState, JSON.parse(JSON.stringify(snapshot)));
  } catch (e: any) {
    loadError.value = e?.response?.data?.message ?? "Failed to load coverage change session";
  } finally {
    loading.value = false;
  }
}

async function addLocation() {
  afterState.locations = [...(afterState.locations ?? []), { order_position: afterState.locations?.length ?? 0 }];
}

function removeLocation(idx: number) {
  afterState.locations = (afterState.locations ?? []).filter((_, i) => i !== idx);
}

const showCommitDialog = ref(false);
const showSuccessDialog = ref(false);
const committing = ref(false);
const effectiveDate = ref<Date | null>(null);
const notes = ref("");
const generateDocument = ref(true);
const committedLog = ref<CommercialCoverageChangeLogV2 | null>(null);

function toIso(d: Date): string {
  return d.toISOString().slice(0, 10);
}

async function commit() {
  if (!effectiveDate.value) return;
  committing.value = true;
  try {
    const log = await commercialCoverageV2Api.commitChange(coverageId, {
      after_state: afterState,
      effective_date: toIso(effectiveDate.value),
      ...(notes.value ? { notes: notes.value } : {}),
      generate_document: generateDocument.value,
    });
    committedLog.value = log;
    showCommitDialog.value = false;
    showSuccessDialog.value = true;
  } catch (e: any) {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: e?.response?.data?.message ?? "Failed to commit change",
      life: 4000,
    });
  } finally {
    committing.value = false;
  }
}

function openDocument(documentId: number) {
  window.open(`/api/documents/${documentId}/download`, "_blank");
}

function finish() {
  showSuccessDialog.value = false;
  router.push(`/commercial-coverage-v2/${coverageId}`);
}

onMounted(loadData);
</script>
