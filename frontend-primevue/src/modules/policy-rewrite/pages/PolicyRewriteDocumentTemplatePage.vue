<script setup lang="ts">
import { computed, onActivated, onMounted, onUnmounted, ref, shallowRef, watch } from "vue";
import { useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import Select from "primevue/select";
import Skeleton from "primevue/skeleton";
import Tab from "primevue/tab";
import TabList from "primevue/tablist";
import TabPanel from "primevue/tabpanel";
import TabPanels from "primevue/tabpanels";
import Tabs from "primevue/tabs";
import Tag from "primevue/tag";
import Textarea from "primevue/textarea";
import { getAllCategories, type DocumentCategory } from "@/services/documentCategoriesApi";
import { lobApi } from "@/services/organizationsApi";
import { formsApi, type FormSummary } from "@/modules/coverage-builder-rewrite/services/formsApi";
import {
  policyRewriteDocumentsApi,
  REWRITE_DOCUMENT_PURPOSES,
  rewriteDocumentFileTypeLabel,
  rewriteDocumentPurposeLabel,
  type RewriteDocumentCatalogueField,
  type RewriteDocumentInputField,
  type RewriteDocumentPurpose,
  type RewriteDocumentTemplateDetail,
  type RewriteDocumentTemplateUpdate,
  type RewriteDocumentSelectionType,
  type RewriteDocumentMapping,
} from "@/services/policyRewriteDocumentsApi";
import { useTabStore } from "@/stores/tabs";
import { downloadNative } from "@/utils/native";
import RewriteDocumentFieldsEditor from "../components/RewriteDocumentFieldsEditor.vue";
import RewriteTemplatePdfPreview, {
  type PdfOverlayField,
  type PdfOverlayStatus,
} from "../components/RewriteTemplatePdfPreview.vue";
import RewriteTemplateTestDialog from "../components/RewriteTemplateTestDialog.vue";
import { documentErrorMessage, documentFileIcon } from "../services/documentGeneration";
import {
  allowedSources,
  documentFieldKind,
  inputFieldProblems,
  mappingOptionGroups,
  mappingRows,
  mappingsFromRows,
  rowStatus,
  scopeFromValue,
  scopeHelp,
  scopeOptions,
  scopeValue,
  selectionOptions,
  type MappingRow,
  type ScopeLine,
} from "../services/documentTemplateEditor";

const props = defineProps<{ templateId: string; tab?: string }>();
const router = useRouter();
const tabs = useTabStore();
const toast = useToast();

const TAB_NAMES = ["settings", "mappings", "inputs"];
const LIST_PATH = "/admin/policy-rewrite/document-templates";
const purposeOptions = [...REWRITE_DOCUMENT_PURPOSES];

const loading = ref(true);
const loadError = ref("");
const template = ref<RewriteDocumentTemplateDetail | null>(null);
const categories = ref<DocumentCategory[]>([]);
const lines = ref<ScopeLine[]>([]);
const forms = ref<FormSummary[]>([]);
const activeTab = ref(props.tab && TAB_NAMES.includes(props.tab) ? props.tab : "mappings");

// The form edits these drafts; the saved template stays untouched until a save succeeds.
const name = ref("");
const description = ref("");
const purpose = ref<RewriteDocumentPurpose>("other");
const categoryId = ref<number | null>(null);
const scope = ref("all");
const selectionType = ref<RewriteDocumentSelectionType>("policy");
const printOptions = computed(() => selectionOptions(scopeFromValue(scope.value).contract_type));
const rows = ref<MappingRow[]>([]);
const inputFields = ref<RewriteDocumentInputField[]>([]);
const blankFields = ref<string[]>([]);

// Interactive PDF workbench state
const sourcePreview = shallowRef<Blob | null>(null);
const previewLoading = ref(false);
const previewError = ref("");
const pdfPage = ref(1);
const pdfNumPages = ref(0);
const activePageFilter = ref<number | null>(null);
const selectedField = ref<string | null>(null);
const hoveredField = ref<string | null>(null);
const showTestDialog = ref(false);
let disposed = false;

const catalogue = ref<RewriteDocumentCatalogueField[]>([]);
const catalogueLoading = ref(false);
const catalogueError = ref("");

const saving = ref(false);
const toggling = ref(false);
const saveError = ref("");

const savedScope = computed(() => (template.value ? scopeValue(template.value) : "all"));
const parsedScope = computed(() => scopeFromValue(scope.value));
const isReplacement = computed(() => template.value?.replaces_template_id != null);
const fileTypeLabel = computed(() =>
  template.value ? rewriteDocumentFileTypeLabel(template.value.file_type) : "",
);

const categoryOptions = computed(() => {
  const options = categories.value
    .filter((item) => item.is_active && item.category_type === "client_document")
    .map((item) => ({ id: item.id, name: item.name }));
  const current = template.value;
  if (current && !options.some((option) => option.id === current.document_category_id)) {
    options.push({
      id: current.document_category_id,
      name: current.document_category_name ?? `Category #${current.document_category_id}`,
    });
  }
  return options;
});
const scopeGroups = computed(() =>
  scopeOptions(
    lines.value,
    template.value
      ? { scope: template.value, lineName: template.value.line_of_business_name }
      : undefined,
    forms.value,
  ),
);
const scopeHelpText = computed(() => scopeHelp(scope.value));

function applyTemplate(saved: RewriteDocumentTemplateDetail) {
  template.value = saved;
  name.value = saved.name;
  description.value = saved.description ?? "";
  purpose.value = saved.purpose;
  categoryId.value = saved.document_category_id;
  scope.value = scopeValue(saved);
  selectionType.value = saved.selection_type ?? "policy";
  rows.value = mappingRows(saved.file_type, saved.template_fields, saved.field_mappings);
  inputFields.value = saved.input_fields.map((field) => ({ ...field }));
  blankFields.value = [...(saved.blank_fields ?? [])];
}

// A slow answer for an earlier scope must not replace the catalogue for the current one.
let catalogueRequest = 0;
async function loadCatalogue() {
  const request = ++catalogueRequest;
  catalogueLoading.value = true;
  catalogueError.value = "";
  const { contract_type, line_of_business_id, form_id, form_version } = scopeFromValue(scope.value);
  try {
    const loaded = await policyRewriteDocumentsApi.getFieldCatalogue({
      ...(selectionType.value !== "policy" ? { selection_type: selectionType.value } : {}),
      ...(contract_type !== null ? { contract_type } : {}),
      ...(line_of_business_id !== null ? { line_of_business_id } : {}),
      ...(form_id != null && form_version != null ? { form_id, form_version } : {}),
    });
    if (request === catalogueRequest) catalogue.value = loaded.fields;
  } catch (cause) {
    if (request === catalogueRequest) {
      catalogue.value = [];
      catalogueError.value = documentErrorMessage(
        cause,
        "The list of available fields could not be loaded.",
      );
    }
  } finally {
    if (request === catalogueRequest) catalogueLoading.value = false;
  }
}

let loadSeq = 0;
let previewSeq = 0;

async function openSourcePreview() {
  if (!template.value || template.value.file_type !== "pdf_form" || sourcePreview.value || previewLoading.value) {
    return;
  }
  const seq = ++previewSeq;
  const targetTemplateId = template.value.id;
  previewLoading.value = true;
  previewError.value = "";
  try {
    const blob = await policyRewriteDocumentsApi.downloadTemplateFile(targetTemplateId);
    if (!disposed && seq === previewSeq && template.value?.id === targetTemplateId && blob) {
      sourcePreview.value = new Blob([blob], { type: "application/pdf" });
    }
  } catch (cause) {
    if (!disposed && seq === previewSeq) {
      previewError.value = documentErrorMessage(cause, "Could not open the source PDF.");
    }
  } finally {
    if (!disposed && seq === previewSeq) previewLoading.value = false;
  }
}

async function load() {
  const seq = ++loadSeq;
  const targetRoutePath = router.currentRoute.value.fullPath;
  loading.value = true;
  loadError.value = "";
  template.value = null;
  sourcePreview.value = null;
  previewError.value = "";
  selectedField.value = null;
  hoveredField.value = null;
  activePageFilter.value = null;
  pdfPage.value = 1;
  try {
    const id = Number(props.templateId);
    if (!Number.isSafeInteger(id) || id < 1) throw new Error("This template link is invalid.");
    const [loaded, loadedCategories, loadedLines, loadedForms] = await Promise.all([
      policyRewriteDocumentsApi.getTemplate(id),
      getAllCategories().catch(() => [] as DocumentCategory[]),
      lobApi.list().catch(() => [] as ScopeLine[]),
      formsApi.list().catch(() => [] as FormSummary[]),
    ]);
    if (disposed || seq !== loadSeq) return;
    categories.value = loadedCategories;
    lines.value = [...loadedLines].sort((a, b) => a.name.localeCompare(b.name));
    forms.value = loadedForms;
    applyTemplate(loaded);
    tabs.setTitle(targetRoutePath, `${loaded.name} · Template`);
    void loadCatalogue();
    // Auto-open the interactive PDF side panel on desktop for fillable PDFs.
    if (
      loaded.file_type === "pdf_form" &&
      typeof window !== "undefined" &&
      window.matchMedia?.("(min-width: 1280px)").matches
    ) {
      void openSourcePreview();
    }
  } catch (cause) {
    if (!disposed && seq === loadSeq) {
      loadError.value = documentErrorMessage(cause, "Could not load the document template.");
    }
  } finally {
    if (!disposed && seq === loadSeq) loading.value = false;
  }
}

function changeScope(value: string | null) {
  if (value === null || value === scope.value) return;
  scope.value = value;
  if (!printOptions.value.some((option) => option.value === selectionType.value))
    selectionType.value = "policy";
  void loadCatalogue();
}

function changePrintFor(value: RewriteDocumentSelectionType) {
  selectionType.value = value;
  void loadCatalogue();
}

// Mapping rows are only checked against the field list while it is known.
const mappingsEditable = computed(() => !catalogueLoading.value && catalogueError.value === "");
const optionGroups = computed(() =>
  mappingOptionGroups(
    catalogue.value,
    purpose.value,
    inputFields.value,
    template.value?.file_type === "pdf_form",
  ),
);
const allowed = computed(() => allowedSources(optionGroups.value));
const optionLabels = computed(() => {
  const names = new Map<string, string>();
  for (const group of optionGroups.value) {
    for (const item of group.items) names.set(item.path, `${group.label} › ${item.label}`);
  }
  return names;
});

const pdfOverlayFields = computed<PdfOverlayField[]>(() =>
  rows.value
    .filter((row) => !row.unused)
    .map((row) => {
      const kind = documentFieldKind(row, blankFields.value);
      const status = mappingsEditable.value ? rowStatus(row, allowed.value) : "ok";
      let overlayStatus: PdfOverlayStatus = kind;
      if (status === "incomplete" || status === "unavailable") overlayStatus = "attention";
      let summary = "Not assigned";
      if (kind === "blank") summary = "Leave blank";
      else if (row.source) summary = optionLabels.value.get(row.source) ?? row.source;
      return { name: row.target, status: overlayStatus, summary };
    }),
);

const mappingIssues = computed(() =>
  mappingsEditable.value
    ? rows.value.filter((row) => {
        const status = rowStatus(row, allowed.value);
        return status === "incomplete" || status === "unavailable";
      }).length
    : 0,
);
const inputIssues = computed(
  () =>
    inputFieldProblems(inputFields.value).filter((problem) => Object.keys(problem).length > 0)
      .length,
);

const draftMappings = computed(() => mappingsFromRows(rows.value));

function sameMappings(
  a: Record<string, RewriteDocumentMapping>,
  b: Record<string, RewriteDocumentMapping>,
): boolean {
  const keys = Object.keys(a);
  return (
    keys.length === Object.keys(b).length &&
    keys.every((key) => JSON.stringify(a[key]) === JSON.stringify(b[key]))
  );
}
function sameInput(a: RewriteDocumentInputField, b: RewriteDocumentInputField): boolean {
  return (
    a.key === b.key &&
    a.label === b.label &&
    a.type === b.type &&
    a.required === b.required &&
    a.sensitive === b.sensitive &&
    a.entity_type === b.entity_type &&
    a.multiple === b.multiple &&
    (a.section ?? "") === (b.section ?? "") &&
    (a.width ?? "full") === (b.width ?? "full") &&
    (a.help_text ?? "") === (b.help_text ?? "") &&
    JSON.stringify(a.options ?? []) === JSON.stringify(b.options ?? []) &&
    a.min === b.min &&
    a.max === b.max &&
    (a.integer ?? false) === (b.integer ?? false)
  );
}

// Only what differs from the saved template is sent. The scope in particular is left out
// unless it was changed: a stored contract type and line collapse into one choice here.
const changes = computed<RewriteDocumentTemplateUpdate>(() => {
  const saved = template.value;
  if (!saved) return {};
  const update: RewriteDocumentTemplateUpdate = {};
  if (selectionType.value !== (saved.selection_type ?? "policy"))
    update.selection_type = selectionType.value;
  const trimmedName = name.value.trim();
  if (trimmedName !== saved.name) update.name = trimmedName;
  const note = description.value.trim() || null;
  if (note !== (saved.description?.trim() || null)) update.description = note;
  if (purpose.value !== saved.purpose) update.purpose = purpose.value;
  if (categoryId.value !== null && categoryId.value !== saved.document_category_id) {
    update.document_category_id = categoryId.value;
  }
  if (scope.value !== savedScope.value) {
    Object.assign(update, scopeFromValue(scope.value));
    if (saved.contract_type === "form" && update.contract_type !== "form") {
      update.form_id = null;
      update.form_version = null;
    }
  }
  const mappings = draftMappings.value;
  if (!sameMappings(mappings, saved.field_mappings)) update.field_mappings = mappings;
  if (
    JSON.stringify([...blankFields.value].sort()) !==
    JSON.stringify([...(saved.blank_fields ?? [])].sort())
  )
    update.blank_fields = blankFields.value;
  const inputs = inputFields.value.map((field) => ({ ...field, label: field.label.trim() }));
  if (
    inputs.length !== saved.input_fields.length ||
    inputs.some((field, index) => !sameInput(field, saved.input_fields[index]!))
  ) {
    update.input_fields = inputs;
  }
  return update;
});
const hasChanges = computed(() => Object.keys(changes.value).length > 0);

const blockers = computed(() => {
  const found: string[] = [];
  if (name.value.trim() === "") found.push("Enter a name.");
  if (mappingIssues.value > 0) {
    found.push(
      mappingIssues.value === 1
        ? "1 field mapping needs attention."
        : `${mappingIssues.value} field mappings need attention.`,
    );
  }
  if (inputIssues.value > 0) {
    found.push(
      inputIssues.value === 1
        ? "1 one-off input needs attention."
        : `${inputIssues.value} one-off inputs need attention.`,
    );
  }
  if (catalogueError.value !== "") {
    if (scope.value !== savedScope.value) {
      found.push("The fields for this scope could not be loaded.");
    } else if (changes.value.field_mappings !== undefined) {
      found.push("Field mapping changes cannot be saved until the field list loads.");
    }
  }
  return found;
});

const canSave = computed(
  () =>
    template.value !== null &&
    hasChanges.value &&
    blockers.value.length === 0 &&
    !catalogueLoading.value &&
    !saving.value &&
    !toggling.value,
);

const canTest = computed(
  () =>
    template.value !== null &&
    blockers.value.length === 0 &&
    !catalogueLoading.value &&
    (template.value.file_type === "docx" || Object.keys(draftMappings.value).length > 0),
);

async function save() {
  const current = template.value;
  if (!current || !canSave.value) return;
  const targetRoutePath = router.currentRoute.value.fullPath;
  saving.value = true;
  saveError.value = "";
  try {
    const updated = await policyRewriteDocumentsApi.updateTemplate(current.id, changes.value);
    if (disposed || template.value?.id !== current.id) return;
    applyTemplate({ ...current, ...updated });
    tabs.setTitle(targetRoutePath, `${updated.name} · Template`);
    toast.add({ severity: "success", summary: "Template saved", detail: updated.name, life: 3000 });
  } catch (cause) {
    if (!disposed) {
      saveError.value = documentErrorMessage(cause, "The template could not be saved.");
    }
  } finally {
    if (!disposed) saving.value = false;
  }
}

function discard() {
  const saved = template.value;
  if (!saved || saving.value) return;
  const scopeChanged = scope.value !== savedScope.value;
  applyTemplate(saved);
  saveError.value = "";
  if (scopeChanged) void loadCatalogue();
}

// Activating is its own action: it sends nothing else and leaves unsaved edits alone.
async function toggleActive() {
  const current = template.value;
  if (!current || toggling.value || saving.value) return;
  toggling.value = true;
  saveError.value = "";
  try {
    const updated = await policyRewriteDocumentsApi.updateTemplate(current.id, {
      is_active: !current.is_active,
    });
    template.value = { ...current, ...updated };
    toast.add({
      severity: "success",
      summary: updated.is_active ? "Template activated" : "Template deactivated",
      detail: updated.name,
      life: 3000,
    });
  } catch (cause) {
    saveError.value = documentErrorMessage(cause, "The template could not be updated.");
  } finally {
    toggling.value = false;
  }
}

async function downloadSource() {
  const current = template.value;
  if (!current) return;
  try {
    const blob = await policyRewriteDocumentsApi.downloadTemplateFile(current.id);
    const savedMessage = await downloadNative(current.original_filename, blob);
    if (savedMessage) {
      toast.add({ severity: "success", summary: "Saved", detail: savedMessage, life: 4000 });
    }
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Could not download the template file",
      life: 3000,
    });
  }
}

function backToTemplates() {
  return router.push(LIST_PATH);
}

function updateFields(value: {
  rows: MappingRow[];
  inputs: RewriteDocumentInputField[];
  blankFields: string[];
}) {
  rows.value = value.rows;
  inputFields.value = value.inputs;
  blankFields.value = value.blankFields;
}

function handleFieldSelected(target: string | null) {
  selectedField.value = target;
  if (!target) return;
  const meta = template.value?.pdf_fields?.find((field) => field.name === target);
  if (meta?.pages.length) {
    pdfPage.value = meta.pages[0]!;
  }
}

function handlePdfBoxSelected(fieldName: string) {
  activeTab.value = "mappings";
  selectedField.value = fieldName;
}

function handlePageFilterChange(page: number | null) {
  activePageFilter.value = page;
  if (page != null) pdfPage.value = page;
}

async function toggleSourcePreview() {
  if (sourcePreview.value) {
    sourcePreview.value = null;
    return;
  }
  await openSourcePreview();
}

watch(
  () => props.tab,
  (next) => {
    if (next && TAB_NAMES.includes(next)) {
      activeTab.value = next;
    }
  },
);

watch(
  () => props.templateId,
  (nextId, prevId) => {
    if (nextId !== prevId) {
      saveError.value = "";
      void load();
    }
  },
);

onUnmounted(() => {
  disposed = true;
  loadSeq += 1;
  previewSeq += 1;
  sourcePreview.value = null;
});
onMounted(() => void load());
let firstActivation = true;
onActivated(() => {
  if (firstActivation) {
    firstActivation = false;
  } else if (!hasChanges.value) {
    void load();
  }
});
</script>

<template>
  <div class="space-y-4">
    <div v-if="loading" class="space-y-4" role="status" aria-label="Loading document template">
      <Skeleton height="3.5rem" border-radius="2px" />
      <Skeleton height="20rem" border-radius="2px" />
    </div>
    <div v-else-if="loadError" class="space-y-4">
      <Message severity="error" :closable="false">{{ loadError }}</Message>
      <div class="flex flex-wrap gap-2">
        <Button label="Back to templates" severity="secondary" size="small" @click="backToTemplates" />
        <Button label="Retry" icon="pi pi-refresh" severity="secondary" size="small" @click="load" />
      </div>
    </div>

    <template v-else-if="template">
      <!-- Unified Architectural Header -->
      <header class="im-panel px-4 py-3">
        <div class="flex flex-wrap items-start justify-between gap-3">
          <div class="flex min-w-0 items-start gap-2.5">
            <Button
              icon="pi pi-arrow-left"
              aria-label="Back to document templates"
              outlined
              severity="secondary"
              size="small"
              @click="backToTemplates"
            />
            <div class="min-w-0">
              <div class="flex flex-wrap items-center gap-2">
                <h2 class="m-0 text-xl font-semibold tracking-tight text-surface-900">
                  {{ template.name }}
                </h2>
                <Tag v-if="template.is_builtin" value="Built-in" severity="info" />
                <Tag
                  :value="template.is_active ? 'Active' : 'Inactive'"
                  :severity="template.is_active ? 'success' : 'secondary'"
                />
              </div>
              <p class="m-0 mt-0.5 text-xs text-surface-500">
                {{ rewriteDocumentPurposeLabel(template.purpose) }} · {{ fileTypeLabel }} ·
                {{ template.original_filename }}
              </p>
            </div>
          </div>

          <div class="flex flex-wrap items-center gap-2">
            <Button
              label="Test template"
              icon="pi pi-play"
              severity="secondary"
              outlined
              size="small"
              :disabled="!canTest"
              @click="showTestDialog = true"
            />
            <Button
              v-if="template.file_type === 'pdf_form'"
              :label="sourcePreview ? 'Hide source PDF' : 'Show source PDF'"
              icon="pi pi-file-pdf"
              severity="secondary"
              outlined
              size="small"
              :loading="previewLoading"
              @click="toggleSourcePreview"
            />
            <Button
              :label="template.is_active ? 'Deactivate' : 'Activate'"
              :icon="template.is_active ? 'pi pi-ban' : 'pi pi-check-circle'"
              severity="secondary"
              outlined
              size="small"
              :loading="toggling"
              :disabled="saving"
              @click="toggleActive"
            />
          </div>
        </div>
      </header>

      <Message v-if="previewError" severity="error" :closable="false">{{ previewError }}</Message>

      <!-- Main Workbench Grid -->
      <div
        class="grid min-w-0 items-start gap-4"
        :class="sourcePreview ? 'xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]' : 'grid-cols-1'"
      >
        <section class="im-panel min-w-0 overflow-hidden">
          <Tabs v-model:value="activeTab" class="min-w-0">
            <TabList class="overflow-x-auto border-b border-surface-200 bg-surface-50 px-2">
              <Tab value="mappings">Field mappings</Tab>
              <Tab value="inputs">Generation form ({{ inputFields.length }})</Tab>
              <Tab value="settings">Settings</Tab>
            </TabList>
            <TabPanels class="p-4">
              <TabPanel value="settings" class="p-0">
                <div class="grid max-w-3xl grid-cols-1 gap-4 md:grid-cols-2">
                  <div class="md:col-span-2">
                    <label
                      for="rewrite-template-name"
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Name
                    </label>
                    <InputText
                      id="rewrite-template-name"
                      v-model="name"
                      size="small"
                      class="w-full"
                      :maxlength="200"
                      :invalid="name.trim() === ''"
                      :disabled="saving"
                    />
                  </div>
                  <div class="md:col-span-2">
                    <label
                      for="rewrite-template-description"
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Description
                    </label>
                    <Textarea
                      id="rewrite-template-description"
                      v-model="description"
                      rows="3"
                      class="w-full"
                      :maxlength="2000"
                      :disabled="saving"
                    />
                  </div>
                  <div>
                    <label
                      for="rewrite-template-purpose"
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Purpose
                    </label>
                    <Select
                      v-model="purpose"
                      input-id="rewrite-template-purpose"
                      :options="purposeOptions"
                      option-label="label"
                      option-value="value"
                      size="small"
                      class="w-full"
                      :disabled="saving || isReplacement"
                    />
                  </div>
                  <div>
                    <label
                      for="rewrite-template-category"
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Filed under
                    </label>
                    <Select
                      v-model="categoryId"
                      input-id="rewrite-template-category"
                      :options="categoryOptions"
                      option-label="name"
                      option-value="id"
                      size="small"
                      class="w-full"
                      :disabled="saving"
                    />
                  </div>
                  <div class="md:col-span-2">
                    <label
                      for="rewrite-template-scope"
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Source
                    </label>
                    <Select
                      :model-value="scope"
                      input-id="rewrite-template-scope"
                      aria-label="Source"
                      :options="scopeGroups"
                      :overlay-style="{ maxWidth: 'calc(100vw - 2rem)' }"
                      :pt="{
                        optionLabel: { style: { whiteSpace: 'normal', overflowWrap: 'anywhere' } },
                      }"
                      option-group-label="label"
                      option-group-children="items"
                      option-label="label"
                      option-value="value"
                      size="small"
                      class="w-full"
                      :disabled="saving || isReplacement"
                      @update:model-value="changeScope"
                    />
                    <p class="m-0 mt-1 text-xs text-surface-500">{{ scopeHelpText }}</p>
                  </div>
                  <p v-if="isReplacement" class="m-0 text-xs text-surface-500 md:col-span-2">
                    Replaces a built-in template. Its purpose and scope follow the built-in and
                    cannot be changed.
                  </p>
                  <div class="md:col-span-2">
                    <label
                      for="rewrite-template-print-for"
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Print for
                    </label>
                    <Select
                      :model-value="selectionType"
                      input-id="rewrite-template-print-for"
                      aria-label="Print for"
                      :options="printOptions"
                      option-label="label"
                      option-value="value"
                      size="small"
                      class="w-full"
                      :disabled="saving || isReplacement"
                      @update:model-value="changePrintFor"
                    />
                    <p class="m-0 mt-1 text-xs text-surface-500">
                      Vehicle and location templates ask staff to choose the saved asset when
                      generating. No asset number belongs in those mappings.
                    </p>
                  </div>
                </div>

                <section
                  class="mt-6 flex max-w-3xl flex-wrap items-center justify-between gap-3 rounded-[2px] border border-surface-200 bg-surface-50 p-3.5"
                  aria-labelledby="rewrite-template-file-heading"
                >
                  <div class="flex items-start gap-3">
                    <i
                      :class="documentFileIcon(template.original_filename)"
                      class="mt-0.5 text-xl text-surface-500"
                      aria-hidden="true"
                    />
                    <div>
                      <p
                        id="rewrite-template-file-heading"
                        class="m-0 text-sm font-semibold text-surface-900"
                      >
                        {{ template.original_filename }}
                      </p>
                      <p class="m-0 text-xs text-surface-500">
                        {{ fileTypeLabel }}. The file cannot be replaced; upload a new template to
                        change the layout.
                      </p>
                    </div>
                  </div>
                  <Button
                    label="Download source"
                    icon="pi pi-download"
                    severity="secondary"
                    outlined
                    size="small"
                    @click="downloadSource"
                  />
                </section>
              </TabPanel>

              <TabPanel
                v-for="tab in ['mappings', 'inputs'] as const"
                :key="tab"
                :value="tab"
                class="p-0"
              >
                <RewriteDocumentFieldsEditor
                  :mode="tab === 'mappings' ? 'data' : 'input'"
                  :file-type="template.file_type"
                  :purpose="purpose"
                  :catalogue="catalogue"
                  :input-fields="inputFields"
                  :rows="rows"
                  :blank-fields="blankFields"
                  :pdf-fields="template.pdf_fields ?? []"
                  :selected-field="selectedField"
                  :hovered-field="hoveredField"
                  :active-page="activePageFilter"
                  :num-pages="pdfNumPages"
                  :loading="catalogueLoading"
                  :error="catalogueError || null"
                  :disabled="saving"
                  @change="updateFields"
                  @select-field="handleFieldSelected"
                  @hover-field="(fieldName) => (hoveredField = fieldName)"
                  @update:active-page="handlePageFilterChange"
                  @open-inputs-tab="activeTab = 'inputs'"
                />
                <Button
                  v-if="catalogueError"
                  label="Try again"
                  icon="pi pi-refresh"
                  severity="secondary"
                  size="small"
                  class="mt-3"
                  @click="loadCatalogue"
                />
              </TabPanel>
            </TabPanels>
          </Tabs>
        </section>

        <aside v-if="sourcePreview" class="min-w-0 xl:sticky xl:top-4">
          <RewriteTemplatePdfPreview
            :src="sourcePreview"
            :page="pdfPage"
            :fields="pdfOverlayFields"
            :selected-field="selectedField"
            :hovered-field="hoveredField"
            @update:page="(p) => (pdfPage = p)"
            @pages-loaded="(total) => (pdfNumPages = total)"
            @select-field="handlePdfBoxSelected"
            @hover-field="(fieldName) => (hoveredField = fieldName)"
          />
        </aside>
      </div>

      <!-- Sticky Save Bar -->
      <footer class="im-panel sticky bottom-0 z-20 space-y-2 px-4 py-3">
        <Message v-if="saveError" severity="error" :closable="false">{{ saveError }}</Message>
        <ul v-if="blockers.length > 0" class="m-0 list-none space-y-1 p-0 text-xs text-red-600 dark:text-red-400">
          <li v-for="blocker in blockers" :key="blocker">{{ blocker }}</li>
        </ul>
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div class="flex flex-wrap items-center gap-2">
            <Button
              label="Save changes"
              icon="pi pi-check"
              size="small"
              :disabled="!canSave"
              :loading="saving"
              @click="save"
            />
            <Button
              label="Discard changes"
              severity="secondary"
              text
              size="small"
              :disabled="!hasChanges || saving"
              @click="discard"
            />
            <span
              v-if="hasChanges"
              class="inline-flex items-center gap-1.5 rounded-[2px] border border-amber-200 bg-amber-50 px-2 py-0.5 text-xs font-medium text-amber-800 dark:border-amber-800/60 dark:bg-amber-950/40 dark:text-amber-200"
            >
              <span class="h-1.5 w-1.5 bg-amber-500" />
              Unsaved changes
            </span>
          </div>
          <span v-if="!hasChanges && blockers.length === 0" class="text-xs text-surface-400">
            All changes saved
          </span>
        </div>
      </footer>

      <RewriteTemplateTestDialog
        v-model="showTestDialog"
        :template-id="template.id"
        :template-name="name.trim() || template.name"
        :purpose="purpose"
        :selection-type="selectionType"
        :contract-type="parsedScope.contract_type"
        :line-of-business-id="parsedScope.line_of_business_id"
        :form-id="parsedScope.form_id ?? null"
        :form-version="parsedScope.form_version ?? null"
        :field-mappings="draftMappings"
        :input-fields="inputFields"
        :blank-fields="blankFields"
        :has-draft-changes="hasChanges"
      />
    </template>
  </div>
</template>
