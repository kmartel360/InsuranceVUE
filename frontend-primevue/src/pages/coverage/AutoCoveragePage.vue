<template>
  <div class="space-y-3 p-2.5 sm:space-y-5 sm:p-4 md:p-5">
    <PageLoadState :loading="loading" :error="loadError" :on-retry="loadData">
      <template #loading>
        <div class="space-y-4 sm:space-y-5">
          <div class="flex flex-wrap items-start justify-between gap-4">
            <div class="space-y-2">
              <Skeleton height="2rem" width="14rem" />
              <Skeleton height="1rem" width="18rem" />
            </div>
            <div class="flex flex-col gap-2 sm:flex-row">
              <Skeleton height="2.75rem" width="8.5rem" />
              <Skeleton height="2.75rem" width="8rem" />
            </div>
          </div>
          <Skeleton height="5.5rem" />
          <Skeleton height="32rem" />
        </div>
      </template>

      <div class="space-y-5">
        <!-- Header -->
        <div class="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
          <div class="flex min-w-0 items-start gap-3">
            <Button
              icon="pi pi-arrow-left"
              text
              rounded
              severity="secondary"
              class="h-11 w-11 shrink-0"
              aria-label="Back"
              @click="goBack"
            />
            <div class="min-w-0">
              <h2 class="text-2xl font-bold leading-tight text-balance text-surface-900 m-0">
                Auto Coverage
              </h2>
              <p class="text-sm text-surface-500 m-0 mt-0.5">
                {{ policySubtitle }}
              </p>
            </div>
          </div>
          <div class="flex flex-col gap-2 sm:flex-row lg:shrink-0">
            <Button
              label="Import from PDF"
              icon="pi pi-upload"
              severity="secondary"
              outlined
              class="h-11 w-full justify-center sm:w-auto"
              @click="triggerPdfUpload"
            />
            <input
              ref="pdfFileInput"
              type="file"
              accept=".pdf"
              class="hidden"
              @change="onPdfSelected"
            />
            <Button
              label="Save Changes"
              icon="pi pi-save"
              class="h-11 w-full justify-center sm:w-auto"
              :loading="saving"
              :disabled="!hasChanges"
              @click="save"
            />
          </div>
        </div>

        <Card class="detail-card">
          <template #content>
            <div
              class="-m-3 grid divide-y divide-surface-200 overflow-hidden rounded-lg sm:-m-5 sm:grid-cols-3 sm:divide-x sm:divide-y-0"
            >
              <div class="flex flex-col gap-1 px-3 py-3 sm:px-5 sm:py-4">
                <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0">
                  Policy
                </p>
                <p class="text-sm font-semibold text-surface-900 m-0">
                  {{ policy?.policy_number ?? "Not linked yet" }}
                </p>
              </div>
              <div class="flex flex-col gap-1 px-3 py-3 sm:px-5 sm:py-4">
                <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0">
                  Vehicles
                </p>
                <p class="text-2xl font-bold text-surface-900 m-0">
                  {{ coverage.vehicles.length }}
                </p>
              </div>
            </div>
          </template>
        </Card>

        <Card class="detail-card">
          <template #content>
            <VehiclesSection v-model="coverage.vehicles" class="pt-1 sm:pt-2" />
          </template>
        </Card>
      </div>
    </PageLoadState>

    <!-- Unsaved changes notice -->
    <div
      v-if="hasChanges && !loading"
      class="sticky bottom-3 z-20 mx-auto w-full max-w-3xl px-1 pb-[max(0.25rem,env(safe-area-inset-bottom))] sm:bottom-4 sm:px-0 lg:fixed lg:bottom-6 lg:right-6 lg:mx-0 lg:max-w-none lg:w-auto"
    >
      <div
        class="flex flex-col gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 shadow-sm sm:flex-row sm:items-center sm:justify-between"
      >
        <div class="flex items-start gap-3">
          <i class="pi pi-exclamation-triangle mt-0.5 text-amber-500" />
          <div>
            <p class="text-sm font-semibold text-amber-900 m-0">Unsaved changes</p>
            <p class="text-sm text-amber-700 m-0">Save before leaving this coverage file.</p>
          </div>
        </div>
        <Button
          label="Save"
          size="small"
          class="w-full sm:w-auto"
          :loading="saving"
          @click="save"
        />
      </div>
    </div>

    <!-- PDF parsing indicator -->
    <Dialog
      v-model:visible="importing"
      modal
      :closable="false"
      :style="{ width: 'min(340px, calc(100vw - 2rem))' }"
    >
      <template #header><span class="text-sm font-semibold">Reading PDF…</span></template>
      <div class="flex flex-col items-center gap-4 py-4">
        <ProgressSpinner style="width: 48px; height: 48px" />
        <p class="text-sm text-surface-500 m-0">Extracting vehicles…</p>
      </div>
    </Dialog>

    <!-- Import preview / merge dialog -->
    <Dialog
      v-model:visible="showImportDialog"
      modal
      header="Import from PDF"
      :style="{ width: 'min(560px, calc(100vw - 2rem))' }"
    >
      <div class="flex flex-col gap-5 pt-2">
        <!-- Summary -->
        <div class="rounded-lg border border-surface-200 bg-surface-50 p-4">
          <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0">
            Vehicles found
          </p>
          <p class="mt-1 text-2xl font-bold text-primary m-0">
            {{ importPreview.vehicles.length }}
          </p>
        </div>

        <!-- Vehicle previews -->
        <div v-if="importPreview.vehicles.length">
          <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 mb-2">
            Vehicles
          </p>
          <div class="flex max-h-56 flex-col gap-2 overflow-y-auto pr-1">
            <div
              v-for="v in importPreview.vehicles"
              :key="v.id"
              class="flex flex-col items-start gap-2 rounded-lg border border-surface-200 bg-white px-3 py-2 text-sm sm:flex-row sm:items-center sm:gap-3"
            >
              <i class="pi pi-car text-surface-400" />
              <span class="font-semibold text-surface-900">{{
                [v.year, v.make, v.model].filter(Boolean).join(" ") || "Unknown Vehicle"
              }}</span>
              <span v-if="v.vin" class="text-xs text-surface-500 sm:ml-auto">{{ v.vin }}</span>
            </div>
          </div>
        </div>

        <!-- Merge mode -->
        <div class="border-t border-surface-200 pt-3">
          <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 mb-2">
            Import mode
          </p>
          <div class="flex flex-col gap-2">
            <div class="flex items-center gap-2">
              <RadioButton v-model="importMode" value="replace" input-id="mode_replace" />
              <label for="mode_replace" class="text-sm text-surface-700 cursor-pointer">
                <span class="font-semibold">Replace</span> — clear existing vehicles and import
              </label>
            </div>
            <div class="flex items-center gap-2">
              <RadioButton v-model="importMode" value="merge" input-id="mode_merge" />
              <label for="mode_merge" class="text-sm text-surface-700 cursor-pointer">
                <span class="font-semibold">Merge</span> — add to existing vehicles
              </label>
            </div>
          </div>
        </div>
      </div>
      <template #footer>
        <Button
          label="Cancel"
          severity="secondary"
          text
          class="w-full sm:w-auto"
          @click="showImportDialog = false"
        />
        <Button
          label="Import"
          icon="pi pi-check"
          class="w-full sm:w-auto"
          @click="applyImport"
        />
      </template>
    </Dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import PageLoadState from "@/components/ui/PageLoadState.vue";
import { autoCoverageApi, type AutoCoverage, type OntarioVehicle } from "@/services/coverageApi";
import { api } from "@/services/api";
import VehiclesSection from "@/components/coverage/VehiclesSection.vue";

interface PolicySummary {
  policy_number?: string | null;
  insurance_company_name?: string | null;
  client_customer_code?: string | null;
}

const route = useRoute();
const router = useRouter();
const toast = useToast();

const policyId = computed(() => Number(route.params.policyId));

// State
const loading = ref(true);
const saving = ref(false);
const loadError = ref<string | null>(null);
const policy = ref<PolicySummary | null>(null);

// PDF import state
const pdfFileInput = ref<HTMLInputElement | null>(null);
const importing = ref(false);
const showImportDialog = ref(false);
const importMode = ref<"replace" | "merge">("replace");
const importPreview = reactive<{ vehicles: OntarioVehicle[] }>({ vehicles: [] });

const coverage = reactive<AutoCoverage>({
  vehicles: [],
});

let savedSnapshot = "";

const hasChanges = computed(() => JSON.stringify(coverage) !== savedSnapshot);
const policySubtitle = computed(() => {
  if (!policy.value?.policy_number && !policy.value?.insurance_company_name) {
    return "Manage vehicles and imported policy details.";
  }

  return [
    policy.value?.policy_number ? `Policy ${policy.value.policy_number}` : null,
    policy.value?.insurance_company_name ?? null,
  ]
    .filter(Boolean)
    .join(" · ");
});

function snapshot() {
  savedSnapshot = JSON.stringify(coverage);
}

async function loadData() {
  loading.value = true;
  loadError.value = null;
  try {
    const res = await autoCoverageApi.getByPolicy(policyId.value);
    const data = res.data;
    coverage.vehicles = data.vehicles ?? [];
    if (data.policy_id !== undefined) coverage.policy_id = data.policy_id;
    snapshot();
  } catch (err: any) {
    if (err?.response?.status === 404) {
      // No coverage record yet — start fresh
      coverage.vehicles = [];
      snapshot();
    } else {
      loadError.value = err?.response?.data?.message ?? "Failed to load coverage data.";
    }
  } finally {
    loading.value = false;
  }
}

async function loadPolicy() {
  try {
    const res = await api.get(`/policies/${policyId.value}`);
    policy.value = res.data;
  } catch {
    // Non-critical — header info only
  }
}

async function save() {
  saving.value = true;
  try {
    await autoCoverageApi.save(policyId.value, {
      policy_id: policyId.value,
      vehicles: coverage.vehicles,
    });
    snapshot();
    toast.add({
      severity: "success",
      summary: "Saved",
      detail: "Auto coverage saved.",
      life: 3000,
    });
  } catch (err: any) {
    toast.add({
      severity: "error",
      summary: "Save failed",
      detail: err?.response?.data?.message ?? "An error occurred.",
      life: 5000,
    });
  } finally {
    saving.value = false;
  }
}

function goBack() {
  const returnTo = route.query.returnTo as string | undefined;
  if (returnTo) router.push(returnTo);
  else router.back();
}

function triggerPdfUpload() {
  pdfFileInput.value?.click();
}

async function onPdfSelected(event: Event) {
  const file = (event.target as HTMLInputElement).files?.[0];
  if (!file) return; // Reset input so the same file can be re-selected
  (event.target as HTMLInputElement).value = "";

  importing.value = true;
  try {
    const formData = new FormData();
    formData.append("file", file);
    if (policy.value?.client_customer_code) {
      formData.append("customer_code", policy.value.client_customer_code);
    }
    const res = await api.post("/auto-coverage/extract-pdf", formData, {
      headers: { "Content-Type": "multipart/form-data" },
    });
    const data = res.data?.data ?? {};
    importPreview.vehicles = data.vehicles ?? [];

    if (!importPreview.vehicles.length) {
      toast.add({
        severity: "warn",
        summary: "Nothing found",
        detail: "Could not extract any vehicles from this PDF.",
        life: 5000,
      });
      return;
    }

    importMode.value = coverage.vehicles.length ? "merge" : "replace";
    showImportDialog.value = true;
  } catch (err: any) {
    toast.add({
      severity: "error",
      summary: "Import failed",
      detail: err?.response?.data?.error ?? "Failed to parse the PDF.",
      life: 5000,
    });
  } finally {
    importing.value = false;
  }
}

function applyImport() {
  if (importMode.value === "replace") {
    coverage.vehicles = [...importPreview.vehicles];
  } else {
    coverage.vehicles = [...coverage.vehicles, ...importPreview.vehicles];
  }

  showImportDialog.value = false;
  toast.add({
    severity: "success",
    summary: "Imported",
    detail: `Added ${importPreview.vehicles.length} vehicle(s).`,
    life: 6000,
  });
}

onMounted(() => {
  loadData();
  loadPolicy();
});
</script>


<style scoped>
.detail-card :deep(.p-card) {
  border: 1px solid var(--p-surface-200);
  box-shadow: none;
}

.coverage-tabs :deep(.p-tablist-content) {
  overflow-x: auto;
  scrollbar-width: none;
}

.coverage-tabs :deep(.p-tablist-content::-webkit-scrollbar) {
  display: none;
}

.coverage-tabs :deep(.p-tablist-tab-list) {
  min-width: max-content;
}

.coverage-tabs :deep(.p-tab) {
  min-height: 2.75rem;
  white-space: nowrap;
}
</style>
