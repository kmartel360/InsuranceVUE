<template>
  <div class="space-y-4 p-3 sm:space-y-5 sm:p-4 md:p-5">
    <PageLoadState :loading="loading" :error="loadError" :on-retry="loadData">
      <div class="space-y-5 pb-10">
        <!-- Fixed top section: header, lock banner, KPI strip, tab-layout toggle.
             Height is measured so the tab nav below can stick right beneath it. -->
        <div ref="topSectionRef" class="sticky top-0 z-20 bg-surface-ground space-y-5 pb-4">
          <div class="flex items-start justify-between gap-4">
            <div>
              <h2 class="text-2xl font-bold text-surface-900 m-0">Commercial Coverage (v2)</h2>
              <p class="text-sm text-surface-500 m-0 mt-0.5">
                Schema-driven commercial coverage workspace.
              </p>
            </div>
            <div class="flex items-center gap-2">
              <Button
                icon="pi pi-file-export"
                label="Generate Document"
                severity="secondary"
                outlined
                :disabled="!mainPolicy || !coverage.client_customer_code"
                v-tooltip.top="!mainPolicy || !coverage.client_customer_code ? 'No linked policy record yet' : ''"
                @click="showGenerateDialog = true"
              />
              <Button
                label="Add Specialty Step"
                icon="pi pi-plus-circle"
                severity="secondary"
                outlined
                :disabled="locked"
                @click="openSpecialtyDialog"
              />
              <Button
                label="Make a Change"
                icon="pi pi-history"
                severity="secondary"
                outlined
                @click="router.push(`/commercial-coverage-v2/${coverage.id}/change`)"
              />
              <Button
                :label="locked ? 'Unlock to Edit' : 'Lock'"
                :icon="locked ? 'pi pi-lock' : 'pi pi-lock-open'"
                severity="secondary"
                outlined
                @click="locked = !locked"
              />
              <Button
                label="Save"
                icon="pi pi-save"
                :loading="saving"
                :disabled="!hasChanges || locked"
                @click="save"
              />
            </div>
          </div>

          <!-- Lock status banner -->
          <div
            v-if="locked"
            class="flex items-center gap-2 rounded-lg border border-surface-200 bg-surface-50 px-4 py-2.5"
          >
            <i class="pi pi-lock text-surface-400" />
            <p class="text-sm text-surface-500 m-0">
              This coverage record is locked for viewing. Click "Unlock to Edit" to make changes.
            </p>
          </div>

          <!-- KPI strip: prefer linked Policy data when available -->
          <div class="grid grid-cols-2 gap-4 md:grid-cols-4">
            <Card>
              <template #content>
                <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Policy Number</p>
                <p class="text-sm font-semibold text-surface-900 m-0 mt-1">{{ mainPolicy?.policy_number ?? '—' }}</p>
              </template>
            </Card>
            <Card>
              <template #content>
                <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Insurance Company</p>
                <p class="text-sm font-semibold text-surface-900 m-0 mt-1">{{ mainPolicy?.insurance_company ?? '—' }}</p>
              </template>
            </Card>
            <Card>
              <template #content>
                <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Start / Expiry</p>
                <p class="text-sm font-semibold text-surface-900 m-0 mt-1">
                  {{ mainPolicy?.start_date ?? '—' }} – {{ mainPolicy?.expiry_date ?? '—' }}
                </p>
              </template>
            </Card>
            <Card>
              <template #content>
                <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Premium</p>
                <p class="text-2xl font-bold text-primary m-0 mt-1">{{ premiumDisplay }}</p>
              </template>
            </Card>
          </div>

          <!-- A/B test: step tab layout -->
          <div v-if="wizardSteps.length > 0" class="flex items-center justify-end gap-2">
            <span class="text-xs text-surface-400">Step tabs:</span>
            <SelectButton
              v-model="tabLayout"
              :options="[
                { label: 'Horizontal', value: 'horizontal' },
                { label: 'Vertical', value: 'vertical' },
              ]"
              option-label="label"
              option-value="value"
              size="small"
              :allow-empty="false"
            />
          </div>
        </div>

        <div
          v-if="wizardSteps.length === 0"
          class="text-center py-10 text-surface-400 text-sm border border-dashed border-surface-200 rounded-lg"
        >
          No coverage sections configured for this application type.
        </div>

        <div v-else :style="{ '--coverage-sticky-offset': `${topSectionHeight}px` }">
          <Tabs
            v-model:value="activeTab"
            scrollable
            :class="{ 'coverage-tabs-vertical': tabLayout === 'vertical' }"
          >
            <TabList>
              <Tab v-for="(step, idx) in wizardSteps" :key="step.step_id" :value="String(idx)">
                <span class="flex items-center gap-1.5">
                  {{ step.name }}
                  <i
                    v-if="isSpecialtyStep(step) && !locked"
                    class="pi pi-times-circle text-surface-400 hover:text-red-500"
                    v-tooltip.top="'Remove specialty step'"
                    @click.stop="removeSpecialtyStep(step)"
                  />
                </span>
              </Tab>
            </TabList>
            <TabPanels :class="lockClasses">
              <TabPanel v-for="(step, idx) in wizardSteps" :key="step.step_id" :value="String(idx)">
                <div class="pt-2">
                  <DynamicStep
                    :step-config="stepConfigs[idx]"
                    :model-value="coverage.coverage_data"
                    :only-component-ids="step.components?.length ? step.components : undefined"
                    :preloaded-components="fullConfigSteps[String(step.step_id)]?.components"
                    :locations="coverage.locations"
                    card-wrap
                    @update:model-value="coverage.coverage_data = $event"
                    @update:locations="onLocationsUpdate"
                  />
                </div>
              </TabPanel>
            </TabPanels>
          </Tabs>
        </div>
      </div>
    </PageLoadState>

    <!-- Unsaved changes notice -->
    <div
      v-if="hasChanges && !loading && !locked"
      class="sticky bottom-3 z-20 mx-auto w-full max-w-3xl px-1 pb-[max(0.25rem,env(safe-area-inset-bottom))] sm:bottom-4 sm:px-0 lg:fixed lg:bottom-6 lg:right-6 lg:mx-0 lg:max-w-none lg:w-auto"
    >
      <div
        class="flex flex-col gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 shadow-sm sm:flex-row sm:items-center sm:justify-between"
      >
        <div class="flex items-start gap-3">
          <i class="pi pi-exclamation-triangle mt-0.5 text-amber-500" />
          <div>
            <p class="text-sm font-semibold text-amber-900 m-0">Unsaved changes</p>
            <p class="text-sm text-amber-700 m-0">Save before leaving this coverage record.</p>
          </div>
        </div>
        <Button label="Save" size="small" class="w-full sm:w-auto" :loading="saving" @click="save" />
      </div>
    </div>

    <!-- Add Specialty Step dialog -->
    <Dialog v-model:visible="specialtyDialog" header="Add Specialty Step" :style="{ width: '480px' }" modal>
      <div v-if="loadingSpecialtyCatalog" class="py-6 text-center text-surface-400 text-sm">Loading…</div>
      <div v-else-if="specialtyCatalog.length === 0" class="py-6 text-center text-surface-400 text-sm">
        No unattached specialty steps available.
      </div>
      <ul v-else class="divide-y divide-surface-200">
        <li
          v-for="item in specialtyCatalog"
          :key="item.id"
          class="py-2.5 flex items-center justify-between gap-3"
        >
          <div>
            <p class="text-sm font-semibold text-surface-900 m-0">{{ item.name }}</p>
            <p v-if="item.description" class="text-xs text-surface-500 m-0 mt-0.5">{{ item.description }}</p>
          </div>
          <Button label="Add" size="small" icon="pi pi-plus" :loading="attachingId === item.id" @click="addSpecialtyStep(item.id)" />
        </li>
      </ul>
      <template #footer>
        <Button label="Close" severity="secondary" @click="specialtyDialog = false" />
      </template>
    </Dialog>

    <GenerateDocumentDialog
      v-if="mainPolicy && coverage.client_customer_code"
      v-model="showGenerateDialog"
      :client-code="coverage.client_customer_code"
      :policies="[mainPolicy]"
      :preselected-policy-id="mainPolicy.id"
    />
  </div>
</template>

<script setup lang="ts">
import { reactive, ref, computed, onMounted, onBeforeUnmount, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import Card from "primevue/card";
import Button from "primevue/button";
import Dialog from "primevue/dialog";
import SelectButton from "primevue/selectbutton";
import Tabs from "primevue/tabs";
import TabList from "primevue/tablist";
import Tab from "primevue/tab";
import TabPanels from "primevue/tabpanels";
import TabPanel from "primevue/tabpanel";
import PageLoadState from "@/components/ui/PageLoadState.vue";
import DynamicStep from "@/components/wizard/DynamicStep.vue";
import GenerateDocumentDialog from "@/components/documents/GenerateDocumentDialog.vue";
import { policiesApi, type Policy } from "@/services/policiesApi";
import {
  commercialWizardApi,
  type SectionConfigStep,
  type FullConfigStep,
} from "@/services/commercialWizardApi";
import {
  commercialCoverageV2Api,
  type CommercialPolicyCoverageV2,
  type SpecialtyStepCatalogItem,
} from "@/services/commercialCoverageV2Api";

const route = useRoute();
const router = useRouter();
const toast = useToast();

const routeId = route.params.id as string | undefined;
const currentId = ref<number | null>(routeId && routeId !== "new" ? Number(routeId) : null);
const policyIdFromQuery = computed(() => {
  const q = route.query.policyId;
  return q ? Number(q) : null;
});

const loading = ref(true);
const saving = ref(false);
const loadError = ref<string | null>(null);
const activeTab = ref("0");
const specialtyDialog = ref(false);
const loadingSpecialtyCatalog = ref(false);
const specialtyCatalog = ref<SpecialtyStepCatalogItem[]>([]);
const attachingId = ref<number | null>(null);
const showGenerateDialog = ref(false);
const mainPolicy = ref<Policy | null>(null);

// Locked by default — same pattern as CommercialCoveragePage.vue. A brand new
// record (auto-created below) starts unlocked so the user can enter data right away.
const locked = ref(true);
// Blocks edits while locked, but keeps text at full contrast/readability —
// the lock banner above already communicates the read-only state.
const lockClasses = computed(() => ({
  "pointer-events-none select-none": locked.value,
}));

const wizardSteps = ref<SectionConfigStep[]>([]);
/** Pre-fetched components per step id (string key) — avoids one GET per step. */
const fullConfigSteps = ref<Record<string, FullConfigStep>>({});

// A/B test: let the user try a left-side vertical step sidebar instead of the
// default horizontal top tabs. Persisted locally so the choice sticks across
// visits while they're trying it out (no backend/schema involved).
const TAB_LAYOUT_STORAGE_KEY = "commercial-coverage-v2-tab-layout";
const tabLayout = ref<"horizontal" | "vertical">(
  (localStorage.getItem(TAB_LAYOUT_STORAGE_KEY) as "horizontal" | "vertical" | null) ?? "horizontal",
);
watch(tabLayout, (val) => localStorage.setItem(TAB_LAYOUT_STORAGE_KEY, val));

// Measures the fixed top section's height so the tab nav can stick directly
// beneath it (only the step content below should scroll).
const topSectionRef = ref<HTMLElement | null>(null);
const topSectionHeight = ref(0);
let topSectionObserver: ResizeObserver | null = null;

onMounted(() => {
  if (topSectionRef.value && typeof ResizeObserver !== "undefined") {
    topSectionObserver = new ResizeObserver(([entry]) => {
      topSectionHeight.value = entry?.contentRect.height ?? 0;
    });
    topSectionObserver.observe(topSectionRef.value);
  }
});

onBeforeUnmount(() => {
  topSectionObserver?.disconnect();
});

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
    const specialtySteps = (coverage.attached_specialty_steps ?? []).map((s) => ({
      step_id: s.step_id,
      name: s.name,
      components: [] as number[],
    }));
    wizardSteps.value = [...standardSteps, ...specialtySteps];
    try {
      const { data: fullConfig } = await commercialWizardApi.getFullConfig(applicationTypeId);
      fullConfigSteps.value = fullConfig.steps ?? {};
    } catch {
      fullConfigSteps.value = {}; // DynamicStep falls back to its own per-step fetch
    }
  } catch {
    wizardSteps.value = [];
  }
}

function isSpecialtyStep(step: SectionConfigStep): boolean {
  return (coverage.attached_specialty_steps ?? []).some((s) => s.step_id === step.step_id);
}

async function openSpecialtyDialog() {
  specialtyDialog.value = true;
  loadingSpecialtyCatalog.value = true;
  try {
    specialtyCatalog.value = await commercialCoverageV2Api.getSpecialtyCatalog(coverage.id);
  } catch {
    specialtyCatalog.value = [];
    toast.add({ severity: "error", summary: "Load failed", detail: "Could not load specialty steps.", life: 4000 });
  } finally {
    loadingSpecialtyCatalog.value = false;
  }
}

async function addSpecialtyStep(stepId: number) {
  attachingId.value = stepId;
  try {
    coverage.attached_specialty_steps = await commercialCoverageV2Api.attachSpecialtyStep(coverage.id, stepId);
    specialtyCatalog.value = specialtyCatalog.value.filter((item) => item.id !== stepId);
    await loadWizardSteps(coverage.application_type_id);
    activeTab.value = String(wizardSteps.value.length - 1);
    toast.add({ severity: "success", summary: "Added", detail: "Specialty step attached.", life: 3000 });
  } catch {
    toast.add({ severity: "error", summary: "Add failed", detail: "Could not attach specialty step.", life: 4000 });
  } finally {
    attachingId.value = null;
  }
}

async function removeSpecialtyStep(step: SectionConfigStep) {
  try {
    coverage.attached_specialty_steps = await commercialCoverageV2Api.detachSpecialtyStep(coverage.id, step.step_id);
    await loadWizardSteps(coverage.application_type_id);
    activeTab.value = "0";
    toast.add({ severity: "success", summary: "Removed", detail: "Specialty step detached.", life: 3000 });
  } catch {
    toast.add({ severity: "error", summary: "Remove failed", detail: "Could not detach specialty step.", life: 4000 });
  }
}

function emptyCoverage(): CommercialPolicyCoverageV2 {
  return {
    id: 0,
    policy_id: null,
    client_customer_code: null,
    status: "draft",
    description_of_operations: null,
    construction_type: null,
    year_built: null,
    square_footage: null,
    number_of_employees: null,
    occupancy_type: null,
    sprinklered: false,
    coverage_data: {},
    application_type_id: null,
    attached_specialty_steps: [],
    insurance_company_id: null,
    version: 1,
    created_at: "",
    updated_at: "",
    locations: [],
  };
}

const coverage = reactive<CommercialPolicyCoverageV2>(emptyCoverage());

let savedSnapshot = "";
function snapshotFields() {
  return {
    description_of_operations: coverage.description_of_operations,
    construction_type: coverage.construction_type,
    year_built: coverage.year_built,
    square_footage: coverage.square_footage,
    number_of_employees: coverage.number_of_employees,
    occupancy_type: coverage.occupancy_type,
    sprinklered: coverage.sprinklered,
    coverage_data: coverage.coverage_data,
    locations: coverage.locations,
  };
}
function snapshot() {
  savedSnapshot = JSON.stringify(snapshotFields());
}
const hasChanges = computed(() => JSON.stringify(snapshotFields()) !== savedSnapshot);

const premiumDisplay = computed(() => {
  const p = mainPolicy.value?.latest_premium ?? mainPolicy.value?.premium;
  return p != null ? fmtCurrency(Number(p)) : "—";
});

function fmtCurrency(n: number) {
  return new Intl.NumberFormat("en-CA", { style: "currency", currency: "CAD", maximumFractionDigits: 0 }).format(n);
}

/** Find-or-create the coverage record for this policy, resolving straight to the
 * policy's default CoverageTemplate (see resolve_coverage_template on the backend) —
 * no manual template selection or "create record" step required. */
async function loadData() {
  loading.value = true;
  loadError.value = null;
  try {
    if (!currentId.value) {
      if (!policyIdFromQuery.value) {
        loadError.value = "No policy specified for this coverage record.";
        return;
      }
      const existing = await commercialCoverageV2Api.getCoverageByPolicy(policyIdFromQuery.value);
      if (existing) {
        currentId.value = existing.id;
      } else {
        const created = await commercialCoverageV2Api.createCoverage({
          status: "draft",
          policy_id: policyIdFromQuery.value,
        });
        currentId.value = created.id;
        // Brand new record — start unlocked so the user can enter data immediately.
        locked.value = false;
      }
      router.replace({ name: "commercial-coverage-v2-detail", params: { id: currentId.value } });
    }
    const data = await commercialCoverageV2Api.getCoverage(currentId.value);
    Object.assign(coverage, data);
    if (!coverage.locations) coverage.locations = [];
    if (coverage.policy_id) {
      try { mainPolicy.value = await policiesApi.get(coverage.policy_id); } catch { mainPolicy.value = null; }
    }
    await loadWizardSteps(coverage.application_type_id);
    snapshot();
  } catch (e: any) {
    loadError.value = e?.response?.data?.message ?? "Failed to load coverage record";
  } finally {
    loading.value = false;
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
      coverage_data: coverage.coverage_data,
      version: coverage.version,
    });
    Object.assign(coverage, updated);
    snapshot();
    locked.value = true;
    toast.add({ severity: "success", summary: "Saved", detail: "Coverage record updated", life: 3000 });
  } catch (e: any) {
    if (e?.type === "VERSION_CONFLICT") {
      toast.add({
        severity: "warn",
        summary: "Version conflict",
        detail: "This record was updated elsewhere. Reload to see the latest changes before saving again.",
        life: 6000,
      });
      return;
    }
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

/** Structural changes (add/remove) from PropertyLocationsSection are persisted
 * immediately via dedicated REST endpoints; plain field edits just sync locally. */
async function onLocationsUpdate(next: Record<string, any>[]) {
  const prev = coverage.locations ?? [];
  if (next.length > prev.length) {
    await addLocation();
    return;
  }
  if (next.length < prev.length) {
    const removedIdx = prev.findIndex((loc) => !next.some((n) => n.id != null && n.id === loc.id));
    await removeLocation(removedIdx === -1 ? prev.length - 1 : removedIdx);
    return;
  }
  coverage.locations = next;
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

onMounted(loadData);
</script>

<style scoped>
/* A/B test: vertical step sidebar instead of the default horizontal top tabs.
   PrimeVue Tabs has no built-in vertical orientation, so this reflows its
   internal elements (see node_modules/primevue/tablist/style for class names). */
:deep(.coverage-tabs-vertical) {
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  gap: 1.25rem;
}

:deep(.coverage-tabs-vertical > .p-tablist) {
  flex: 0 0 220px;
  width: 220px;
  /* Keep the step menu in place while the coverage detail panel scrolls,
     right below the fixed header/KPI section above it. */
  position: sticky;
  top: var(--coverage-sticky-offset, 0px);
  align-self: flex-start;
}

:deep(.coverage-tabs-vertical > .p-tablist > .p-tablist-content) {
  overflow-x: visible;
  overflow-y: auto;
  max-height: calc(100vh - var(--coverage-sticky-offset, 0px) - 2rem);
}

:deep(.coverage-tabs-vertical > .p-tablist .p-tablist-tab-list) {
  flex-direction: column;
  align-items: stretch;
}

:deep(.coverage-tabs-vertical .p-tablist-active-bar) {
  display: none;
}

:deep(.coverage-tabs-vertical .p-tablist-prev-button),
:deep(.coverage-tabs-vertical .p-tablist-next-button) {
  display: none;
}

/* Horizontal layout: keep the top tab bar fixed in place too, right below
   the fixed header/KPI section, so only the panel content scrolls. */
:deep(.p-tabs:not(.coverage-tabs-vertical) > .p-tablist) {
  position: sticky;
  top: var(--coverage-sticky-offset, 0px);
  z-index: 10;
  background: var(--p-surface-ground);
}

:deep(.coverage-tabs-vertical .p-tab) {
  width: 100%;
  justify-content: flex-start;
  text-align: left;
  border-radius: 6px;
  font-weight: 500;
  transition: background-color 0.15s ease, color 0.15s ease;
}

:deep(.coverage-tabs-vertical .p-tab:not(.p-tab-active):hover) {
  background: var(--p-surface-100);
}

:deep(.coverage-tabs-vertical .p-tab.p-tab-active) {
  background: var(--p-primary-50);
  color: var(--p-primary-700);
  font-weight: 700;
  box-shadow: inset 3px 0 0 0 var(--p-primary-color);
}

:deep(.coverage-tabs-vertical > .p-tabpanels) {
  flex: 1 1 0%;
  min-width: 0;
}
</style>
