<template>
  <div v-if="loading" class="flex flex-col items-center justify-center py-20 gap-3">
    <i class="pi pi-spin pi-spinner text-3xl text-surface-400" />
    <p class="text-sm text-surface-500 m-0">Loading template...</p>
  </div>

  <div v-else-if="!template" class="text-center py-20 text-surface-400">
    <i class="pi pi-exclamation-circle text-4xl mb-3 block" />
    <p class="text-sm m-0">Template not found.</p>
    <Button
      label="Back to Templates"
      size="small"
      severity="secondary"
      class="mt-4"
      @click="goBack"
    />
  </div>

  <div v-else class="space-y-5">
    <!-- Page header -->
    <div class="flex items-start justify-between gap-4 flex-wrap">
      <div class="flex items-center gap-3 min-w-0">
        <Button
          icon="pi pi-arrow-left"
          text
          rounded
          severity="secondary"
          size="small"
          @click="goBack"
        />
        <div class="min-w-0">
          <h2 class="text-2xl font-bold text-surface-900 m-0 truncate">{{ template.name }}</h2>
          <p class="text-sm text-surface-500 m-0 mt-0.5">
            Field Mappings · {{ template.category || "Uncategorized" }} ·
            <span class="tabular-nums">{{
              template.template_path?.split("/").pop() ?? template.template_filename
            }}</span>
          </p>
        </div>
      </div>
      <div class="flex items-center gap-2 shrink-0">
        <Button
          label="Back to Templates"
          severity="secondary"
          outlined
          size="small"
          @click="goBack"
        />
        <Button
          label="Save Mappings"
          icon="pi pi-check"
          size="small"
          :loading="saving"
          @click="handleSave"
        />
      </div>
    </div>

    <Message v-if="error" severity="error" :closable="true" @close="error = ''">{{
      error
    }}</Message>

    <!-- Unmapped variables — informational only, no longer blocks saving -->
    <div
      v-if="unmappedVariables.length > 0"
      class="rounded-[2px] border border-amber-200 bg-amber-50 px-4 py-3"
    >
      <div class="flex items-center justify-between mb-2 gap-3">
        <p class="text-xs font-semibold text-amber-700 uppercase tracking-wider m-0 shrink-0">
          {{ unmappedVariables.length }} unmapped variable{{
            unmappedVariables.length > 1 ? "s" : ""
          }}
          — you can save now and finish mapping later
        </p>
        <Button
          label="Suggest All"
          icon="pi pi-sparkles"
          size="small"
          text
          class="shrink-0"
          :loading="suggesting"
          @click="suggestAllMappings"
        />
      </div>
      <div class="flex items-center gap-2 mb-2">
        <IconField class="flex-1">
          <InputIcon class="pi pi-filter" />
          <InputText
            v-model="unmappedFilter"
            size="small"
            placeholder="Filter unmapped variables..."
            class="w-full"
          />
        </IconField>
        <SelectButton
          v-model="unmappedSortMode"
          :options="[
            { label: 'Document order', value: 'document' },
            { label: 'A-Z', value: 'alphabetical' },
          ]"
          option-label="label"
          option-value="value"
          size="small"
          :allow-empty="false"
        />
      </div>
      <p
        v-if="unmappedFilter && filteredUnmappedVariables.length === 0"
        class="text-xs text-surface-400 mb-2"
      >
        No unmapped variables match "{{ unmappedFilter }}".
      </p>
      <div class="flex flex-wrap gap-1.5">
        <span
          v-for="v in filteredUnmappedVariables"
          :key="v"
          class="inline-flex items-center gap-1 text-xs bg-surface-0 border border-amber-300 text-amber-800 rounded px-2 py-0.5"
        >
          {{ v }}
          <button
            class="text-primary hover:underline"
            title="Suggest a mapping"
            @click="openSuggestPopover($event, v)"
          >
            <i class="pi pi-sparkles text-[10px]" />
          </button>
          <button
            class="ml-1 text-surface-700 hover:text-surface-900"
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

    <Popover ref="suggestPopover">
      <div class="w-[28rem] max-w-[90vw]">
        <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0 mb-2">
          Suggestions for "{{ suggestPopoverVariable }}"
        </p>
        <div v-if="suggestingPopover" class="text-xs text-surface-400 py-2 text-center">
          <i class="pi pi-spin pi-spinner mr-1" />Searching fields...
        </div>
        <div v-else-if="popoverCandidates.length === 0" class="text-xs text-surface-400 py-2">
          No close matches found — map it manually instead.
        </div>
        <div v-else class="space-y-1">
          <button
            v-for="c in popoverCandidates"
            :key="`${c.table}.${c.field}`"
            class="w-full text-left px-2 py-1.5 rounded hover:bg-surface-100 flex items-center justify-between gap-3"
            @click="acceptSuggestion(c)"
          >
            <span class="text-sm text-surface-700">{{ c.tableLabel }} — {{ c.fieldLabel }}</span>
            <span class="text-xs text-surface-400 shrink-0">{{ Math.round(c.score * 100) }}%</span>
          </button>
        </div>
      </div>
    </Popover>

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
                class="border rounded-[2px] p-3"
                :class="
                  suggestedVariables[field.variable_name] !== undefined
                    ? 'border-amber-300 bg-amber-50/60 ring-1 ring-amber-200'
                    : 'border-surface-200 bg-surface-50'
                "
              >
                <div
                  v-if="suggestedVariables[field.variable_name] !== undefined"
                  class="flex items-center justify-between mb-2"
                >
                  <span class="text-[10px] font-semibold text-amber-700 uppercase tracking-wider">
                    <i class="pi pi-sparkles mr-1" />Suggested match ·
                    {{ Math.round(suggestedVariables[field.variable_name] * 100) }}% confidence —
                    review before saving
                  </span>
                  <Button
                    label="Confirm"
                    icon="pi pi-check"
                    size="small"
                    text
                    @click="confirmSuggestion(field.variable_name)"
                  />
                </div>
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
                      :options="groupedTables"
                      option-label="label"
                      option-value="name"
                      option-group-label="label"
                      option-group-children="items"
                      placeholder="Select table..."
                      class="w-full"
                      panel-class="max-w-[min(26rem,90vw)]"
                      size="small"
                      @change="onTableSelected(idx)"
                    >
                      <template #optiongroup="{ option }">
                        <span
                          class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                          >{{ option.label }}</span
                        >
                      </template>
                      <template #option="{ option }">
                        <span class="block truncate" :title="option.label">{{ option.label }}</span>
                      </template>
                    </Select>
                  </div>
                  <div class="col-span-12 sm:col-span-4">
                    <label
                      class="block text-[10px] font-semibold text-surface-400 uppercase tracking-wider mb-1"
                      >Source Field</label
                    >
                    <Select
                      v-model="field.source_field"
                      :options="fieldOptionsFor(field.source_table)"
                      option-label="label"
                      option-value="name"
                      :option-group-label="
                        fieldsHaveCategories(field.source_table) ? 'label' : undefined
                      "
                      :option-group-children="
                        fieldsHaveCategories(field.source_table) ? 'items' : undefined
                      "
                      placeholder="Select field..."
                      class="w-full"
                      panel-class="max-w-[min(26rem,90vw)]"
                      size="small"
                      :disabled="!field.source_table"
                      editable
                      filter
                      filter-placeholder="Search fields..."
                      filter-by="label"
                    >
                      <template
                        v-if="fieldsHaveCategories(field.source_table)"
                        #optiongroup="{ option }"
                      >
                        <span
                          class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                          >{{ option.label }}</span
                        >
                      </template>
                      <template #option="{ option }">
                        <span class="block truncate" :title="option.label">{{ option.label }}</span>
                      </template>
                    </Select>
                  </div>
                  <div class="col-span-12 sm:col-span-1 flex justify-end sm:justify-center pb-0.5">
                    <Button
                      icon="pi pi-trash"
                      severity="danger"
                      text
                      size="small"
                      class="h-7! w-7!"
                      aria-label="Remove field mapping"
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
                class="border border-surface-200 rounded-[2px] p-3 bg-surface-50"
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
                    <div v-if="field.field_type === 'checkbox'" class="flex items-center gap-2 h-8">
                      <Checkbox
                        v-model="field.default_value"
                        :binary="true"
                        :inputId="`fm-cf-default-${idx}`"
                      />
                      <label :for="`fm-cf-default-${idx}`" class="text-sm text-surface-700"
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
    <div class="border border-surface-200 rounded-[2px] overflow-hidden">
      <button
        type="button"
        class="w-full flex items-center justify-between px-4 py-2.5 bg-surface-50 hover:bg-surface-100 transition-colors"
        @click="showTestGenerate = !showTestGenerate"
      >
        <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
          >Test Generate (validate mappings before saving)</span
        >
        <i
          :class="showTestGenerate ? 'pi pi-chevron-up' : 'pi pi-chevron-down'"
          class="text-surface-400"
        />
      </button>
      <div v-if="showTestGenerate" class="p-4 space-y-3">
        <Message v-if="testError" severity="error" :closable="true" @close="testError = ''">{{
          testError
        }}</Message>
        <Message v-if="testResult" severity="success" :closable="true" @close="testResult = null">
          Test document generated.
          <a href="#" class="font-semibold underline" @click.prevent="downloadTestResult"
            >Download {{ testResult.filename }}</a
          >
        </Message>

        <div class="flex gap-3">
          <div class="flex-1">
            <label
              class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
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
        </div>

        <template v-if="customFields.some((f) => f.name)">
          <p class="text-xs text-surface-400 m-0">Custom field values for this test:</p>
          <div class="grid grid-cols-2 gap-3">
            <div v-for="f in customFields.filter((f) => f.name)" :key="f.name">
              <label
                class="block text-[10px] font-semibold text-surface-400 uppercase tracking-wider mb-1"
                >{{ f.label || f.name }}</label
              >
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
          :disabled="!testClientCode"
          @click="runTestGenerate"
        />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import IconField from "primevue/iconfield";
import InputIcon from "primevue/inputicon";
import SelectButton from "primevue/selectbutton";
import Select from "primevue/select";
import Checkbox from "primevue/checkbox";
import Message from "primevue/message";
import Tabs from "primevue/tabs";
import TabList from "primevue/tablist";
import Tab from "primevue/tab";
import TabPanels from "primevue/tabpanels";
import TabPanel from "primevue/tabpanel";
import AutoComplete from "primevue/autocomplete";
import Popover from "primevue/popover";
import { useToast } from "primevue/usetoast";
import {
  templateApi,
  isAccountDocumentTable,
  isAccountDocumentTemplate,
  type DocumentTemplate,
  type DatabaseFieldMapping,
  type CustomFieldDef,
  type FieldInfo,
  type GeneratedDocument,
} from "@/services/templateApi";
import { api } from "@/services/api";
import {
  suggestFieldMatches,
  SUGGESTION_THRESHOLD,
  type MatchCandidate,
} from "../utils/fieldMatcher";

const SYSTEM_FIELDS = new Set(["current_date", "today", "current_datetime", "current_year"]);

const route = useRoute();
const router = useRouter();
const toast = useToast();

const templateId = computed(() => Number(route.params.id));

const loading = ref(false);
const saving = ref(false);
const error = ref("");

const activeTab = ref<"database" | "custom">("database");
const template = ref<DocumentTemplate | null>(null);
const availableTables = ref<{ name: string; label: string; category?: string }[]>([]);

const groupedTables = computed(() => {
  const groups = new Map<string, { name: string; label: string; category?: string }[]>();
  for (const t of availableTables.value) {
    const category = t.category || "Other";
    if (!groups.has(category)) groups.set(category, []);
    groups.get(category)!.push(t);
  }
  return [...groups.entries()].map(([label, items]) => ({ label, items }));
});
const tableFieldsCache = ref<Record<string, FieldInfo[]>>({});

// Returns true when a table's fields span more than one category (e.g.
// commercial_coverage's "Property", "Liability", "Location & Premises", etc.) —
// only then is the Source Field dropdown worth grouping.
function fieldsHaveCategories(tableName: string): boolean {
  const fields = tableFieldsCache.value[tableName] ?? [];
  const categories = new Set(fields.map((f) => f.category || "General"));
  return categories.size > 1;
}

// Source Field options for a given table — grouped by category (same optgroup
// pattern as groupedTables) when the table has multiple categories, otherwise a
// flat list exactly as before.
function fieldOptionsFor(tableName: string): FieldInfo[] | { label: string; items: FieldInfo[] }[] {
  const fields = tableFieldsCache.value[tableName] ?? [];
  if (!fieldsHaveCategories(tableName)) return fields;
  const groups = new Map<string, FieldInfo[]>();
  for (const f of fields) {
    const category = f.category || "General";
    if (!groups.has(category)) groups.set(category, []);
    groups.get(category)!.push(f);
  }
  return [...groups.entries()].map(([label, items]) => ({ label, items }));
}

const ignoredVariables = ref<Set<string>>(new Set());
const unmappedVariables = ref<string[]>([]);
const unmappedFilter = ref("");
// Backend already returns extracted_variables in document (first-appearance) order.
const unmappedSortMode = ref<"document" | "alphabetical">("document");
const filteredUnmappedVariables = computed(() => {
  const q = unmappedFilter.value.trim().toLowerCase();
  const list = q
    ? unmappedVariables.value.filter((v) => v.toLowerCase().includes(q))
    : unmappedVariables.value;
  return unmappedSortMode.value === "alphabetical" ? [...list].sort() : list;
});
const databaseFields = ref<DatabaseFieldMapping[]>([]);
const customFields = ref<CustomFieldDef[]>([]);

// ── Fuzzy field-match suggestions ───────────────────────────────────────────
// Keyed by variable_name -> confidence (0-1). Purely a local UI hint: never
// sent to the backend, cleared on confirm/reject, never auto-saved.
const suggestedVariables = ref<Record<string, number>>({});
const suggesting = ref(false);
const suggestPopover = ref();
const suggestPopoverVariable = ref("");
const suggestingPopover = ref(false);
const popoverCandidates = ref<MatchCandidate[]>([]);

const fieldTypeOptions = [
  { label: "Text", value: "text" },
  { label: "Checkbox", value: "checkbox" },
  { label: "Date", value: "date" },
  { label: "Radio", value: "radio" },
];

function goBack() {
  router.push({ name: "admin-document-templates" });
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

async function loadData(id: number) {
  loading.value = true;
  error.value = "";
  try {
    const [tpl, tables] = await Promise.all([
      templateApi.get(id),
      templateApi.getAvailableTables(id),
    ]);
    if (!isAccountDocumentTemplate(tpl)) {
      await router.replace("/admin/policy-rewrite/document-templates");
      return;
    }
    template.value = tpl;
    availableTables.value = tables.filter((table) => isAccountDocumentTable(table.name));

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
    const fields = await templateApi.getTableFields(tableName, templateId.value);
    tableFieldsCache.value = { ...tableFieldsCache.value, [tableName]: fields };
  } catch {
    error.value = "Account document fields could not be loaded. Retry before mapping.";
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
  const variableName = databaseFields.value[idx]?.variable_name;
  databaseFields.value.splice(idx, 1);
  if (variableName) {
    const { [variableName]: _removed, ...rest } = suggestedVariables.value;
    suggestedVariables.value = rest;
  }
  recomputeUnmapped();
}

function confirmSuggestion(variableName: string) {
  const { [variableName]: _confirmed, ...rest } = suggestedVariables.value;
  suggestedVariables.value = rest;
}

/** Fetch field metadata for every table not yet cached, so fuzzy matching can search across all of them. */
async function preloadAllTableFields() {
  const missing = availableTables.value.filter((t) => !tableFieldsCache.value[t.name]);
  await Promise.all(missing.map((t) => loadTableFields(t.name)));
}

async function suggestAllMappings() {
  suggesting.value = true;
  try {
    await preloadAllTableFields();
    const bestByVariable: Record<string, MatchCandidate[]> = {};
    for (const variable of unmappedVariables.value) {
      bestByVariable[variable] = suggestFieldMatches(
        variable,
        availableTables.value,
        tableFieldsCache.value,
        1,
      );
    }
    let appliedCount = 0;
    for (const variable of unmappedVariables.value) {
      const [best] = bestByVariable[variable] ?? [];
      if (best && best.score >= SUGGESTION_THRESHOLD) {
        databaseFields.value.push({
          variable_name: variable,
          source_table: best.table,
          source_field: best.field,
        });
        suggestedVariables.value = { ...suggestedVariables.value, [variable]: best.score };
        appliedCount++;
      }
    }
    activeTab.value = "database";
    recomputeUnmapped();
    toast.add({
      severity: appliedCount ? "success" : "info",
      summary: appliedCount ? "Suggestions applied" : "No confident matches",
      detail: appliedCount
        ? `${appliedCount} field${appliedCount > 1 ? "s" : ""} suggested — review and confirm each.`
        : "No fields matched closely enough — try mapping these manually.",
      life: 4000,
    });
  } finally {
    suggesting.value = false;
  }
}

async function openSuggestPopover(event: Event, variableName: string) {
  suggestPopoverVariable.value = variableName;
  popoverCandidates.value = [];
  suggestPopover.value?.toggle(event);
  suggestingPopover.value = true;
  try {
    await preloadAllTableFields();
    popoverCandidates.value = suggestFieldMatches(
      variableName,
      availableTables.value,
      tableFieldsCache.value,
      3,
    );
  } finally {
    suggestingPopover.value = false;
  }
}

function acceptSuggestion(candidate: MatchCandidate) {
  const variableName = suggestPopoverVariable.value;
  databaseFields.value.push({
    variable_name: variableName,
    source_table: candidate.table,
    source_field: candidate.field,
  });
  suggestedVariables.value = { ...suggestedVariables.value, [variableName]: candidate.score };
  activeTab.value = "database";
  recomputeUnmapped();
  suggestPopover.value?.hide();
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
    const updated = await templateApi.saveFieldMappings(template.value.id, {
      database_fields: databaseFields.value,
      custom_fields: customFields.value,
    });
    template.value = updated;
    toast.add({
      severity: "success",
      summary: "Saved",
      detail: "Field mappings saved",
      life: 3000,
    });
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
      {
        params: { q: event.query },
      },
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

function onTestClientSelect(event: { value: { label: string; value: string } }) {
  testClientCode.value = event.value.value;
}

async function runTestGenerate() {
  if (!template.value || !testClientCode.value) return;
  testing.value = true;
  testError.value = "";
  testResult.value = null;
  try {
    testResult.value = await templateApi.generate(template.value.id, {
      client_code: testClientCode.value,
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

onMounted(() => loadData(templateId.value));
</script>
