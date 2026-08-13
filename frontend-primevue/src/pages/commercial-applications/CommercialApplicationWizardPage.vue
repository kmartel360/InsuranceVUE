<template>
  <!-- ── Loading ─────────────────────────────────────────────────────────────── -->
  <div v-if="loading" class="flex flex-col items-center justify-center py-20 gap-4">
    <ProgressSpinner style="width: 50px; height: 50px" />
    <p class="text-sm text-surface-500 m-0">Loading application…</p>
  </div>

  <!-- ── Application Type Selection (new-app only) ────────────────────────── -->
  <div v-else-if="isNew && !selectedApplicationType" class="max-w-3xl mx-auto space-y-6">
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

    <div class="flex justify-end pt-2">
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
          @click="saveAsDraft"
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
            v-else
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
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import Button from "primevue/button";
import Tag from "primevue/tag";
import Stepper from "primevue/stepper";
import StepList from "primevue/steplist";
import Step from "primevue/step";
import StepPanels from "primevue/steppanels";
import StepPanel from "primevue/steppanel";
import ProgressSpinner from "primevue/progressspinner";
import { useAuthStore } from "@/stores/auth";
import { commercialApplicationsApi } from "@/services/commercialApplicationsApi";
import {
  commercialWizardApi,
  type ApplicationType,
  type WizardConfigStep,
} from "@/services/commercialWizardApi";
import DynamicStep from "@/components/wizard/DynamicStep.vue";
import CommAppSignoffPicker from "@/components/wizard/CommAppSignoffPicker.vue";

// ─── Router / route ──────────────────────────────────────────────────────────

const route = useRoute();
const router = useRouter();
const toast = useToast();
const auth = useAuthStore();

// ─── Route params ────────────────────────────────────────────────────────────

const clientCode = computed(() => route.params.clientCode as string);
const applicationId = computed(() => route.params.id as string);
const isNew = computed(() => applicationId.value === "new");

// ─── State ───────────────────────────────────────────────────────────────────

const loading = ref(false);
const configLoading = ref(false);
const saving = ref(false);

const applicationTypes = ref<ApplicationType[]>([]);
const selectedTypeId = ref<number | null>(null);
const selectedApplicationType = ref<ApplicationType | null>(null);
// Synthetic step_id for the always-last sign-off step (never from DB)
const SIGNOFF_STEP_ID = -1;

const wizardSteps = ref<WizardConfigStep[]>([]);

const currentStep = ref("0");
const formData = ref<Record<string, any>>({ status: "draft" });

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
  } catch (err: any) {
    showError(
      "Failed to load wizard configuration: " +
        (err?.response?.data?.error ?? err?.message ?? "Unknown error"),
    );
  } finally {
    configLoading.value = false;
  }
}

// ─── Load existing application ────────────────────────────────────────────────

async function loadExistingApplication() {
  loading.value = true;
  try {
    const { data: app } = await commercialApplicationsApi.get(Number(applicationId.value));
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

// ─── Save draft ──────────────────────────────────────────────────────────────

async function saveAsDraft() {
  if (!selectedApplicationType.value) return;
  saving.value = true;
  console.log("[saveAsDraft] formData.value:", JSON.parse(JSON.stringify(formData.value)));
  try {
    if (isNew.value) {
      const { data: created } = await commercialApplicationsApi.create({
        client_customer_code: clientCode.value,
        application_type_id: selectedApplicationType.value.id,
        form_data: formData.value,
        ...(auth.user?.username ? { created_by: auth.user.username } : {}),
        status: "draft",
      });
      showSuccess("Application saved as draft");
      // Update URL to the real ID without remounting
      router.replace({
        name: "commercial-application-wizard",
        params: { clientCode: clientCode.value, id: String(created.id) },
      });
    } else {
      await commercialApplicationsApi.update(Number(applicationId.value), {
        form_data: formData.value,
        status: "draft",
      });
      showSuccess("Application saved");
    }
  } catch {
    showError("Failed to save application");
  } finally {
    saving.value = false;
  }
}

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
  saving.value = true;
  console.log("[submitApplication] formData.value:", JSON.parse(JSON.stringify(formData.value)));
  try {
    let submittedId: number;

    if (isNew.value) {
      const { data: created } = await commercialApplicationsApi.create({
        client_customer_code: clientCode.value,
        application_type_id: selectedApplicationType.value.id,
        form_data: formData.value,
        ...(auth.user?.username ? { created_by: auth.user.username } : {}),
        status: "draft",
      });
      submittedId = created.id;
    } else {
      await commercialApplicationsApi.update(Number(applicationId.value), {
        form_data: formData.value,
        status: "submitted",
      });
      submittedId = Number(applicationId.value);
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

// ─── Lifecycle ───────────────────────────────────────────────────────────────

onMounted(async () => {
  if (isNew.value) {
    await loadApplicationTypes();
  } else {
    await loadExistingApplication();
  }
});
</script>
