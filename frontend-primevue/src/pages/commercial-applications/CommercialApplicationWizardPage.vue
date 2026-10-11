<template>
  <!-- ── Loading ─────────────────────────────────────────────────────────────── -->
  <div v-if="loading" class="flex flex-col items-center justify-center py-20 gap-4">
    <ProgressSpinner style="width: 50px; height: 50px" />
    <p class="text-sm text-surface-500 m-0">Loading application…</p>
  </div>

  <!-- ── Application Type Selection (new application only) ───────────────── -->
  <div v-else-if="(isNew || isPolicyMode) && !selectedApplicationType" class="max-w-3xl mx-auto space-y-6">
    <div>
      <h2 class="text-2xl font-bold text-surface-900 m-0">New Commercial Application</h2>
      <p class="text-sm text-surface-500 m-0 mt-0.5">Select the application type to begin</p>
    </div>

    <div v-if="applicationTypes.length === 0" class="text-center py-12 text-surface-400">
      <i class="pi pi-inbox text-4xl mb-3 block opacity-40" />
      <p class="text-sm m-0">No application types configured.</p>
    </div>

    <div v-else class="grid grid-cols-1 sm:grid-cols-2 gap-4">
      <div
        v-for="appType in applicationTypes"
        :key="appType.id"
        class="border rounded-xl p-5 cursor-pointer transition-all duration-150 hover:border-primary-400 hover:shadow-sm"
        :class="
          selectedTypeId === appType.id
            ? 'border-primary-500 bg-primary-50 shadow-sm'
            : 'border-surface-200 bg-white'
        "
        @click="selectedTypeId = appType.id"
      >
        <div class="flex items-start gap-3">
          <div
            class="w-9 h-9 rounded-lg flex items-center justify-center shrink-0 mt-0.5"
            :class="selectedTypeId === appType.id ? 'bg-primary-100' : 'bg-surface-100'"
          >
            <i
              class="pi pi-file-edit text-base"
              :class="selectedTypeId === appType.id ? 'text-primary-600' : 'text-surface-500'"
            />
          </div>
          <div class="flex-1 min-w-0">
            <p
              class="text-sm font-semibold m-0"
              :class="selectedTypeId === appType.id ? 'text-primary-700' : 'text-surface-900'"
            >
              {{ appType.name }}
            </p>
            <p v-if="appType.description" class="text-xs text-surface-500 m-0 mt-0.5 line-clamp-2">
              {{ appType.description }}
            </p>
          </div>
          <i
            v-if="selectedTypeId === appType.id"
            class="pi pi-check-circle text-primary-500 text-lg shrink-0"
          />
        </div>
      </div>
    </div>

    <div class="flex items-center pt-2" :class="isPolicyMode ? 'justify-between' : 'justify-end'">
      <Button
        v-if="isPolicyMode"
        label="Just need basic coverage? Use the simple form instead"
        icon="pi pi-shield"
        text
        size="small"
        severity="secondary"
        @click="useBasicCoverageInstead"
      />
      <Button
        label="Continue"
        icon="pi pi-arrow-right"
        icon-pos="right"
        :disabled="!selectedTypeId"
        :loading="configLoading"
        @click="confirmTypeSelection"
      />
    </div>
  </div>

  <!-- ── Wizard ────────────────────────────────────────────────────────────── -->
  <div v-else-if="selectedApplicationType" class="flex flex-col gap-5">
    <!-- Page header -->
    <div class="flex items-center gap-3 flex-wrap">
      <Button
        icon="pi pi-arrow-left"
        severity="secondary"
        text
        rounded
        size="small"
        v-tooltip.bottom="'Back to client'"
        @click="router.push(`/accounts/${clientCode}`)"
      />
      <div class="flex-1 min-w-0">
        <h2 class="text-2xl font-bold text-surface-900 m-0 truncate">
          {{ selectedApplicationType.name }}
        </h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">Commercial Application Wizard</p>
      </div>
      <Tag
        :value="(formData.status || 'draft').toUpperCase()"
        :severity="statusSeverity"
        class="text-xs"
      />
      <Button
        v-if="isPolicyMode && routePolicyId"
        label="Generate Document"
        icon="pi pi-file-export"
        severity="secondary"
        outlined
        size="small"
        @click="openGenerateMenu"
      />
      <Menu ref="generateMenuRef" :model="generateMenuItems" popup />
      <Button
        v-if="isPolicyMode && recordId && formData.status !== 'bound'"
        label="Bind &amp; Issue Policy"
        icon="pi pi-check-circle"
        size="small"
        :loading="binding"
        @click="bindAndIssue"
      />
      <Button
        v-if="isPolicyMode && formData.status === 'bound'"
        label="Revert to Quote"
        icon="pi pi-undo"
        severity="secondary"
        outlined
        size="small"
        :loading="reverting"
        @click="confirmRevertToQuote"
      />
    </div>

    <!-- Stepper -->
    <div v-if="wizardSteps.length === 0" class="text-center py-10 text-surface-400 text-sm">
      No steps configured for this application type.
    </div>

    <template v-else>
      <Stepper v-model:value="currentStep" class="w-full">
        <StepList>
          <Step v-for="(step, idx) in wizardSteps" :key="step.step_id" :value="String(idx)">
            <span class="text-sm">{{ step.name }}</span>
          </Step>
        </StepList>

        <StepPanels>
          <StepPanel
            v-for="(step, idx) in wizardSteps"
            :key="step.step_id"
            :value="String(idx)"
            class="p-0 pt-6"
          >
            <CommAppSignoffPicker
              v-if="step.step_id === SIGNOFF_STEP_ID"
              :model-value="formData.selected_signoffs ?? []"
              @update:model-value="formData = { ...formData, selected_signoffs: $event }"
            />
            <DynamicStep
              v-else
              :stepConfig="stepConfigs[idx]"
              :modelValue="formData"
              :enabled-coverages="selectedApplicationType.available_coverages ?? null"
              :only-component-ids="step.components"
              :preloaded-components="fullConfigSteps[String(step.step_id)]?.components"
              card-wrap
              @update:modelValue="formData = $event"
            />
          </StepPanel>
        </StepPanels>
      </Stepper>

      <!-- Footer nav -->
      <div class="flex items-center justify-between gap-3 pt-2 border-t border-surface-200">
        <!-- Left: Save Draft -->
        <Button
          label="Save Draft"
          icon="pi pi-save"
          severity="secondary"
          outlined
          size="small"
          :loading="saving"
          @click="saveAsDraft()"
        />

        <!-- Right: Previous / Next / Submit -->
        <div class="flex items-center gap-2">
          <Button
            v-if="currentStepIndex > 0"
            label="Previous"
            icon="pi pi-arrow-left"
            severity="secondary"
            outlined
            size="small"
            :disabled="saving"
            @click="goPrev"
          />
          <Button
            v-if="!isLastStep"
            label="Next"
            icon="pi pi-arrow-right"
            icon-pos="right"
            size="small"
            :loading="saving"
            @click="goNext"
          />
          <Button
            v-else-if="!isPolicyMode"
            label="Submit Application"
            icon="pi pi-send"
            icon-pos="right"
            size="small"
            :loading="saving"
            @click="submitApplication"
          />
        </div>
      </div>
    </template>
  </div>

  <!-- ── Fallback ──────────────────────────────────────────────────────────── -->
  <div v-else class="flex flex-col items-center justify-center py-20 gap-3 text-surface-400">
    <i class="pi pi-exclamation-circle text-4xl" />
    <p class="text-sm m-0">Unable to load application. Please go back and try again.</p>
    <Button
      label="Back to Client"
      size="small"
      severity="secondary"
      @click="router.push(`/accounts/${clientCode}`)"
    />
  </div>

  <GenerateDocumentDialog
    v-if="isPolicyMode && mainPolicy && clientCode"
    v-model="showGenerateDialog"
    :client-code="clientCode"
    :policies="[mainPolicy]"
    :preselected-policy-id="mainPolicy.id"
  />
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import { useConfirm } from "primevue/useconfirm";
import Button from "primevue/button";
import Tag from "primevue/tag";
import Stepper from "primevue/stepper";
import StepList from "primevue/steplist";
import Step from "primevue/step";
import StepPanels from "primevue/steppanels";
import StepPanel from "primevue/steppanel";
import ProgressSpinner from "primevue/progressspinner";
import Menu from "primevue/menu";
import type { MenuItem } from "primevue/menuitem";
import { useAuthStore } from "@/stores/auth";
import { useTabStore } from "@/stores/tabs";
import { api } from "@/services/api";
import { commercialApplicationsApi } from "@/services/commercialApplicationsApi";
import {
  commercialWizardApi,
  type ApplicationType,
  type WizardConfigStep,
  type FullConfigStep,
} from "@/services/commercialWizardApi";
import { policiesApi, type Policy } from "@/services/policiesApi";
import DynamicStep from "@/components/wizard/DynamicStep.vue";
import CommAppSignoffPicker from "@/components/wizard/CommAppSignoffPicker.vue";
import GenerateDocumentDialog from "@/components/documents/GenerateDocumentDialog.vue";

// ─── Router / route ──────────────────────────────────────────────────────────

const route = useRoute();
const router = useRouter();
const toast = useToast();
const confirm = useConfirm();
const auth = useAuthStore();
const tabStore = useTabStore();

// ─── Route params ────────────────────────────────────────────────────────────

const routePolicyId = computed(() =>
  route.params.policyId ? Number(route.params.policyId) : null,
);
const isPolicyMode = computed(() => routePolicyId.value !== null);
const applicationId = computed(() => route.params.id as string);
const isNew = computed(() => !isPolicyMode.value && applicationId.value === "new");

// Resolved client code — from the route in account-code mode, or fetched via
// the policy in policy mode.
const linkedClientCode = ref<string | null>(null);
const clientCode = computed(() => linkedClientCode.value ?? (route.params.clientCode as string));

// The real CommercialApplication id once known/created — used for all
// update/generate calls instead of assuming it always comes from the route.
const recordId = ref<number | null>(null);

// ─── State ───────────────────────────────────────────────────────────────────

const loading = ref(false);
const configLoading = ref(false);
const saving = ref(false);
const binding = ref(false);
const reverting = ref(false);

const applicationTypes = ref<ApplicationType[]>([]);
const selectedTypeId = ref<number | null>(null);
const selectedApplicationType = ref<ApplicationType | null>(null);
// Synthetic step_id for the always-last sign-off step (never from DB)
const SIGNOFF_STEP_ID = -1;

const wizardSteps = ref<WizardConfigStep[]>([]);
/** Pre-fetched components per step id (string key) — avoids one GET per step. */
const fullConfigSteps = ref<Record<string, FullConfigStep>>({});

const currentStep = ref("0");
const formData = ref<Record<string, any>>({ status: "draft" });

// Generate Document (policy-mode quote flow — print the application itself
// via its assigned CommAppDocumentTemplate, or any other general template)
const mainPolicy = ref<Policy | null>(null);
const showGenerateDialog = ref(false);
const generateMenuRef = ref<InstanceType<typeof Menu> | null>(null);
const generateMenuItems = ref<MenuItem[]>([
  {
    label: "Print Application",
    icon: "pi pi-file-word",
    command: () => printApplication(),
  },
  { separator: true },
  {
    label: "Other Document Template…",
    icon: "pi pi-file",
    command: () => {
      showGenerateDialog.value = true;
    },
  },
]);

function openGenerateMenu(event: MouseEvent) {
  generateMenuRef.value?.show(event);
}

// ─── Computed ────────────────────────────────────────────────────────────────

const currentStepIndex = computed(() => parseInt(currentStep.value, 10));
const isLastStep = computed(
  () => wizardSteps.value.length > 0 && currentStepIndex.value === wizardSteps.value.length - 1,
);

// Build stepConfig objects without undefined properties (exactOptionalPropertyTypes)
const stepConfigs = computed(() =>
  wizardSteps.value.map((step) => ({
    id: step.step_id,
    name: step.name,
    ...(step.description ? { description: step.description } : {}),
  })),
);

const statusSeverity = computed(() => {
  const status = ((formData.value.status as string) || "draft").toLowerCase();
  const map: Record<string, "secondary" | "info" | "success" | "danger" | "warn"> = {
    draft: "secondary",
    completed: "success",
    submitted: "info",
    bound: "success",
  };
  return map[status] ?? "secondary";
});

// ─── Helpers ─────────────────────────────────────────────────────────────────

function showSuccess(msg: string) {
  toast.add({ severity: "success", summary: "Success", detail: msg, life: 4000 });
}

function showError(msg: string) {
  toast.add({ severity: "error", summary: "Error", detail: msg, life: 6000 });
}

// Not every commercial policy needs the full application — jump to the
// legacy flat coverage form instead (policy-mode entry only).
function useBasicCoverageInstead() {
  if (!routePolicyId.value) return;
  tabStore.pendingNewTab = true;
  router.push({
    name: "commercial-coverage",
    params: { policyId: routePolicyId.value },
    query: { returnTo: `/accounts/${clientCode.value}` },
  });
}

// ─── Load application types (new-app type selection) ─────────────────────────

async function loadApplicationTypes() {
  try {
    const { data } = await commercialWizardApi.getApplicationTypes({ is_active: true });
    applicationTypes.value = data.application_types ?? [];
  } catch {
    showError("Failed to load application types");
  }
}

// ─── Type selection confirmed — fetch full wizard config ─────────────────────

async function confirmTypeSelection() {
  const found = applicationTypes.value.find((t) => t.id === selectedTypeId.value);
  if (!found) return;

  selectedApplicationType.value = found;
  await loadWizardConfiguration(found.id);
}

// ─── Load wizard steps from the full application type ────────────────────────

async function loadWizardConfiguration(appTypeId: number) {
  configLoading.value = true;
  try {
    const { data: appType } = await commercialWizardApi.getApplicationType(appTypeId);
    selectedApplicationType.value = appType;

    const steps = appType.wizard_config?.steps;
    if (!steps?.length) {
      showError("No wizard steps configured for this application type.");
      wizardSteps.value = [];
      return;
    }
    wizardSteps.value = [...steps, { step_id: SIGNOFF_STEP_ID, name: "Sign-offs & Restrictions", components: [] }];
    currentStep.value = "0";

    // Batched fetch — one request for every step's components instead of one per step.
    try {
      const { data: fullConfig } = await commercialWizardApi.getFullConfig(appTypeId);
      fullConfigSteps.value = fullConfig.steps ?? {};
    } catch {
      fullConfigSteps.value = {}; // DynamicStep falls back to its own per-step fetch
    }
  } catch (err: any) {
    showError(
      "Failed to load wizard configuration: " +
        (err?.response?.data?.error ?? err?.message ?? "Unknown error"),
    );
  } finally {
    configLoading.value = false;
  }
}

// ─── Load existing application (account-code entry: /accounts/:code/commercial-applications/:id) ──

async function loadExistingApplication() {
  loading.value = true;
  try {
    const { data: app } = await commercialApplicationsApi.get(Number(applicationId.value));
    recordId.value = app.id;
    formData.value = { ...app.form_data, status: app.status ?? "draft" };

    await loadApplicationTypes();

    const appTypeId = app.application_type_id;
    if (!appTypeId) {
      showError("Application is missing its type — cannot load wizard.");
      return;
    }

    const found = applicationTypes.value.find((t) => t.id === appTypeId);
    if (found) selectedApplicationType.value = found;

    await loadWizardConfiguration(appTypeId);
  } catch (err: any) {
    showError(
      "Failed to load application: " +
        (err?.response?.data?.error ?? err?.message ?? "Unknown error"),
    );
  } finally {
    loading.value = false;
  }
}

// ─── Load/create by policy (entry: /commercial-application/policy/:policyId) ──

async function loadByPolicy() {
  loading.value = true;
  try {
    const [policyRes, app] = await Promise.all([
      api.get<Policy & { client_customer_code: string }>(`/policies/${routePolicyId.value}`),
      commercialApplicationsApi.getByPolicy(routePolicyId.value!),
    ]);
    linkedClientCode.value = policyRes.data?.client_customer_code ?? null;
    mainPolicy.value = policyRes.data;

    if (!app) {
      // No application linked yet — fall through to the type-picker, which
      // will create one (with policy_id set) on the first Save Draft.
      await loadApplicationTypes();
      return;
    }

    recordId.value = app.id;
    formData.value = { ...app.form_data, status: app.status ?? "draft" };

    await loadApplicationTypes();
    const found = applicationTypes.value.find((t) => t.id === app.application_type_id);
    if (found) selectedApplicationType.value = found;
    if (app.application_type_id) await loadWizardConfiguration(app.application_type_id);
  } catch (err: any) {
    showError(
      "Failed to load commercial application: " +
        (err?.response?.data?.error ?? err?.message ?? "Unknown error"),
    );
  } finally {
    loading.value = false;
  }
}

// ─── Save draft ──────────────────────────────────────────────────────────────

async function saveAsDraft(silent = false) {
  if (!selectedApplicationType.value) return;
  saving.value = true;
  try {
    if (recordId.value === null) {
      const { data: created } = await commercialApplicationsApi.create({
        client_customer_code: clientCode.value,
        application_type_id: selectedApplicationType.value.id,
        form_data: formData.value,
        ...(auth.user?.username ? { created_by: auth.user.username } : {}),
        ...(isPolicyMode.value ? { policy_id: routePolicyId.value! } : {}),
        status: "draft",
      });
      recordId.value = created.id;
      if (!silent) showSuccess("Application saved as draft");
      if (isNew.value) {
        // Update URL to the real ID without remounting (account-code entry only —
        // policy-mode entry keeps its stable /commercial-application/policy/:id URL)
        router.replace({
          name: "commercial-application-wizard",
          params: { clientCode: clientCode.value, id: String(created.id) },
        });
      }
    } else {
      // Only form_data — status is intentionally omitted so saving/auto-saving
      // never downgrades an already-submitted/bound application back to draft.
      await commercialApplicationsApi.update(recordId.value, {
        form_data: formData.value,
      });
      if (!silent) showSuccess("Application saved");
    }
  } catch {
    if (!silent) showError("Failed to save application");
  } finally {
    saving.value = false;
  }
}

// ─── Auto-save (debounced) ──────────────────────────────────────────────────

let autoSaveTimer: ReturnType<typeof setTimeout> | null = null;

watch(
  formData,
  () => {
    if (!selectedApplicationType.value || saving.value) return;
    if (autoSaveTimer) clearTimeout(autoSaveTimer);
    autoSaveTimer = setTimeout(() => {
      saveAsDraft(true);
    }, 3000);
  },
  { deep: true },
);

// ─── Navigation ──────────────────────────────────────────────────────────────

async function goNext() {
  await saveAsDraft();
  if (currentStepIndex.value < wizardSteps.value.length - 1) {
    currentStep.value = String(currentStepIndex.value + 1);
  }
}

function goPrev() {
  if (currentStepIndex.value > 0) {
    currentStep.value = String(currentStepIndex.value - 1);
  }
}

// ─── Submit application ──────────────────────────────────────────────────────

async function submitApplication() {
  if (!selectedApplicationType.value) return;

  // Validate against every required section before submitting (bug #6 fix —
  // these backend endpoints existed but were never called from the wizard).
  try {
    const result = await commercialWizardApi.validateApplication(
      selectedApplicationType.value.id,
      formData.value,
    );
    if (!result.is_valid) {
      const messages = Object.values(result.errors_by_section).flat();
      toast.add({
        severity: "warn",
        summary: "Missing required information",
        detail: messages.slice(0, 6).join(" · ") + (messages.length > 6 ? ` · +${messages.length - 6} more` : ""),
        life: 10000,
      });
      return;
    }
  } catch {
    // Validation call itself failing shouldn't block submission — fall through.
  }

  saving.value = true;
  try {
    let submittedId: number;

    if (recordId.value === null) {
      const { data: created } = await commercialApplicationsApi.create({
        client_customer_code: clientCode.value,
        application_type_id: selectedApplicationType.value.id,
        form_data: formData.value,
        ...(auth.user?.username ? { created_by: auth.user.username } : {}),
        ...(isPolicyMode.value ? { policy_id: routePolicyId.value! } : {}),
        status: "draft",
      });
      recordId.value = created.id;
      submittedId = created.id;
      await commercialApplicationsApi.update(submittedId, {
        form_data: formData.value,
        status: "submitted",
      });
    } else {
      await commercialApplicationsApi.update(recordId.value, {
        form_data: formData.value,
        status: "submitted",
      });
      submittedId = recordId.value;
    }

    // Generate the Word document
    try {
      await commercialApplicationsApi.generate(submittedId, auth.user?.username);
      showSuccess("Application submitted and document generated successfully");
    } catch (genErr: any) {
      const data = genErr?.response?.data ?? {};
      const msg: string = data?.error ?? genErr?.message ?? "Unknown error";
      const logPath: string = data?.error_log ? ` (log: ${data.error_log})` : "";
      if (msg.includes("No template configured")) {
        showError(
          "Submitted, but no Word template is configured. Upload one in Application Builder.",
        );
      } else {
        toast.add({
          severity: "error",
          summary: "Document Generation Failed",
          detail: `${msg}${logPath}`,
          life: 12000,
        });
      }
    }

    router.push(`/accounts/${clientCode.value}`);
  } catch {
    showError("Failed to submit application");
  } finally {
    saving.value = false;
  }
}

// ─── Print application (policy-mode quote flow) ──────────────────────────────
// Generates the filled Word document from the application's assigned
// CommAppDocumentTemplate and downloads it — the document is also saved to
// the client's file system via the standard Document record, same as any
// other document generation.

async function printApplication() {
  if (!recordId.value) {
    showError("Save the application before generating a document.");
    return;
  }
  saving.value = true;
  try {
    // Ensure the latest form_data is persisted before generating.
    await saveAsDraft(true);
    await commercialApplicationsApi.generate(recordId.value, auth.user?.username);
    const response = await commercialApplicationsApi.download(recordId.value);
    const url = URL.createObjectURL(response.data);
    const a = document.createElement("a");
    a.href = url;
    a.download = `application_${recordId.value}.docx`;
    a.click();
    URL.revokeObjectURL(url);
    showSuccess("Application document generated");
  } catch (err: any) {
    const data = err?.response?.data ?? {};
    const msg: string = data?.error ?? err?.message ?? "Unknown error";
    if (msg.includes("No template configured")) {
      showError("No Word template is configured for this application type. Upload one in Application Builder.");
    } else {
      showError("Failed to generate document: " + msg);
    }
  } finally {
    saving.value = false;
  }
}

// ─── Bind & Issue (policy-mode only) ──────────────────────────────────────────

async function bindAndIssue() {
  if (!routePolicyId.value) return;
  binding.value = true;
  try {
    // Save the latest form_data first so nothing entered since the last Save
    // Draft is lost, then issue — the detailed wizard data already carries
    // over automatically (it IS the quote), same as Auto/Home.
    await saveAsDraft();
    await commercialApplicationsApi.bind(routePolicyId.value, {});
    formData.value = { ...formData.value, status: "bound" };
    showSuccess("Policy issued successfully");
  } catch (err: any) {
    showError(
      "Failed to issue policy: " + (err?.response?.data?.error ?? err?.message ?? "Unknown error"),
    );
  } finally {
    binding.value = false;
  }
}

// ─── Revert to quote (undo an accidental issue) ───────────────────────────────

function confirmRevertToQuote() {
  if (!routePolicyId.value) return;
  confirm.require({
    header: "Revert to Quote?",
    message:
      "This un-issues the policy and clears its commission calculation and billing ledger entries. " +
      "The quote data itself (coverages, insureds, application form) is kept. This cannot be undone " +
      "if the transaction has already been reconciled against a statement.",
    icon: "pi pi-exclamation-triangle",
    acceptLabel: "Revert to Quote",
    acceptProps: { severity: "danger" },
    rejectProps: { severity: "secondary", outlined: true },
    accept: revertToQuote,
  });
}

async function revertToQuote() {
  if (!routePolicyId.value) return;
  reverting.value = true;
  try {
    const policy = await policiesApi.revertToQuote(routePolicyId.value);
    mainPolicy.value = policy;
    formData.value = { ...formData.value, status: "draft" };
    showSuccess("Policy reverted to quote");
  } catch (err: any) {
    showError(
      "Failed to revert to quote: " + (err?.response?.data?.error ?? err?.message ?? "Unknown error"),
    );
  } finally {
    reverting.value = false;
  }
}

// ─── Lifecycle ───────────────────────────────────────────────────────────────

onMounted(async () => {
  if (isPolicyMode.value) {
    await loadByPolicy();
  } else if (isNew.value) {
    await loadApplicationTypes();
  } else {
    await loadExistingApplication();
  }
});
</script>
