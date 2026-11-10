<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { useRouter, useRoute } from "vue-router";
import { useToast } from "primevue/usetoast";
import Drawer from "primevue/drawer";
import Select from "primevue/select";
import InputText from "primevue/inputtext";
import Textarea from "primevue/textarea";
import Button from "primevue/button";
import Dialog from "primevue/dialog";
import Tag from "primevue/tag";
import Skeleton from "primevue/skeleton";
import Checkbox from "primevue/checkbox";
import { VueDraggable } from "vue-draggable-plus";
import DynamicStep from "@/components/wizard/DynamicStep.vue";
import CompactLayoutSettings from "@/components/wizard/CompactLayoutSettings.vue";
import {
  commercialWizardApi,
  type RawStep,
  type RawComponent,
  type FormComponent,
  type LibraryComponent,
  type FieldDef,
} from "@/services/commercialWizardApi";

const router = useRouter();
const route = useRoute();
const toast = useToast();

const stepId = computed(() => Number(route.params.stepId));

// ─── State ─────────────────────────────────────────────────────────────────────

const loading = ref(true);
const step = ref<HydratedStep | null>(null);
const libraryComponents = ref<LibraryComponent[]>([]);

const drawerOpen = ref(false);
const isDragOver = ref(false);
const searchQuery = ref("");

const previewMode = ref(false);
const previewData = ref<Record<string, any>>({});

// Step edit dialog
const stepDialog = ref(false);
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

// Delete confirm
const deleteStepDialog = ref(false);

// ─── Types ─────────────────────────────────────────────────────────────────────

interface HydratedStep extends RawStep {
  children: (RawComponent & { field_schema?: FormComponent["field_schema"] })[];
}

// ─── Constants ─────────────────────────────────────────────────────────────────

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
  { label: "Property Locations", value: "property_locations" },
];

const widthOptions = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12].map((n) => ({
  label: `${n}/12`,
  value: n,
}));

const operatorOptions = [
  { label: "Equals", value: "equals" },
  { label: "Not Equals", value: "not_equals" },
  { label: "Is True/Yes", value: "truthy" },
  { label: "Is False/No", value: "falsy" },
];

// ─── Computed ──────────────────────────────────────────────────────────────────

const filteredLibrary = computed(() => {
  const q = searchQuery.value.toLowerCase();
  if (!q) return libraryComponents.value;
  return libraryComponents.value.filter(
    (c) => c.name.toLowerCase().includes(q) || (c.code ?? "").toLowerCase().includes(q),
  );
});

// library items not already added to this step
const availableLibrary = computed(() => {
  if (!step.value) return filteredLibrary.value;
  const usedIds = new Set(step.value.children.map((c) => c.id));
  return filteredLibrary.value.filter((c) => !usedIds.has(c.id));
});

// ─── Data loading ──────────────────────────────────────────────────────────────

const loadData = async () => {
  loading.value = true;
  try {
    const [stepsRes, libRes] = await Promise.all([
      commercialWizardApi.getSections(),
      commercialWizardApi.getComponents(),
    ]);
    const raw = (stepsRes.data.steps ?? []).find((s) => s.id === stepId.value);
    if (!raw) {
      toast.add({ severity: "error", summary: "Not found", detail: "Step not found.", life: 3000 });
      router.push({ name: "admin-step-builder" });
      return;
    }
    const childRes = await commercialWizardApi.getSectionComponents(raw.id);
    step.value = { ...raw, children: childRes.data.components ?? [] };
    libraryComponents.value = libRes.data.components ?? [];
  } catch {
    toast.add({
      severity: "error",
      summary: "Load failed",
      detail: "Could not load step.",
      life: 4000,
    });
  } finally {
    loading.value = false;
  }
};

// ─── Drag & Drop (library → step) ─────────────────────────────────────────────

const onDragStart = (evt: DragEvent, component: LibraryComponent) => {
  evt.dataTransfer!.effectAllowed = "copy";
  evt.dataTransfer!.setData("componentId", String(component.id));
};

const onDragOver = (evt: DragEvent) => {
  evt.preventDefault();
  isDragOver.value = true;
};

const onDragLeave = () => {
  isDragOver.value = false;
};

const onDrop = async (evt: DragEvent) => {
  evt.preventDefault();
  isDragOver.value = false;
  const componentId = parseInt(evt.dataTransfer!.getData("componentId"));
  if (!componentId) return;
  const comp = libraryComponents.value.find((c) => c.id === componentId);
  if (comp) await linkComponent(comp);
};

// ─── Section linking ───────────────────────────────────────────────────────────

const linkComponent = async (comp: LibraryComponent) => {
  if (!step.value) return;
  try {
    await commercialWizardApi.linkComponent(step.value.id, comp.id, {
      order_position: (step.value.children?.length ?? 0) + 1,
      is_required: false,
    });
    await loadData();
    toast.add({
      severity: "success",
      summary: "Added",
      detail: `"${comp.name}" added.`,
      life: 2500,
    });
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Could not add component.",
      life: 3000,
    });
  }
};

const unlinkComponent = async (comp: RawComponent) => {
  if (!step.value) return;
  try {
    await commercialWizardApi.unlinkComponent(step.value.id, comp.id);
    await loadData();
    toast.add({
      severity: "success",
      summary: "Removed",
      detail: `"${comp.name}" removed.`,
      life: 2500,
    });
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Could not remove component.",
      life: 3000,
    });
  }
};

// ─── Section-level conditional logic ─────────────────────────────────────────

const sectionCondOperatorOptions = [
  { label: "Equals", value: "equals" },
  { label: "Not Equals", value: "not_equals" },
  { label: "Is True/Yes", value: "truthy" },
  { label: "Is False/No", value: "falsy" },
];

const toggleSectionConditional = (comp: RawComponent) => {
  const c = comp as any;
  if (!c._showConditional && !comp.conditional_logic) {
    comp.conditional_logic = { field: "", operator: "equals", value: "" };
  }
  c._showConditional = !c._showConditional;
};

const getSectionConditional = (comp: RawComponent) => {
  if (!comp.conditional_logic)
    comp.conditional_logic = { field: "", operator: "equals", value: "" };
  return comp.conditional_logic!;
};

const saveSectionConditional = async (comp: RawComponent) => {
  if (!step.value) return;
  try {
    await commercialWizardApi.linkComponent(step.value.id, comp.id, {
      conditional_logic: comp.conditional_logic ?? null,
    });
    (comp as any)._showConditional = false;
    toast.add({
      severity: "success",
      summary: "Saved",
      detail: "Section condition saved.",
      life: 2500,
    });
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Could not save condition.",
      life: 3000,
    });
  }
};

const removeSectionConditional = async (comp: RawComponent) => {
  if (!step.value) return;
  try {
    await commercialWizardApi.linkComponent(step.value.id, comp.id, { conditional_logic: null });
    comp.conditional_logic = null;
    (comp as any)._showConditional = false;
    toast.add({
      severity: "success",
      summary: "Removed",
      detail: "Section condition removed.",
      life: 2500,
    });
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Could not remove condition.",
      life: 3000,
    });
  }
};

// ─── Step edit ─────────────────────────────────────────────────────────────────

const openStepEditDialog = () => {
  if (!step.value) return;
  stepData.value = { ...step.value };
  stepDialog.value = true;
};

const saveStep = async () => {
  if (!stepData.value.name?.trim() || !step.value) return;
  await commercialWizardApi.updateSection(step.value.id, stepData.value);
  toast.add({ severity: "success", summary: "Saved", detail: "Step updated.", life: 2500 });
  stepDialog.value = false;
  await loadData();
};

const doDeleteStep = async () => {
  if (!step.value) return;
  await commercialWizardApi.deleteSection(step.value.id);
  toast.add({ severity: "success", summary: "Deleted", detail: "Component deleted.", life: 2500 });
  router.push({ name: "admin-step-builder" });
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

const openComponentDialog = (existing?: LibraryComponent | RawComponent) => {
  if (existing) {
    const copy = JSON.parse(JSON.stringify(existing)) as LibraryComponent & {
      field_schema: { fields: (FieldDef & { optionsStr?: string; showConditions?: boolean })[] };
    };
    if (!copy.field_schema) copy.field_schema = { fields: [] };
    copy.field_schema.fields.forEach((f) => {
      if (Array.isArray(f.options))
        (f as FieldDef & { optionsStr?: string }).optionsStr = f.options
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
    is_active: componentData.value.is_active !== false,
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
      const res = await commercialWizardApi.createComponent(payload);
      // auto-link newly created section to this step
      if (step.value && res.data?.id) {
        await commercialWizardApi.linkComponent(step.value.id, res.data.id, {
          order_position: (step.value.children?.length ?? 0) + 1,
          is_required: false,
        });
      }
      toast.add({
        severity: "success",
        summary: "Created",
        detail: "Component created and added.",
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

// Types whose key is never used for storage — stays in sync with field_resolver.py's
// _LAYOUT_ONLY_FIELD_TYPES and schemas.py's FormComponentSchema._LAYOUT_ONLY_FIELD_TYPES.
const LAYOUT_ONLY_TYPES = ["label", "heading", "divider", "vdivider", "break"];
const isLayoutOnly = (type?: string) => LAYOUT_ONLY_TYPES.includes(type ?? "");

const autoFillFieldName = (field: FieldDef) => {
  if (!field.name && !isLayoutOnly(field.type)) {
    const slug = field.label
      .toLowerCase()
      .replace(/[^a-z0-9]/g, "_")
      .replace(/_+/g, "_")
      .replace(/^_|_$/g, "");
    field.name = slug;
    field.key = slug;
  }
};

// Layout-only fields (label/heading/divider/etc.) have no storage key — they
// must never be offered as a condition's controlling field.
const getFieldsBeforeIndex = (idx: number) =>
  componentData.value.field_schema.fields
    .slice(0, idx)
    .filter((f) => (f.key || f.name) && !isLayoutOnly(f.type))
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
    <div class="flex items-start justify-between gap-4 shrink-0">
      <div class="flex items-center gap-3">
        <Button
          icon="pi pi-arrow-left"
          severity="secondary"
          text
          rounded
          @click="router.push({ name: 'admin-step-builder' })"
        />
        <div>
          <h2 class="text-2xl font-bold text-surface-900 m-0">
            {{ loading ? "…" : (step?.name ?? "Step") }}
          </h2>
          <p v-if="step?.description" class="text-sm text-surface-500 m-0 mt-0.5">
            {{ step.description }}
          </p>
          <p v-else-if="!loading" class="text-sm text-surface-400 m-0 mt-0.5">No description</p>
        </div>
      </div>
      <div class="flex items-center gap-2 shrink-0">
        <Button
          :label="previewMode ? 'Edit Mode' : 'Preview'"
          :icon="previewMode ? 'pi pi-pencil' : 'pi pi-eye'"
          severity="secondary"
          size="small"
          :disabled="loading"
          @click="previewMode = !previewMode"
        />
        <Button
          label="Edit Step"
          icon="pi pi-pencil"
          severity="secondary"
          outlined
          size="small"
          :disabled="loading"
          @click="openStepEditDialog"
        />
        <Button
          label="Delete"
          icon="pi pi-trash"
          severity="danger"
          outlined
          size="small"
          :disabled="loading"
          @click="deleteStepDialog = true"
        />
      </div>
    </div>

    <!-- ── Loading ─────────────────────────────────────────────────────────── -->
    <div v-if="loading" class="space-y-3">
      <Skeleton height="60px" border-radius="8px" />
      <Skeleton height="60px" border-radius="8px" />
      <Skeleton height="60px" border-radius="8px" />
    </div>

    <!-- ── Preview mode ────────────────────────────────────────────────────── -->
    <div v-else-if="previewMode" class="flex-1 overflow-y-auto">
      <div>
        <div class="mb-3 flex items-center gap-2">
          <Tag severity="warn" value="Preview" />
          <span class="text-xs text-surface-500"
            >This is a live render of the step using real form components.</span
          >
        </div>
        <DynamicStep
          v-if="step"
          v-model="previewData"
          :step-config="{
            id: step.id,
            name: step.name,
            ...(step.description ? { description: step.description } : {}),
          }"
          :only-component-ids="step.children.map((c) => c.id)"
          card-wrap
        />
        <div v-else class="text-center py-10 text-surface-400 text-sm">No step data.</div>
      </div>
    </div>

    <!-- ── Edit mode ───────────────────────────────────────────────────────── -->
    <template v-else>
      <!-- Toolbar -->
      <div class="flex items-center justify-between shrink-0">
        <p class="text-sm text-surface-500 m-0">
          <span class="font-semibold text-surface-900">{{ step?.children.length ?? 0 }}</span>
          component{{ (step?.children.length ?? 0) !== 1 ? "s" : "" }} in this step
        </p>
        <div class="flex items-center gap-2">
          <Button
            label="Add Existing Component"
            icon="pi pi-book"
            severity="secondary"
            outlined
            size="small"
            @click="drawerOpen = true"
          />
          <Button
            label="Create New Component"
            icon="pi pi-plus"
            size="small"
            @click="openComponentDialog()"
          />
        </div>
      </div>

      <!-- Components list -->
      <div
        class="flex-1 overflow-y-auto rounded-xl border-2 border-dashed transition-colors p-3"
        :class="
          isDragOver ? 'border-primary-400 bg-primary-50' : 'border-surface-200 bg-surface-50'
        "
        @dragover="onDragOver"
        @dragleave="onDragLeave"
        @drop="onDrop"
      >
        <!-- Empty state -->
        <div
          v-if="step && step.children.length === 0"
          class="flex flex-col items-center justify-center h-full min-h-32 text-surface-400"
        >
          <i class="pi pi-inbox text-3xl mb-2 opacity-40" />
          <p class="text-sm font-semibold m-0">No components yet</p>
          <p class="text-xs m-0 mt-1">
            Drag from the library, or
            <button
              class="text-primary underline border-none bg-transparent cursor-pointer p-0"
              @click="drawerOpen = true"
            >
              open the library
            </button>
          </p>
        </div>

        <!-- Draggable section cards -->
        <VueDraggable
          v-else-if="step"
          v-model="step.children"
          handle=".section-drag-handle"
          :animation="150"
          class="flex flex-col gap-2"
        >
          <div
            v-for="comp in step.children"
            :key="comp.id"
            class="bg-white border border-surface-200 rounded-lg shadow-sm overflow-hidden"
          >
            <div class="flex items-center gap-3 px-3 py-2.5">
              <i
                class="section-drag-handle pi pi-bars text-surface-300 text-sm shrink-0 cursor-grab"
              />
              <i class="pi pi-file-edit text-surface-400 text-sm shrink-0" />
              <div class="flex-1 min-w-0">
                <p class="text-sm font-semibold text-surface-900 m-0">{{ comp.name }}</p>
                <p class="text-xs text-surface-500 m-0 mt-0.5">
                  {{ comp.section_type ?? "form" }}
                  <template v-if="(comp as any).field_schema?.fields?.length">
                    &middot; {{ (comp as any).field_schema.fields.length }} field(s)
                  </template>
                  <Tag
                    v-if="comp.conditional_logic"
                    value="Conditional"
                    severity="warn"
                    class="ml-1 text-[10px]"
                  />
                </p>
              </div>
              <div class="flex items-center gap-1 shrink-0">
                <Button
                  icon="pi pi-eye"
                  :severity="comp.conditional_logic ? 'warn' : 'secondary'"
                  text
                  rounded
                  size="small"
                  v-tooltip.top="
                    comp.conditional_logic ? 'Edit section condition' : 'Add section condition'
                  "
                  @click="toggleSectionConditional(comp)"
                />
                <Button
                  icon="pi pi-pencil"
                  severity="secondary"
                  text
                  rounded
                  size="small"
                  v-tooltip.top="'Edit component definition'"
                  @click="openComponentDialog(comp as LibraryComponent)"
                />
                <Button
                  icon="pi pi-times"
                  severity="danger"
                  text
                  rounded
                  size="small"
                  v-tooltip.top="'Remove from step'"
                  @click="unlinkComponent(comp)"
                />
              </div>
            </div>
            <!-- Section conditional row -->
            <div
              v-if="(comp as any)._showConditional"
              class="bg-amber-50 border-t border-amber-100 px-4 py-2"
            >
              <div class="flex items-center gap-2 flex-wrap">
                <i class="pi pi-eye-slash text-amber-500 text-xs" />
                <span class="text-xs font-semibold text-amber-700">Show section only when:</span>
                <InputText
                  v-model="getSectionConditional(comp).field"
                  placeholder="Field key…"
                  class="text-xs!"
                  size="small"
                  style="width: 160px"
                />
                <Select
                  v-model="getSectionConditional(comp).operator"
                  :options="sectionCondOperatorOptions"
                  option-label="label"
                  option-value="value"
                  class="text-xs!"
                  size="small"
                  style="width: 130px"
                />
                <InputText
                  v-if="!['truthy', 'falsy'].includes(getSectionConditional(comp).operator ?? '')"
                  v-model="getSectionConditional(comp).value"
                  placeholder="e.g. Yes"
                  class="text-xs!"
                  size="small"
                  style="width: 120px"
                />
                <Button
                  label="Save"
                  icon="pi pi-check"
                  size="small"
                  @click="saveSectionConditional(comp)"
                />
                <Button
                  icon="pi pi-trash"
                  severity="danger"
                  text
                  rounded
                  size="small"
                  v-tooltip.top="'Remove condition'"
                  @click="removeSectionConditional(comp)"
                />
              </div>
            </div>
          </div>
        </VueDraggable>
      </div>
    </template>

    <!-- ── Section Library Drawer ─────────────────────────────────────────── -->
    <Drawer
      v-model:visible="drawerOpen"
      position="right"
      :style="{ width: '360px' }"
      header="Component Library"
    >
      <div class="flex flex-col gap-3 h-full">
        <div class="relative shrink-0">
          <i
            class="pi pi-search absolute left-2.5 top-1/2 -translate-y-1/2 text-surface-400 text-xs z-10"
          />
          <InputText
            v-model="searchQuery"
            placeholder="Search components..."
            class="w-full pl-8!"
            size="small"
          />
        </div>

        <div class="flex-1 overflow-y-auto space-y-2">
          <div
            v-for="comp in availableLibrary"
            :key="comp.id"
            draggable="true"
            class="flex items-center gap-3 bg-white border border-surface-200 rounded-lg px-3 py-2.5 cursor-grab hover:bg-surface-50 hover:border-surface-300 transition-colors select-none"
            @dragstart="onDragStart($event, comp)"
            @dblclick="linkComponent(comp)"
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
                v-tooltip.top="'Add to step'"
                @click.stop="linkComponent(comp)"
              />
            </div>
          </div>

          <div v-if="availableLibrary.length === 0" class="text-center py-8 text-surface-400">
            <i class="pi pi-check-circle text-2xl block mb-2 opacity-40" />
            <p class="text-xs m-0">All components already added</p>
          </div>
        </div>

        <Button
          label="Create New Component"
          icon="pi pi-plus"
          class="w-full shrink-0"
          severity="secondary"
          outlined
          @click="openComponentDialog()"
        />
      </div>
    </Drawer>

    <!-- ── Edit Step Dialog ──────────────────────────────────────────────── -->
    <Dialog
      v-model:visible="stepDialog"
      header="Edit Step"
      :style="{ width: '460px' }"
      modal
      :draggable="false"
    >
      <div class="space-y-4 pt-2">
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Name <span class="text-red-500">*</span></label
          >
          <InputText v-model="stepData.name" class="w-full" />
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Category</label
          >
          <InputText
            v-model="stepData.category"
            class="w-full"
            placeholder="e.g. Customer Information"
          />
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Description</label
          >
          <Textarea v-model="stepData.description" class="w-full" rows="3" auto-resize />
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Code (read-only)</label
          >
          <InputText :model-value="stepData.code" class="w-full bg-surface-50" readonly />
        </div>
      </div>
      <template #footer>
        <Button label="Cancel" severity="secondary" text @click="stepDialog = false" />
        <Button label="Save" icon="pi pi-check" @click="saveStep" />
      </template>
    </Dialog>

    <!-- ── Delete Confirm ────────────────────────────────────────────────── -->
    <Dialog
      v-model:visible="deleteStepDialog"
      header="Delete Step"
      :style="{ width: '400px' }"
      modal
      :draggable="false"
    >
      <p class="text-sm text-surface-700 m-0">
        Are you sure you want to delete <strong>{{ step?.name }}</strong
        >? This will remove all component assignments from this step, but will not delete the
        components themselves.
      </p>
      <template #footer>
        <Button label="Cancel" severity="secondary" text @click="deleteStepDialog = false" />
        <Button label="Delete" icon="pi pi-trash" severity="danger" @click="doDeleteStep" />
      </template>
    </Dialog>

    <!-- ── Component Dialog ───────────────────────────────────── -->
    <Dialog
      v-model:visible="componentDialog"
      :header="componentData.id ? 'Edit Component' : 'Create Component'"
      :style="{ width: '900px', maxWidth: '95vw' }"
      modal
      :draggable="false"
    >
      <div class="space-y-4 pt-2">
        <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Name <span class="text-red-500">*</span></label
            >
            <InputText v-model="componentData.name" class="w-full" placeholder="Component name" />
          </div>
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Code</label
            >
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
              >Type</label
            >
            <Select
              v-model="componentData.section_type"
              :options="sectionTypes"
              option-label="label"
              option-value="value"
              class="w-full"
            />
          </div>
        </div>

        <div
          v-if="
            ['form', 'form_group', 'checkbox_group', 'textarea'].includes(
              componentData.section_type ?? '',
            )
          "
        >
          <label
            for="step-component-layout"
            class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Layout</label
          >
          <Select
            input-id="step-component-layout"
            :model-value="componentData.field_schema.layout ?? 'standard'"
            :options="[
              { label: 'Standard', value: 'standard' },
              { label: 'Compact', value: 'compact' },
            ]"
            option-label="label"
            option-value="value"
            class="w-full"
            @update:model-value="componentData.field_schema.layout = $event"
          />
        </div>

        <CompactLayoutSettings
          v-if="
            componentData.field_schema.layout === 'compact' &&
            ['form', 'form_group', 'checkbox_group', 'textarea'].includes(
              componentData.section_type ?? '',
            )
          "
          v-model:columns="componentData.field_schema.compactColumns"
          v-model:groups="componentData.field_schema.groups"
          :fields="componentData.field_schema.fields"
        />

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
                      <Select
                        v-else-if="['checkbox', 'checkbox_group'].includes(field.type)"
                        :input-id="`checkbox-label-${idx}`"
                        :aria-label="`Label position for ${field.label || field.name || idx + 1}`"
                        :model-value="field.checkboxLabelPosition ?? 'default'"
                        :options="[
                          { label: 'Default', value: 'default' },
                          { label: 'Left', value: 'left' },
                          { label: 'Right', value: 'right' },
                        ]"
                        option-label="label"
                        option-value="value"
                        class="w-full"
                        size="small"
                        @update:model-value="
                          $event === 'default'
                            ? delete field.checkboxLabelPosition
                            : (field.checkboxLabelPosition = $event)
                        "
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
