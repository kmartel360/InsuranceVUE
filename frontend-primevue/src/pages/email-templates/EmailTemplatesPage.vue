<script setup lang="ts">
import { ref, reactive, computed, watch, nextTick, onMounted } from "vue";
import { useToast } from "primevue/usetoast";
import { useConfirm } from "primevue/useconfirm";
import {
  emailTemplatesApi,
  type EmailTemplate,
  type AvailableVariables,
} from "@/services/emailTemplatesApi";

const toast = useToast();
const confirm = useConfirm();

// ─── State ────────────────────────────────────────────────────────────────────
const templates = ref<EmailTemplate[]>([]);
const loading = ref(false);
const saving = ref(false);
const deleting = ref(false);
const resetting = ref(false);
const selectedKey = ref<string | null>(null);
const selectedTemplate = ref<EmailTemplate | null>(null);
const listSearch = ref("");

const form = reactive({ name: "", subject: "", body: "" });
const dirty = ref(false);
const editingName = ref(false);
const nameInput = ref<InstanceType<any> | null>(null);

const bodyRef = ref<InstanceType<any> | null>(null);
const cursorPos = ref(0);

// Variables drawer
const showVariablesDrawer = ref(false);
const availableVariables = ref<AvailableVariables>({});
const variableSearch = ref("");

// Preview dialog
const showPreviewDialog = ref(false);
const previewLoading = ref(false);
const previewResult = ref<{ subject: string; body: string; using_sample_data: boolean } | null>(
  null,
);
const previewRecipient = ref("");

// New template dialog
const showNewDialog = ref(false);
const newForm = reactive({ key: "", name: "" });
const creating = ref(false);

// ─── Computed ─────────────────────────────────────────────────────────────────
const filteredTemplates = computed(() => {
  const q = listSearch.value.trim().toLowerCase();
  if (!q) return templates.value;
  return templates.value.filter(
    (t) => t.name.toLowerCase().includes(q) || t.key.toLowerCase().includes(q),
  );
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

const hasVariables = computed(() => Object.keys(availableVariables.value).length > 0);

// ─── Watchers ─────────────────────────────────────────────────────────────────
watch(
  () => ({ ...form }),
  (val) => {
    if (!selectedTemplate.value) return;
    dirty.value =
      val.name !== selectedTemplate.value.name ||
      val.subject !== selectedTemplate.value.subject ||
      val.body !== selectedTemplate.value.body;
  },
  { deep: true },
);

// ─── Load ─────────────────────────────────────────────────────────────────────
async function loadTemplates() {
  loading.value = true;
  try {
    const res = await emailTemplatesApi.getAll({ per_page: 100 });
    templates.value = res.data.data;
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to load templates",
      life: 3000,
    });
  } finally {
    loading.value = false;
  }
}

async function loadVariables() {
  try {
    const res = await emailTemplatesApi.getAvailableVariables();
    availableVariables.value = res.data.data;
  } catch {
    // Non-critical — silently fail
  }
}

onMounted(() => {
  loadTemplates();
  loadVariables();
});

// ─── Select template ──────────────────────────────────────────────────────────
function selectTemplate(key: string) {
  if (key === selectedKey.value) return;

  const doSelect = () => {
    const t = templates.value.find((x) => x.key === key) ?? null;
    selectedTemplate.value = t;
    selectedKey.value = key;
    if (t) {
      form.name = t.name;
      form.subject = t.subject;
      form.body = t.body;
    }
    dirty.value = false;
    editingName.value = false;
    previewResult.value = null;
    variableSearch.value = "";
  };

  if (dirty.value) {
    confirm.require({
      message: "You have unsaved changes. Discard and switch templates?",
      header: "Unsaved Changes",
      icon: "pi pi-exclamation-triangle",
      acceptLabel: "Discard",
      rejectLabel: "Keep Editing",
      acceptClass: "p-button-danger",
      accept: doSelect,
    });
  } else {
    doSelect();
  }
}

// ─── Save ─────────────────────────────────────────────────────────────────────
async function saveTemplate() {
  if (!selectedKey.value) return;
  saving.value = true;
  try {
    const res = await emailTemplatesApi.update(selectedKey.value, {
      name: form.name,
      subject: form.subject,
      body: form.body,
    });
    const updated = res.data;
    const idx = templates.value.findIndex((t) => t.key === selectedKey.value);
    if (idx !== -1) templates.value[idx] = updated;
    selectedTemplate.value = updated;
    dirty.value = false;
    toast.add({ severity: "success", summary: "Saved", detail: "Template updated", life: 2500 });
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to save template",
      life: 3000,
    });
  } finally {
    saving.value = false;
  }
}

// ─── Delete ───────────────────────────────────────────────────────────────────
function confirmDelete() {
  if (!selectedTemplate.value) return;
  confirm.require({
    message: `Delete "${selectedTemplate.value.name}"? This cannot be undone.`,
    header: "Delete Template",
    icon: "pi pi-trash",
    acceptLabel: "Delete",
    rejectLabel: "Cancel",
    acceptClass: "p-button-danger",
    accept: doDelete,
  });
}

async function doDelete() {
  if (!selectedKey.value) return;
  deleting.value = true;
  try {
    await emailTemplatesApi.delete(selectedKey.value);
    templates.value = templates.value.filter((t) => t.key !== selectedKey.value);
    selectedTemplate.value = null;
    selectedKey.value = null;
    dirty.value = false;
    toast.add({ severity: "success", summary: "Deleted", detail: "Template removed", life: 2500 });
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to delete template",
      life: 3000,
    });
  } finally {
    deleting.value = false;
  }
}

// ─── Reset ────────────────────────────────────────────────────────────────────
function confirmReset() {
  if (!selectedTemplate.value) return;
  confirm.require({
    message: `Reset "${selectedTemplate.value.name}" to its default content? Your edits will be lost.`,
    header: "Reset to Default",
    icon: "pi pi-refresh",
    acceptLabel: "Reset",
    rejectLabel: "Cancel",
    acceptClass: "p-button-warning",
    accept: doReset,
  });
}

async function doReset() {
  if (!selectedKey.value) return;
  resetting.value = true;
  try {
    const res = await emailTemplatesApi.reset(selectedKey.value);
    const updated = res.data;
    const idx = templates.value.findIndex((t) => t.key === selectedKey.value);
    if (idx !== -1) templates.value[idx] = updated;
    selectedTemplate.value = updated;
    form.name = updated.name;
    form.subject = updated.subject;
    form.body = updated.body;
    dirty.value = false;
    toast.add({
      severity: "success",
      summary: "Reset",
      detail: "Template restored to default",
      life: 2500,
    });
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to reset template",
      life: 3000,
    });
  } finally {
    resetting.value = false;
  }
}

// ─── Variable insertion ───────────────────────────────────────────────────────
function trackCursor(e: Event) {
  cursorPos.value = (e.target as HTMLTextAreaElement).selectionStart ?? 0;
}

function insertVariable(variable: string) {
  // variable already includes curly braces e.g. "{customer_code}"
  const pos = cursorPos.value;
  const body = form.body;
  form.body = body.slice(0, pos) + variable + body.slice(pos);
  dirty.value = true;
  cursorPos.value = pos + variable.length;
  showVariablesDrawer.value = false;
  nextTick(() => {
    const el = bodyRef.value?.$el as HTMLTextAreaElement | undefined;
    if (el) {
      el.selectionStart = el.selectionEnd = pos + variable.length;
      el.focus();
    }
  });
}

// ─── Preview ──────────────────────────────────────────────────────────────────
async function openPreview() {
  if (!selectedKey.value) return;
  showPreviewDialog.value = true;
  previewLoading.value = true;
  previewResult.value = null;
  try {
    const res = await emailTemplatesApi.preview(selectedKey.value, { use_sample_data: true });
    previewResult.value = res.data;
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to generate preview",
      life: 3000,
    });
    showPreviewDialog.value = false;
  } finally {
    previewLoading.value = false;
  }
}

function openInMail() {
  if (!previewResult.value) return;
  const subject = encodeURIComponent(previewResult.value.subject);
  const body = encodeURIComponent(previewResult.value.body);
  const to = previewRecipient.value.trim();
  window.open(`mailto:${to}?subject=${subject}&body=${body}`, "_blank");
}

function copyBody() {
  if (!previewResult.value) return;
  navigator.clipboard.writeText(previewResult.value.body).then(() => {
    toast.add({
      severity: "success",
      summary: "Copied",
      detail: "Email body copied to clipboard",
      life: 2000,
    });
  });
}

// ─── Name inline edit ─────────────────────────────────────────────────────────
function startEditName() {
  editingName.value = true;
  nextTick(() => {
    const el = nameInput.value?.$el as HTMLInputElement | undefined;
    el?.focus();
    el?.select();
  });
}

function commitName() {
  editingName.value = false;
  if (selectedTemplate.value && form.name !== selectedTemplate.value.name) {
    dirty.value = true;
  }
}

// ─── New template dialog ──────────────────────────────────────────────────────
function openNewDialog() {
  newForm.key = "";
  newForm.name = "";
  showNewDialog.value = true;
}

async function createTemplate() {
  const key = newForm.key.trim();
  const name = newForm.name.trim();
  if (!key || !name) return;

  creating.value = true;
  try {
    const res = await emailTemplatesApi.create({
      key,
      name,
      subject: name,
      body: `Dear {first_name},\n\n\n\nBest regards,`,
    });
    const created = res.data;
    templates.value.unshift(created);
    showNewDialog.value = false;
    selectTemplate(created.key);
    toast.add({
      severity: "success",
      summary: "Created",
      detail: `Template "${name}" created`,
      life: 2500,
    });
  } catch (err: any) {
    const detail = err?.response?.data?.message ?? "Failed to create template";
    toast.add({ severity: "error", summary: "Error", detail, life: 3000 });
  } finally {
    creating.value = false;
  }
}
</script>

<template>
  <div class="flex flex-col gap-4 min-h-full">
    <!-- Header -->
    <div class="flex items-center justify-between flex-wrap gap-2">
      <div>
        <h2 class="text-xl font-semibold tracking-tight text-surface-900 m-0">Email Templates</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">
          Manage and customise outbound email templates
        </p>
      </div>
    </div>

    <!-- Body: responsive two-panel layout -->
    <div class="flex flex-col lg:flex-row gap-4 flex-1 min-h-0 lg:h-[calc(100vh-160px)]">
      <!-- Left panel: template list -->
      <div class="flex flex-col gap-3 w-full lg:w-[280px] lg:shrink-0">
        <Card class="flex-1 overflow-hidden">
          <template #title>
            <div class="flex items-center justify-between">
              <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                >Templates</span
              >
              <Button
                icon="pi pi-plus"
                text
                size="small"
                aria-label="New template"
                v-tooltip.top="'New template'"
                @click="openNewDialog"
              />
            </div>
          </template>
          <template #content>
            <div class="flex flex-col gap-2 h-full">
              <InputText v-model="listSearch" placeholder="Search..." class="w-full" size="small" />
              <div
                class="flex flex-col gap-1 overflow-y-auto flex-1 max-h-60 lg:max-h-[calc(100vh-280px)]"
              >
                <div v-if="loading" class="flex justify-center py-4">
                  <ProgressSpinner style="width: 28px; height: 28px" />
                </div>
                <template v-else>
                  <button
                    v-for="t in filteredTemplates"
                    :key="t.key"
                    type="button"
                    class="w-full text-left px-3 py-2.5 rounded-[2px] border transition-colors cursor-pointer"
                    :class="
                      selectedKey === t.key
                        ? 'bg-primary-50 border-primary-200 text-primary-800 dark:bg-surface-800 dark:border-surface-600 dark:text-surface-0'
                        : 'bg-transparent border-transparent text-surface-700 hover:bg-surface-100 dark:hover:bg-surface-800'
                    "
                    @click="selectTemplate(t.key)"
                  >
                    <div class="flex items-center justify-between gap-2">
                      <span class="text-sm font-semibold truncate">{{ t.name }}</span>
                      <Tag
                        v-if="t.is_system"
                        severity="secondary"
                        value="System"
                        class="text-xs shrink-0"
                      />
                    </div>
                    <div class="text-xs text-surface-400 mt-0.5 truncate">{{ t.key }}</div>
                  </button>
                  <div
                    v-if="!filteredTemplates.length"
                    class="text-sm text-surface-400 text-center py-4"
                  >
                    No templates found
                  </div>
                </template>
              </div>
            </div>
          </template>
        </Card>
      </div>

      <!-- Right panel: editor -->
      <div class="flex-1 min-w-0">
        <!-- Empty state -->
        <div
          v-if="!selectedTemplate"
          class="h-full flex flex-col items-center justify-center gap-3 text-surface-400"
        >
          <i class="pi pi-envelope text-5xl" />
          <p class="text-sm m-0">Select a template to edit</p>
        </div>

        <!-- Editor -->
        <Card v-else class="h-full flex flex-col overflow-hidden">
          <template #title>
            <div class="flex items-center gap-3 min-w-0">
              <!-- Inline name editing -->
              <div class="flex items-center gap-2 min-w-0 flex-1">
                <InputText
                  v-if="editingName"
                  ref="nameInput"
                  v-model="form.name"
                  class="text-base font-semibold"
                  size="small"
                  @blur="commitName"
                  @keyup.enter="commitName"
                  @keyup.escape="editingName = false"
                />
                <span v-else class="text-base font-semibold text-surface-900 truncate">{{
                  form.name
                }}</span>
                <Button
                  icon="pi pi-pencil"
                  text
                  rounded
                  size="small"
                  v-tooltip.top="'Edit name'"
                  @click="startEditName"
                />
              </div>
              <Tag v-if="selectedTemplate.is_system" severity="info" value="System" />
              <Tag v-else severity="secondary" value="Custom" />
            </div>
          </template>

          <template #content>
            <div class="flex flex-col gap-4 h-full">
              <!-- Toolbar -->
              <div class="flex items-center gap-2 flex-wrap">
                <Button
                  label="Variables"
                  icon="pi pi-code"
                  severity="secondary"
                  size="small"
                  @click="showVariablesDrawer = true"
                />
                <Button
                  label="Preview"
                  icon="pi pi-eye"
                  severity="secondary"
                  size="small"
                  :disabled="!selectedKey"
                  @click="openPreview"
                />
                <Button
                  v-if="selectedTemplate.is_system"
                  label="Reset"
                  icon="pi pi-refresh"
                  severity="warn"
                  size="small"
                  :loading="resetting"
                  @click="confirmReset"
                />
                <Button
                  v-if="!selectedTemplate.is_system"
                  label="Delete"
                  icon="pi pi-trash"
                  severity="danger"
                  size="small"
                  :loading="deleting"
                  @click="confirmDelete"
                />
                <div class="flex-1" />
                <Button
                  label="Save"
                  icon="pi pi-check"
                  size="small"
                  :loading="saving"
                  :disabled="!dirty"
                  @click="saveTemplate"
                />
              </div>

              <!-- Subject -->
              <div>
                <label
                  class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                >
                  Subject
                </label>
                <InputText v-model="form.subject" class="w-full" placeholder="Email subject line" />
              </div>

              <!-- Body -->
              <div class="flex flex-col flex-1 min-h-0">
                <label
                  class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                >
                  Body
                </label>
                <Textarea
                  ref="bodyRef"
                  v-model="form.body"
                  class="w-full flex-1 text-sm"
                  style="resize: vertical; min-height: 240px"
                  @keyup="trackCursor"
                  @mouseup="trackCursor"
                  @click="trackCursor"
                />
                <p class="text-xs text-surface-400 mt-1 m-0">
                  Use <code class="font-sans bg-surface-100 px-1 rounded-[2px]">{variable_name}</code> for dynamic
                  content. Click <strong>Variables</strong> to browse and insert.
                </p>
              </div>
            </div>
          </template>
        </Card>
      </div>
    </div>

    <!-- ─── Variables Drawer ─────────────────────────────────────────────────── -->
    <Drawer
      v-model:visible="showVariablesDrawer"
      header="Insert Variable"
      position="right"
      :style="{ width: '420px', maxWidth: '100vw' }"
    >
      <div class="flex flex-col gap-4 h-full">
        <InputText v-model="variableSearch" placeholder="Search variables..." class="w-full" />

        <div v-if="!hasVariables" class="text-sm text-surface-400 text-center py-6">
          Loading variables...
        </div>

        <div v-else class="flex flex-col gap-5 overflow-y-auto flex-1">
          <div v-for="(vars, group) in filteredVariableGroups" :key="group">
            <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2 m-0">
              {{ group }}
            </p>
            <div class="flex flex-col gap-1">
              <div
                v-for="v in vars"
                :key="v.field_name"
                class="flex items-start justify-between gap-3 p-2 rounded-[2px] hover:bg-surface-50"
              >
                <div class="flex-1 min-w-0">
                  <code
                    class="font-sans text-xs bg-surface-100 text-primary-700 px-1.5 py-0.5 rounded-[2px] font-semibold"
                  >
                    {{ v.variable }}
                  </code>
                  <p class="text-xs text-surface-500 mt-0.5 m-0">{{ v.description }}</p>
                </div>
                <Button
                  label="Insert"
                  size="small"
                  text
                  class="shrink-0"
                  @click="insertVariable(v.variable)"
                />
              </div>
            </div>
          </div>
          <div
            v-if="!Object.keys(filteredVariableGroups).length"
            class="text-sm text-surface-400 text-center py-4"
          >
            No variables match your search
          </div>
        </div>
      </div>
    </Drawer>

    <!-- ─── Preview Dialog ───────────────────────────────────────────────────── -->
    <Dialog
      v-model:visible="showPreviewDialog"
      header="Email Preview"
      :style="{ width: '680px', maxWidth: '95vw' }"
      modal
    >
      <div v-if="previewLoading" class="flex justify-center py-8">
        <ProgressSpinner />
      </div>

      <div v-else-if="previewResult" class="flex flex-col gap-4">
        <!-- Sample data notice -->
        <Message v-if="previewResult.using_sample_data" severity="info" class="m-0">
          Preview is using sample data — placeholders were not resolved from a real client.
        </Message>

        <!-- Subject -->
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
            Subject
          </label>
          <div
            class="bg-surface-50 border border-surface-200 rounded-[2px] px-3 py-2 text-sm text-surface-900"
          >
            {{ previewResult.subject }}
          </div>
        </div>

        <!-- Body -->
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
            Body
          </label>
          <pre
            class="bg-surface-50 border border-surface-200 rounded-[2px] px-3 py-2 text-sm text-surface-900 whitespace-pre-wrap font-sans overflow-y-auto m-0"
            style="max-height: 340px"
            >{{ previewResult.body }}</pre>
        </div>

        <!-- Compose section -->
        <Divider class="my-0" />
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
            Send via mail client
          </label>
          <div class="flex flex-wrap gap-2">
            <InputText
              v-model="previewRecipient"
              placeholder="Recipient email (optional)"
              class="flex-1 min-w-[200px]"
            />
            <Button label="Open in Mail" icon="pi pi-send" size="small" @click="openInMail" />
            <Button
              label="Copy Body"
              icon="pi pi-copy"
              size="small"
              severity="secondary"
              @click="copyBody"
            />
          </div>
        </div>
      </div>

      <template #footer>
        <Button label="Close" severity="secondary" @click="showPreviewDialog = false" />
      </template>
    </Dialog>

    <!-- ─── New Template Dialog ──────────────────────────────────────────────── -->
    <Dialog
      v-model:visible="showNewDialog"
      header="New Template"
      :style="{ width: '480px', maxWidth: '95vw' }"
      modal
    >
      <div class="flex flex-col gap-4 pt-1">
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
            Key
            <span class="text-surface-400 font-normal normal-case tracking-normal"
              >(unique identifier, camelCase)</span
            >
          </label>
          <InputText v-model="newForm.key" class="w-full" placeholder="e.g. welcomeEmail" />
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
            Display Name
          </label>
          <InputText v-model="newForm.name" class="w-full" placeholder="e.g. Welcome Email" />
        </div>
      </div>

      <template #footer>
        <Button label="Cancel" severity="secondary" @click="showNewDialog = false" />
        <Button
          label="Create"
          icon="pi pi-plus"
          :loading="creating"
          :disabled="!newForm.key.trim() || !newForm.name.trim()"
          @click="createTemplate"
        />
      </template>
    </Dialog>

    <ConfirmDialog />
  </div>
</template>
