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

            <div
              v-if="wizardSteps.length === 0"
              class="text-center py-10 text-surface-400 text-sm border border-dashed border-surface-200 rounded-lg"
            >
              No coverage sections configured for this application type.
            </div>

            <Tabs v-else v-model:value="activeTab" scrollable>
              <TabList>
                <Tab v-for="(step, idx) in wizardSteps" :key="step.step_id" :value="String(idx)">
                  {{ step.name }}
                </Tab>
              </TabList>
              <TabPanels>
                <TabPanel
                  v-for="(step, idx) in wizardSteps"
                  :key="step.step_id"
                  :value="String(idx)"
                >
                  <div class="pt-2">
                    <DynamicStep
                      :step-config="stepConfigs[idx]"
                      :model-value="afterState.coverage_data"
                      :only-component-ids="step.components?.length ? step.components : undefined"
                      :preloaded-components="fullConfigSteps[String(step.step_id)]?.components"
                      :locations="afterState.locations"
                      card-wrap
                      @update:model-value="afterState.coverage_data = $event"
                      @update:locations="onLocationsUpdate"
                    />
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
    <Dialog
      v-model:visible="showCommitDialog"
      header="Commit Change"
      :style="{ width: '480px', maxWidth: '96vw' }"
      modal
    >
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
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Notes</label
          >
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
      :style="{ width: '520px', maxWidth: '96vw' }"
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
import ChangeSessionPanel from "../components/ChangeSessionPanel.vue";
import { diffSnapshots } from "../utils/diffSnapshot";
import {
  commercialWizardApi,
  type SectionConfigStep,
  type FullConfigStep,
} from "@/services/commercialWizardApi";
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
const activeTab = ref("0");

const wizardSteps = ref<SectionConfigStep[]>([]);
const fullConfigSteps = ref<Record<string, FullConfigStep>>({});

const stepConfigs = computed(() =>
  wizardSteps.value.map((step) => ({
    id: step.step_id,
    name: step.name,
    ...(step.description ? { description: step.description } : {}),
  })),
);

async function loadWizardSteps(applicationTypeId: number | null) {
  wizardSteps.value = [];
  fullConfigSteps.value = {};
  if (!applicationTypeId) return;
  try {
    const { data: appType } = await commercialWizardApi.getCoverageTemplate(applicationTypeId);
    const standardSteps = appType.section_config?.steps ?? [];
    const specialtySteps = (afterState.attached_specialty_steps ?? []).map((s) => ({
      step_id: s.step_id,
      name: s.name,
      components: [] as number[],
    }));
    wizardSteps.value = [...standardSteps, ...specialtySteps];
    try {
      const { data: fullConfig } = await commercialWizardApi.getFullConfig(applicationTypeId);
      fullConfigSteps.value = fullConfig.steps ?? {};
    } catch {
      fullConfigSteps.value = {};
    }
  } catch {
    wizardSteps.value = [];
  }
}

function emptySnapshot(): CommercialCoverageSnapshotV2 {
  return {
    business_profile: {},
    locations: [],
    attached_specialty_steps: [],
    coverage_data: {},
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
    const coverage = await commercialCoverageV2Api.getCoverage(coverageId);
    await loadWizardSteps(coverage.application_type_id);
  } catch (e: any) {
    loadError.value = e?.response?.data?.message ?? "Failed to load coverage change session";
  } finally {
    loading.value = false;
  }
}

function onLocationsUpdate(next: Record<string, any>[]) {
  afterState.locations = next as any;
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
