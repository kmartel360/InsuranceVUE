<template>
  <Dialog
    v-model:visible="visible"
    header="Upload Document Template"
    :style="{ width: '640px', maxWidth: '96vw' }"
    modal
    @hide="resetForm"
  >
    <div class="space-y-4">
      <!-- Error message -->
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

        <!-- Checkboxes -->
        <div class="grid grid-cols-2 gap-2 pt-1">
          <div class="flex items-center gap-2">
            <Checkbox v-model="requiresPolicy" :binary="true" inputId="requires-policy" />
            <label for="requires-policy" class="text-sm text-surface-700 cursor-pointer"
              >Requires Policy</label
            >
          </div>
          <div class="flex items-center gap-2">
            <Checkbox v-model="showCoverages" :binary="true" inputId="show-coverages" />
            <label for="show-coverages" class="text-sm text-surface-700 cursor-pointer"
              >Show Coverages</label
            >
          </div>
          <div class="flex items-center gap-2">
            <Checkbox v-model="showCertificateHolder" :binary="true" inputId="show-cert-holder" />
            <label for="show-cert-holder" class="text-sm text-surface-700 cursor-pointer"
              >Show Certificate Holder</label
            >
          </div>
          <div class="flex items-center gap-2">
            <Checkbox v-model="showNamedInsured" :binary="true" inputId="show-named-insured" />
            <label for="show-named-insured" class="text-sm text-surface-700 cursor-pointer"
              >Show Named Insured</label
            >
          </div>
        </div>

        <!-- Policy type filter -->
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

        <!-- Template purpose (code hook, not a display category) -->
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
            Only set this if a backend process looks up this exact template by purpose (e.g. the
            shared policy change letter used for all lines of business).
          </p>
        </div>

        <!-- Coverage template scoping -->
        <div>
          <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
            Coverage Template
          </label>
          <Select
            v-model="coverageTemplateId"
            :options="coverageTemplateOptions"
            option-label="label"
            option-value="value"
            placeholder="None (universal fields only)"
            class="w-full"
            size="small"
            show-clear
            :loading="loadingCoverageTemplates"
          />
          <p class="text-xs text-surface-400 mt-1 mb-0">
            Scopes the field-mapping picker to this CoverageTemplate's assigned components only
            (e.g. "Certificate of Liability" → "General Liability"), instead of every component in
            the builder. Policy/Account/Client/Insurance Company fields remain available either way.
          </p>
        </div>
      </div>
    </div>

    <template #footer>
      <Button label="Cancel" severity="secondary" text @click="visible = false" />
      <Button
        label="Upload Template"
        icon="pi pi-upload"
        :loading="uploading"
        :disabled="!selectedFile || !templateName || !category"
        @click="handleUpload"
      />
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import Dialog from "primevue/dialog";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import Textarea from "primevue/textarea";
import Select from "primevue/select";
import Checkbox from "primevue/checkbox";
import Message from "primevue/message";
import { templateApi, type DocumentTemplate } from "@/services/templateApi";
import { commercialWizardApi, type CoverageTemplate } from "@/services/commercialWizardApi";
import { getAllCategories } from "@/services/documentCategoriesApi";

interface Props {
  modelValue: boolean;
}

const props = defineProps<Props>();
const emit = defineEmits<{
  (e: "update:modelValue", value: boolean): void;
  (e: "upload-complete", template: DocumentTemplate): void;
}>();

const visible = computed({
  get: () => props.modelValue,
  set: (v) => emit("update:modelValue", v),
});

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
const coverageTemplateId = ref<number | null>(null);

const coverageTemplates = ref<CoverageTemplate[]>([]);
const loadingCoverageTemplates = ref(false);
const coverageTemplateOptions = computed(() =>
  coverageTemplates.value.map((t) => ({ label: t.name, value: t.id })),
);

async function fetchCoverageTemplates() {
  loadingCoverageTemplates.value = true;
  try {
    const res = await commercialWizardApi.getCoverageTemplates({ is_active: true });
    coverageTemplates.value = res.data.application_types;
  } catch {
    // non-fatal
  } finally {
    loadingCoverageTemplates.value = false;
  }
}

const policyTypeOptions = [
  { label: "Auto / Vehicle", value: "auto" },
  { label: "Home / Property", value: "home" },
  { label: "Commercial / Liability", value: "commercial" },
];

const templatePurposeOptions = [
  { label: "Policy Change Letter (shared, all LOBs)", value: "policy_change_letter" },
];

const dragging = ref(false);
const uploading = ref(false);
const error = ref("");
const loadingCategories = ref(false);
const categoryOptions = ref<{ value: string; title: string }[]>([]);

onMounted(() => {
  loadCategories();
  fetchCoverageTemplates();
});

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
  error.value = "";
  if (!templateName.value) templateName.value = file.name.replace(/\.(docx|pdf)$/i, "");
}

function handleDrop(e: DragEvent) {
  dragging.value = false;
  const file = e.dataTransfer?.files[0];
  if (!file) return;
  const err = validateFile(file);
  if (err) {
    error.value = err;
    return;
  }
  selectedFile.value = file;
  error.value = "";
  if (!templateName.value) templateName.value = file.name.replace(/\.(docx|pdf)$/i, "");
}

function removeFile() {
  selectedFile.value = null;
  error.value = "";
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
      coverage_template_id: coverageTemplateId.value || null,
      ...(description.value ? { description: description.value } : {}),
    };
    const template = await templateApi.upload(selectedFile.value, meta);
    visible.value = false;
    emit("upload-complete", template);
  } catch (err: any) {
    error.value = err?.response?.data?.message ?? err?.message ?? "Upload failed";
  } finally {
    uploading.value = false;
  }
}

function resetForm() {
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
  coverageTemplateId.value = null;
  error.value = "";
}
</script>
