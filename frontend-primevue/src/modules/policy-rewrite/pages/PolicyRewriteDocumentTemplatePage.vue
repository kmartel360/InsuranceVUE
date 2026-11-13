<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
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
import RewriteTemplateInputFieldsEditor from "../components/RewriteTemplateInputFieldsEditor.vue";
import RewriteTemplateMappingEditor from "../components/RewriteTemplateMappingEditor.vue";
import { documentErrorMessage, documentFileIcon } from "../services/documentGeneration";
import {
  allowedSources,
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
const activeTab = ref(props.tab && TAB_NAMES.includes(props.tab) ? props.tab : "settings");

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

const catalogue = ref<RewriteDocumentCatalogueField[]>([]);
const catalogueLoading = ref(false);
const catalogueError = ref("");

const saving = ref(false);
const toggling = ref(false);
const saveError = ref("");

const savedScope = computed(() => (template.value ? scopeValue(template.value) : "all"));
const isReplacement = computed(() => template.value?.replaces_template_id != null);
const fileTypeLabel = computed(() =>
  template.value ? rewriteDocumentFileTypeLabel(template.value.file_type) : "",
);
const mappingCount = computed(() => rows.value.filter((row) => !row.unused).length);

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

async function load() {
  loading.value = true;
  loadError.value = "";
  template.value = null;
  try {
    const id = Number(props.templateId);
    if (!Number.isSafeInteger(id) || id < 1) throw new Error("This template link is invalid.");
    const [loaded, loadedCategories, loadedLines, loadedForms] = await Promise.all([
      policyRewriteDocumentsApi.getTemplate(id),
      getAllCategories().catch(() => [] as DocumentCategory[]),
      lobApi.list().catch(() => [] as ScopeLine[]),
      formsApi.list(),
    ]);
    categories.value = loadedCategories;
    lines.value = [...loadedLines].sort((a, b) => a.name.localeCompare(b.name));
    forms.value = loadedForms;
    applyTemplate(loaded);
    tabs.setTitle(router.currentRoute.value.fullPath, `${loaded.name} · Template`);
    void loadCatalogue();
  } catch (cause) {
    loadError.value = documentErrorMessage(cause, "Could not load the document template.");
  } finally {
    loading.value = false;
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
const allowed = computed(() =>
  allowedSources(
    mappingOptionGroups(
      catalogue.value,
      purpose.value,
      inputFields.value,
      template.value?.file_type === "pdf_form",
    ),
  ),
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
    inputFieldProblems(inputFields.value).filter(
      (problem) => problem.key !== undefined || problem.label !== undefined,
    ).length,
);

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
    a.multiple === b.multiple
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
  const mappings = mappingsFromRows(rows.value);
  if (!sameMappings(mappings, saved.field_mappings)) update.field_mappings = mappings;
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
      // Edits made before the failure stay in the form; they just cannot be checked yet.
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

async function save() {
  const current = template.value;
  if (!current || !canSave.value) return;
  saving.value = true;
  saveError.value = "";
  try {
    const updated = await policyRewriteDocumentsApi.updateTemplate(current.id, changes.value);
    // The update response leaves out the file's own fields, so they carry over from the loaded one.
    applyTemplate({ ...current, ...updated });
    tabs.setTitle(router.currentRoute.value.fullPath, `${updated.name} · Template`);
    toast.add({ severity: "success", summary: "Template saved", detail: updated.name, life: 3000 });
  } catch (cause) {
    saveError.value = documentErrorMessage(cause, "The template could not be saved.");
  } finally {
    saving.value = false;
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

onMounted(() => void load());
</script>

<template>
  <div class="space-y-5">
    <div v-if="loading" class="space-y-4" role="status" aria-label="Loading document template">
      <Skeleton height="3rem" />
      <Skeleton height="18rem" />
    </div>
    <div v-else-if="loadError" class="space-y-4">
      <Message severity="error" :closable="false">{{ loadError }}</Message>
      <div class="flex flex-wrap gap-2">
        <Button label="Back to templates" severity="secondary" @click="backToTemplates" />
        <Button label="Retry" icon="pi pi-refresh" severity="secondary" @click="load" />
      </div>
    </div>
    <template v-else-if="template">
      <header class="flex flex-wrap items-start justify-between gap-3">
        <div class="flex items-start gap-3">
          <Button
            icon="pi pi-arrow-left"
            aria-label="Back to document templates"
            text
            rounded
            severity="secondary"
            size="small"
            @click="backToTemplates"
          />
          <div>
            <h2 class="m-0 text-2xl font-bold text-surface-900">{{ template.name }}</h2>
            <p class="m-0 mt-0.5 text-sm text-surface-500">
              {{ rewriteDocumentPurposeLabel(template.purpose) }} · {{ fileTypeLabel }} ·
              {{ template.original_filename }}
            </p>
          </div>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <Tag v-if="template.is_builtin" value="Built-in" severity="info" />
          <Tag
            :value="template.is_active ? 'Active' : 'Inactive'"
            :severity="template.is_active ? 'success' : 'secondary'"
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
      </header>

      <Tabs v-model:value="activeTab">
        <TabList class="overflow-x-auto">
          <Tab value="settings">Settings</Tab>
          <Tab value="mappings">Field mappings ({{ mappingCount }})</Tab>
          <Tab value="inputs">One-off inputs ({{ inputFields.length }})</Tab>
        </TabList>
        <TabPanels>
          <TabPanel value="settings" class="pt-4">
            <div class="grid max-w-3xl grid-cols-1 gap-4 md:grid-cols-2">
              <div class="md:col-span-2">
                <label
                  for="rewrite-template-name"
                  class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500"
                >
                  Name
                </label>
                <InputText
                  id="rewrite-template-name"
                  v-model="name"
                  class="w-full"
                  :maxlength="200"
                  :invalid="name.trim() === ''"
                  :disabled="saving"
                />
              </div>
              <div class="md:col-span-2">
                <label
                  for="rewrite-template-description"
                  class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500"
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
                  class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500"
                >
                  Purpose
                </label>
                <Select
                  v-model="purpose"
                  input-id="rewrite-template-purpose"
                  :options="purposeOptions"
                  option-label="label"
                  option-value="value"
                  class="w-full"
                  :disabled="saving || isReplacement"
                />
              </div>
              <div>
                <label
                  for="rewrite-template-category"
                  class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500"
                >
                  Filed under
                </label>
                <Select
                  v-model="categoryId"
                  input-id="rewrite-template-category"
                  :options="categoryOptions"
                  option-label="name"
                  option-value="id"
                  class="w-full"
                  :disabled="saving"
                />
              </div>
              <div class="md:col-span-2">
                <label
                  for="rewrite-template-scope"
                  class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500"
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
                  class="w-full"
                  :disabled="saving || isReplacement"
                  @update:model-value="changeScope"
                />
                <p class="m-0 mt-1 text-sm text-surface-500">{{ scopeHelpText }}</p>
              </div>
              <p v-if="isReplacement" class="m-0 text-sm text-surface-500 md:col-span-2">
                Replaces a built-in template. Its purpose and scope follow the built-in and cannot
                be changed.
              </p>
              <div class="md:col-span-2">
                <label
                  for="rewrite-template-print-for"
                  class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500"
                  >Print for</label
                >
                <Select
                  :model-value="selectionType"
                  input-id="rewrite-template-print-for"
                  aria-label="Print for"
                  :options="printOptions"
                  option-label="label"
                  option-value="value"
                  class="w-full"
                  :disabled="saving || isReplacement"
                  @update:model-value="changePrintFor"
                />
                <p class="m-0 mt-1 text-sm text-surface-500">
                  Vehicle and location templates ask staff to choose the saved asset when
                  generating. No asset number belongs in those mappings.
                </p>
              </div>
            </div>

            <section
              class="mt-6 flex max-w-3xl flex-wrap items-center justify-between gap-3 rounded-lg border border-surface-200 p-4"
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
                  <p class="m-0 text-sm text-surface-500">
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

          <TabPanel value="mappings" class="pt-4">
            <RewriteTemplateMappingEditor
              :file-type="template.file_type"
              :purpose="purpose"
              :catalogue="catalogue"
              :input-fields="inputFields"
              :rows="rows"
              :pdf-fields="template.pdf_fields ?? []"
              :loading="catalogueLoading"
              :error="catalogueError || null"
              :disabled="saving"
              @update:rows="rows = $event"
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

          <TabPanel value="inputs" class="pt-4">
            <RewriteTemplateInputFieldsEditor v-model="inputFields" :disabled="saving" />
          </TabPanel>
        </TabPanels>
      </Tabs>

      <footer class="space-y-3 border-t border-surface-200 pt-4">
        <Message v-if="saveError" severity="error" :closable="false">{{ saveError }}</Message>
        <ul v-if="blockers.length > 0" class="m-0 list-none space-y-1 p-0 text-xs text-red-600">
          <li v-for="blocker in blockers" :key="blocker">{{ blocker }}</li>
        </ul>
        <div class="flex flex-wrap items-center gap-2">
          <Button
            label="Save changes"
            icon="pi pi-check"
            :disabled="!canSave"
            :loading="saving"
            @click="save"
          />
          <Button
            label="Discard changes"
            severity="secondary"
            text
            :disabled="!hasChanges || saving"
            @click="discard"
          />
          <span v-if="hasChanges" class="text-sm text-surface-500">Unsaved changes</span>
        </div>
      </footer>
    </template>
  </div>
</template>
