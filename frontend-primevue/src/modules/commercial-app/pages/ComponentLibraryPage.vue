<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import InputText from "primevue/inputtext";
import Select from "primevue/select";
import Button from "primevue/button";
import Dialog from "primevue/dialog";
import Tag from "primevue/tag";
import Skeleton from "primevue/skeleton";
import Checkbox from "primevue/checkbox";
import ToggleSwitch from "primevue/toggleswitch";
import {
  commercialWizardApi,
  type LibraryComponent,
  type FieldDef,
} from "@/services/commercialWizardApi";

const toast = useToast();
const router = useRouter();

// ─── State ─────────────────────────────────────────────────────────────────────

const loading = ref(true);
const components = ref<LibraryComponent[]>([]);
const search = ref("");
const categoryFilter = ref<string | null>(null);
const allCategories = ref<string[]>([]);
const showInactive = ref(false);

const componentDialog = ref(false);
const deleteDialog = ref(false);
const permanentDeleteDialog = ref(false);
const componentToDelete = ref<LibraryComponent | null>(null);

const componentData = ref<
  Partial<LibraryComponent> & {
    field_schema: {
      type?: string;
      fields: (FieldDef & { optionsStr?: string; showConditions?: boolean })[];
    };
  }
>({ name: "", code: "", section_type: "form", field_schema: { fields: [] } });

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

const filtered = computed(() => {
  const q = search.value.toLowerCase();
  return components.value.filter((c) => {
    if (categoryFilter.value && c.category !== categoryFilter.value) return false;
    if (!q) return true;
    return (
      c.name.toLowerCase().includes(q) ||
      (c.display_label ?? "").toLowerCase().includes(q) ||
      (c.code ?? "").toLowerCase().includes(q) ||
      (c.category ?? "").toLowerCase().includes(q) ||
      (c.section_type ?? "").toLowerCase().includes(q)
    );
  });
});

// Group filtered components by category for sectioned display
const groupedFiltered = computed(() => {
  const groups: Array<{ category: string; items: LibraryComponent[] }> = [];
  const seen = new Map<string, LibraryComponent[]>();
  for (const c of filtered.value) {
    const key = c.category || "Uncategorised";
    if (!seen.has(key)) {
      seen.set(key, []);
      groups.push({ category: key, items: seen.get(key)! });
    }
    seen.get(key)!.push(c);
  }
  return groups;
});

// ─── Data loading ──────────────────────────────────────────────────────────────

const loadData = async () => {
  loading.value = true;
  try {
    const params = showInactive.value ? {} : { is_active: true };
    const res = await commercialWizardApi.getComponents(params);
    components.value = (res.data.components ?? []).sort(
      (a, b) => (a.category ?? "").localeCompare(b.category ?? "") || a.name.localeCompare(b.name),
    );
    allCategories.value = (res.data as any).categories ?? [];
  } catch {
    toast.add({
      severity: "error",
      summary: "Load failed",
      detail: "Could not load components.",
      life: 4000,
    });
  } finally {
    loading.value = false;
  }
};

// ─── Component CRUD ────────────────────────────────────────────────────────────

const openCreate = () => {
  router.push({ name: "admin-component-library-new" });
};

const openEdit = (comp: LibraryComponent) => {
  router.push({ name: "admin-component-library-edit", params: { componentId: String(comp.id) } });
};

const duplicateComponent = async (comp: LibraryComponent) => {
  try {
    const copyName = `Copy of ${comp.name}`;
    const payload: Partial<LibraryComponent> = {
      name: copyName,
      code:
        "commercial_" +
        copyName
          .toLowerCase()
          .replace(/[^a-z0-9]/g, "_")
          .replace(/_+/g, "_")
          .replace(/^_|_$/g, "")
          .slice(0, 90),
      section_type: comp.section_type,
      description: comp.description ?? "",
      field_schema: comp.field_schema,
      default_props: comp.default_props ?? {},
      is_active: true,
    };
    await commercialWizardApi.createComponent(payload);
    toast.add({
      severity: "success",
      summary: "Duplicated",
      detail: `"${comp.name}" copied.`,
      life: 2500,
    });
    await loadData();
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Could not duplicate component.",
      life: 3000,
    });
  }
};

const saveComponent = async () => {
  if (!componentData.value.name?.trim()) return;

  if (!componentData.value.code) {
    componentData.value.code =
      "commercial_" + componentData.value.name.toLowerCase().replace(/[^a-z0-9]/g, "_");
  }

  componentData.value.field_schema.type =
    componentData.value.section_type === "checkbox_group" ? "checkbox_group" : "form_group";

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
    // Always keep key in sync with name
    if (clean.name) (clean as any).key = clean.name;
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
    toast.add({
      severity: "error",
      summary: "Save failed",
      detail: JSON.stringify(e.response?.data?.errors) || e.message || "Unknown error",
      life: 5000,
    });
  }
};

const confirmDelete = (comp: LibraryComponent) => {
  componentToDelete.value = comp;
  deleteDialog.value = true;
};

const confirmPermanentDelete = (comp: LibraryComponent) => {
  componentToDelete.value = comp;
  permanentDeleteDialog.value = true;
};

const doDelete = async () => {
  if (!componentToDelete.value) return;
  try {
    await commercialWizardApi.deleteSectionLibraryItem(componentToDelete.value.id!);
    toast.add({
      severity: "success",
      summary: "Deleted",
      detail: "Component deleted.",
      life: 2500,
    });
    deleteDialog.value = false;
    await loadData();
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Could not delete component.",
      life: 3000,
    });
  }
};

const reactivate = async (comp: LibraryComponent) => {
  try {
    await commercialWizardApi.updateSectionLibraryItem(comp.id!, { is_active: true });
    toast.add({
      severity: "success",
      summary: "Reactivated",
      detail: `"${comp.name}" is now active.`,
      life: 2500,
    });
    await loadData();
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Could not reactivate component.",
      life: 3000,
    });
  }
};

const permanentlyDelete = async () => {
  if (!componentToDelete.value) return;
  try {
    await commercialWizardApi.permanentlyDeleteSectionLibraryItem(componentToDelete.value.id!);
    toast.add({
      severity: "success",
      summary: "Deleted",
      detail: "Component permanently deleted.",
      life: 2500,
    });
    permanentDeleteDialog.value = false;
    await loadData();
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Could not permanently delete component.",
      life: 3000,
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
      <div>
        <h2 class="text-2xl font-bold text-surface-900 m-0">Component Library</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">
          Build and manage reusable form components that can be added to steps
        </p>
      </div>
      <Button label="New Component" icon="pi pi-plus" size="small" @click="openCreate" />
    </div>

    <!-- ── Search + Filter ──────────────────────────────────────────────────── -->
    <div class="flex items-center gap-2 shrink-0 flex-wrap">
      <div class="relative flex-1 min-w-48 max-w-sm">
        <i
          class="pi pi-search absolute left-2.5 top-1/2 -translate-y-1/2 text-surface-400 text-xs z-10"
        />
        <InputText
          v-model="search"
          placeholder="Search components..."
          class="w-full pl-8!"
          size="small"
        />
      </div>
      <Select
        v-model="categoryFilter"
        :options="[
          { label: 'All Categories', value: null },
          ...allCategories.map((c) => ({ label: c, value: c })),
        ]"
        option-label="label"
        option-value="value"
        placeholder="All Categories"
        class="w-48"
        size="small"
      />
      <div class="flex items-center gap-2 ml-auto">
        <ToggleSwitch
          v-model="showInactive"
          inputId="show-inactive"
          @update:modelValue="loadData"
        />
        <label for="show-inactive" class="text-sm text-surface-600 cursor-pointer select-none"
          >Show inactive</label
        >
      </div>
    </div>

    <!-- ── Loading ─────────────────────────────────────────────────────────── -->
    <div v-if="loading" class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
      <Skeleton v-for="n in 6" :key="n" height="100px" border-radius="12px" />
    </div>

    <!-- ── Empty state ─────────────────────────────────────────────────────── -->
    <div
      v-else-if="components.length === 0"
      class="flex-1 flex flex-col items-center justify-center text-center py-16 text-surface-400 border-2 border-dashed border-surface-200 rounded-xl"
    >
      <i class="pi pi-file-edit text-5xl mb-4 opacity-40" />
      <p class="text-sm m-0 font-semibold">No components yet</p>
      <p class="text-xs m-0 mt-1">Create your first reusable form component</p>
      <Button
        label="New Component"
        icon="pi pi-plus"
        size="small"
        class="mt-4"
        @click="openCreate"
      />
    </div>

    <!-- ── Component grid ──────────────────────────────────────────────────── -->
    <div v-else class="flex-1 overflow-y-auto">
      <div v-if="filtered.length === 0" class="text-center py-10 text-surface-400">
        <i class="pi pi-search text-2xl block mb-2 opacity-40" />
        <p class="text-xs m-0">No components match your search</p>
      </div>

      <div v-else class="space-y-6">
        <div v-for="group in groupedFiltered" :key="group.category">
          <h3 class="text-xs font-semibold text-surface-400 uppercase tracking-wider mb-2 px-0.5">
            {{ group.category }}
          </h3>
          <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
            <div
              v-for="comp in group.items"
              :key="comp.id"
              class="relative flex flex-col gap-2 bg-white border border-surface-200 rounded-xl p-4 hover:border-primary hover:shadow-sm transition-all cursor-pointer"
              @click="openEdit(comp)"
            >
              <div class="flex items-start justify-between gap-2">
                <div class="flex-1 min-w-0">
                  <p class="text-sm font-semibold text-surface-900 m-0 truncate">{{ comp.name }}</p>
                  <p v-if="comp.display_label" class="text-xs text-primary m-0 mt-0.5 truncate">
                    {{ comp.display_label }}
                  </p>
                  <p
                    v-if="comp.description"
                    class="text-xs text-surface-500 m-0 mt-0.5 line-clamp-2"
                  >
                    {{ comp.description }}
                  </p>
                  <p
                    v-else-if="!comp.display_label"
                    class="text-xs text-surface-400 m-0 mt-0.5 font-mono"
                  >
                    {{ comp.code }}
                  </p>
                </div>
                <Button
                  icon="pi pi-eye-slash"
                  severity="warn"
                  text
                  rounded
                  size="small"
                  v-tooltip.top="'Deactivate'"
                  @click.stop="confirmDelete(comp)"
                />
                <Button
                  icon="pi pi-copy"
                  severity="secondary"
                  text
                  rounded
                  size="small"
                  v-tooltip.top="'Duplicate'"
                  @click.stop="duplicateComponent(comp)"
                />
              </div>
              <div class="flex items-center gap-2 flex-wrap">
                <Tag v-if="comp.is_active === false" value="Inactive" severity="warn" />
                <Tag
                  v-if="comp.category"
                  :value="comp.category"
                  severity="secondary"
                  class="text-[10px]!"
                />
                <Tag :value="comp.section_type ?? 'form'" severity="secondary" />
                <Tag
                  v-if="comp.field_schema?.fields?.length"
                  :value="`${comp.field_schema.fields.length} field${comp.field_schema.fields.length !== 1 ? 's' : ''}`"
                  severity="info"
                />
              </div>
              <div
                v-if="comp.is_active === false"
                class="border-t border-surface-100 pt-2 flex items-center justify-between gap-2"
              >
                <Button
                  label="Reactivate"
                  icon="pi pi-check-circle"
                  severity="success"
                  size="small"
                  outlined
                  @click.stop="reactivate(comp)"
                />
                <Button
                  label="Permanently Delete"
                  icon="pi pi-trash"
                  severity="danger"
                  size="small"
                  outlined
                  @click.stop="confirmPermanentDelete(comp)"
                />
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- ── Create/Edit Dialog ──────────────────────────────────────────────── -->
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

        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Description</label
          >
          <Textarea
            v-model="componentData.description"
            class="w-full"
            rows="2"
            auto-resize
            placeholder="Optional description"
          />
        </div>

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
                        @input="
                          (e: Event) => {
                            (field as any).key = (e.target as HTMLInputElement).value;
                          }
                        "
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

    <!-- ── Delete Confirm ──────────────────────────────────────────────────── -->
    <Dialog
      v-model:visible="deleteDialog"
      header="Deactivate Component"
      :style="{ width: '400px' }"
      modal
      :draggable="false"
    >
      <p class="text-sm text-surface-700 m-0">
        Deactivate <strong>{{ componentToDelete?.name }}</strong
        >? It will be hidden from the library but not removed. You can permanently delete it
        afterwards.
      </p>
      <template #footer>
        <Button label="Cancel" severity="secondary" text @click="deleteDialog = false" />
        <Button label="Deactivate" icon="pi pi-eye-slash" severity="warn" @click="doDelete" />
      </template>
    </Dialog>

    <Dialog
      v-model:visible="permanentDeleteDialog"
      header="Permanently Delete Component"
      :style="{ width: '420px' }"
      modal
      :draggable="false"
    >
      <p class="text-sm text-surface-700 m-0">
        Permanently delete <strong>{{ componentToDelete?.name }}</strong
        >? This cannot be undone and will remove all step links.
      </p>
      <template #footer>
        <Button label="Cancel" severity="secondary" text @click="permanentDeleteDialog = false" />
        <Button
          label="Permanently Delete"
          icon="pi pi-trash"
          severity="danger"
          @click="permanentlyDelete"
        />
      </template>
    </Dialog>
  </div>
</template>
