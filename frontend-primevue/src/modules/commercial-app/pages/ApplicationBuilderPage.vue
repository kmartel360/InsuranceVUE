<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { useToast } from "primevue/usetoast";
import { VueDraggable } from "vue-draggable-plus";
import Stepper from "primevue/stepper";
import StepList from "primevue/steplist";
import Step from "primevue/step";
import StepPanels from "primevue/steppanels";
import StepPanel from "primevue/steppanel";
import DynamicStep from "@/components/wizard/DynamicStep.vue";
import Select from "primevue/select";
import ToggleSwitch from "primevue/toggleswitch";
import {
  commercialWizardApi,
  type CoverageTemplate,
  type TemplateSectionUI,
  type SectionComponentUI,
} from "@/services/commercialWizardApi";
import { lobApi, type LineOfBusiness } from "@/services/organizationsApi";

const toast = useToast();

// ─── State ────────────────────────────────────────────────────────────────────

const loading = ref(true);
const applicationTypes = ref<CoverageTemplate[]>([]);
const categoryFilter = ref<string | null>(null);
const linesOfBusiness = ref<LineOfBusiness[]>([]);
const lobOptions = computed(() => linesOfBusiness.value.map((l) => l.name));

const allCategories = computed(() =>
  [...new Set(applicationTypes.value.map((a) => a.category).filter(Boolean) as string[])].sort(),
);

const filteredApplicationTypes = computed(() =>
  categoryFilter.value
    ? applicationTypes.value.filter((a) => a.category === categoryFilter.value)
    : applicationTypes.value,
);
const librarySteps = ref<TemplateSectionUI[]>([]); // all steps from DB — picker source

// Wizard state
const wizardMode = ref(false);
const editingApplication = ref<CoverageTemplate | null>(null);
const applicationSteps = ref<TemplateSectionUI[]>([]); // steps in THIS application, ordered
const previewMode = ref(false);
const previewCurrentStep = ref("0");
const previewFormData = ref<Record<number, Record<string, any>>>({});
const builderCurrentStep = ref("0");

const previewCurrentStepIndex = computed(() => parseInt(previewCurrentStep.value, 10));
const isPreviewLastStep = computed(
  () =>
    applicationSteps.value.length > 0 &&
    previewCurrentStepIndex.value === applicationSteps.value.length - 1,
);

const builderCurrentStepIndex = computed(() => parseInt(builderCurrentStep.value, 10));
const isBuilderLastStep = computed(
  () =>
    applicationSteps.value.length > 0 &&
    builderCurrentStepIndex.value === applicationSteps.value.length - 1,
);

// Library steps not yet added to this application
const availableToAdd = computed(() => {
  const usedIds = new Set(applicationSteps.value.map((s) => s.id));
  return librarySteps.value.filter((s) => !usedIds.has(s.id));
});

const addStepSearch = ref("");

// Available steps filtered + grouped by category for the Add Step dialog
const availableToAddGrouped = computed(() => {
  const q = addStepSearch.value.toLowerCase();
  const list = q
    ? availableToAdd.value.filter(
        (s) => s.name.toLowerCase().includes(q) || (s.category ?? "").toLowerCase().includes(q),
      )
    : availableToAdd.value;
  const groups: Record<string, TemplateSectionUI[]> = {};
  for (const step of list) {
    const key = step.category?.trim() || "Uncategorized";
    if (!groups[key]) groups[key] = [];
    groups[key].push(step);
  }
  return Object.entries(groups).sort(([a], [b]) => {
    if (a === "Uncategorized") return 1;
    if (b === "Uncategorized") return -1;
    return a.localeCompare(b);
  });
});

function getStepFormData(stepId: number): Record<string, any> {
  if (!previewFormData.value[stepId]) previewFormData.value[stepId] = {};
  return previewFormData.value[stepId];
}

function setStepFormData(stepId: number, val: Record<string, any>): void {
  previewFormData.value[stepId] = val;
}

// Dialog state
const newApplicationDialog = ref(false);
const deleteConfirmDialog = ref(false);
const reorderDialog = ref(false);
const addStepDialog = ref(false);
const applicationToDelete = ref<CoverageTemplate | null>(null);
const editDetailsDialog = ref(false);
const editDetailsTarget = ref<CoverageTemplate | null>(null);
const editDetailsData = ref({ name: "", description: "", category: "", is_default: false });
const editDetailsSaving = ref(false);

// New application form
const applicationData = ref({
  name: "",
  code: "",
  description: "",
  category: "Commercial",
  is_default: false,
});
const selectedFile = ref<File | null>(null);
const fileInputRef = ref<HTMLInputElement | null>(null);
const formSaving = ref(false);

// ─── Coverage sections ────────────────────────────────────────────────────────

interface CoverageSection {
  code: string;
  label: string;
  description: string;
  enabled: boolean;
}

const coverageSections = ref<CoverageSection[]>([
  {
    code: "property",
    label: "1. Property Coverage",
    description: "Building, contents, equipment, and property-related coverages",
    enabled: true,
  },
  {
    code: "multi_peril",
    label: "2. Multi-Peril Coverage",
    description: "CEF, tool floater, and installation floater coverages",
    enabled: true,
  },
  {
    code: "business_interruption",
    label: "3. Business Interruption",
    description: "ALS and specified limit business income protection",
    enabled: true,
  },
  {
    code: "equipment_breakdown",
    label: "4. Equipment Breakdown",
    description: "Coverage for mechanical and electrical equipment failures",
    enabled: true,
  },
  {
    code: "crime",
    label: "5. Crime Coverage",
    description: "Employee dishonesty and crime-related coverages",
    enabled: true,
  },
  {
    code: "liability",
    label: "6. Liability Coverage",
    description: "CGL, umbrella, and additional liability coverages",
    enabled: true,
  },
  {
    code: "cyber",
    label: "7. Cyber / Privacy Breach",
    description: "Cyber liability and data breach coverage",
    enabled: true,
  },
  {
    code: "legal",
    label: "8. Legal Advice & Legal Expense",
    description: "Legal advice and expense coverage",
    enabled: true,
  },
]);

// ─── Data loading ──────────────────────────────────────────────────────────────

const loadData = async () => {
  loading.value = true;
  try {
    const [appRes, stepsRes, lobRes] = await Promise.all([
      commercialWizardApi.getCoverageTemplates({ is_active: true }),
      commercialWizardApi.getSections(),
      lobApi.list(),
    ]);

    applicationTypes.value = appRes.data.application_types ?? [];
    linesOfBusiness.value = lobRes;

    const rawSteps = (stepsRes.data.steps ?? []).sort(
      (a, b) => a.order_priority - b.order_priority,
    );

    librarySteps.value = await Promise.all(
      rawSteps.map(async (step) => {
        try {
          const childRes = await commercialWizardApi.getSectionComponents(step.id);
          return {
            ...step,
            included: true,
            children: (childRes.data.components ?? []).map((c) => ({ ...c, included: true })),
          } satisfies TemplateSectionUI;
        } catch {
          return { ...step, included: true, children: [] } satisfies TemplateSectionUI;
        }
      }),
    );
  } catch (err) {
    console.error("Failed to load application builder data", err);
    toast.add({
      severity: "error",
      summary: "Load failed",
      detail: "Could not load coverage templates.",
      life: 4000,
    });
  } finally {
    loading.value = false;
  }
};

// ─── New application dialog ────────────────────────────────────────────────────

const openNewApplicationDialog = () => {
  applicationData.value = {
    name: "",
    code: "",
    description: "",
    category: "Commercial",
    is_default: false,
  };
  selectedFile.value = null;
  newApplicationDialog.value = true;
};

const autoGenerateCode = () => {
  applicationData.value.code = applicationData.value.name
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "");
};

const onFileSelected = (evt: Event) => {
  const input = evt.target as HTMLInputElement;
  selectedFile.value = input.files?.[0] ?? null;
};

const createApplication = async () => {
  if (!applicationData.value.name.trim()) {
    toast.add({
      severity: "warn",
      summary: "Required",
      detail: "Please enter a name for the coverage template.",
      life: 3000,
    });
    return;
  }

  formSaving.value = true;
  try {
    const formData = new FormData();
    formData.append("name", applicationData.value.name);
    formData.append("code", applicationData.value.code);
    if (applicationData.value.description)
      formData.append("description", applicationData.value.description);
    if (applicationData.value.category) formData.append("category", applicationData.value.category);
    formData.append("is_default", String(applicationData.value.is_default));
    formData.append("enabled_components", JSON.stringify([]));
    if (selectedFile.value) formData.append("template_file", selectedFile.value);

    const response = await commercialWizardApi.createCoverageTemplate(formData);
    newApplicationDialog.value = false;
    await loadData();

    const newApp = applicationTypes.value.find((a) => a.id === response.data.id);
    if (newApp) editApplication(newApp);
  } catch (err) {
    const e = err as { response?: { data?: { message?: string } }; message?: string };
    toast.add({
      severity: "error",
      summary: "Create failed",
      detail: e.response?.data?.message ?? e.message ?? "Unknown error",
      life: 5000,
    });
  } finally {
    formSaving.value = false;
  }
};

// ─── Edit details dialog ──────────────────────────────────────────────────────

const openEditDetails = (app: CoverageTemplate) => {
  editDetailsTarget.value = app;
  editDetailsData.value = {
    name: app.name,
    description: app.description ?? "",
    category: app.category ?? "",
    is_default: app.is_default,
  };
  editDetailsDialog.value = true;
};

const saveEditDetails = async () => {
  if (!editDetailsTarget.value || !editDetailsData.value.name.trim()) return;
  editDetailsSaving.value = true;
  try {
    await commercialWizardApi.updateCoverageTemplate(editDetailsTarget.value.id, {
      name: editDetailsData.value.name.trim(),
      description: editDetailsData.value.description.trim() || undefined,
      category: editDetailsData.value.category.trim() || undefined,
      is_default: editDetailsData.value.is_default,
    });
    editDetailsDialog.value = false;
    await loadData();
    toast.add({
      severity: "success",
      summary: "Saved",
      detail: "Coverage template updated.",
      life: 3000,
    });
  } catch {
    toast.add({
      severity: "error",
      summary: "Save failed",
      detail: "Could not update coverage template.",
      life: 4000,
    });
  } finally {
    editDetailsSaving.value = false;
  }
};

// ─── Edit / wizard ─────────────────────────────────────────────────────────────

const editApplication = (app: CoverageTemplate) => {
  editingApplication.value = app;

  // Reset coverages
  coverageSections.value.forEach((c) => {
    c.enabled = true;
  });
  if (app.available_coverages != null && app.available_coverages.length > 0) {
    coverageSections.value.forEach((c) => {
      c.enabled = false;
    });
    app.available_coverages.forEach((code) => {
      const s = coverageSections.value.find((c) => c.code === code);
      if (s) s.enabled = true;
    });
  } else if (Array.isArray(app.available_coverages) && app.available_coverages.length === 0) {
    coverageSections.value.forEach((c) => {
      c.enabled = false;
    });
  }

  // Build applicationSteps from section_config (preferred) or legacy enabled_components
  const steps: TemplateSectionUI[] = [];
  if (app.section_config?.steps?.length) {
    for (const configStep of app.section_config.steps) {
      const lib = librarySteps.value.find((s) => s.id === configStep.step_id);
      if (!lib) continue;
      const children: SectionComponentUI[] = [];
      configStep.components.forEach((id) => {
        const c = lib.children.find((x) => x.id === id);
        if (c) children.push({ ...c, included: true });
      });
      lib.children.forEach((c) => {
        if (!children.find((x) => x.id === c.id)) children.push({ ...c, included: false });
      });
      steps.push({ ...lib, included: true, children });
    }
  } else if (app.enabled_components?.length) {
    const enabledIds = new Set(app.enabled_components);
    for (const lib of librarySteps.value) {
      if (lib.children.some((c) => enabledIds.has(c.id))) {
        steps.push({
          ...lib,
          included: true,
          children: lib.children.map((c) => ({ ...c, included: enabledIds.has(c.id) })),
        });
      }
    }
  }

  applicationSteps.value = steps;
  builderCurrentStep.value = "0";
  previewMode.value = false;
  wizardMode.value = true;
};

const closeWizard = () => {
  wizardMode.value = false;
  editingApplication.value = null;
  previewMode.value = false;
};

const togglePreviewMode = () => {
  previewMode.value = !previewMode.value;
  previewCurrentStep.value = "0";
};

// ─── Step add / remove ────────────────────────────────────────────────────────

const addStepToApp = (lib: TemplateSectionUI) => {
  applicationSteps.value.push({
    ...lib,
    included: true,
    children: lib.children.map((c) => ({ ...c, included: true })),
  });
  builderCurrentStep.value = String(applicationSteps.value.length - 1);
  addStepDialog.value = false;
};

const removeStepFromApp = (step: TemplateSectionUI) => {
  const idx = applicationSteps.value.findIndex((s) => s.id === step.id);
  if (idx === -1) return;
  applicationSteps.value.splice(idx, 1);
  builderCurrentStep.value = String(
    Math.max(0, Math.min(builderCurrentStepIndex.value, applicationSteps.value.length - 1)),
  );
};

// ─── Coverage helpers ──────────────────────────────────────────────────────────

const getCoverageConfiguration = () =>
  coverageSections.value.filter((c) => c.enabled).map((c) => c.code);

const selectAllCoverages = (value: boolean) => {
  coverageSections.value.forEach((c) => {
    c.enabled = value;
  });
};

const isCoverageScheduleStep = (step: TemplateSectionUI): boolean => {
  if (step.code === "commercial_coverage_schedule" || step.name === "Schedule of Coverage")
    return true;
  return step.children.some(
    (c) => c.code === "commercial_coverage_schedule" || c.name === "Schedule of Coverage",
  );
};

// ─── Section toggle helpers ───────────────────────────────────────────────────

const selectAllComponents = (step: TemplateSectionUI, value: boolean) => {
  step.children.forEach((c) => {
    c.included = value;
  });
};

// ─── Save configuration ────────────────────────────────────────────────────────

const saveConfiguration = async () => {
  if (!editingApplication.value) return;

  const enabledComponents: number[] = [];
  applicationSteps.value.forEach((step) => {
    step.children.forEach((comp) => {
      if (comp.included) enabledComponents.push(comp.id);
    });
  });

  const sectionConfig = {
    steps: applicationSteps.value.map((s) => ({
      step_id: s.id,
      name: s.name,
      components: s.children.filter((c) => c.included).map((c) => c.id),
    })),
  };

  try {
    await commercialWizardApi.updateCoverageTemplate(editingApplication.value.id, {
      enabled_components: enabledComponents,
      section_config: sectionConfig,
      available_coverages: getCoverageConfiguration(),
    });
    toast.add({
      severity: "success",
      summary: "Saved",
      detail: "Configuration saved successfully.",
      life: 3000,
    });
    await loadData();
    closeWizard();
  } catch (err) {
    const e = err as { response?: { data?: { message?: string } }; message?: string };
    toast.add({
      severity: "error",
      summary: "Save failed",
      detail: e.response?.data?.message ?? e.message ?? "Unknown error",
      life: 5000,
    });
  }
};

// ─── Generate placeholder reference ───────────────────────────────────────────

const generatePlaceholderReference = async (app: CoverageTemplate) => {
  try {
    const response = await commercialWizardApi.generatePlaceholderReference(app.id);
    const blob = new Blob([response.data], {
      type: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `${app.code}_placeholder_reference.docx`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  } catch (err) {
    const e = err as { response?: { data?: { message?: string } }; message?: string };
    toast.add({
      severity: "error",
      summary: "Download failed",
      detail: e.response?.data?.message ?? e.message ?? "Unknown error",
      life: 5000,
    });
  }
};

// ─── Delete ────────────────────────────────────────────────────────────────────

const deleteApplication = (app: CoverageTemplate) => {
  applicationToDelete.value = app;
  deleteConfirmDialog.value = true;
};

const confirmDelete = async () => {
  if (!applicationToDelete.value) return;
  try {
    await commercialWizardApi.deleteCoverageTemplate(applicationToDelete.value.id);
    deleteConfirmDialog.value = false;
    applicationToDelete.value = null;
    await loadData();
    toast.add({
      severity: "success",
      summary: "Deleted",
      detail: "Coverage template deleted.",
      life: 3000,
    });
  } catch (err) {
    const e = err as { response?: { data?: { message?: string } }; message?: string };
    toast.add({
      severity: "error",
      summary: "Delete failed",
      detail: e.response?.data?.message ?? e.message ?? "Unknown error",
      life: 5000,
    });
  }
};

onMounted(loadData);
</script>

<template>
  <Toast />
  <div>
    <!-- ── List View ───────────────────────────────────────────────────────── -->
    <template v-if="!wizardMode">
      <div class="flex items-start justify-between mb-6">
        <div>
          <h2 class="text-xl font-semibold text-surface-900 m-0">Coverage Template Builder</h2>
          <p class="text-sm text-surface-500 m-0 mt-0.5">
            Configure wizard steps and components for each commercial coverage template
          </p>
        </div>
        <Button label="New Coverage Template" icon="pi pi-plus" @click="openNewApplicationDialog" />
      </div>

      <Card>
        <template #content>
          <div v-if="allCategories.length" class="flex items-center gap-2 mb-3">
            <span class="text-xs text-surface-500">Filter:</span>
            <div class="flex flex-wrap gap-1">
              <Tag
                :value="'All'"
                :severity="!categoryFilter ? 'primary' : 'secondary'"
                class="cursor-pointer text-xs"
                @click="categoryFilter = null"
              />
              <Tag
                v-for="cat in allCategories"
                :key="cat"
                :value="cat"
                :severity="categoryFilter === cat ? 'primary' : 'secondary'"
                class="cursor-pointer text-xs"
                @click="categoryFilter = categoryFilter === cat ? null : cat"
              />
            </div>
          </div>
          <DataTable :value="filteredApplicationTypes" :loading="loading" size="small" row-hover>
            <Column field="name" header="Name">
              <template #body="{ data }">
                <span class="text-sm font-semibold text-surface-900">{{ data.name }}</span>
              </template>
            </Column>
            <Column field="category" header="Line of Business" style="width: 190px">
              <template #body="{ data }">
                <div class="flex items-center gap-1.5">
                  <Tag
                    v-if="data.category"
                    :value="data.category"
                    severity="secondary"
                    class="text-xs"
                  />
                  <span v-else class="text-surface-300">—</span>
                  <Tag v-if="data.is_default" value="Default" severity="success" class="text-xs" />
                </div>
              </template>
            </Column>
            <Column field="code" header="Code">
              <template #body="{ data }">
                <span class="text-sm text-surface-500">{{ data.code }}</span>
              </template>
            </Column>
            <Column field="description" header="Description">
              <template #body="{ data }">
                <span class="text-sm text-surface-700">{{ data.description ?? "—" }}</span>
              </template>
            </Column>
            <Column header="Steps" style="width: 110px">
              <template #body="{ data }">
                <Tag
                  :value="`${data.section_config?.steps?.length ?? 0} steps`"
                  severity="secondary"
                />
              </template>
            </Column>
            <Column header="Actions" style="width: 120px">
              <template #body="{ data }">
                <div class="flex items-center gap-1">
                  <Button
                    icon="pi pi-file-word"
                    size="small"
                    text
                    rounded
                    severity="info"
                    v-tooltip.top="'Generate Placeholder Reference'"
                    @click="generatePlaceholderReference(data)"
                  />
                  <Button
                    icon="pi pi-file-edit"
                    size="small"
                    text
                    rounded
                    severity="secondary"
                    v-tooltip.top="'Edit Details'"
                    @click="openEditDetails(data)"
                  />
                  <Button
                    icon="pi pi-pencil"
                    size="small"
                    text
                    rounded
                    v-tooltip.top="'Configure'"
                    @click="editApplication(data)"
                  />
                  <Button
                    icon="pi pi-trash"
                    size="small"
                    text
                    rounded
                    severity="danger"
                    v-tooltip.top="'Delete'"
                    @click="deleteApplication(data)"
                  />
                </div>
              </template>
            </Column>
            <template #empty>
              <div class="text-center py-10 text-surface-400 text-sm">
                No coverage templates found. Create one to get started.
              </div>
            </template>
          </DataTable>
        </template>
      </Card>
    </template>

    <!-- ── Wizard View ─────────────────────────────────────────────────────── -->
    <template v-else>
      <!-- Wizard header -->
      <div class="flex flex-wrap items-center gap-3 mb-4">
        <div class="flex items-center gap-2">
          <i class="pi pi-sliders-h text-surface-500" />
          <h2 class="text-xl font-semibold text-surface-900 m-0">
            Configure: {{ editingApplication?.name }}
          </h2>
        </div>
        <div class="ml-auto flex items-center gap-2">
          <Button
            label="Add Step"
            icon="pi pi-plus"
            severity="secondary"
            outlined
            :disabled="previewMode"
            @click="addStepDialog = true"
          />
          <Button
            :label="previewMode ? 'Exit Preview' : 'Preview Mode'"
            :icon="previewMode ? 'pi pi-times' : 'pi pi-eye'"
            severity="secondary"
            @click="togglePreviewMode"
          />
          <Button
            icon="pi pi-sort-alt"
            label="Reorder Steps"
            severity="secondary"
            :disabled="applicationSteps.length < 2"
            @click="reorderDialog = true"
          />
          <Button
            icon="pi pi-save"
            label="Save Configuration"
            severity="success"
            @click="saveConfiguration"
          />
          <Button icon="pi pi-times" label="Close" severity="secondary" text @click="closeWizard" />
        </div>
      </div>

      <Message v-if="previewMode" severity="info" :closable="false" class="mb-4">
        <strong>Preview Mode</strong> — this is exactly how the wizard will appear to users.
      </Message>

      <!-- ── PREVIEW MODE ──────────────────────────────────────────────── -->
      <template v-if="previewMode">
        <div
          v-if="applicationSteps.length === 0"
          class="text-center py-12 text-surface-400 text-sm"
        >
          No steps added to this coverage template.
        </div>
        <template v-else>
          <Stepper v-model:value="previewCurrentStep" class="w-full">
            <StepList>
              <Step v-for="(step, idx) in applicationSteps" :key="step.id" :value="String(idx)">
                <span class="text-sm">{{ step.name }}</span>
              </Step>
            </StepList>
            <StepPanels>
              <StepPanel
                v-for="(step, idx) in applicationSteps"
                :key="step.id"
                :value="String(idx)"
                class="p-0 pt-6"
              >
                <DynamicStep
                  :step-config="{
                    id: step.id,
                    ...(step.name ? { name: step.name } : {}),
                    ...(step.description ? { description: step.description } : {}),
                  }"
                  :modelValue="getStepFormData(step.id)"
                  :enabled-coverages="coverageSections.filter((c) => c.enabled).map((c) => c.code)"
                  :only-component-ids="step.children.filter((c) => c.included).map((c) => c.id)"
                  card-wrap
                  @update:modelValue="setStepFormData(step.id, $event)"
                />
              </StepPanel>
            </StepPanels>
          </Stepper>

          <div class="flex items-center justify-end gap-2 pt-4 border-t border-surface-200 mt-2">
            <Button
              v-if="previewCurrentStepIndex > 0"
              label="Previous"
              icon="pi pi-arrow-left"
              severity="secondary"
              outlined
              size="small"
              @click="previewCurrentStep = String(previewCurrentStepIndex - 1)"
            />
            <Button
              v-if="!isPreviewLastStep"
              label="Next"
              icon="pi pi-arrow-right"
              icon-pos="right"
              size="small"
              @click="previewCurrentStep = String(previewCurrentStepIndex + 1)"
            />
            <Button
              v-else
              label="Submit Application"
              icon="pi pi-send"
              icon-pos="right"
              size="small"
              disabled
            />
          </div>
        </template>
      </template>

      <!-- ── BUILDER MODE ──────────────────────────────────────────────── -->
      <template v-else>
        <!-- Empty state -->
        <div v-if="applicationSteps.length === 0" class="text-center py-16 text-surface-400">
          <i class="pi pi-list-check text-4xl block mb-3 opacity-40" />
          <p class="text-sm m-0">No steps added yet. Use "Add Step" above to build the wizard.</p>
        </div>

        <template v-else>
          <Stepper v-model:value="builderCurrentStep" class="w-full">
            <StepList>
              <Step v-for="(step, index) in applicationSteps" :key="step.id" :value="String(index)">
                <span class="text-sm">{{ step.name }}</span>
              </Step>
            </StepList>

            <StepPanels>
              <StepPanel
                v-for="(step, index) in applicationSteps"
                :key="step.id"
                :value="String(index)"
                class="p-0 pt-6"
              >
                <!-- Step header -->
                <div class="flex justify-between items-start mb-6">
                  <div>
                    <h3 class="text-base font-semibold text-surface-900 m-0 mb-1">
                      {{ step.name }}
                    </h3>
                    <p v-if="step.description" class="text-sm text-surface-500 m-0">
                      {{ step.description }}
                    </p>
                  </div>
                  <Button
                    icon="pi pi-trash"
                    label="Remove step"
                    severity="danger"
                    text
                    size="small"
                    v-tooltip.top="'Remove this step from the application'"
                    @click="removeStepFromApp(step)"
                  />
                </div>

                <!-- Coverage Schedule special config -->
                <div v-if="isCoverageScheduleStep(step)" class="mb-6">
                  <Message severity="info" :closable="false" class="mb-4">
                    <strong>Coverage Schedule Configuration:</strong> Select which coverage sections
                    should be available in this coverage template.
                  </Message>
                  <div class="flex items-center justify-between mb-4">
                    <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">
                      Available Coverage Sections
                    </p>
                    <div class="flex gap-2">
                      <Button
                        label="Select All"
                        size="small"
                        text
                        @click="selectAllCoverages(true)"
                      />
                      <Button
                        label="Deselect All"
                        size="small"
                        text
                        severity="secondary"
                        @click="selectAllCoverages(false)"
                      />
                    </div>
                  </div>
                  <div class="grid grid-cols-1 md:grid-cols-2 gap-3 mb-6">
                    <div
                      v-for="coverage in coverageSections"
                      :key="coverage.code"
                      :class="[
                        'flex items-center gap-3 px-4 py-3 rounded-lg border transition-colors cursor-pointer',
                        coverage.enabled
                          ? 'border-primary bg-primary/5'
                          : 'border-surface-200 bg-surface-50',
                      ]"
                      @click="coverage.enabled = !coverage.enabled"
                    >
                      <Checkbox v-model="coverage.enabled" :binary="true" @click.stop />
                      <div class="flex-1 min-w-0">
                        <p class="text-sm font-semibold text-surface-900 m-0">
                          {{ coverage.label }}
                        </p>
                        <p class="text-xs text-surface-500 m-0 mt-0.5">
                          {{ coverage.description }}
                        </p>
                      </div>
                      <Tag
                        :value="coverage.enabled ? 'Enabled' : 'Disabled'"
                        :severity="coverage.enabled ? 'success' : 'secondary'"
                        class="shrink-0"
                      />
                    </div>
                  </div>
                </div>

                <!-- Sections list -->
                <div class="flex items-center justify-between mb-3">
                  <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">
                    Components
                  </p>
                  <div class="flex gap-2">
                    <Button
                      label="Select All"
                      size="small"
                      text
                      @click="selectAllComponents(step, true)"
                    />
                    <Button
                      label="Deselect All"
                      size="small"
                      text
                      severity="secondary"
                      @click="selectAllComponents(step, false)"
                    />
                  </div>
                </div>

                <VueDraggable
                  v-model="step.children"
                  handle=".comp-drag-handle"
                  class="flex flex-col gap-2"
                  :animation="150"
                >
                  <div
                    v-for="component in step.children"
                    :key="component.id"
                    :class="[
                      'flex items-center gap-3 px-4 py-3 rounded-lg border transition-colors',
                      component.included
                        ? 'border-surface-200 bg-white'
                        : 'border-surface-100 bg-surface-50',
                    ]"
                  >
                    <i
                      class="pi pi-bars comp-drag-handle text-surface-300 cursor-grab text-sm shrink-0"
                    />
                    <Checkbox v-model="component.included" :binary="true" />
                    <div class="flex-1 min-w-0">
                      <p class="text-sm font-semibold text-surface-900 m-0">{{ component.name }}</p>
                      <p class="text-xs text-surface-500 m-0">{{ component.section_type }}</p>
                    </div>
                    <Tag
                      :value="component.included ? 'Included' : 'Excluded'"
                      :severity="component.included ? 'success' : 'secondary'"
                      class="shrink-0"
                    />
                  </div>
                </VueDraggable>

                <div
                  v-if="step.children.length === 0"
                  class="text-center py-8 text-surface-400 text-sm"
                >
                  No sections available for this step.
                </div>
              </StepPanel>
            </StepPanels>
          </Stepper>

          <!-- Builder footer -->
          <div class="flex items-center justify-between pt-4 border-t border-surface-200 mt-4">
            <div>
              <Button label="Close" severity="secondary" text @click="closeWizard" />
            </div>
            <div class="flex items-center gap-2">
              <Button
                v-if="builderCurrentStepIndex > 0"
                label="Previous"
                icon="pi pi-arrow-left"
                severity="secondary"
                outlined
                size="small"
                @click="builderCurrentStep = String(builderCurrentStepIndex - 1)"
              />
              <Button
                v-if="!isBuilderLastStep"
                label="Next"
                icon="pi pi-arrow-right"
                icon-pos="right"
                severity="secondary"
                outlined
                size="small"
                @click="builderCurrentStep = String(builderCurrentStepIndex + 1)"
              />
              <Button
                label="Save Configuration"
                icon="pi pi-save"
                severity="success"
                @click="saveConfiguration"
              />
            </div>
          </div>
        </template>
      </template>
      <!-- end builder mode -->
    </template>

    <!-- ── Add Step Dialog ────────────────────────────────────────────────── -->
    <Dialog
      v-model:visible="addStepDialog"
      header="Add Step"
      :style="{ width: '560px' }"
      modal
      :pt="{ content: { style: 'overflow-y: auto; max-height: 60vh' } }"
    >
      <div v-if="availableToAdd.length === 0" class="text-center py-8 text-surface-400 text-sm">
        All available steps have already been added to this application.
      </div>
      <template v-else>
        <!-- Search -->
        <div class="relative mb-4">
          <i
            class="pi pi-search absolute left-2.5 top-1/2 -translate-y-1/2 text-surface-400 text-xs z-10"
          />
          <InputText
            v-model="addStepSearch"
            placeholder="Search by name or category..."
            class="w-full pl-8!"
            size="small"
          />
        </div>

        <div
          v-if="availableToAddGrouped.length === 0"
          class="text-center py-6 text-surface-400 text-sm"
        >
          No steps match your search.
        </div>

        <template v-for="[group, groupSteps] in availableToAddGrouped" :key="group">
          <p
            class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2 mt-4 first:mt-0"
          >
            {{ group }}
          </p>
          <div class="flex flex-col gap-1.5 mb-2">
            <div
              v-for="step in groupSteps"
              :key="step.id"
              class="flex items-center gap-3 px-4 py-3 rounded-lg border border-surface-200 bg-white hover:bg-surface-50 transition-colors"
            >
              <div class="flex-1 min-w-0">
                <p class="text-sm font-semibold text-surface-900 m-0">{{ step.name }}</p>
                <p class="text-xs text-surface-400 m-0 mt-0.5">
                  {{ step.children.length }} section{{ step.children.length !== 1 ? "s" : "" }}
                  <template v-if="step.description"> &middot; {{ step.description }}</template>
                </p>
              </div>
              <Button label="Add" icon="pi pi-plus" size="small" @click="addStepToApp(step)" />
            </div>
          </div>
        </template>
      </template>
      <template #footer>
        <Button label="Close" severity="secondary" text @click="addStepDialog = false" />
      </template>
    </Dialog>

    <!-- ── Reorder Steps Dialog ────────────────────────────────────────────── -->
    <Dialog
      v-model:visible="reorderDialog"
      header="Reorder Wizard Steps"
      :style="{ width: '520px' }"
      modal
    >
      <p class="text-sm text-surface-500 mb-4">
        Drag steps into the order they should appear in the wizard.
      </p>
      <VueDraggable
        v-model="applicationSteps"
        handle=".drag-handle"
        :animation="150"
        class="flex flex-col gap-2"
      >
        <div
          v-for="(step, index) in applicationSteps"
          :key="step.id"
          class="flex items-center gap-3 px-4 py-3 rounded-lg border border-surface-200 bg-white"
        >
          <i class="pi pi-bars drag-handle text-surface-400 cursor-grab text-sm shrink-0" />
          <span class="text-sm font-semibold text-surface-900 flex-1"
            >{{ index + 1 }}. {{ step.name }}</span
          >
        </div>
      </VueDraggable>
      <template #footer>
        <Button label="Done" icon="pi pi-check" @click="reorderDialog = false" />
      </template>
    </Dialog>

    <!-- ── New Application Dialog ──────────────────────────────────────────── -->
    <Dialog
      v-model:visible="newApplicationDialog"
      header="New Coverage Template"
      :style="{ width: '560px' }"
      modal
      :closable="!formSaving"
    >
      <div class="flex flex-col gap-4 py-2">
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
            Template Name <span class="text-red-500">*</span>
          </label>
          <InputText
            v-model="applicationData.name"
            class="w-full"
            placeholder="e.g. Commercial General Liability"
            @input="autoGenerateCode"
          />
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Template Code</label
          >
          <InputText
            v-model="applicationData.code"
            class="w-full"
            readonly
            :pt="{ root: { class: 'bg-surface-50 cursor-not-allowed opacity-70' } }"
          />
          <p class="text-xs text-surface-400 mt-1">Auto-generated from name</p>
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Description</label
          >
          <Textarea v-model="applicationData.description" class="w-full" rows="3" auto-resize />
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Line of Business</label
          >
          <Select
            v-model="applicationData.category"
            :options="lobOptions"
            placeholder="Select a line of business"
            class="w-full"
            showClear
          />
          <p class="text-xs text-surface-400 mt-1">
            Which line of business this coverage template applies to
          </p>
        </div>
        <div
          class="flex items-center justify-between rounded-lg border border-surface-200 px-3 py-2.5"
        >
          <div>
            <p class="text-sm text-surface-700 font-medium m-0">Set as default</p>
            <p class="text-xs text-surface-400 m-0">
              The default template is used automatically for this line of business. Only one
              template per line of business can be default.
            </p>
          </div>
          <ToggleSwitch v-model="applicationData.is_default" input-id="new-app-is-default" />
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
            Word Template (.docx / .pdf)
          </label>
          <div class="flex items-center gap-3">
            <Button
              label="Choose File"
              icon="pi pi-upload"
              severity="secondary"
              @click="fileInputRef?.click()"
            />
            <span
              :class="['text-sm', selectedFile ? 'text-surface-700' : 'text-surface-400 italic']"
            >
              {{ selectedFile ? selectedFile.name : "No file chosen" }}
            </span>
          </div>
          <input
            ref="fileInputRef"
            type="file"
            accept=".docx,.pdf"
            class="hidden"
            @change="onFileSelected"
          />
          <p class="text-xs text-surface-400 mt-1">
            Optional — only needed if this template generates a Word/PDF document
          </p>
        </div>
      </div>
      <template #footer>
        <Button
          label="Cancel"
          severity="secondary"
          text
          @click="newApplicationDialog = false"
          :disabled="formSaving"
        />
        <Button
          label="Create & Configure"
          icon="pi pi-check"
          :loading="formSaving"
          @click="createApplication"
        />
      </template>
    </Dialog>

    <!-- ── Edit Details Dialog ────────────────────────────────────────────── -->
    <Dialog
      v-model:visible="editDetailsDialog"
      header="Edit Coverage Template"
      :style="{ width: '500px' }"
      modal
      :closable="!editDetailsSaving"
    >
      <div class="flex flex-col gap-4 py-2">
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Name <span class="text-red-500">*</span></label
          >
          <InputText
            v-model="editDetailsData.name"
            class="w-full"
            placeholder="Coverage template name"
          />
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Description</label
          >
          <Textarea v-model="editDetailsData.description" class="w-full" rows="3" auto-resize />
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Line of Business</label
          >
          <Select
            v-model="editDetailsData.category"
            :options="lobOptions"
            placeholder="Select a line of business"
            class="w-full"
            showClear
          />
        </div>
        <div
          class="flex items-center justify-between rounded-lg border border-surface-200 px-3 py-2.5"
        >
          <div>
            <p class="text-sm text-surface-700 font-medium m-0">Set as default</p>
            <p class="text-xs text-surface-400 m-0">
              The default template is used automatically for this line of business. Only one
              template per line of business can be default.
            </p>
          </div>
          <ToggleSwitch v-model="editDetailsData.is_default" input-id="edit-app-is-default" />
        </div>
      </div>
      <template #footer>
        <Button
          label="Cancel"
          severity="secondary"
          text
          @click="editDetailsDialog = false"
          :disabled="editDetailsSaving"
        />
        <Button
          label="Save"
          icon="pi pi-check"
          :loading="editDetailsSaving"
          @click="saveEditDetails"
        />
      </template>
    </Dialog>

    <!-- ── Delete Confirmation Dialog ──────────────────────────────────────── -->
    <Dialog
      v-model:visible="deleteConfirmDialog"
      header="Confirm Delete"
      :style="{ width: '460px' }"
      modal
    >
      <div class="flex items-start gap-3 py-2">
        <i class="pi pi-exclamation-triangle text-2xl text-red-500 shrink-0 mt-0.5" />
        <p class="text-sm text-surface-700 m-0">
          Are you sure you want to delete coverage template
          <strong>&ldquo;{{ applicationToDelete?.name }}&rdquo;</strong>? This action cannot be
          undone.
        </p>
      </div>
      <template #footer>
        <Button label="Cancel" severity="secondary" text @click="deleteConfirmDialog = false" />
        <Button label="Delete" icon="pi pi-trash" severity="danger" @click="confirmDelete" />
      </template>
    </Dialog>
  </div>
</template>
