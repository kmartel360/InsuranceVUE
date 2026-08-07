<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { useToast } from "primevue/usetoast";
import Drawer from "primevue/drawer";
import Select from "primevue/select";
import InputText from "primevue/inputtext";
import Textarea from "primevue/textarea";
import Button from "primevue/button";
import Dialog from "primevue/dialog";
import Tag from "primevue/tag";
import Message from "primevue/message";
import Skeleton from "primevue/skeleton";
import Checkbox from "primevue/checkbox";
import {
  commercialWizardApi,
  type RawStep,
  type RawComponent,
  type FormComponent,
  type LibraryComponent,
  type FieldDef,
} from "@/services/commercialWizardApi";

const toast = useToast();

// ─── State ─────────────────────────────────────────────────────────────────────

const loading = ref(true);
const steps = ref<HydratedStep[]>([]);
const libraryComponents = ref<LibraryComponent[]>([]);
// tracks which top-level component is the target for library quick-add
const selectedStepId = ref<number | null>(null);

const drawerOpen = ref(false);
const isDragOver = ref<number | null>(null); // step id being hovered
const searchQuery = ref("");

// Step dialog
const stepDialog = ref(false);
const stepEditMode = ref(false);
const stepData = ref<Partial<RawStep>>({});

// Component dialog
const componentDialog = ref(false);
const componentData = ref<
  Partial<LibraryComponent> & {
    field_schema: {
      type?: string;
      fields: (FieldDef & { optionsStr?: string; showConditions?: boolean })[];
    };
  }
>({
  name: "",
  code: "",
  section_type: "form",
  field_schema: { fields: [] },
});

// Delete step confirm
const deleteStepDialog = ref(false);
const stepToDelete = ref<HydratedStep | null>(null);

// ─── Types ─────────────────────────────────────────────────────────────────────

interface HydratedStep extends RawStep {
  children: (RawComponent & { field_schema?: FormComponent["field_schema"] })[];
}

// ─── Constants ────────────────────────────────────────────────────────────────

const fieldTypes = [
  { label: "Text", value: "text" },
  { label: "Number", value: "number" },
  { label: "Currency", value: "currency" },
  { label: "Date", value: "date" },
  { label: "Email", value: "email" },
  { label: "Phone", value: "tel" },
  { label: "Checkbox", value: "checkbox" },
  { label: "Switch", value: "switch" },
  { label: "Select", value: "select" },
  { label: "Radio Group", value: "radio" },
  { label: "Textarea", value: "textarea" },
  { label: "Label (Display Only)", value: "label" },
  { label: "Line Break", value: "break" },
  { label: "Divider (—)", value: "divider" },
];

const sectionTypes = [
  { label: "Form", value: "form" },
  { label: "Form Group", value: "form_group" },
  { label: "Table", value: "table" },
  { label: "Checkbox Group", value: "checkbox_group" },
  { label: "Repeater", value: "repeater" },
];

const widthOptions = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12].map((n) => ({ label: `${n}/12`, value: n }));

const operatorOptions = [
  { label: "Equals", value: "equals" },
  { label: "Not Equals", value: "not_equals" },
  { label: "Is True/Yes", value: "truthy" },
  { label: "Is False/No", value: "falsy" },
];

// ─── Computed ─────────────────────────────────────────────────────────────────

const filteredLibrary = computed(() => {
  if (!searchQuery.value) return libraryComponents.value;
  const q = searchQuery.value.toLowerCase();
  return libraryComponents.value.filter(
    (c) => c.name.toLowerCase().includes(q) || (c.code ?? "").toLowerCase().includes(q),
  );
});

const gridSearch = ref("");

const filteredSteps = computed(() => {
  if (!gridSearch.value) return steps.value;
  const q = gridSearch.value.toLowerCase();
  return steps.value.filter(
    (s) =>
      s.name.toLowerCase().includes(q) ||
      (s.description ?? "").toLowerCase().includes(q) ||
      (s.category ?? "").toLowerCase().includes(q),
  );
});

// Steps grouped by category for the left panel
const groupedSteps = computed(() => {
  const groups: Record<string, HydratedStep[]> = {};
  for (const step of filteredSteps.value) {
    const key = step.category?.trim() || "Uncategorized";
    if (!groups[key]) groups[key] = [];
    groups[key].push(step);
  }
  // Sort groups alphabetically, Uncategorized last
  return Object.entries(groups).sort(([a], [b]) => {
    if (a === "Uncategorized") return 1;
    if (b === "Uncategorized") return -1;
    return a.localeCompare(b);
  });
});

// All distinct categories (for autocomplete)
const allCategories = computed(() =>
  [...new Set(steps.value.map((s) => s.category).filter(Boolean) as string[])].sort(),
);

const activeStep = computed(
  () => steps.value.find((s) => s.id === selectedStepId.value) ?? null,
);

// ─── Data loading ──────────────────────────────────────────────────────────────

const loadData = async () => {
  loading.value = true;
  try {
    const [stepsRes, libRes] = await Promise.all([
      commercialWizardApi.getSections(),
      commercialWizardApi.getComponents(),
    ]);

    const rawSteps = (stepsRes.data.steps ?? []).sort(
      (a, b) => a.order_priority - b.order_priority,
    );

    const hydrated: HydratedStep[] = await Promise.all(
      rawSteps.map(async (step) => {
        try {
          const childRes = await commercialWizardApi.getSectionComponents(step.id);
          return { ...step, children: childRes.data.components ?? [] };
        } catch {
          return { ...step, children: [] };
        }
      }),
    );

    steps.value = hydrated;
    libraryComponents.value = libRes.data.components ?? [];

    if (hydrated.length > 0 && !selectedStepId.value) {
      selectedStepId.value = hydrated[0].id;
    }
  } catch (err) {
    console.error("VisualBuilder load failed", err);
    toast.add({
      severity: "error",
      summary: "Load failed",
      detail: "Could not load wizard configuration.",
      life: 4000,
    });
  } finally {
    loading.value = false;
  }
};

// ─── Drag & Drop ──────────────────────────────────────────────────────────────

const onDragStart = (evt: DragEvent, component: LibraryComponent) => {
  evt.dataTransfer!.effectAllowed = "copy";
  evt.dataTransfer!.setData("componentId", String(component.id));
};

const onDragOver = (evt: DragEvent, stepId: number) => {
  evt.preventDefault();
  isDragOver.value = stepId;
};

const onDragLeave = () => {
  isDragOver.value = null;
};

const onDrop = async (evt: DragEvent, step: HydratedStep) => {
  evt.preventDefault();
  isDragOver.value = null;
  const componentId = parseInt(evt.dataTransfer!.getData("componentId"));
  if (!componentId) return;
  const comp = libraryComponents.value.find((c) => c.id === componentId);
  if (comp) await linkComponent(comp, step);
};

// ─── Component linking ────────────────────────────────────────────────────────

const linkComponent = async (comp: LibraryComponent, step: HydratedStep | null) => {
  const target = step ?? activeStep.value;
  if (!target) return;
  try {
    await commercialWizardApi.linkComponent(target.id, comp.id, {
      order_position: (target.children?.length ?? 0) + 1,
      is_required: false,
    });
    await loadData();
    toast.add({
      severity: "success",
      summary: "Added",
      detail: `"${comp.name}" added to ${target.name}.`,
      life: 2500,
    });
  } catch (err) {
    console.error("Link failed", err);
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Could not add component.",
      life: 3000,
    });
  }
};

const unlinkComponent = async (step: HydratedStep, comp: LibraryComponent) => {
  try {
    await commercialWizardApi.unlinkComponent(step.id, comp.id);
    await loadData();
    toast.add({
      severity: "success",
      summary: "Removed",
      detail: `"${comp.name}" removed.`,
      life: 2500,
    });
  } catch (err) {
    console.error("Unlink failed", err);
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Could not remove component.",
      life: 3000,
    });
  }
};

// ─── Step management ──────────────────────────────────────────────────────────

const openStepDialog = (step?: HydratedStep) => {
  stepEditMode.value = !!step;
  stepData.value = step ? { ...step } : { name: "", description: "", category: "", code: "", order_priority: 0 };
  stepDialog.value = true;
};

const autoGenerateStepCode = () => {
  if (!stepEditMode.value && stepData.value.name) {
    stepData.value.code = stepData.value.name
      .toLowerCase()
      .replace(/[^a-z0-9\s-]/g, "")
      .replace(/\s+/g, "_")
      .replace(/_+/g, "_")
      .replace(/^_+|_+$/g, "");
  }
};

const saveStep = async () => {
  if (!stepData.value.name?.trim()) return;

  const payload = { ...stepData.value };

  if (stepEditMode.value) {
    await commercialWizardApi.updateSection(stepData.value.id!, payload);
    toast.add({ severity: "success", summary: "Saved", detail: "Step updated.", life: 2500 });
  } else {
    const sorted = [...steps.value].sort((a, b) => a.order_priority - b.order_priority);
    if (sorted.length >= 2) {
      payload.order_priority = sorted[sorted.length - 2].order_priority - 5;
    } else {
      payload.order_priority = (sorted[sorted.length - 1]?.order_priority ?? 0) + 10;
    }
    await commercialWizardApi.createSection(payload);
    toast.add({ severity: "success", summary: "Created", detail: "New step added.", life: 2500 });
  }

  stepDialog.value = false;
  await loadData();
};

const confirmDeleteStep = (step: HydratedStep) => {
  stepToDelete.value = step;
  deleteStepDialog.value = true;
};

const doDeleteStep = async () => {
  if (!stepToDelete.value) return;
  await commercialWizardApi.deleteSection(stepToDelete.value.id);
  deleteStepDialog.value = false;
  toast.add({ severity: "success", summary: "Deleted", detail: "Component removed.", life: 2500 });
  if (selectedStepId.value === stepToDelete.value.id) {
    selectedStepId.value = null;
  }
  await loadData();
  if (!selectedStepId.value && steps.value.length) {
    selectedStepId.value = steps.value[0].id;
  }
};

// ─── Component CRUD ────────────────────────────────────────────────────────────

const resetComponentData = () => {
  componentData.value = {
    name: "",
    code: "",
    description: "",
    section_type: "form",
    field_schema: { version: "1.0", fields: [] },
  };
};

const openComponentDialog = (existing?: LibraryComponent) => {
  if (existing) {
    const copy = JSON.parse(JSON.stringify(existing)) as LibraryComponent & {
      field_schema: { fields: (FieldDef & { optionsStr?: string; showConditions?: boolean })[] };
    };
    if (!copy.field_schema) copy.field_schema = { fields: [] };
    // Hydrate UI helpers
    const hydratedFields = copy.field_schema.fields as (FieldDef & {
      optionsStr?: string;
      showConditions?: boolean;
    })[];
    hydratedFields.forEach((f) => {
      if (Array.isArray(f.options))
        f.optionsStr = f.options
          .map((o) => (typeof o === "string" ? o : (o.value ?? o.label ?? "")))
          .join(", ");
    });
    componentData.value = copy as typeof componentData.value;
  } else {
    resetComponentData();
  }
  componentDialog.value = true;
};

const saveComponent = async () => {
  if (!componentData.value.name?.trim()) return;

  if (!componentData.value.code) {
    componentData.value.code =
      "commercial_" + componentData.value.name.toLowerCase().replace(/[^a-z0-9]/g, "_");
  }

  if (componentData.value.section_type === "checkbox_group") {
    componentData.value.field_schema.type = "checkbox_group";
  } else {
    componentData.value.field_schema.type = "form_group";
  }

  // Process fields
  const processedFields = componentData.value.field_schema.fields.map((f) => {
    const clean = { ...f } as FieldDef & { optionsStr?: string; showConditions?: boolean };
    if (clean.optionsStr) {
      clean.options = clean.optionsStr
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean)
        .map((v) => ({ label: v, value: v }));
    }
    delete clean.optionsStr;
    delete clean.showConditions;
    if (clean.conditional && !clean.conditional.operator) clean.conditional.operator = "equals";
    return clean;
  });

  const payload: Partial<LibraryComponent> = {
    name: componentData.value.name,
    code: componentData.value.code,
    section_type: componentData.value.section_type ?? "form",
    description: componentData.value.description ?? "",
    field_schema: { ...componentData.value.field_schema, fields: processedFields },
    default_props: componentData.value.default_props ?? {},
    placeholder_map: componentData.value.placeholder_map ?? {},
    is_active: componentData.value.is_active !== false,
    ...(componentData.value.icon ? { icon: componentData.value.icon } : {}),
    ...(componentData.value.vue_component_name
      ? { vue_component_name: componentData.value.vue_component_name }
      : {}),
  };

  try {
    if (componentData.value.id) {
      await commercialWizardApi.updateComponent(componentData.value.id, payload);
      toast.add({
        severity: "success",
        summary: "Saved",
        detail: "Component updated.",
        life: 2500,
      });
    } else {
      await commercialWizardApi.createComponent(payload);
      toast.add({
        severity: "success",
        summary: "Created",
        detail: "Component created.",
        life: 2500,
      });
    }
    componentDialog.value = false;
    await loadData();
  } catch (err: unknown) {
    const e = err as {
      response?: { data?: { errors?: unknown; message?: string } };
      message?: string;
    };
    console.error("Save component failed", err);
    toast.add({
      severity: "error",
      summary: "Save failed",
      detail: JSON.stringify(e.response?.data?.errors) || e.message || "Unknown error",
      life: 5000,
    });
  }
};

// ─── Field management ─────────────────────────────────────────────────────────

const addField = () => {
  componentData.value.field_schema.fields.push({
    key: "",
    name: "",
    label: "",
    type: "text",
    required: false,
    md: 12,
  } as FieldDef);
};

const removeField = (idx: number) => {
  componentData.value.field_schema.fields.splice(idx, 1);
};

const moveFieldUp = (idx: number) => {
  if (idx === 0) return;
  const arr = componentData.value.field_schema.fields;
  [arr[idx], arr[idx - 1]] = [arr[idx - 1], arr[idx]];
};

const moveFieldDown = (idx: number) => {
  const arr = componentData.value.field_schema.fields;
  if (idx === arr.length - 1) return;
  [arr[idx], arr[idx + 1]] = [arr[idx + 1], arr[idx]];
};

const addCondition = (field: FieldDef) => {
  field.conditional = { field: "", operator: "equals", value: "" };
  (field as FieldDef & { showConditions: boolean }).showConditions = true;
};

const removeCondition = (field: FieldDef) => {
  delete field.conditional;
  delete (field as FieldDef & { showConditions?: boolean }).showConditions;
};

const autoFillFieldName = (field: FieldDef) => {
  if (!field.name || field.name === "") {
    const slug = field.label
      .toLowerCase()
      .replace(/[^a-z0-9]/g, "_")
      .replace(/_+/g, "_")
      .replace(/^_|_$/g, "");
    field.name = slug;
    field.key = slug;
  }
};

const getFieldsBeforeIndex = (idx: number) =>
  componentData.value.field_schema.fields
    .slice(0, idx)
    .filter((f) => f.key || f.name)
    .map((f) => {
      const id = f.key || f.name || "";
      return { label: f.label || id, value: id };
    });

// ─── Lifecycle ────────────────────────────────────────────────────────────────

onMounted(loadData);
</script>

<template>
  <div class="h-full flex flex-col gap-4">
    <!-- ── Page header ──────────────────────────────────────────────────────── -->
    <div class="flex items-start justify-between gap-4">
      <div>
        <h2 class="text-2xl font-bold text-surface-900 m-0">Form Component Builder</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">
          Build top-level components and assign form sections to each one
        </p>
      </div>
      <div class="flex items-center gap-2 shrink-0">
        <Button
          label="Section Library"
          icon="pi pi-book"
          severity="secondary"
          size="small"
          @click="drawerOpen = true"
        />
        <Button label="New Component" icon="pi pi-plus" size="small" @click="openStepDialog()" />
      </div>
    </div>

    <!-- ── Loading skeleton ─────────────────────────────────────────────────── -->
    <div v-if="loading" class="space-y-3">
      <Skeleton height="40px" border-radius="8px" />
      <Skeleton height="200px" border-radius="8px" />
    </div>

    <!-- ── Empty state ──────────────────────────────────────────────────────── -->
    <div
      v-else-if="steps.length === 0"
      class="flex-1 flex flex-col items-center justify-center text-center py-16 text-surface-400 border-2 border-dashed border-surface-200 rounded-xl"
    >
      <i class="pi pi-layout text-5xl mb-4 opacity-40" />
      <p class="text-sm m-0 font-semibold">No components created yet</p>
      <p class="text-xs m-0 mt-1 text-surface-400">Create a top-level component to get started</p>
      <Button
        label="New Component"
        icon="pi pi-plus"
        size="small"
        class="mt-4"
        @click="openStepDialog()"
      />
    </div>

    <!-- ── Two-panel layout ─────────────────────────────────────────────────── -->
    <div v-else class="flex gap-4 min-h-0 flex-1">

      <!-- Left: searchable component list -->
      <div class="w-72 shrink-0 flex flex-col gap-3 min-h-0">
        <div class="relative shrink-0">
          <i class="pi pi-search absolute left-2.5 top-1/2 -translate-y-1/2 text-surface-400 text-xs z-10" />
          <InputText v-model="gridSearch" placeholder="Search components..." class="w-full pl-8!" size="small" />
        </div>

        <div class="flex-1 overflow-y-auto pr-0.5">
          <template v-for="([group, groupSteps]) in groupedSteps" :key="group">
            <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider px-1 mt-3 mb-1.5 first:mt-0">{{ group }}</p>
            <div class="space-y-1.5 mb-1">
              <div
                v-for="step in groupSteps"
                :key="step.id"
                :class="[
                  'group flex items-start gap-2.5 px-3 py-2.5 rounded-xl border cursor-pointer transition-colors',
                  selectedStepId === step.id
                    ? 'border-primary-300 bg-primary-50'
                    : 'border-surface-200 bg-white hover:bg-surface-50',
                ]"
                @click="selectedStepId = step.id"
              >
                <i class="pi pi-th-large text-surface-400 text-sm shrink-0 mt-0.5" />
                <div class="flex-1 min-w-0">
                  <p class="text-sm font-semibold text-surface-900 m-0 truncate">{{ step.name }}</p>
                  <p v-if="step.description" class="text-xs text-surface-500 m-0 mt-0.5 truncate">{{ step.description }}</p>
                  <Tag
                    :value="`${step.children.length} section${step.children.length !== 1 ? 's' : ''}`"
                    severity="secondary"
                    class="mt-1.5"
                  />
                </div>
                <div class="flex items-center gap-0.5 opacity-0 group-hover:opacity-100 transition-opacity shrink-0">
                  <Button icon="pi pi-pencil" severity="secondary" text rounded size="small" v-tooltip.top="'Edit'" @click.stop="openStepDialog(step)" />
                  <Button icon="pi pi-trash" severity="danger" text rounded size="small" v-tooltip.top="'Delete'" @click.stop="confirmDeleteStep(step)" />
                </div>
              </div>
            </div>
          </template>

          <div v-if="groupedSteps.length === 0" class="text-center py-8 text-surface-400">
            <i class="pi pi-search text-2xl block mb-2 opacity-40" />
            <p class="text-xs m-0">No components match</p>
          </div>
        </div>
      </div>

      <!-- Right: selected component detail -->
      <div class="flex-1 min-h-0 flex flex-col">
        <!-- Nothing selected -->
        <div
          v-if="!activeStep"
          class="flex-1 flex flex-col items-center justify-center text-center text-surface-400 border-2 border-dashed border-surface-200 rounded-xl"
        >
          <i class="pi pi-arrow-left text-3xl mb-3 opacity-40" />
          <p class="text-sm font-semibold m-0">Select a component</p>
          <p class="text-xs m-0 mt-1">Click a component on the left to configure its sections</p>
        </div>

        <!-- Component detail -->
        <template v-else>
          <!-- Detail header -->
          <div class="flex items-start justify-between gap-4 mb-4 shrink-0">
            <div>
              <h3 class="text-base font-semibold text-surface-900 m-0">{{ activeStep.name }}</h3>
              <p v-if="activeStep.description" class="text-sm text-surface-500 m-0 mt-0.5">{{ activeStep.description }}</p>
            </div>
            <div class="flex items-center gap-1.5 shrink-0">
              <Button icon="pi pi-pencil" severity="secondary" outlined size="small" label="Edit" @click="openStepDialog(activeStep)" />
              <Button icon="pi pi-trash" severity="danger" outlined size="small" label="Delete" @click="confirmDeleteStep(activeStep)" />
            </div>
          </div>

          <!-- Edit mode: drop zone + section cards -->
          <template v-else>
            <div
              class="flex-1 min-h-0 overflow-y-auto rounded-xl border-2 border-dashed transition-colors p-3 space-y-2"
              :class="isDragOver === activeStep.id ? 'border-primary-400 bg-primary-50' : 'border-surface-200 bg-surface-50'"
              @dragover="onDragOver($event, activeStep.id)"
              @dragleave="onDragLeave"
              @drop="onDrop($event, activeStep)"
            >
              <div
                v-for="comp in activeStep.children"
                :key="comp.id"
                class="flex items-center gap-3 bg-white border border-surface-200 rounded-lg px-3 py-2.5 shadow-sm"
              >
                <i class="pi pi-file-edit text-surface-400 text-sm shrink-0" />
                <div class="flex-1 min-w-0">
                  <p class="text-sm font-semibold text-surface-900 m-0">{{ comp.name }}</p>
                  <p class="text-xs text-surface-500 m-0 mt-0.5">
                    {{ comp.section_type ?? "form" }}
                    <template v-if="(comp as any).field_schema?.fields?.length">
                      &middot; {{ (comp as any).field_schema.fields.length }} field(s)
                    </template>
                  </p>
                </div>
                <div class="flex items-center gap-1 shrink-0">
                  <Button icon="pi pi-pencil" severity="secondary" text rounded size="small" v-tooltip.top="'Edit section definition'" @click="openComponentDialog(comp as LibraryComponent)" />
                  <Button icon="pi pi-times" severity="danger" text rounded size="small" v-tooltip.top="'Remove from component'" @click="unlinkComponent(activeStep, comp as LibraryComponent)" />
                </div>
              </div>

              <div v-if="activeStep.children.length === 0" class="flex flex-col items-center justify-center py-10 text-surface-400">
                <i class="pi pi-inbox text-3xl mb-2 opacity-40" />
                <p class="text-xs m-0">
                  Drag a section here or
                  <button class="text-primary cursor-pointer underline border-none bg-transparent p-0" @click="drawerOpen = true">open library</button>
                </p>
              </div>
            </div>

            <div class="mt-3 flex justify-end shrink-0">
              <Button label="Add Section" icon="pi pi-plus" severity="secondary" size="small" text @click="drawerOpen = true" />
            </div>
          </template>
        </template>
      </div>
    </div>

    <!-- ── Section Library Drawer ─────────────────────────────────────────── -->
    <Drawer
      v-model:visible="drawerOpen"
      position="right"
      :style="{ width: '360px' }"
      header="Section Library"
    >
      <div class="flex flex-col gap-3 h-full">
        <!-- Target indicator -->
        <div
          v-if="activeStep"
          class="flex items-center gap-2 px-3 py-2 rounded-lg bg-primary-50 border border-primary-100 text-xs text-primary"
        >
          <i class="pi pi-arrow-right" />
          Adding to: <span class="font-semibold">{{ activeStep.name }}</span>
        </div>
        <div
          v-else
          class="flex items-center gap-2 px-3 py-2 rounded-lg bg-surface-100 text-xs text-surface-500"
        >
          <i class="pi pi-info-circle" />
          Click a component card first to set the target
        </div>

        <!-- Search -->
        <div class="relative">
          <i
            class="pi pi-search absolute left-2.5 top-1/2 -translate-y-1/2 text-surface-400 text-xs z-10"
          />
          <InputText
            v-model="searchQuery"
            placeholder="Search sections..."
            class="w-full pl-8!"
            size="small"
          />
        </div>

        <!-- Section cards -->
        <div class="flex-1 overflow-y-auto space-y-2">
          <div
            v-for="comp in filteredLibrary"
            :key="comp.id"
            draggable="true"
            class="flex items-center gap-3 bg-white border border-surface-200 rounded-lg px-3 py-2.5 cursor-grab hover:bg-surface-50 hover:border-surface-300 transition-colors select-none"
            @dragstart="onDragStart($event, comp)"
            @dblclick="linkComponent(comp, activeStep)"
          >
            <i class="pi pi-file text-surface-400 text-sm shrink-0" />
            <div class="flex-1 min-w-0">
              <p class="text-sm font-semibold text-surface-900 m-0 truncate">{{ comp.name }}</p>
              <p class="text-xs text-surface-400 m-0 mt-0.5">{{ comp.section_type ?? "form" }}</p>
            </div>
            <div class="flex items-center gap-1 shrink-0">
              <Button
                icon="pi pi-pencil"
                severity="secondary"
                text
                rounded
                size="small"
                v-tooltip.top="'Edit definition'"
                @click.stop="openComponentDialog(comp)"
              />
              <Button
                icon="pi pi-plus-circle"
                severity="primary"
                text
                rounded
                size="small"
                v-tooltip.top="'Add to selected component'"
                :disabled="!activeStep"
                @click.stop="linkComponent(comp, activeStep)"
              />
            </div>
          </div>

          <div v-if="filteredLibrary.length === 0" class="text-center py-8 text-surface-400">
            <i class="pi pi-search text-2xl block mb-2 opacity-40" />
            <p class="text-xs m-0">No sections found</p>
          </div>
        </div>

        <!-- Create new section -->
        <Button
          label="Create New Section"
          icon="pi pi-plus"
          class="w-full"
          severity="secondary"
          outlined
          @click="openComponentDialog()"
        />
      </div>
    </Drawer>

    <!-- ── Component Dialog (create/edit top-level component) ───────────────── -->
    <Dialog
      v-model:visible="stepDialog"
      :header="stepEditMode ? 'Edit Component' : 'New Component'"
      :style="{ width: '460px' }"
      modal
      :draggable="false"
    >
      <div class="space-y-4 pt-2">
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
            Component Name <span class="text-red-500">*</span>
          </label>
          <InputText
            v-model="stepData.name"
            placeholder="e.g. Business Information"
            class="w-full"
            @input="autoGenerateStepCode"
          />
        </div>

        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
            Category
          </label>
          <AutoComplete
            v-model="stepData.category"
            :suggestions="allCategories.filter(c => !stepData.category || c.toLowerCase().includes((stepData.category as string).toLowerCase()))"
            placeholder="e.g. Customer Information, Coverage, Location"
            class="w-full"
            :pt="{ root: { class: 'w-full' }, input: { class: 'w-full' } }"
          />
          <p class="text-xs text-surface-400 mt-1">Groups components in the library for easier browsing</p>
        </div>

        <div>
          <Textarea
            v-model="stepData.description"
            placeholder="Optional description of this step"
            class="w-full"
            rows="3"
            auto-resize
          />
        </div>

        <div v-if="stepEditMode">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
            Code (read-only)
          </label>
          <InputText :model-value="stepData.code" class="w-full bg-surface-50" readonly />
          <p class="text-xs text-surface-400 mt-1">Cannot be changed after creation.</p>
        </div>

        <Message v-else severity="info" :closable="false" class="text-xs">
          Code will be auto-generated from name.
        </Message>
      </div>

      <template #footer>
        <Button label="Cancel" severity="secondary" text @click="stepDialog = false" />
        <Button label="Save" icon="pi pi-check" @click="saveStep" />
      </template>
    </Dialog>

    <!-- ── Delete Step Confirm ──────────────────────────────────────────────── -->
    <Dialog
      v-model:visible="deleteStepDialog"
      header="Delete Component"
      :style="{ width: '400px' }"
      modal
      :draggable="false"
    >
      <p class="text-sm text-surface-700 m-0">
        Are you sure you want to delete
        <strong>{{ stepToDelete?.name }}</strong
        >? This will also remove all component assignments from this component.
      </p>
      <template #footer>
        <Button label="Cancel" severity="secondary" text @click="deleteStepDialog = false" />
        <Button label="Delete" icon="pi pi-trash" severity="danger" @click="doDeleteStep" />
      </template>
    </Dialog>

    <!-- ── Component Dialog ─────────────────────────────────────────────────── -->
    <Dialog
      v-model:visible="componentDialog"
      :header="componentData.id ? 'Edit Component' : 'Create Component'"
      :style="{ width: '900px', maxWidth: '95vw' }"
      modal
      :draggable="false"
      :closable="true"
    >
      <div class="space-y-4 pt-2">
        <!-- Basic info -->
        <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >
              Name <span class="text-red-500">*</span>
            </label>
            <InputText v-model="componentData.name" class="w-full" placeholder="Component name" />
          </div>
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >
              Code
            </label>
            <InputText
              v-model="componentData.code"
              class="w-full"
              placeholder="auto-generated"
              :disabled="!!componentData.id"
            />
          </div>
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >
              Type
            </label>
            <Select
              v-model="componentData.section_type"
              :options="sectionTypes"
              option-label="label"
              option-value="value"
              class="w-full"
            />
          </div>
        </div>

        <!-- Fields table -->
        <div>
          <div class="flex items-center justify-between mb-2">
            <span class="text-sm font-semibold text-surface-700">Fields</span>
            <Button
              label="Add Field"
              icon="pi pi-plus"
              size="small"
              severity="secondary"
              @click="addField"
            />
          </div>

          <div class="border rounded-lg overflow-hidden">
            <table class="w-full text-xs">
              <thead class="bg-surface-50 border-b border-surface-200">
                <tr>
                  <th
                    class="text-left px-2 py-2 font-semibold text-surface-500 uppercase tracking-wider w-[20%]"
                  >
                    Label
                  </th>
                  <th
                    class="text-left px-2 py-2 font-semibold text-surface-500 uppercase tracking-wider w-[15%]"
                  >
                    Name (key)
                  </th>
                  <th
                    class="text-left px-2 py-2 font-semibold text-surface-500 uppercase tracking-wider w-[13%]"
                  >
                    Type
                  </th>
                  <th
                    class="text-left px-2 py-2 font-semibold text-surface-500 uppercase tracking-wider w-[14%]"
                  >
                    Options (CSV)
                  </th>
                  <th
                    class="text-left px-2 py-2 font-semibold text-surface-500 uppercase tracking-wider w-[9%]"
                  >
                    Width
                  </th>
                  <th
                    class="text-center px-2 py-2 font-semibold text-surface-500 uppercase tracking-wider w-[7%]"
                  >
                    Req.
                  </th>
                  <th
                    class="text-left px-2 py-2 font-semibold text-surface-500 uppercase tracking-wider w-[14%]"
                  >
                    Visibility
                  </th>
                  <th
                    class="text-center px-2 py-2 font-semibold text-surface-500 uppercase tracking-wider w-[8%]"
                  >
                    Sort
                  </th>
                  <th
                    class="text-center px-2 py-2 font-semibold text-surface-500 uppercase tracking-wider w-[7%]"
                  ></th>
                </tr>
              </thead>
              <tbody>
                <template v-for="(field, idx) in componentData.field_schema.fields" :key="idx">
                  <tr class="border-b border-surface-100 hover:bg-surface-50">
                    <td class="px-1 py-1">
                      <InputText
                        v-model="field.label"
                        class="w-full text-xs!"
                        size="small"
                        placeholder="Label"
                        @update:model-value="autoFillFieldName(field)"
                      />
                    </td>
                    <td class="px-1 py-1">
                      <InputText
                        v-model="field.name"
                        class="w-full text-xs!"
                        size="small"
                        placeholder="field_name"
                      />
                    </td>
                    <td class="px-1 py-1">
                      <Select
                        v-model="field.type"
                        :options="fieldTypes"
                        option-label="label"
                        option-value="value"
                        class="w-full text-xs!"
                        size="small"
                      />
                    </td>
                    <td class="px-1 py-1">
                      <InputText
                        v-if="['select', 'radio'].includes(field.type)"
                        v-model="(field as FieldDef & { optionsStr?: string }).optionsStr"
                        class="w-full text-xs!"
                        size="small"
                        placeholder="Yes, No"
                      />
                      <span v-else class="text-surface-300 text-xs px-1">—</span>
                    </td>
                    <td class="px-1 py-1">
                      <Select
                        v-model="field.md"
                        :options="widthOptions"
                        option-label="label"
                        option-value="value"
                        class="w-full text-xs!"
                        size="small"
                      />
                    </td>
                    <td class="px-1 py-1 text-center">
                      <Checkbox v-model="field.required" :binary="true" />
                    </td>
                    <td class="px-1 py-1">
                      <Tag
                        v-if="field.conditional"
                        value="Cond."
                        severity="warn"
                        class="cursor-pointer text-[10px]"
                        @click="
                          (field as FieldDef & { showConditions?: boolean }).showConditions = !(
                            field as FieldDef & { showConditions?: boolean }
                          ).showConditions
                        "
                      />
                      <Button
                        v-else
                        label="Add rule"
                        severity="secondary"
                        text
                        size="small"
                        @click="addCondition(field)"
                      />
                    </td>
                    <td class="px-1 py-1 text-center whitespace-nowrap">
                      <Button
                        icon="pi pi-chevron-up"
                        severity="secondary"
                        text
                        rounded
                        size="small"
                        :disabled="idx === 0"
                        @click="moveFieldUp(idx)"
                      />
                      <Button
                        icon="pi pi-chevron-down"
                        severity="secondary"
                        text
                        rounded
                        size="small"
                        :disabled="idx === componentData.field_schema.fields.length - 1"
                        @click="moveFieldDown(idx)"
                      />
                    </td>
                    <td class="px-1 py-1 text-center">
                      <Button
                        icon="pi pi-trash"
                        severity="danger"
                        text
                        rounded
                        size="small"
                        @click="removeField(idx)"
                      />
                    </td>
                  </tr>

                  <!-- Conditional visibility row -->
                  <tr
                    v-if="
                      field.conditional &&
                      (field as FieldDef & { showConditions?: boolean }).showConditions
                    "
                    class="bg-amber-50 border-b border-amber-100"
                  >
                    <td colspan="9" class="px-3 py-2">
                      <div class="flex items-center gap-2 flex-wrap">
                        <i class="pi pi-eye-slash text-amber-500 text-xs" />
                        <span class="text-xs font-semibold text-amber-700">Show only when:</span>
                        <Select
                          v-model="field.conditional.field"
                          :options="getFieldsBeforeIndex(idx)"
                          option-label="label"
                          option-value="value"
                          placeholder="Field…"
                          class="text-xs!"
                          size="small"
                          style="width: 160px"
                        />
                        <Select
                          v-model="field.conditional.operator"
                          :options="operatorOptions"
                          option-label="label"
                          option-value="value"
                          class="text-xs!"
                          size="small"
                          style="width: 130px"
                        />
                        <InputText
                          v-if="!['truthy', 'falsy'].includes(field.conditional.operator ?? '')"
                          v-model="field.conditional.value"
                          placeholder="e.g. Yes"
                          class="text-xs!"
                          size="small"
                          style="width: 120px"
                        />
                        <Button
                          icon="pi pi-trash"
                          severity="danger"
                          text
                          rounded
                          size="small"
                          v-tooltip.top="'Remove condition'"
                          @click="removeCondition(field)"
                        />
                      </div>
                    </td>
                  </tr>
                </template>

                <tr v-if="componentData.field_schema.fields.length === 0">
                  <td colspan="9" class="text-center text-surface-400 py-6 text-xs">
                    No fields. Click "Add Field" to start.
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <template #footer>
        <Button label="Cancel" severity="secondary" text @click="componentDialog = false" />
        <Button
          :label="componentData.id ? 'Save Changes' : 'Create Component'"
          icon="pi pi-check"
          severity="success"
          @click="saveComponent"
        />
      </template>
    </Dialog>
  </div>
</template>
