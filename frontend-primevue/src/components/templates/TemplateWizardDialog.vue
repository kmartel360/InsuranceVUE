<template>
  <Dialog
    v-model:visible="visible"
    :header="step === 1 ? 'Upload Document Template' : (template?.name ?? 'Configure Template')"
    :style="{ width: '860px', maxWidth: '96vw' }"
    modal
    @show="onShow"
    @hide="resetState"
  >
    <!-- ── Step 1: upload + metadata (new template only) ─────────────────── -->
    <div v-if="step === 1" class="space-y-4">
      <Message v-if="error" severity="error" :closable="true" @close="error = ''">{{
        error
      }}</Message>

      <!-- File drop zone -->
      <div
        class="border-2 border-dashed rounded-lg p-6 text-center cursor-pointer transition-colors"
        :class="
          dragging
            ? 'border-primary bg-primary/5'
            : 'border-surface-300 hover:border-primary/50 hover:bg-surface-50'
        "
        @dragover.prevent="dragging = true"
        @dragleave="dragging = false"
        @drop.prevent="handleDrop"
        @click="triggerFileInput"
      >
        <input
          ref="fileInputRef"
          type="file"
          accept=".docx,.pdf"
          class="hidden"
          @change="handleFileSelect"
        />

        <div v-if="!selectedFile">
          <i class="pi pi-file text-4xl text-surface-400 mb-3 block" />
          <p class="text-sm font-semibold text-surface-700 m-0 mb-1">
            Drop your .docx or .pdf file here
          </p>
          <p class="text-xs text-surface-500 m-0">or click to browse — max 10MB</p>
        </div>

        <div v-else class="flex items-center justify-between gap-3">
          <div class="flex items-center gap-3 min-w-0">
            <i
              :class="
                selectedFile?.name.endsWith('.pdf')
                  ? 'pi pi-file-pdf text-red-500'
                  : 'pi pi-file-word text-violet-600'
              "
              class="text-2xl shrink-0"
            />
            <div class="text-left min-w-0">
              <p class="text-sm font-semibold text-surface-900 m-0 truncate">
                {{ selectedFile.name }}
              </p>
              <p class="text-xs text-surface-500 m-0">{{ formatFileSize(selectedFile.size) }}</p>
            </div>
          </div>
          <Button
            icon="pi pi-times"
            severity="secondary"
            text
            rounded
            size="small"
            @click.stop="removeFile"
          />
        </div>
      </div>

      <!-- Metadata form -->
      <div class="space-y-3">
        <div>
          <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
            Template Name <span class="text-red-500">*</span>
          </label>
          <InputText
            v-model="templateName"
            placeholder="e.g., Certificate of Insurance"
            class="w-full"
            size="small"
          />
        </div>

        <div>
          <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
            Description
          </label>
          <Textarea
            v-model="description"
            placeholder="Brief description of this template..."
            class="w-full"
            rows="2"
            auto-resize
          />
        </div>

        <div>
          <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
            Category <span class="text-red-500">*</span>
          </label>
          <Select
            v-model="category"
            :options="categoryOptions"
            option-label="title"
            option-value="value"
            placeholder="Select a category..."
            class="w-full"
            size="small"
            :loading="loadingCategories"
          />
        </div>

        <div class="grid grid-cols-2 gap-2 pt-1">
          <div class="flex items-center gap-2">
            <Checkbox v-model="requiresPolicy" :binary="true" inputId="w-requires-policy" />
            <label for="w-requires-policy" class="text-sm text-surface-700 cursor-pointer"
              >Requires Policy</label
            >
          </div>
          <div class="flex items-center gap-2">
            <Checkbox v-model="showCoverages" :binary="true" inputId="w-show-coverages" />
            <label for="w-show-coverages" class="text-sm text-surface-700 cursor-pointer"
              >Show Coverages</label
            >
          </div>
          <div class="flex items-center gap-2">
            <Checkbox v-model="showCertificateHolder" :binary="true" inputId="w-show-cert-holder" />
            <label for="w-show-cert-holder" class="text-sm text-surface-700 cursor-pointer"
              >Show Certificate Holder</label
            >
          </div>
          <div class="flex items-center gap-2">
            <Checkbox v-model="showNamedInsured" :binary="true" inputId="w-show-named-insured" />
            <label for="w-show-named-insured" class="text-sm text-surface-700 cursor-pointer"
              >Show Named Insured</label
            >
          </div>
        </div>

        <div>
          <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
            Policy Type Filter
          </label>
          <Select
            v-model="policyType"
            :options="policyTypeOptions"
            option-label="label"
            option-value="value"
            placeholder="All policies (no filter)"
            class="w-full"
            size="small"
            show-clear
          />
          <p class="text-xs text-surface-400 mt-1 mb-0">
            Limits which policies appear in the policy dropdown when generating this template.
          </p>
        </div>

        <div>
          <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
            Template Purpose
          </label>
          <Select
            v-model="templatePurpose"
            :options="templatePurposeOptions"
            option-label="label"
            option-value="value"
            placeholder="None (plain client document)"
            class="w-full"
            size="small"
            show-clear
          />
          <p class="text-xs text-surface-400 mt-1 mb-0">
            Only set this if a backend process looks up this exact template by purpose
            (e.g. the shared policy change letter used for all lines of business).
          </p>
        </div>
      </div>
    </div>

    <!-- ── Step 2: field mapping ────────────────────────────────────────── -->
    <div v-else class="space-y-4">
      <div v-if="loading" class="flex flex-col items-center justify-center py-12 gap-3">
        <i class="pi pi-spin pi-spinner text-3xl text-surface-400" />
        <p class="text-sm text-surface-500 m-0">Loading template...</p>
      </div>

      <div v-else class="space-y-4">
        <Message v-if="error" severity="error" :closable="true" @close="error = ''">{{
          error
        }}</Message>

        <!-- Template info banner -->
        <div
          v-if="template"
          class="flex items-center gap-3 bg-violet-50 border border-violet-200 rounded-lg px-4 py-3"
        >
          <i class="pi pi-file-word text-xl text-violet-600 shrink-0" />
          <div class="min-w-0">
            <p class="text-sm font-semibold text-surface-900 m-0">{{ template.name }}</p>
            <p class="text-xs text-surface-500 m-0">
              {{ template.category || "Uncategorized" }} ·
              <span class="font-mono">{{
                template.template_path?.split("/").pop() ?? template.template_filename
              }}</span>
            </p>
          </div>
        </div>

        <!-- Unmapped variables alert -->
        <div
          v-if="unmappedVariables.length > 0"
          class="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3"
        >
          <p class="text-xs font-semibold text-amber-700 uppercase tracking-wider m-0 mb-2">
            {{ unmappedVariables.length }} unmapped variable{{
              unmappedVariables.length > 1 ? "s" : ""
            }}
            — must be mapped or ignored before saving
          </p>
          <div class="flex flex-wrap gap-1.5">
            <span
              v-for="v in unmappedVariables"
              :key="v"
              class="inline-flex items-center gap-1 text-xs bg-white border border-amber-300 text-amber-800 rounded px-2 py-0.5"
            >
              {{ v }}
              <button
                class="ml-1 text-violet-600 hover:text-violet-900"
                title="Map as database field"
                @click="addDatabaseField(v)"
              >
                <i class="pi pi-database text-[10px]" />
              </button>
              <button
                class="text-emerald-600 hover:text-emerald-900"
                title="Map as custom field"
                @click="addCustomField(v)"
              >
                <i class="pi pi-pencil text-[10px]" />
              </button>
              <button
                class="text-surface-400 hover:text-surface-700"
                title="Ignore — not used in generation"
                @click="ignoreVariable(v)"
              >
                <i class="pi pi-eye-slash text-[10px]" />
              </button>
            </span>
          </div>
        </div>
        <div
          v-else-if="ignoredVariables.size > 0"
          class="text-xs text-surface-400 flex items-center gap-1.5"
        >
          <i class="pi pi-check-circle text-emerald-500" />
          All variables mapped or ignored ({{ ignoredVariables.size }} ignored this session).
        </div>

        <!-- Tabs -->
        <Tabs v-model:value="activeTab">
          <TabList>
            <Tab value="database">
              <i class="pi pi-database mr-1.5" />
              Database Fields ({{ databaseFields.length }})
            </Tab>
            <Tab value="custom">
              <i class="pi pi-pencil mr-1.5" />
              Custom Fields ({{ customFields.length }})
            </Tab>
          </TabList>

          <TabPanels>
            <!-- Database fields tab -->
            <TabPanel value="database">
              <div class="pt-3">
                <div class="flex items-center justify-between mb-3">
                  <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">
                    Map template variables to database fields
                  </p>
                  <Button
                    label="Add Field"
                    icon="pi pi-plus"
                    size="small"
                    severity="secondary"
                    @click="addDatabaseField('')"
                  />
                </div>

                <div
                  v-if="databaseFields.length === 0"
                  class="text-center py-10 text-surface-400 text-sm"
                >
                  <i class="pi pi-database text-3xl mb-3 block opacity-40" />
                  No database field mappings. Click "Add Field" to get started.
                </div>

                <div v-else class="space-y-2">
                  <div
                    v-for="(field, idx) in databaseFields"
                    :key="idx"
                    class="border border-surface-200 rounded-lg p-3 bg-surface-50"
                  >
                    <div class="grid grid-cols-12 gap-2 items-end">
                      <div class="col-span-12 sm:col-span-4">
                        <label
                          class="block text-[10px] font-semibold text-surface-400 uppercase tracking-wider mb-1"
                          >Variable Name</label
                        >
                        <InputText
                          v-model="field.variable_name"
                          placeholder="e.g., client_name"
                          class="w-full"
                          size="small"
                        />
                      </div>
                      <div class="col-span-12 sm:col-span-3">
                        <label
                          class="block text-[10px] font-semibold text-surface-400 uppercase tracking-wider mb-1"
                          >Source Table</label
                        >
                        <Select
                          v-model="field.source_table"
                          :options="availableTables"
                          option-label="label"
                          option-value="name"
                          placeholder="Select table..."
                          class="w-full"
                          size="small"
                          @change="onTableSelected(idx)"
                        />
                      </div>
                      <div class="col-span-12 sm:col-span-4">
                        <label
                          class="block text-[10px] font-semibold text-surface-400 uppercase tracking-wider mb-1"
                          >Source Field</label
                        >
                        <Select
                          v-model="field.source_field"
                          :options="tableFieldsCache[field.source_table] ?? []"
                          option-label="label"
                          option-value="name"
                          placeholder="Select field..."
                          class="w-full"
                          size="small"
                          :disabled="!field.source_table"
                          editable
                        />
                      </div>
                      <div class="col-span-12 sm:col-span-1 flex justify-end sm:justify-center pb-0.5">
                        <Button
                          icon="pi pi-trash"
                          severity="danger"
                          text
                          rounded
                          size="small"
                          @click="removeDatabaseField(idx)"
                        />
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </TabPanel>

            <!-- Custom fields tab -->
            <TabPanel value="custom">
              <div class="pt-3">
                <div class="flex items-center justify-between mb-3">
                  <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">
                    Define custom fields with default values
                  </p>
                  <Button
                    label="Add Field"
                    icon="pi pi-plus"
                    size="small"
                    severity="secondary"
                    @click="addCustomField('')"
                  />
                </div>

                <div
                  v-if="customFields.length === 0"
                  class="text-center py-10 text-surface-400 text-sm"
                >
                  <i class="pi pi-pencil text-3xl mb-3 block opacity-40" />
                  No custom fields. Click "Add Field" to create one.
                </div>

                <div v-else class="space-y-2">
                  <div
                    v-for="(field, idx) in customFields"
                    :key="idx"
                    class="border border-surface-200 rounded-lg p-3 bg-surface-50"
                  >
                    <div class="grid grid-cols-12 gap-2 items-end">
                      <div class="col-span-12 sm:col-span-3">
                        <label
                          class="block text-[10px] font-semibold text-surface-400 uppercase tracking-wider mb-1"
                          >Variable Name</label
                        >
                        <InputText
                          v-model="field.name"
                          placeholder="e.g., broker_name"
                          class="w-full"
                          size="small"
                        />
                      </div>
                      <div class="col-span-12 sm:col-span-3">
                        <label
                          class="block text-[10px] font-semibold text-surface-400 uppercase tracking-wider mb-1"
                          >Display Label</label
                        >
                        <InputText
                          v-model="field.label"
                          placeholder="e.g., Broker Name"
                          class="w-full"
                          size="small"
                        />
                      </div>
                      <div class="col-span-12 sm:col-span-2">
                        <label
                          class="block text-[10px] font-semibold text-surface-400 uppercase tracking-wider mb-1"
                          >Type</label
                        >
                        <Select
                          v-model="field.field_type"
                          :options="fieldTypeOptions"
                          option-label="label"
                          option-value="value"
                          class="w-full"
                          size="small"
                        />
                      </div>
                      <div class="col-span-12 sm:col-span-3">
                        <label
                          class="block text-[10px] font-semibold text-surface-400 uppercase tracking-wider mb-1"
                          >Default Value</label
                        >
                        <div
                          v-if="field.field_type === 'checkbox'"
                          class="flex items-center gap-2 h-8"
                        >
                          <Checkbox
                            v-model="field.default_value"
                            :binary="true"
                            :inputId="`w-cf-default-${idx}`"
                          />
                          <label :for="`w-cf-default-${idx}`" class="text-sm text-surface-700"
                            >Default checked</label
                          >
                        </div>
                        <Select
                          v-else-if="field.field_type === 'radio'"
                          v-model="field.default_value"
                          :options="field.options?.filter((o) => o.trim()) ?? []"
                          placeholder="No default"
                          show-clear
                          class="w-full"
                          size="small"
                          :disabled="!field.options?.some((o) => o.trim())"
                        />
                        <InputText
                          v-else
                          v-model="field.default_value as string"
                          placeholder="Optional default"
                          class="w-full"
                          size="small"
                        />
                      </div>
                      <div class="col-span-12 sm:col-span-1 flex justify-end sm:justify-center pb-0.5">
                        <Button
                          icon="pi pi-trash"
                          severity="danger"
                          text
                          rounded
                          size="small"
                          @click="removeCustomField(idx)"
                        />
                      </div>
                    </div>

                    <div
                      v-if="field.field_type === 'radio'"
                      class="mt-2.5 pt-2.5 border-t border-surface-200"
                    >
                      <div class="flex items-center justify-between mb-2">
                        <span
                          class="text-[10px] font-semibold text-surface-400 uppercase tracking-wider"
                          >Radio Options</span
                        >
                        <Button
                          label="Add Option"
                          icon="pi pi-plus"
                          size="small"
                          severity="secondary"
                          text
                          @click="addRadioOption(idx)"
                        />
                      </div>
                      <div v-if="!field.options?.length" class="text-xs text-surface-400 italic">
                        No options yet — click "Add Option"
                      </div>
                      <div class="flex flex-wrap gap-2">
                        <div
                          v-for="(_opt, oi) in field.options"
                          :key="oi"
                          class="flex items-center gap-1"
                        >
                          <InputText
                            v-model="field.options![oi]"
                            :placeholder="`Option ${oi + 1}`"
                            size="small"
                            class="w-28"
                          />
                          <Button
                            icon="pi pi-times"
                            severity="danger"
                            text
                            rounded
                            size="small"
                            @click="removeRadioOption(idx, oi)"
                          />
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </TabPanel>
          </TabPanels>
        </Tabs>

        <!-- Test Generate -->
        <div class="border border-surface-200 rounded-lg overflow-hidden">
          <button
            type="button"
            class="w-full flex items-center justify-between px-4 py-2.5 bg-surface-50 hover:bg-surface-100 transition-colors"
            @click="showTestGenerate = !showTestGenerate"
          >
            <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >Test Generate (validate mappings before saving)</span
            >
            <i :class="showTestGenerate ? 'pi pi-chevron-up' : 'pi pi-chevron-down'" class="text-surface-400" />
          </button>
          <div v-if="showTestGenerate" class="p-4 space-y-3">
            <Message v-if="testError" severity="error" :closable="true" @close="testError = ''">{{
              testError
            }}</Message>
            <Message v-if="testResult" severity="success" :closable="true" @close="testResult = null">
              Test document generated.
              <a
                href="#"
                class="font-semibold underline"
                @click.prevent="downloadTestResult"
                >Download {{ testResult.filename }}</a
              >
            </Message>

            <div class="flex gap-3">
              <div class="flex-1">
                <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                  >Test Client</label
                >
                <AutoComplete
                  v-model="testClientSearch"
                  :suggestions="testClientSuggestions"
                  option-label="label"
                  placeholder="Search by name or code..."
                  class="w-full"
                  size="small"
                  :loading="loadingTestClients"
                  @complete="searchTestClients"
                  @item-select="onTestClientSelect"
                />
              </div>
              <div v-if="template?.requires_policy" class="flex-1">
                <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                  >Test Policy</label
                >
                <Select
                  v-model="testPolicyId"
                  :options="testPolicyOptions"
                  option-label="label"
                  option-value="value"
                  placeholder="Select policy..."
                  class="w-full"
                  size="small"
                  :loading="loadingTestPolicies"
                  :disabled="!testClientCode"
                />
              </div>
            </div>

            <template v-if="customFields.some((f) => f.name)">
              <p class="text-xs text-surface-400 m-0">Custom field values for this test:</p>
              <div class="grid grid-cols-2 gap-3">
                <div v-for="f in customFields.filter((f) => f.name)" :key="f.name">
                  <label class="block text-[10px] font-semibold text-surface-400 uppercase tracking-wider mb-1">{{
                    f.label || f.name
                  }}</label>
                  <div v-if="f.field_type === 'checkbox'" class="flex items-center h-8">
                    <Checkbox v-model="testCustomValues[f.name]" :binary="true" />
                  </div>
                  <InputText
                    v-else
                    v-model="testCustomValues[f.name] as string"
                    class="w-full"
                    size="small"
                  />
                </div>
              </div>
            </template>

            <Button
              label="Generate Test Document"
              icon="pi pi-play"
              size="small"
              :loading="testing"
              :disabled="!testClientCode || (template?.requires_policy && !testPolicyId)"
              @click="runTestGenerate"
            />
          </div>
        </div>
      </div>
    </div>

    <template #footer>
      <Button label="Cancel" severity="secondary" text @click="visible = false" />
      <Button
        v-if="step === 1"
        label="Next: Map Fields"
        icon="pi pi-arrow-right"
        icon-pos="right"
        :loading="uploading"
        :disabled="!selectedFile || !templateName || !category"
        @click="handleUpload"
      />
      <Button
        v-else
        label="Save Mappings"
        icon="pi pi-check"
        :loading="saving"
        :disabled="loading || unmappedVariables.length > 0"
        v-tooltip.top="unmappedVariables.length > 0 ? 'Map or ignore every variable first' : ''"
        @click="handleSave"
      />
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, computed, watch } from "vue";
import Dialog from "primevue/dialog";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import Textarea from "primevue/textarea";
import Select from "primevue/select";
import Checkbox from "primevue/checkbox";
import Message from "primevue/message";
import Tabs from "primevue/tabs";
import TabList from "primevue/tablist";
import Tab from "primevue/tab";
import TabPanels from "primevue/tabpanels";
import TabPanel from "primevue/tabpanel";
import AutoComplete from "primevue/autocomplete";
import { useToast } from "primevue/usetoast";
import {
  templateApi,
  type DocumentTemplate,
  type DatabaseFieldMapping,
  type CustomFieldDef,
  type GeneratedDocument,
} from "@/services/templateApi";
import { getAllCategories } from "@/services/documentCategoriesApi";
import { policiesApi } from "@/services/policiesApi";
import { api } from "@/services/api";

interface Props {
  modelValue: boolean;
  /** Existing template to configure mappings for. Omit/null to start the upload flow for a new template. */
  templateId?: number | null;
}

const SYSTEM_FIELDS = new Set(["current_date", "today", "current_datetime", "current_year"]);

const props = defineProps<Props>();
const emit = defineEmits<{
  (e: "update:modelValue", value: boolean): void;
  (e: "saved", template: DocumentTemplate): void;
}>();

const toast = useToast();

const visible = computed({
  get: () => props.modelValue,
  set: (v: boolean) => emit("update:modelValue", v),
});

const step = ref<1 | 2>(1);
const loading = ref(false);
const saving = ref(false);
const error = ref("");

// ── Step 1: upload form state ──────────────────────────────────────────────
const fileInputRef = ref<HTMLInputElement | null>(null);
const selectedFile = ref<File | null>(null);
const templateName = ref("");
const description = ref("");
const category = ref("");
const requiresPolicy = ref(true);
const showCoverages = ref(false);
const showCertificateHolder = ref(false);
const showNamedInsured = ref(false);
const policyType = ref<string | null>(null);
const templatePurpose = ref<string | null>(null);
const dragging = ref(false);
const uploading = ref(false);
const loadingCategories = ref(false);
const categoryOptions = ref<{ value: string; title: string }[]>([]);

const policyTypeOptions = [
  { label: "Auto / Vehicle", value: "auto" },
  { label: "Home / Property", value: "home" },
  { label: "Commercial / Liability", value: "commercial" },
];
const templatePurposeOptions = [
  { label: "Policy Change Letter (shared, all LOBs)", value: "policy_change_letter" },
];

async function loadCategories() {
  loadingCategories.value = true;
  try {
    const cats = await getAllCategories();
    categoryOptions.value = cats
      .filter((c) => c.is_active)
      .map((c) => ({ value: c.name, title: c.name }));
  } catch {
    // non-fatal
  } finally {
    loadingCategories.value = false;
  }
}

function triggerFileInput() {
  fileInputRef.value?.click();
}

function validateFile(file: File): string | null {
  const ext = file.name.split(".").pop()?.toLowerCase() ?? "";
  if (ext !== "docx" && ext !== "pdf") return "Only .docx or .pdf files are allowed";
  if (file.size > 10 * 1024 * 1024)
    return `File too large (${(file.size / 1024 / 1024).toFixed(1)}MB — max 10MB)`;
  return null;
}

function handleFileSelect(e: Event) {
  const file = (e.target as HTMLInputElement).files?.[0];
  if (!file) return;
  const err = validateFile(file);
  if (err) {
    error.value = err;
    return;
  }
  selectedFile.value = file;
  if (!templateName.value) {
    templateName.value = file.name.replace(/\.(docx|pdf)$/i, "").replace(/[_-]/g, " ");
  }
}

function handleDrop(e: DragEvent) {
  dragging.value = false;
  const file = e.dataTransfer?.files?.[0];
  if (!file) return;
  const err = validateFile(file);
  if (err) {
    error.value = err;
    return;
  }
  selectedFile.value = file;
  if (!templateName.value) {
    templateName.value = file.name.replace(/\.(docx|pdf)$/i, "").replace(/[_-]/g, " ");
  }
}

function removeFile() {
  selectedFile.value = null;
  if (fileInputRef.value) fileInputRef.value.value = "";
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

async function handleUpload() {
  if (!selectedFile.value || !templateName.value || !category.value) return;
  uploading.value = true;
  error.value = "";
  try {
    const meta = {
      name: templateName.value,
      category: category.value,
      requires_policy: requiresPolicy.value,
      show_coverages: showCoverages.value,
      show_certificate_holder: showCertificateHolder.value,
      show_named_insured: showNamedInsured.value,
      policy_type: policyType.value || null,
      template_purpose: templatePurpose.value || null,
      ...(description.value ? { description: description.value } : {}),
    };
    const uploaded = await templateApi.upload(selectedFile.value, meta);
    toast.add({ severity: "success", summary: "Template uploaded", life: 3000 });
    // Move straight into the mapping step for the template we just created —
    // no dialog close/reopen round-trip.
    step.value = 2;
    await loadData(uploaded.id);
  } catch (err: any) {
    error.value = err?.response?.data?.message ?? err?.message ?? "Upload failed";
  } finally {
    uploading.value = false;
  }
}

// ── Step 2: field mapping state ────────────────────────────────────────────
const activeTab = ref<"database" | "custom">("database");
const template = ref<DocumentTemplate | null>(null);
const availableTables = ref<{ name: string; label: string }[]>([]);
const tableFieldsCache = ref<Record<string, { name: string; label: string }[]>>({});
const ignoredVariables = ref<Set<string>>(new Set());
const unmappedVariables = ref<string[]>([]);
const databaseFields = ref<DatabaseFieldMapping[]>([]);
const customFields = ref<CustomFieldDef[]>([]);

const fieldTypeOptions = [
  { label: "Text", value: "text" },
  { label: "Checkbox", value: "checkbox" },
  { label: "Date", value: "date" },
  { label: "Radio", value: "radio" },
];

function onShow() {
  if (props.templateId) {
    step.value = 2;
    loadData(props.templateId);
  } else {
    step.value = 1;
    loadCategories();
  }
}

function recomputeUnmapped() {
  const allVariables = template.value?.field_mappings?.extracted_variables ?? [];
  const mappedVariables = new Set([
    ...databaseFields.value.map((f) => f.variable_name),
    ...customFields.value.map((f) => f.name),
  ]);
  unmappedVariables.value = allVariables.filter(
    (v) => !mappedVariables.has(v) && !SYSTEM_FIELDS.has(v) && !ignoredVariables.value.has(v),
  );
}

async function loadData(templateId: number) {
  loading.value = true;
  error.value = "";
  try {
    const [tpl, tables] = await Promise.all([
      templateApi.get(templateId),
      templateApi.getAvailableTables(),
    ]);
    template.value = tpl;
    availableTables.value = tables;

    const fm = tpl.field_mappings;
    databaseFields.value = fm?.database_fields?.map((f) => ({ ...f })) ?? [];
    customFields.value = fm?.custom_fields?.map((f) => ({ label: "", options: [], ...f })) ?? [];

    const uniqueTables = [
      ...new Set(databaseFields.value.map((f) => f.source_table).filter(Boolean)),
    ];
    await Promise.all(uniqueTables.map(loadTableFields));

    recomputeUnmapped();
  } catch (e: any) {
    error.value = e?.response?.data?.message ?? e?.message ?? "Failed to load template";
  } finally {
    loading.value = false;
  }
}

async function loadTableFields(tableName: string) {
  if (!tableName || tableFieldsCache.value[tableName]) return;
  try {
    const fields = await templateApi.getTableFields(tableName);
    tableFieldsCache.value = { ...tableFieldsCache.value, [tableName]: fields };
  } catch {
    // non-fatal
  }
}

async function onTableSelected(idx: number) {
  const table = databaseFields.value[idx]?.source_table;
  if (table) await loadTableFields(table);
}

function addDatabaseField(varName: string) {
  databaseFields.value.push({ variable_name: varName, source_table: "", source_field: "" });
  activeTab.value = "database";
  recomputeUnmapped();
}

function removeDatabaseField(idx: number) {
  databaseFields.value.splice(idx, 1);
  recomputeUnmapped();
}

function addCustomField(varName: string) {
  customFields.value.push({
    name: varName,
    label: "",
    field_type: varName.startsWith("chk_") ? "checkbox" : "text",
    default_value: null,
    options: [],
  });
  activeTab.value = "custom";
  recomputeUnmapped();
}

function ignoreVariable(varName: string) {
  ignoredVariables.value = new Set(ignoredVariables.value).add(varName);
  recomputeUnmapped();
}

function addRadioOption(idx: number) {
  const f = customFields.value[idx];
  if (!f.options) f.options = [];
  f.options.push("");
}

function removeRadioOption(fieldIdx: number, optIdx: number) {
  customFields.value[fieldIdx].options?.splice(optIdx, 1);
}

function removeCustomField(idx: number) {
  customFields.value.splice(idx, 1);
  recomputeUnmapped();
}

watch(databaseFields, recomputeUnmapped, { deep: true });
watch(customFields, recomputeUnmapped, { deep: true });

async function handleSave() {
  if (!template.value) return;
  saving.value = true;
  error.value = "";
  try {
    await templateApi.saveFieldMappings(template.value.id, {
      database_fields: databaseFields.value,
      custom_fields: customFields.value,
    });
    toast.add({ severity: "success", summary: "Saved", detail: "Field mappings saved", life: 3000 });
    visible.value = false;
    emit("saved", template.value);
  } catch (e: any) {
    error.value = e?.response?.data?.message ?? e?.message ?? "Failed to save mappings";
  } finally {
    saving.value = false;
  }
}

// ── Test generate ───────────────────────────────────────────────────────────
const showTestGenerate = ref(false);
const testClientSearch = ref<{ label: string; value: string } | null>(null);
const testClientSuggestions = ref<{ label: string; value: string }[]>([]);
const loadingTestClients = ref(false);
const testClientCode = ref<string | null>(null);
const testPolicyId = ref<number | null>(null);
const testPolicyOptions = ref<{ label: string; value: number }[]>([]);
const loadingTestPolicies = ref(false);
const testCustomValues = ref<Record<string, string | boolean>>({});
const testing = ref(false);
const testError = ref("");
const testResult = ref<GeneratedDocument | null>(null);

async function searchTestClients(event: { query: string }) {
  if (event.query.length < 2) {
    testClientSuggestions.value = [];
    return;
  }
  loadingTestClients.value = true;
  try {
    const { data } = await api.get<{ clients: { customer_code: string; name: string }[] }>(
      "/search",
      { params: { q: event.query } },
    );
    testClientSuggestions.value = (data.clients ?? []).map((c) => ({
      label: `${c.customer_code} — ${c.name}`,
      value: c.customer_code,
    }));
  } catch {
    testClientSuggestions.value = [];
  } finally {
    loadingTestClients.value = false;
  }
}

async function onTestClientSelect(event: { value: { label: string; value: string } }) {
  testClientCode.value = event.value.value;
  testPolicyId.value = null;
  testPolicyOptions.value = [];
  if (!template.value?.requires_policy) return;
  loadingTestPolicies.value = true;
  try {
    const policies = await policiesApi.list({ customer_code: event.value.value });
    testPolicyOptions.value = policies.map((p) => ({
      label: `${p.policy_number} — ${p.line_of_business ?? ""}`,
      value: p.id,
    }));
  } catch {
    testPolicyOptions.value = [];
  } finally {
    loadingTestPolicies.value = false;
  }
}

async function runTestGenerate() {
  if (!template.value || !testClientCode.value) return;
  testing.value = true;
  testError.value = "";
  testResult.value = null;
  try {
    testResult.value = await templateApi.generate(template.value.id, {
      client_code: testClientCode.value,
      policy_id: testPolicyId.value,
      custom_values: testCustomValues.value,
    });
  } catch (e: any) {
    testError.value = e?.response?.data?.message ?? e?.message ?? "Test generation failed";
  } finally {
    testing.value = false;
  }
}

async function downloadTestResult() {
  if (!testResult.value) return;
  try {
    const { blob, filename } = await templateApi.downloadBlob(testResult.value.id);
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  } catch {
    toast.add({ severity: "error", summary: "Download failed", life: 3000 });
  }
}

function resetState() {
  step.value = 1;
  selectedFile.value = null;
  templateName.value = "";
  description.value = "";
  category.value = "";
  requiresPolicy.value = true;
  showCoverages.value = false;
  showCertificateHolder.value = false;
  showNamedInsured.value = false;
  policyType.value = null;
  templatePurpose.value = null;
  error.value = "";

  template.value = null;
  databaseFields.value = [];
  customFields.value = [];
  unmappedVariables.value = [];
  ignoredVariables.value = new Set();
  tableFieldsCache.value = {};
  activeTab.value = "database";

  showTestGenerate.value = false;
  testClientSearch.value = null;
  testClientSuggestions.value = [];
  testClientCode.value = null;
  testPolicyId.value = null;
  testPolicyOptions.value = [];
  testCustomValues.value = {};
  testError.value = "";
  testResult.value = null;
}
</script>
