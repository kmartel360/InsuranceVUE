<script setup lang="ts">
import { computed, nextTick, onMounted, reactive, ref, watch } from "vue";
import AutoComplete from "primevue/autocomplete";
import Button from "primevue/button";
import Checkbox from "primevue/checkbox";
import ConfirmDialog from "primevue/confirmdialog";
import Dialog from "primevue/dialog";
import Drawer from "primevue/drawer";
import IconField from "primevue/iconfield";
import InputIcon from "primevue/inputicon";
import InputText from "primevue/inputtext";
import Select from "primevue/select";
import SelectButton from "primevue/selectbutton";
import Skeleton from "primevue/skeleton";
import Tag from "primevue/tag";
import Textarea from "primevue/textarea";
import { useConfirm } from "primevue/useconfirm";
import { useToast } from "primevue/usetoast";

import { accountsApi, type AccountSearchResult } from "@/services/accountsApi";
import {
  EMAIL_CATEGORIES,
  buildOutlookWebComposeUrl,
  emailTemplatesApi,
  type AvailableVariables,
  type EmailCategory,
  type EmailDeliveryCapabilities,
  type EmailTemplate,
  type PreviewResult,
} from "@/services/emailTemplatesApi";

const toast = useToast();
const confirm = useConfirm();

// ─── State ────────────────────────────────────────────────────────────────────
const templates = ref<EmailTemplate[]>([]);
const loading = ref(false);
const saving = ref(false);
const deleting = ref(false);
const resetting = ref(false);
const capabilities = ref<EmailDeliveryCapabilities | null>(null);

const selectedKey = ref<string | null>(null);
const selectedTemplate = ref<EmailTemplate | null>(null);
const listSearch = ref("");
const activeCategory = ref<string>("all");

const form = reactive<{
  name: string;
  category: EmailCategory;
  subject: string;
  body: string;
}>({
  name: "",
  category: "general",
  subject: "",
  body: "",
});
const dirty = ref(false);
const editingName = ref(false);
const nameInput = ref<{ $el?: HTMLElement } | null>(null);

const subjectInputRef = ref<{ $el?: HTMLElement } | null>(null);
const bodyInputRef = ref<{ $el?: HTMLElement } | null>(null);
const activeField = ref<"subject" | "body">("body");
const cursorPos = ref(0);

// Variables drawer
const showVariablesDrawer = ref(false);
const availableVariables = ref<AvailableVariables>({});
const variableSearch = ref("");

// Preview mode & data
const workspaceTab = ref<"edit" | "preview">("edit");
const workspaceTabOptions = [
  { label: "Edit Template", value: "edit" },
  { label: "Live Preview", value: "preview" },
];
const previewFormat = ref<"html" | "text">("html");
const previewFormatOptions = [
  { label: "Branded HTML", value: "html" },
  { label: "Plain Text", value: "text" },
];
const previewBrandedWrapper = ref(true);
const previewLoading = ref(false);
const previewResult = ref<PreviewResult | null>(null);
const previewAccount = ref<AccountSearchResult | null>(null);
const accountSuggestions = ref<AccountSearchResult[]>([]);
const exportingEml = ref(false);

// Gemini template assistant
const showAiDialog = ref(false);
const aiInstruction = ref("");
const aiMode = ref<"template" | "polish" | "shorten">("template");
const aiTone = ref<"professional" | "warm" | "concise">("professional");
const aiLoading = ref(false);
const aiModeOptions = [
  { label: "Generate New Template", value: "template" },
  { label: "Polish Current", value: "polish" },
  { label: "Shorten Current", value: "shorten" },
];
const aiToneOptions = [
  { label: "Professional", value: "professional" },
  { label: "Warm", value: "warm" },
  { label: "Concise", value: "concise" },
];

// New template dialog
const showNewDialog = ref(false);
const newForm = reactive<{ key: string; name: string; category: EmailCategory }>({
  key: "",
  name: "",
  category: "general",
});
const creating = ref(false);

// ─── Computed ─────────────────────────────────────────────────────────────────
const categoryLabelMap = computed<Record<string, string>>(() => {
  const map: Record<string, string> = {};
  for (const c of EMAIL_CATEGORIES) map[c.value] = c.label;
  return map;
});

const categoryCounts = computed<Record<string, number>>(() => {
  const counts: Record<string, number> = { all: templates.value.length };
  for (const c of EMAIL_CATEGORIES) counts[c.value] = 0;
  for (const t of templates.value) {
    const cat = t.category || "general";
    counts[cat] = (counts[cat] ?? 0) + 1;
  }
  return counts;
});

const filteredTemplates = computed(() => {
  const q = listSearch.value.trim().toLowerCase();
  return templates.value.filter((t) => {
    const cat = t.category || "general";
    if (activeCategory.value !== "all" && cat !== activeCategory.value) return false;
    if (!q) return true;
    return (
      t.name.toLowerCase().includes(q) ||
      t.key.toLowerCase().includes(q) ||
      (t.subject || "").toLowerCase().includes(q)
    );
  });
});

const filteredVariableGroups = computed(() => {
  const q = variableSearch.value.trim().toLowerCase();
  const result: AvailableVariables = {};
  for (const [group, vars] of Object.entries(availableVariables.value)) {
    const filtered = q
      ? vars.filter(
          (v) =>
            v.variable.toLowerCase().includes(q) ||
            v.description.toLowerCase().includes(q) ||
            v.field_name.toLowerCase().includes(q),
        )
      : vars;
    if (filtered.length) result[group] = filtered;
  }
  return result;
});

const knownVariableSet = computed(() => {
  const set = new Set<string>();
  for (const vars of Object.values(availableVariables.value)) {
    for (const v of vars) set.add(v.variable);
  }
  return set;
});

const unknownVariablesInEditor = computed(() => {
  if (knownVariableSet.value.size === 0) return [];
  const combined = `${form.subject}\n${form.body}`;
  const matches = combined.match(/\{[a-zA-Z0-9_]+\}/g) ?? [];
  return Array.from(new Set(matches.filter((m) => !knownVariableSet.value.has(m))));
});

// ─── Watchers ─────────────────────────────────────────────────────────────────
watch(
  () => ({ ...form }),
  (val) => {
    if (!selectedTemplate.value) return;
    dirty.value =
      val.name !== selectedTemplate.value.name ||
      val.category !== ((selectedTemplate.value.category || "general") as EmailCategory) ||
      val.subject !== selectedTemplate.value.subject ||
      val.body !== selectedTemplate.value.body;
  },
  { deep: true },
);

// ─── Load ─────────────────────────────────────────────────────────────────────
async function loadTemplates() {
  loading.value = true;
  try {
    const res = await emailTemplatesApi.getAll({ per_page: 200 });
    templates.value = res.data.data;
  } catch {
    toast.add({
      severity: "error",
      summary: "Load failed",
      detail: "Failed to load email templates.",
      life: 3500,
    });
  } finally {
    loading.value = false;
  }
}

async function loadVariablesAndCapabilities() {
  await Promise.all([
    emailTemplatesApi
      .getAvailableVariables()
      .then((res) => {
        availableVariables.value = res.data.data;
      })
      .catch(() => {}),
    emailTemplatesApi
      .getDeliveryCapabilities()
      .then((res) => {
        capabilities.value = res.data;
      })
      .catch(() => {}),
  ]);
}

onMounted(async () => {
  await Promise.all([loadTemplates(), loadVariablesAndCapabilities()]);
  if (templates.value.length > 0 && !selectedKey.value) {
    applyTemplate(templates.value[0]!);
  }
});

// ─── Selection ────────────────────────────────────────────────────────────────
function selectTemplate(tpl: EmailTemplate) {
  if (tpl.key === selectedKey.value) return;
  if (dirty.value) {
    confirm.require({
      message: "You have unsaved changes. Discard them and switch templates?",
      header: "Unsaved Changes",
      icon: "pi pi-exclamation-triangle",
      acceptLabel: "Discard",
      rejectLabel: "Keep Editing",
      acceptProps: { severity: "danger", size: "small" },
      rejectProps: { severity: "secondary", outlined: true, size: "small" },
      accept: () => applyTemplate(tpl),
    });
    return;
  }
  applyTemplate(tpl);
}

function applyTemplate(tpl: EmailTemplate) {
  selectedKey.value = tpl.key;
  selectedTemplate.value = { ...tpl };
  form.name = tpl.name;
  form.category = (tpl.category || "general") as EmailCategory;
  form.subject = tpl.subject;
  form.body = tpl.body;
  dirty.value = false;
  editingName.value = false;
  previewResult.value = null;
  if (workspaceTab.value === "preview") {
    refreshPreview();
  }
}

function startEditName() {
  editingName.value = true;
  nextTick(() => {
    const el = nameInput.value?.$el as HTMLInputElement | undefined;
    el?.focus();
    el?.select();
  });
}

function commitEditName() {
  if (!form.name.trim() && selectedTemplate.value) {
    form.name = selectedTemplate.value.name;
  }
  editingName.value = false;
}

// ─── Save / Reset / Delete / Create ───────────────────────────────────────────
async function saveTemplate() {
  if (!selectedTemplate.value || !form.name.trim()) return;
  saving.value = true;
  try {
    const res = await emailTemplatesApi.update(selectedTemplate.value.key, {
      name: form.name.trim(),
      category: form.category,
      subject: form.subject,
      body: form.body,
    });
    const updated = res.data;
    const idx = templates.value.findIndex((t) => t.key === updated.key);
    if (idx !== -1) templates.value[idx] = updated;
    selectedTemplate.value = { ...updated };
    dirty.value = false;
    toast.add({
      severity: "success",
      summary: "Template saved",
      detail: `"${updated.name}" updated.`,
      life: 2500,
    });
  } catch (err) {
    const e = err as { response?: { data?: { error?: string } } };
    toast.add({
      severity: "error",
      summary: "Save failed",
      detail: e.response?.data?.error ?? "Failed to save template.",
      life: 4000,
    });
  } finally {
    saving.value = false;
  }
}

function confirmReset() {
  if (!selectedTemplate.value) return;
  confirm.require({
    message: `Reset "${selectedTemplate.value.name}" to the factory default wording?`,
    header: "Reset System Template",
    icon: "pi pi-refresh",
    acceptLabel: "Reset to Default",
    rejectLabel: "Cancel",
    acceptProps: { severity: "warn", size: "small" },
    rejectProps: { severity: "secondary", outlined: true, size: "small" },
    accept: resetTemplate,
  });
}

async function resetTemplate() {
  if (!selectedTemplate.value) return;
  resetting.value = true;
  try {
    const res = await emailTemplatesApi.reset(selectedTemplate.value.key);
    const updated = res.data;
    const idx = templates.value.findIndex((t) => t.key === updated.key);
    if (idx !== -1) templates.value[idx] = updated;
    applyTemplate(updated);
    toast.add({
      severity: "info",
      summary: "Template reset",
      detail: `"${updated.name}" restored to defaults.`,
      life: 3000,
    });
  } catch (err) {
    const e = err as { response?: { data?: { error?: string } } };
    toast.add({
      severity: "error",
      summary: "Reset failed",
      detail: e.response?.data?.error ?? "Failed to reset template.",
      life: 4000,
    });
  } finally {
    resetting.value = false;
  }
}

function confirmDelete() {
  if (!selectedTemplate.value) return;
  confirm.require({
    message: `Delete "${selectedTemplate.value.name}" permanently?`,
    header: "Delete Template",
    icon: "pi pi-trash",
    acceptLabel: "Delete",
    rejectLabel: "Cancel",
    acceptProps: { severity: "danger", size: "small" },
    rejectProps: { severity: "secondary", outlined: true, size: "small" },
    accept: deleteTemplate,
  });
}

async function deleteTemplate() {
  if (!selectedTemplate.value) return;
  const keyToDelete = selectedTemplate.value.key;
  const nameToDelete = selectedTemplate.value.name;
  deleting.value = true;
  try {
    await emailTemplatesApi.delete(keyToDelete);
    templates.value = templates.value.filter((t) => t.key !== keyToDelete);
    selectedKey.value = null;
    selectedTemplate.value = null;
    dirty.value = false;
    if (templates.value.length > 0) {
      applyTemplate(templates.value[0]!);
    }
    toast.add({
      severity: "success",
      summary: "Template deleted",
      detail: `"${nameToDelete}" deleted.`,
      life: 2500,
    });
  } catch (err) {
    const e = err as { response?: { data?: { error?: string } } };
    toast.add({
      severity: "error",
      summary: "Delete failed",
      detail: e.response?.data?.error ?? "Failed to delete template.",
      life: 4000,
    });
  } finally {
    deleting.value = false;
  }
}

function openNewDialog() {
  newForm.name = "";
  newForm.key = "";
  newForm.category = activeCategory.value !== "all" ? (activeCategory.value as EmailCategory) : "general";
  showNewDialog.value = true;
}

function onNewNameInput() {
  newForm.key = newForm.name
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "")
    .slice(0, 64);
}

async function createTemplate() {
  if (!newForm.key.trim() || !newForm.name.trim()) return;
  creating.value = true;
  try {
    const res = await emailTemplatesApi.create({
      key: newForm.key.trim(),
      name: newForm.name.trim(),
      category: newForm.category,
      subject: `${newForm.name.trim()} — {client_name}`,
      body: `Hi {first_name},\n\n\nBest regards,\n{broker_signature}`,
    });
    const created = res.data;
    templates.value.push(created);
    showNewDialog.value = false;
    activeCategory.value = "all";
    applyTemplate(created);
    workspaceTab.value = "edit";
    toast.add({
      severity: "success",
      summary: "Template created",
      detail: `"${created.name}" is ready to edit.`,
      life: 2500,
    });
  } catch (err) {
    const e = err as { response?: { data?: { error?: string } } };
    toast.add({
      severity: "error",
      summary: "Create failed",
      detail: e.response?.data?.error ?? "Failed to create template.",
      life: 4000,
    });
  } finally {
    creating.value = false;
  }
}

// ─── Cursor & Variable Insertion ──────────────────────────────────────────────
function trackCursor(field: "subject" | "body", event: Event) {
  activeField.value = field;
  const el = event.target as HTMLInputElement | HTMLTextAreaElement;
  cursorPos.value = el.selectionStart ?? (field === "subject" ? form.subject.length : form.body.length);
}

function insertVariable(variable: string) {
  const target = activeField.value;
  const current = target === "subject" ? form.subject : form.body;
  const pos = Math.min(cursorPos.value, current.length);
  const nextValue = current.slice(0, pos) + variable + current.slice(pos);
  if (target === "subject") {
    form.subject = nextValue;
  } else {
    form.body = nextValue;
  }
  cursorPos.value = pos + variable.length;
  nextTick(() => {
    const refObj = target === "subject" ? subjectInputRef.value : bodyInputRef.value;
    const el = refObj?.$el as HTMLInputElement | HTMLTextAreaElement | undefined;
    if (el && typeof el.setSelectionRange === "function") {
      el.focus();
      el.setSelectionRange(cursorPos.value, cursorPos.value);
    }
  });
}

// ─── Live Preview (Sample Data OR Real Account) ───────────────────────────────
async function searchAccounts(event: { query: string }) {
  const q = event.query.trim();
  if (q.length < 2) {
    accountSuggestions.value = [];
    return;
  }
  try {
    accountSuggestions.value = await accountsApi.search(q, 10);
  } catch {
    accountSuggestions.value = [];
  }
}

async function refreshPreview() {
  if (!selectedTemplate.value) return;
  previewLoading.value = true;
  try {
    const customerCode =
      previewAccount.value && typeof previewAccount.value === "object"
        ? previewAccount.value.customer_code
        : undefined;
    const res = await emailTemplatesApi.renderAdHoc({
      subject: form.subject,
      body: form.body,
      customer_code: customerCode,
      use_sample_data: !customerCode,
      use_branded_html: previewBrandedWrapper.value,
    });
    previewResult.value = res.data;
  } catch {
    toast.add({
      severity: "error",
      summary: "Preview failed",
      detail: "Could not render email preview.",
      life: 3500,
    });
  } finally {
    previewLoading.value = false;
  }
}

function onWorkspaceTabChange() {
  if (workspaceTab.value === "preview") {
    refreshPreview();
  }
}

async function downloadSampleEml() {
  if (!previewResult.value) await refreshPreview();
  if (!previewResult.value) return;
  exportingEml.value = true;
  try {
    const customerCode =
      previewAccount.value && typeof previewAccount.value === "object"
        ? previewAccount.value.customer_code
        : undefined;
    const res = await emailTemplatesApi.exportEml({
      to_email: previewAccount.value?.email || "john.smith@example.com",
      subject: previewResult.value.subject || form.name,
      body: previewResult.value.body,
      customer_code: customerCode,
      template_key: selectedTemplate.value?.key,
      use_branded_html: previewBrandedWrapper.value,
      log_activity: false,
    });
    const blob = new Blob([res.data], { type: "message/rfc822" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `${selectedTemplate.value?.key || "template"}_preview.eml`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
    toast.add({
      severity: "success",
      summary: "Test draft downloaded",
      detail: "Double-click the .eml file to verify how it opens in Outlook.",
      life: 4000,
    });
  } catch {
    toast.add({
      severity: "error",
      summary: "Export failed",
      detail: "Could not export test .eml file.",
      life: 3500,
    });
  } finally {
    exportingEml.value = false;
  }
}

function openPreviewInOutlookWeb() {
  if (!previewResult.value) return;
  const url = buildOutlookWebComposeUrl({
    to: previewAccount.value?.email || "",
    subject: previewResult.value.subject,
    body: previewResult.value.body,
  });
  window.open(url, "_blank", "noopener,noreferrer");
}

// ─── Gemini Template Assist ───────────────────────────────────────────────────
function openAiDialog() {
  aiMode.value = form.body.trim().length > 40 ? "polish" : "template";
  aiInstruction.value = "";
  showAiDialog.value = true;
}

async function runGeminiTemplateAssist() {
  aiLoading.value = true;
  try {
    const res = await emailTemplatesApi.aiAssist({
      mode: aiMode.value,
      instruction: aiInstruction.value.trim(),
      subject: form.subject,
      body: form.body,
      category: form.category,
      tone: aiTone.value,
      preserve_variables: true,
    });
    if (res.data.subject) form.subject = res.data.subject;
    if (res.data.body) form.body = res.data.body;
    showAiDialog.value = false;
    if (workspaceTab.value === "preview") {
      await refreshPreview();
    }
    toast.add({
      severity: "success",
      summary: "Template updated by Gemini",
      detail: "Review the wording and merge variables, then click Save.",
      life: 3500,
    });
  } catch (err) {
    const e = err as { response?: { data?: { error?: string } }; message?: string };
    toast.add({
      severity: "error",
      summary: "Gemini Assist failed",
      detail: e.response?.data?.error ?? e.message ?? "Could not draft template.",
      life: 4500,
    });
  } finally {
    aiLoading.value = false;
  }
}
</script>

<template>
  <div class="flex flex-col gap-4">
    <ConfirmDialog />

    <!-- Page header -->
    <header class="flex flex-wrap items-center justify-between gap-3">
      <div>
        <h1 class="m-0 text-xl font-bold tracking-tight text-surface-900">Email Templates</h1>
        <p class="m-0 mt-0.5 text-xs text-surface-500">
          Reusable brokerage email templates with live merge variables, personal signatures, and
          Outlook-ready HTML formatting.
        </p>
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <Button
          label="Variables"
          icon="pi pi-code"
          severity="secondary"
          outlined
          size="small"
          @click="showVariablesDrawer = true"
        />
        <Button
          label="New Template"
          icon="pi pi-plus"
          size="small"
          @click="openNewDialog"
        />
      </div>
    </header>

    <!-- Category Filter Rail -->
    <div class="flex flex-wrap items-center gap-1.5">
      <button
        type="button"
        class="inline-flex items-center gap-1.5 rounded-[4px] border px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer"
        :class="
          activeCategory === 'all'
            ? 'border-primary-500 bg-primary-50 text-primary-800'
            : 'border-surface-200 bg-surface-0 text-surface-600 hover:bg-surface-50'
        "
        @click="activeCategory = 'all'"
      >
        <span>All</span>
        <span class="tabular-nums text-[11px] opacity-75">{{ categoryCounts.all ?? 0 }}</span>
      </button>
      <button
        v-for="cat in EMAIL_CATEGORIES"
        :key="cat.value"
        type="button"
        class="inline-flex items-center gap-1.5 rounded-[4px] border px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer"
        :class="
          activeCategory === cat.value
            ? 'border-primary-500 bg-primary-50 text-primary-800'
            : 'border-surface-200 bg-surface-0 text-surface-600 hover:bg-surface-50'
        "
        @click="activeCategory = cat.value"
      >
        <span>{{ cat.label }}</span>
        <span class="tabular-nums text-[11px] opacity-75">{{ categoryCounts[cat.value] ?? 0 }}</span>
      </button>
    </div>

    <!-- Main 2-column workspace -->
    <div class="grid grid-cols-1 lg:grid-cols-[290px_minmax(0,1fr)] gap-4 items-start">
      <!-- Left rail: Template list -->
      <aside class="rounded-[2px] border border-surface-200 bg-surface-0 overflow-hidden">
        <div class="border-b border-surface-200 bg-surface-50 p-2.5">
          <IconField>
            <InputIcon class="pi pi-search text-xs" />
            <InputText
              v-model="listSearch"
              size="small"
              class="w-full"
              placeholder="Search templates…"
            />
          </IconField>
        </div>

        <div v-if="loading" class="p-3 space-y-2">
          <Skeleton v-for="n in 6" :key="n" height="48px" border-radius="2px" />
        </div>

        <div
          v-else-if="filteredTemplates.length === 0"
          class="p-6 text-center text-xs text-surface-500"
        >
          No templates match this filter.
        </div>

        <ul v-else class="m-0 list-none divide-y divide-surface-100 p-0 max-h-[640px] overflow-y-auto">
          <li v-for="tpl in filteredTemplates" :key="tpl.key">
            <button
              type="button"
              class="w-full text-left px-3 py-2.5 border-0 border-l-2 transition-colors cursor-pointer flex flex-col gap-1"
              :class="
                tpl.key === selectedKey
                  ? 'border-l-primary-600 bg-primary-50/50'
                  : 'border-l-transparent bg-surface-0 hover:bg-surface-50'
              "
              @click="selectTemplate(tpl)"
            >
              <div class="flex items-center justify-between gap-2">
                <span class="text-sm font-semibold text-surface-900 truncate">{{ tpl.name }}</span>
                <span
                  v-if="tpl.is_system"
                  class="text-[10px] font-semibold uppercase tracking-wider text-surface-400 shrink-0"
                >
                  System
                </span>
              </div>
              <div class="flex items-center justify-between gap-2 text-[11px] text-surface-500">
                <span class="truncate">{{ categoryLabelMap[tpl.category || "general"] || "General" }}</span>
                <span
                  v-if="tpl.key === selectedKey && dirty"
                  class="inline-flex items-center gap-1 text-amber-700 font-medium shrink-0"
                >
                  <span class="inline-block h-1.5 w-1.5 rounded-[1px] bg-amber-500" />
                  Unsaved
                </span>
              </div>
            </button>
          </li>
        </ul>
      </aside>

      <!-- Right workspace: Editor + Live Preview -->
      <section class="rounded-[2px] border border-surface-200 bg-surface-0 overflow-hidden">
        <div
          v-if="!selectedTemplate"
          class="flex flex-col items-center justify-center py-20 px-6 text-center text-surface-500"
        >
          <i class="pi pi-envelope text-3xl text-surface-300 mb-3" />
          <p class="m-0 text-sm font-medium text-surface-700">Select a template to edit</p>
          <p class="m-0 mt-1 text-xs">
            Choose one from the left or click <strong>New Template</strong> to create your own.
          </p>
        </div>

        <template v-else>
          <!-- Editor Header Band -->
          <div
            class="flex flex-wrap items-center justify-between gap-3 border-b border-surface-200 bg-surface-50 px-4 py-3"
          >
            <div class="min-w-0 flex-1">
              <div v-if="editingName" class="flex items-center gap-2">
                <InputText
                  ref="nameInput"
                  v-model="form.name"
                  size="small"
                  class="w-full max-w-sm"
                  @blur="commitEditName"
                  @keyup.enter="commitEditName"
                />
              </div>
              <div v-else class="flex flex-wrap items-center gap-2">
                <h2
                  class="m-0 text-base font-semibold text-surface-900 cursor-pointer hover:text-primary-700"
                  title="Click to rename template"
                  @click="startEditName"
                >
                  {{ form.name }}
                </h2>
                <button
                  type="button"
                  class="border-0 bg-transparent p-0 text-surface-400 hover:text-surface-700 cursor-pointer"
                  aria-label="Rename template"
                  @click="startEditName"
                >
                  <i class="pi pi-pencil text-xs" />
                </button>
                <Tag
                  :value="selectedTemplate.is_system ? 'System' : 'Custom'"
                  :severity="selectedTemplate.is_system ? 'secondary' : 'info'"
                />
                <span v-if="dirty" class="inline-flex items-center gap-1.5 text-xs text-amber-700">
                  <span class="inline-block h-1.5 w-1.5 rounded-[1px] bg-amber-500" />
                  Unsaved changes
                </span>
              </div>
              <p class="m-0 mt-0.5 text-[11px] text-surface-500">
                Key: {{ selectedTemplate.key }}
              </p>
            </div>

            <div class="flex flex-wrap items-center gap-2">
              <SelectButton
                v-model="workspaceTab"
                :options="workspaceTabOptions"
                option-label="label"
                option-value="value"
                size="small"
                :allow-empty="false"
                @change="onWorkspaceTabChange"
              />
              <Button
                label="Gemini Assist"
                icon="pi pi-sparkles"
                severity="secondary"
                outlined
                size="small"
                @click="openAiDialog"
              />
              <Button
                v-if="selectedTemplate.is_system"
                label="Reset"
                icon="pi pi-refresh"
                severity="secondary"
                outlined
                size="small"
                :loading="resetting"
                @click="confirmReset"
              />
              <Button
                v-else
                label="Delete"
                icon="pi pi-trash"
                severity="danger"
                outlined
                size="small"
                :loading="deleting"
                @click="confirmDelete"
              />
              <Button
                label="Save"
                icon="pi pi-check"
                size="small"
                :disabled="!dirty || saving"
                :loading="saving"
                @click="saveTemplate"
              />
            </div>
          </div>

          <!-- EDIT TAB -->
          <div v-if="workspaceTab === 'edit'" class="p-4 flex flex-col gap-4">
            <!-- Unknown variable warning -->
            <div
              v-if="unknownVariablesInEditor.length > 0"
              class="flex items-start gap-2 rounded-[2px] border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-900"
            >
              <i class="pi pi-exclamation-triangle text-amber-600 mt-0.5 shrink-0" />
              <div>
                <span class="font-semibold">Unrecognized placeholders:</span>
                <span class="ml-1">{{ unknownVariablesInEditor.join(", ") }}</span>
                <span class="block text-amber-800/90 mt-0.5">
                  Open <strong>Variables</strong> to see supported merge tokens that auto-fill when
                  sending.
                </span>
              </div>
            </div>

            <div class="grid grid-cols-1 md:grid-cols-[220px_minmax(0,1fr)] gap-3">
              <div>
                <label
                  class="block text-[11px] font-semibold uppercase tracking-wider text-surface-500 mb-1"
                >
                  Category
                </label>
                <Select
                  v-model="form.category"
                  :options="EMAIL_CATEGORIES"
                  option-label="label"
                  option-value="value"
                  size="small"
                  class="w-full"
                />
              </div>

              <div>
                <label
                  class="block text-[11px] font-semibold uppercase tracking-wider text-surface-500 mb-1"
                >
                  Subject Line
                </label>
                <InputText
                  ref="subjectInputRef"
                  v-model="form.subject"
                  size="small"
                  class="w-full"
                  placeholder="Email subject with optional {variables}"
                  @click="trackCursor('subject', $event)"
                  @keyup="trackCursor('subject', $event)"
                />
              </div>
            </div>

            <div>
              <div class="flex flex-wrap items-center justify-between gap-2 mb-1.5">
                <label class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
                  Email Body
                </label>
                <div class="flex flex-wrap items-center gap-1">
                  <span class="text-[11px] text-surface-400 mr-1">Quick insert:</span>
                  <button
                    v-for="token in [
                      '{first_name}',
                      '{policy_number}',
                      '{expiry_date}',
                      '{insurer_name}',
                      '{broker_signature}',
                    ]"
                    :key="token"
                    type="button"
                    class="rounded-[4px] border border-surface-200 bg-surface-50 px-1.5 py-0.5 text-[11px] text-surface-700 hover:border-primary-400 hover:bg-primary-50 cursor-pointer"
                    @click="insertVariable(token)"
                  >
                    {{ token }}
                  </button>
                  <Button
                    label="All Variables"
                    text
                    size="small"
                    class="!px-1.5 !py-0.5 !text-[11px]"
                    @click="showVariablesDrawer = true"
                  />
                </div>
              </div>
              <Textarea
                ref="bodyInputRef"
                v-model="form.body"
                rows="16"
                class="w-full text-sm leading-relaxed"
                placeholder="Write your email template here…"
                auto-resize
                @click="trackCursor('body', $event)"
                @keyup="trackCursor('body', $event)"
              />
            </div>

            <div
              class="flex flex-wrap items-center justify-between gap-2 rounded-[2px] border border-surface-200 bg-surface-50 px-3 py-2 text-xs text-surface-600"
            >
              <span>
                <i class="pi pi-info-circle text-surface-400 mr-1" />
                Use <code>{broker_signature}</code> to automatically insert each broker's personal
                signature from Account Settings.
              </span>
              <span v-if="capabilities?.broker_name" class="text-surface-500">
                Active broker: <strong>{{ capabilities.broker_name }}</strong>
              </span>
            </div>
          </div>

          <!-- LIVE PREVIEW TAB -->
          <div v-else class="p-4 flex flex-col gap-3.5">
            <!-- Preview controls bar -->
            <div
              class="flex flex-wrap items-end justify-between gap-3 rounded-[2px] border border-surface-200 bg-surface-50 p-3"
            >
              <div class="flex flex-wrap items-end gap-3 flex-1 min-w-[240px]">
                <div class="w-full sm:w-72">
                  <label
                    class="block text-[11px] font-semibold uppercase tracking-wider text-surface-500 mb-1"
                  >
                    Preview Against Real Account (optional)
                  </label>
                  <AutoComplete
                    v-model="previewAccount"
                    :suggestions="accountSuggestions"
                    option-label="name"
                    placeholder="Leave blank for sample client…"
                    size="small"
                    class="w-full"
                    input-class="w-full"
                    @complete="searchAccounts"
                    @item-select="refreshPreview"
                    @clear="refreshPreview"
                  >
                    <template #option="{ option }">
                      <div class="flex flex-col text-xs">
                        <span class="font-medium text-surface-900">{{ option.name }}</span>
                        <span class="text-surface-500">
                          #{{ option.customer_code }}
                          <span v-if="option.email"> · {{ option.email }}</span>
                        </span>
                      </div>
                    </template>
                  </AutoComplete>
                </div>

                <Button
                  v-if="previewAccount"
                  label="Use Sample Data"
                  severity="secondary"
                  text
                  size="small"
                  @click="
                    previewAccount = null;
                    refreshPreview();
                  "
                />
              </div>

              <div class="flex flex-wrap items-center gap-2">
                <label class="inline-flex items-center gap-1.5 text-xs text-surface-600 cursor-pointer">
                  <Checkbox
                    v-model="previewBrandedWrapper"
                    binary
                    input-id="tpl-preview-branded"
                    @change="refreshPreview"
                  />
                  <span>Branded frame</span>
                </label>
                <SelectButton
                  v-model="previewFormat"
                  :options="previewFormatOptions"
                  option-label="label"
                  option-value="value"
                  size="small"
                  :allow-empty="false"
                />
              </div>
            </div>

            <!-- Unresolved tokens banner -->
            <div
              v-if="previewResult?.unresolved_variables?.length"
              class="flex items-start gap-2 rounded-[2px] border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-900"
            >
              <i class="pi pi-exclamation-triangle text-amber-600 mt-0.5 shrink-0" />
              <div>
                <span class="font-semibold">Unresolved variables in this preview:</span>
                <span class="ml-1">{{ previewResult.unresolved_variables.join(", ") }}</span>
              </div>
            </div>

            <!-- Preview subject + actions -->
            <div
              class="flex flex-wrap items-center justify-between gap-2 rounded-[2px] border border-surface-200 bg-surface-0 px-3 py-2"
            >
              <div class="min-w-0">
                <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-400 mr-2">
                  Subject
                </span>
                <span class="text-sm font-semibold text-surface-900">
                  {{ previewResult?.subject || "(Empty subject)" }}
                </span>
              </div>
              <div class="flex items-center gap-1.5">
                <Button
                  label="Outlook Web"
                  icon="pi pi-external-link"
                  severity="secondary"
                  outlined
                  size="small"
                  :disabled="!previewResult"
                  @click="openPreviewInOutlookWeb"
                />
                <Button
                  label="Test Outlook Draft (.eml)"
                  icon="pi pi-download"
                  severity="secondary"
                  outlined
                  size="small"
                  :loading="exportingEml"
                  @click="downloadSampleEml"
                />
              </div>
            </div>

            <!-- Preview body output -->
            <div
              class="rounded-[2px] border border-surface-200 bg-surface-50 overflow-hidden"
              style="min-height: 420px"
            >
              <div
                v-if="previewLoading"
                class="flex items-center justify-center h-[420px] text-xs text-surface-500 gap-2"
              >
                <i class="pi pi-spin pi-spinner" />
                <span>Rendering template preview…</span>
              </div>
              <iframe
                v-else-if="previewFormat === 'html' && previewResult"
                :srcdoc="previewResult.html_body"
                sandbox=""
                title="Rendered HTML email preview"
                class="w-full h-[460px] border-0 bg-white block"
              />
              <pre
                v-else-if="previewResult"
                class="m-0 p-4 text-sm text-surface-800 whitespace-pre-wrap font-sans leading-relaxed bg-surface-0 min-h-[420px]"
              >{{ previewResult.body }}</pre>
            </div>
          </div>
        </template>
      </section>
    </div>

    <!-- Variables Drawer -->
    <Drawer
      v-model:visible="showVariablesDrawer"
      position="right"
      header="Available Merge Variables"
      :style="{ width: '380px', maxWidth: '94vw' }"
    >
      <div class="flex flex-col gap-3">
        <p class="m-0 text-xs text-surface-500">
          Click any variable to insert it into the active
          <strong>{{ activeField === "subject" ? "Subject" : "Body" }}</strong> field.
        </p>
        <IconField>
          <InputIcon class="pi pi-search text-xs" />
          <InputText
            v-model="variableSearch"
            size="small"
            class="w-full"
            placeholder="Filter variables…"
          />
        </IconField>

        <div
          v-for="(vars, group) in filteredVariableGroups"
          :key="group"
          class="rounded-[2px] border border-surface-200 bg-surface-0 overflow-hidden"
        >
          <div
            class="border-b border-surface-200 bg-surface-50 px-3 py-1.5 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
          >
            {{ group }}
          </div>
          <div class="divide-y divide-surface-100">
            <button
              v-for="v in vars"
              :key="v.variable"
              type="button"
              class="w-full text-left px-3 py-2 border-0 bg-surface-0 hover:bg-primary-50/50 cursor-pointer flex flex-col gap-0.5 transition-colors"
              @click="insertVariable(v.variable)"
            >
              <span class="text-xs font-semibold text-primary-700">{{ v.variable }}</span>
              <span class="text-[11px] text-surface-500">{{ v.description }}</span>
            </button>
          </div>
        </div>
      </div>
    </Drawer>

    <!-- New Template Dialog -->
    <Dialog
      v-model:visible="showNewDialog"
      header="Create Email Template"
      :style="{ width: '460px', maxWidth: '95vw' }"
      modal
      :draggable="false"
    >
      <div class="flex flex-col gap-3.5">
        <div>
          <label
            class="block text-[11px] font-semibold uppercase tracking-wider text-surface-500 mb-1"
          >
            Template Name
          </label>
          <InputText
            v-model="newForm.name"
            size="small"
            class="w-full"
            placeholder="e.g. Auto Renewal Follow-Up"
            @input="onNewNameInput"
          />
        </div>
        <div>
          <label
            class="block text-[11px] font-semibold uppercase tracking-wider text-surface-500 mb-1"
          >
            Category
          </label>
          <Select
            v-model="newForm.category"
            :options="EMAIL_CATEGORIES"
            option-label="label"
            option-value="value"
            size="small"
            class="w-full"
          />
        </div>
        <div>
          <label
            class="block text-[11px] font-semibold uppercase tracking-wider text-surface-500 mb-1"
          >
            Template Key
          </label>
          <InputText
            v-model="newForm.key"
            size="small"
            class="w-full"
            placeholder="auto_renewal_follow_up"
          />
          <p class="m-0 mt-1 text-[11px] text-surface-400">
            Unique identifier used internally. Cannot be changed after creation.
          </p>
        </div>
      </div>
      <template #footer>
        <div class="flex justify-end gap-2">
          <Button label="Cancel" severity="secondary" text size="small" @click="showNewDialog = false" />
          <Button
            label="Create Template"
            icon="pi pi-plus"
            size="small"
            :disabled="!newForm.name.trim() || !newForm.key.trim() || creating"
            :loading="creating"
            @click="createTemplate"
          />
        </div>
      </template>
    </Dialog>

    <!-- Gemini Template Assistant Dialog -->
    <Dialog
      v-model:visible="showAiDialog"
      header="Gemini Template Assistant"
      :style="{ width: '520px', maxWidth: '95vw' }"
      modal
      :draggable="false"
    >
      <div class="flex flex-col gap-3.5">
        <div
          v-if="capabilities && !capabilities.gemini_connected"
          class="rounded-[2px] border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-900"
        >
          Connect your Google Gemini API key in <strong>Account Settings → Integrations</strong> to
          use AI template drafting.
        </div>

        <div>
          <label
            class="block text-[11px] font-semibold uppercase tracking-wider text-surface-500 mb-1"
          >
            Action
          </label>
          <SelectButton
            v-model="aiMode"
            :options="aiModeOptions"
            option-label="label"
            option-value="value"
            size="small"
            :allow-empty="false"
          />
        </div>

        <div>
          <label
            class="block text-[11px] font-semibold uppercase tracking-wider text-surface-500 mb-1"
          >
            Tone
          </label>
          <SelectButton
            v-model="aiTone"
            :options="aiToneOptions"
            option-label="label"
            option-value="value"
            size="small"
            :allow-empty="false"
          />
        </div>

        <div>
          <label
            class="block text-[11px] font-semibold uppercase tracking-wider text-surface-500 mb-1"
          >
            What should this template cover?
          </label>
          <Textarea
            v-model="aiInstruction"
            rows="4"
            class="w-full text-sm"
            placeholder="e.g. Friendly 30-day renewal check-in asking if any drivers, vehicles, or mileage changed and inviting them to book a quick call."
          />
        </div>
      </div>

      <template #footer>
        <div class="flex justify-end gap-2">
          <Button label="Cancel" severity="secondary" text size="small" @click="showAiDialog = false" />
          <Button
            label="Generate with Gemini"
            icon="pi pi-sparkles"
            size="small"
            :loading="aiLoading"
            :disabled="aiLoading || Boolean(capabilities && !capabilities.gemini_connected)"
            @click="runGeminiTemplateAssist"
          />
        </div>
      </template>
    </Dialog>
  </div>
</template>
