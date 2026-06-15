<template>
  <Dialog
    v-model:visible="visible"
    header="Configure Field Mappings"
    :style="{ width: '900px', maxWidth: '96vw' }"
    modal
    @show="loadData"
    @hide="resetState"
  >
    <!-- Loading -->
    <div v-if="loading" class="flex flex-col items-center justify-center py-12 gap-3">
      <i class="pi pi-spin pi-spinner text-3xl text-surface-400" />
      <p class="text-sm text-surface-500 m-0">Loading template...</p>
    </div>

    <div v-else class="space-y-4">
      <!-- Error -->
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
          </span>
        </div>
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
                    <!-- Variable name -->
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
                    <!-- Source table -->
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
                    <!-- Source field -->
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
                    <!-- Remove -->
                    <div
                      class="col-span-12 sm:col-span-1 flex justify-end sm:justify-center pb-0.5"
                    >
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
                    <!-- Field name (template variable) -->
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
                    <!-- Plain language label -->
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
                    <!-- Field type -->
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
                    <!-- Default value -->
                    <div class="col-span-12 sm:col-span-3">
                      <label
                        class="block text-[10px] font-semibold text-surface-400 uppercase tracking-wider mb-1"
                        >Default Value</label
                      >
                      <!-- Checkbox default -->
                      <div
                        v-if="field.field_type === 'checkbox'"
                        class="flex items-center gap-2 h-8"
                      >
                        <Checkbox
                          v-model="field.default_value"
                          :binary="true"
                          :inputId="`cf-default-${idx}`"
                        />
                        <label :for="`cf-default-${idx}`" class="text-sm text-surface-700"
                          >Default checked</label
                        >
                      </div>
                      <!-- Radio default: pick from its own options -->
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
                      <!-- Text / date default -->
                      <InputText
                        v-else
                        v-model="field.default_value as string"
                        placeholder="Optional default"
                        class="w-full"
                        size="small"
                      />
                    </div>
                    <!-- Remove -->
                    <div
                      class="col-span-12 sm:col-span-1 flex justify-end sm:justify-center pb-0.5"
                    >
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

                  <!-- Radio options editor (shown only for radio type) -->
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
    </div>

    <template #footer>
      <Button label="Cancel" severity="secondary" text @click="visible = false" />
      <Button
        label="Save Mappings"
        icon="pi pi-check"
        :loading="saving"
        :disabled="loading"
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
import Select from "primevue/select";
import Checkbox from "primevue/checkbox";
import Message from "primevue/message";
import Tabs from "primevue/tabs";
import TabList from "primevue/tablist";
import Tab from "primevue/tab";
import TabPanels from "primevue/tabpanels";
import TabPanel from "primevue/tabpanel";
import { useToast } from "primevue/usetoast";
import {
  templateApi,
  type DocumentTemplate,
  type DatabaseFieldMapping,
  type CustomFieldDef,
} from "@/services/templateApi";

interface Props {
  modelValue: boolean;
  templateId?: number | null;
}

const SYSTEM_FIELDS = new Set(["current_date", "today", "current_datetime", "current_year"]);

const props = defineProps<Props>();
const emit = defineEmits<{
  (e: "update:modelValue", value: boolean): void;
  (e: "saved"): void;
}>();

const toast = useToast();

const visible = computed({
  get: () => props.modelValue,
  set: (v) => emit("update:modelValue", v),
});

const loading = ref(false);
const saving = ref(false);
const error = ref("");
const activeTab = ref<"database" | "custom">("database");

const template = ref<DocumentTemplate | null>(null);
const availableTables = ref<{ name: string; label: string }[]>([]);
const tableFieldsCache = ref<Record<string, { name: string; label: string }[]>>({});
const unmappedVariables = ref<string[]>([]);
const databaseFields = ref<DatabaseFieldMapping[]>([]);
const customFields = ref<CustomFieldDef[]>([]);

const fieldTypeOptions = [
  { label: "Text", value: "text" },
  { label: "Checkbox", value: "checkbox" },
  { label: "Date", value: "date" },
  { label: "Radio", value: "radio" },
];

watch(
  () => props.templateId,
  (id) => {
    if (id && props.modelValue) loadData();
  },
);

async function loadData() {
  if (!props.templateId) return;
  loading.value = true;
  error.value = "";
  try {
    const [tpl, tables] = await Promise.all([
      templateApi.get(props.templateId),
      templateApi.getAvailableTables(),
    ]);
    template.value = tpl;
    availableTables.value = tables;

    // Parse existing field mappings
    const fm = tpl.field_mappings;
    databaseFields.value = fm?.database_fields?.map((f) => ({ ...f })) ?? [];
    customFields.value = fm?.custom_fields?.map((f) => ({ label: "", options: [], ...f })) ?? [];

    // Pre-load table fields for already-mapped tables
    const uniqueTables = [
      ...new Set(databaseFields.value.map((f) => f.source_table).filter(Boolean)),
    ];
    await Promise.all(uniqueTables.map(loadTableFields));

    // Compute unmapped variables
    const allVariables = fm?.extracted_variables ?? [];
    const mappedVariables = new Set([
      ...databaseFields.value.map((f) => f.variable_name),
      ...customFields.value.map((f) => f.name),
    ]);
    unmappedVariables.value = allVariables.filter(
      (v) => !mappedVariables.has(v) && !SYSTEM_FIELDS.has(v),
    );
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
}

function removeDatabaseField(idx: number) {
  databaseFields.value.splice(idx, 1);
}

function addCustomField(varName: string) {
  customFields.value.push({
    name: varName,
    label: "",
    field_type: "text",
    default_value: null,
    options: [],
  });
  activeTab.value = "custom";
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
}

async function handleSave() {
  if (!props.templateId) return;
  saving.value = true;
  try {
    await templateApi.saveFieldMappings(props.templateId, {
      database_fields: databaseFields.value,
      custom_fields: customFields.value,
    });
    toast.add({
      severity: "success",
      summary: "Saved",
      detail: "Field mappings saved",
      life: 3000,
    });
    visible.value = false;
    emit("saved");
  } catch (e: any) {
    error.value = e?.response?.data?.message ?? e?.message ?? "Failed to save mappings";
  } finally {
    saving.value = false;
  }
}

function resetState() {
  template.value = null;
  databaseFields.value = [];
  customFields.value = [];
  unmappedVariables.value = [];
  tableFieldsCache.value = {};
  activeTab.value = "database";
  error.value = "";
}
</script>
