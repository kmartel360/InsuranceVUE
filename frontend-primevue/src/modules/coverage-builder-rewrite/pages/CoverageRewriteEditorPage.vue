<script setup lang="ts">
import { computed, onMounted, onUnmounted, onActivated, onDeactivated, ref } from "vue";
import { onBeforeRouteLeave, useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import { useConfirm } from "primevue/useconfirm";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import Select from "primevue/select";
import Checkbox from "primevue/checkbox";
import Dialog from "primevue/dialog";
import Message from "primevue/message";
import Tag from "primevue/tag";
import Skeleton from "primevue/skeleton";
import AutoComplete from "primevue/autocomplete";
import { accountsApi, type AccountSearchResult } from "@/services/accountsApi";
import CoverageRewriteRenderer from "../components/CoverageRewriteRenderer.vue";
import CoverageRewritePreview from "../components/CoverageRewritePreview.vue";
import CoverageRewriteOptionsEditor from "../components/CoverageRewriteOptionsEditor.vue";
import CoverageRewriteRuleEditor from "../components/CoverageRewriteRuleEditor.vue";
import {
  coverageBuilderApi,
  builderError,
  type Answers,
  type CoverageField,
  type CoverageGroup,
  type CoverageOption,
  type CoverageSection,
  type CoverageTable,
  type GroupKind,
  type PublishedComponent,
  type RewriteComponent,
  type SourceContext,
  type SourceEntity,
  type TableColumn,
  type TableRow,
  type VisibilityRule,
} from "../services/coverageBuilderApi";
import {
  MAX_TABLE_COLUMNS,
  MAX_TABLE_ROWS,
  addressKey,
  addressParts,
  addressTypes,
  blankDraft,
  cellKey,
  columnTypes,
  fieldTypes,
  fieldsOf,
  groupTones,
  identityIds,
  isChoiceType,
  isLockableType,
  isLocked,
  memberDefaults,
  move,
  newColumn,
  newField,
  newGroup,
  newRow,
  newSection,
  newTable,
  provinces,
  radioLayouts,
  rowsOf,
  sourceAttribute,
  sourceAttributes,
  sourceCaption,
  sourceEntities,
  withoutMemberChoices,
} from "../services/definition";

const route = useRoute();
const router = useRouter();
const toast = useToast();
const confirm = useConfirm();
const draft = ref(blankDraft());
const record = ref<RewriteComponent | null>(null);
const loading = ref(false);
const busy = ref(false);
const error = ref("");
const baseline = ref(JSON.stringify(draft.value));
const dirty = computed(() => baseline.value !== JSON.stringify(draft.value));
const mode = ref<"design" | "test">("design");
const selectedId = ref("");
const answers = ref<Answers>({});
const historyVisible = ref(false);
const historyVersion = ref<PublishedComponent | null>(null);
const historyLoading = ref(false);
const historyError = ref("");
const publishedIds = ref(new Set<string>());
const publishedOptions = ref(new Set<string>());
const fields = computed(() => fieldsOf(draft.value.definition));
const groups = computed(() => draft.value.definition.sections.flatMap((section) => section.groups));
const selectedField = computed(() => fields.value.find((field) => field.id === selectedId.value));
const fieldPublished = computed(
  () => !!selectedField.value && publishedIds.value.has(selectedField.value.id),
);
/** Published fields keep their type, except that choice fields may swap between Select and Radio. */
const fieldTypeChoices = computed(() =>
  fieldPublished.value && isChoiceType(selectedField.value!.type)
    ? fieldTypes.filter((type) => isChoiceType(type.value))
    : fieldTypes,
);
const fieldTypeLocked = computed(
  () => fieldPublished.value && !isChoiceType(selectedField.value!.type),
);
const selectedGroup = computed(() => groups.value.find((group) => group.id === selectedId.value));
const selectedSection = computed(() =>
  draft.value.definition.sections.find((section) => section.id === selectedId.value),
);
const fieldGroup = computed(() =>
  groups.value.find((group) => group.fields.some((field) => field.id === selectedId.value)),
);
const selectedTable = computed(
  () =>
    groups.value.find(
      (group) =>
        group.kind === "table" &&
        !!group.table &&
        [...group.table.rows, ...group.table.columns].some((item) => item.id === selectedId.value),
    )?.table,
);
const selectedRow = computed(() =>
  selectedTable.value?.rows.find((row) => row.id === selectedId.value),
);
const selectedColumn = computed(() =>
  selectedTable.value?.columns.find((column) => column.id === selectedId.value),
);
const groupSection = computed(() =>
  draft.value.definition.sections.find((section) =>
    section.groups.some((group) => group.id === selectedId.value),
  ),
);
const ruleFields = computed(() => fields.value.filter((field) => field.id !== selectedId.value));
const pickerFields = computed(() =>
  fields.value
    .filter((field) => field.type === "member")
    .map((field) => ({
      label: field.label.trim() || field.key || "Member picker",
      value: field.id,
    })),
);
/** Only entities that offer an attribute of the selected field's type can lock it. */
const sourceEntityChoices = computed(() => {
  const type = selectedField.value?.type;
  return sourceEntities.filter((entity) =>
    sourceAttributes[entity.value].some((attribute) => attribute.type === type),
  );
});
const sourceAttributeChoices = computed(() => {
  const field = selectedField.value;
  return field?.source
    ? sourceAttributes[field.source.entity].filter((attribute) => attribute.type === field.type)
    : [];
});
const selectedLocked = computed(() => !!selectedField.value && isLocked(selectedField.value));
const usesAccountData = computed(() =>
  fields.value.some((field) => field.type === "member" || !!field.source),
);
const pickerInUse = "A locked field reads from this member picker. Change its data source first.";
const testAccount = ref<AccountSearchResult | string | null>(null);
const accountSuggestions = ref<AccountSearchResult[]>([]);
const testContext = ref<SourceContext | null>(null);
const contextLoading = ref(false);
const contextError = ref("");
let contextRequest = 0;
const allGroups = computed(() =>
  draft.value.definition.sections.flatMap((section, index) =>
    section.groups
      .filter((group) => group.kind !== "table")
      .map((group) => ({
        label: `${section.title || `Section ${index + 1}`} / ${group.title || "Group"}`,
        value: group.id,
      })),
  ),
);
const json = () => JSON.parse(JSON.stringify(draft.value));

async function load() {
  const id = route.params.id;
  if (id === "new") return;
  loading.value = true;
  error.value = "";
  try {
    const component = await coverageBuilderApi.get(Number(id));
    const published = component.published_version
      ? await coverageBuilderApi.published(component.id, component.published_version)
      : null;
    record.value = component;
    draft.value = {
      name: component.name,
      description: component.description,
      definition: component.definition,
    };
    const frozen = published ? identityIds(published.definition) : null;
    publishedIds.value = frozen?.identities ?? new Set();
    publishedOptions.value = frozen?.options ?? new Set();
    baseline.value = JSON.stringify(draft.value);
  } catch (cause) {
    error.value = builderError(cause);
  } finally {
    loading.value = false;
  }
}
async function save() {
  busy.value = true;
  error.value = "";
  try {
    const result = record.value
      ? await coverageBuilderApi.save(record.value.id, record.value.version, json())
      : await coverageBuilderApi.create(json());
    record.value = result;
    draft.value = {
      name: result.name,
      description: result.description,
      definition: result.definition,
    };
    baseline.value = JSON.stringify(draft.value);
    toast.add({ severity: "success", summary: "Draft saved", life: 3000 });
    if (route.params.id === "new")
      await router.replace({ name: "coverage-builder-rewrite-editor", params: { id: result.id } });
  } catch (cause) {
    error.value = builderError(cause);
  } finally {
    busy.value = false;
  }
}
function publish() {
  confirm.require({
    header: "Publish this component?",
    message:
      "Creates an immutable version of the saved draft. This does not attach it to any policies.",
    acceptLabel: "Publish",
    rejectLabel: "Cancel",
    accept: async () => {
      if (!record.value || dirty.value) return;
      busy.value = true;
      error.value = "";
      try {
        record.value = await coverageBuilderApi.publish(record.value.id, record.value.version);
        const frozen = identityIds(draft.value.definition);
        publishedIds.value = frozen.identities;
        publishedOptions.value = frozen.options;
        toast.add({
          severity: "success",
          summary: `Version ${record.value.published_version} published`,
          life: 3000,
        });
      } catch (cause) {
        error.value = builderError(cause);
      } finally {
        busy.value = false;
      }
    },
  });
}
function addSection() {
  const section = newSection();
  draft.value.definition.sections.push(section);
  selectedId.value = section.id;
}
function addGroup(section: CoverageSection, kind: GroupKind = "fields") {
  const group = newGroup(kind);
  section.groups.push(group);
  if (group.table) addRow(group.table);
  else selectedId.value = group.id;
}
function addColumn(table: CoverageTable) {
  if (table.columns.length >= MAX_TABLE_COLUMNS) return;
  const column = newColumn();
  table.columns.push(column);
  selectedId.value = column.id;
}
function addRow(table: CoverageTable) {
  if (table.rows.length >= MAX_TABLE_ROWS) return;
  const row = newRow();
  table.rows.push(row);
  selectedId.value = row.id;
}
const groupEmpty = (group: CoverageGroup) => !group.fields.length && !group.table?.rows.length;
function changeKind(group: CoverageGroup, kind: GroupKind) {
  if (group.kind === kind || !groupEmpty(group)) return;
  group.kind = kind;
  if (kind === "table") group.table = newTable();
  else delete group.table;
}
function changeColumnType(table: CoverageTable, column: TableColumn, type: TableColumn["type"]) {
  column.type = type;
  column.options = [];
  const cleared: Answers = {};
  for (const row of table.rows) {
    row.option_overrides = row.option_overrides.filter((item) => item.column_id !== column.id);
    cleared[cellKey(row.id, column.id)] = null;
  }
  answers.value = { ...answers.value, ...cleared };
}
const overrideFor = (row: TableRow, column: TableColumn) =>
  row.option_overrides.find((item) => item.column_id === column.id);
function setNotApplicable(row: TableRow, column: TableColumn, on: boolean) {
  row.na_column_ids = on
    ? [...row.na_column_ids, column.id]
    : row.na_column_ids.filter((id) => id !== column.id);
  if (on)
    row.option_overrides = row.option_overrides.filter((item) => item.column_id !== column.id);
}
function setCustomOptions(row: TableRow, column: TableColumn, on: boolean) {
  row.option_overrides = on
    ? [
        ...row.option_overrides,
        {
          column_id: column.id,
          options: column.options.map((option) => ({ ...option, id: crypto.randomUUID() })),
        },
      ]
    : row.option_overrides.filter((item) => item.column_id !== column.id);
}
function setOverrideOptions(row: TableRow, column: TableColumn, options: CoverageOption[]) {
  const override = overrideFor(row, column);
  if (override) override.options = options;
}
function setRule(target: { show_when?: VisibilityRule }, rule: VisibilityRule | null) {
  if (rule) target.show_when = rule;
  else delete target.show_when;
}
function addField(group: CoverageGroup) {
  const field = newField();
  group.fields.push(field);
  selectedId.value = field.id;
}
function changeColumns(section: CoverageSection, columns: 1 | 2) {
  section.columns = columns;
  if (columns === 1)
    section.groups.forEach((group) => {
      group.column = 1;
    });
}
function changeType(field: CoverageField, type: CoverageField["type"]) {
  const previous = field.type;
  if (
    previous === "member" &&
    type !== "member" &&
    fields.value.some((item) => item.source?.picker_field_id === field.id)
  ) {
    error.value = pickerInUse;
    return;
  }
  const sameValues = isChoiceType(previous) && isChoiceType(type);
  field.type = type;
  if (field.source && sourceAttribute(field.source)?.type !== type) field.source = null;
  if (sameValues) return;
  field.options = [];
  // Untouched answers let defaults (primary insured, default province) apply to the new type.
  const next = { ...answers.value };
  delete next[field.id];
  if (previous === "address")
    for (const part of addressParts) delete next[addressKey(field.id, part)];
  answers.value = next;
}
/** Picks the member picker a new member source reads: one in the same group, else the first. */
function defaultPicker() {
  const local = fieldGroup.value?.fields.find((item) => item.type === "member");
  return local?.id ?? pickerFields.value[0]?.value ?? null;
}
function setSourceEntity(field: CoverageField, entity: SourceEntity | null) {
  const attribute = entity
    ? sourceAttributes[entity].find((item) => item.type === field.type)
    : undefined;
  field.source =
    entity && attribute
      ? {
          entity,
          attribute: attribute.value,
          picker_field_id: entity === "member" ? defaultPicker() : null,
          address_type: entity === "member" && attribute.type === "address" ? "primary" : null,
        }
      : null;
}
function setSourceAttribute(field: CoverageField, attribute: string) {
  if (!field.source) return;
  const memberAddress = field.source.entity === "member" && attribute === "address";
  field.source = {
    ...field.source,
    attribute,
    address_type: memberAddress ? (field.source.address_type ?? "primary") : null,
  };
}
const accountLabel = (account: AccountSearchResult) => `${account.name} · ${account.customer_code}`;
async function searchAccounts(event: { query: string }) {
  try {
    accountSuggestions.value = await accountsApi.search(event.query.trim(), 8);
  } catch {
    accountSuggestions.value = [];
  }
}
async function chooseAccount(account: AccountSearchResult) {
  const request = ++contextRequest;
  contextLoading.value = true;
  contextError.value = "";
  try {
    const context = await coverageBuilderApi.sourceContext(account.customer_code);
    if (request !== contextRequest) return;
    testContext.value = context;
    answers.value = withoutMemberChoices(draft.value.definition, answers.value);
  } catch (cause) {
    if (request !== contextRequest) return;
    testContext.value = null;
    contextError.value = builderError(cause);
  } finally {
    if (request === contextRequest) contextLoading.value = false;
  }
}
function clearAccount() {
  contextRequest++;
  testAccount.value = null;
  accountSuggestions.value = [];
  contextLoading.value = false;
  contextError.value = "";
  if (!testContext.value) return;
  testContext.value = null;
  answers.value = withoutMemberChoices(draft.value.definition, answers.value);
}
function moveField(groupId: string) {
  const group = draft.value.definition.sections
    .flatMap((section) => section.groups)
    .find((item) => item.id === groupId);
  const field = selectedField.value;
  if (!group || !field || !fieldGroup.value || group === fieldGroup.value) return;
  fieldGroup.value.fields.splice(fieldGroup.value.fields.indexOf(field), 1);
  group.fields.push(field);
}
function moveGroup(sectionId: string) {
  const section = draft.value.definition.sections.find((item) => item.id === sectionId);
  const group = selectedGroup.value;
  if (!section || !group || !groupSection.value || section === groupSection.value) return;
  groupSection.value.groups.splice(groupSection.value.groups.indexOf(group), 1);
  if (section.columns === 1) group.column = 1;
  section.groups.push(group);
}
function reload() {
  if (!dirty.value) {
    void load();
    return;
  }
  confirm.require({
    header: "Reload saved draft?",
    message: "Your unsaved changes will be discarded.",
    acceptLabel: "Reload",
    rejectLabel: "Keep editing",
    accept: () => void load(),
  });
}
function removeSelected() {
  const field = selectedField.value,
    group = selectedGroup.value,
    section = selectedSection.value,
    table = selectedTable.value,
    row = selectedRow.value,
    column = selectedColumn.value;
  const removedGroups = group ? [group] : (section?.groups ?? []);
  const removing = new Set([
    ...(field ? [field.id] : []),
    ...(row ? [row.id] : []),
    ...removedGroups.flatMap((item) => [
      ...item.fields.map((child) => child.id),
      ...(item.table?.rows.map((child) => child.id) ?? []),
    ]),
  ]);
  if (
    [...fields.value, ...rowsOf(draft.value.definition)].some(
      (item) => !removing.has(item.id) && item.show_when && removing.has(item.show_when.field_id),
    )
  ) {
    error.value =
      "Another field or row depends on this selection. Remove or change its visibility rule first.";
    return;
  }
  if (
    fields.value.some(
      (item) =>
        !removing.has(item.id) &&
        !!item.source?.picker_field_id &&
        removing.has(item.source.picker_field_id),
    )
  ) {
    error.value = pickerInUse;
    return;
  }
  confirm.require({
    header: "Remove from draft?",
    message: "Published versions stay unchanged.",
    acceptLabel: "Remove",
    rejectLabel: "Cancel",
    accept: () => {
      if (field && fieldGroup.value)
        fieldGroup.value.fields.splice(fieldGroup.value.fields.indexOf(field), 1);
      if (group && groupSection.value)
        groupSection.value.groups.splice(groupSection.value.groups.indexOf(group), 1);
      if (section)
        draft.value.definition.sections.splice(draft.value.definition.sections.indexOf(section), 1);
      if (row && table) table.rows.splice(table.rows.indexOf(row), 1);
      if (column && table) {
        table.columns.splice(table.columns.indexOf(column), 1);
        for (const item of table.rows) {
          item.na_column_ids = item.na_column_ids.filter((id) => id !== column.id);
          item.option_overrides = item.option_overrides.filter(
            (override) => override.column_id !== column.id,
          );
        }
      }
      selectedId.value = "";
    },
  });
}
async function openVersion(number: number) {
  if (!record.value) return;
  historyLoading.value = true;
  historyError.value = "";
  historyVersion.value = null;
  try {
    historyVersion.value = await coverageBuilderApi.published(record.value.id, number);
  } catch (cause) {
    historyError.value = builderError(cause);
  } finally {
    historyLoading.value = false;
  }
}
function beforeUnload(event: BeforeUnloadEvent) {
  if (dirty.value) {
    event.preventDefault();
    event.returnValue = "";
  }
}
onBeforeRouteLeave(() => {
  if (!dirty.value) return true;
  return new Promise<boolean>((resolve) =>
    confirm.require({
      header: "Leave without saving?",
      message: "This draft has unsaved changes.",
      acceptLabel: "Leave",
      rejectLabel: "Stay",
      accept: () => resolve(true),
      reject: () => resolve(false),
      onHide: () => resolve(false),
    }),
  );
});
onMounted(() => {
  void load();
  window.addEventListener("beforeunload", beforeUnload);
});
onActivated(() => {
  window.addEventListener("beforeunload", beforeUnload);
  if (route.params.id === "new" && record.value) {
    record.value = null;
    draft.value = blankDraft();
    baseline.value = JSON.stringify(draft.value);
    selectedId.value = "";
    answers.value = {};
    clearAccount();
    publishedIds.value = new Set();
    publishedOptions.value = new Set();
  }
});
onDeactivated(() => window.removeEventListener("beforeunload", beforeUnload));
onUnmounted(() => window.removeEventListener("beforeunload", beforeUnload));
</script>
<template>
  <div class="space-y-4 coverage-builder-page">
    <header class="flex flex-wrap justify-between items-start gap-3">
      <div>
        <RouterLink
          :to="{ name: 'coverage-builder-rewrite' }"
          class="text-sm text-primary hover:underline"
          >Coverage Builder Rewrite</RouterLink
        >
        <h2 class="text-2xl font-bold text-surface-900 m-0">
          {{ record?.name || "New component" }}
        </h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">
          Draft workspace · not connected to policies
        </p>
      </div>
      <div class="flex flex-wrap gap-2 items-center">
        <Button
          v-if="route.params.id !== 'new'"
          label="Reload saved"
          icon="pi pi-refresh"
          severity="secondary"
          :disabled="busy || loading"
          @click="reload"
        />
        <Tag
          :severity="dirty ? 'warn' : 'secondary'"
          :value="dirty ? 'Unsaved changes' : record ? 'Saved draft' : 'New draft'"
        />
        <Button
          label="Versions"
          icon="pi pi-history"
          severity="secondary"
          :disabled="!record?.published_version || busy"
          @click="historyVisible = true"
        />
        <Button
          label="Save draft"
          icon="pi pi-save"
          :loading="busy"
          :disabled="loading || !draft.name.trim()"
          @click="save"
        />
        <Button
          label="Publish"
          icon="pi pi-check"
          severity="success"
          :disabled="loading || busy || dirty || !record?.has_unpublished_changes"
          @click="publish"
        />
      </div>
    </header>
    <Message v-if="error" severity="error" :closable="false">{{ error }}</Message>
    <Skeleton v-if="loading" height="28rem" />
    <template v-else-if="route.params.id === 'new' || record">
      <fieldset :disabled="busy" :inert="busy" class="border-0 p-0 m-0 min-w-0">
        <div class="grid grid-cols-1 md:grid-cols-3 gap-3 mb-4">
          <div>
            <label for="rewrite-name" class="builder-label">Component name</label
            ><InputText id="rewrite-name" v-model="draft.name" class="w-full" maxlength="200" />
          </div>
          <div>
            <label for="rewrite-description" class="builder-label">Description</label
            ><InputText
              id="rewrite-description"
              v-model="draft.description"
              class="w-full"
              maxlength="2000"
            />
          </div>
          <div>
            <label for="rewrite-layout" class="builder-label">Presentation</label
            ><Select
              v-model="draft.definition.layout"
              input-id="rewrite-layout"
              :options="['compact', 'standard']"
              class="w-full"
            />
          </div>
        </div>
        <div class="rewrite-workspace">
          <aside class="builder-pane" aria-label="Form structure">
            <div class="flex items-center justify-between mb-3">
              <h3 class="text-sm font-semibold text-surface-900 m-0">Structure</h3>
              <Button label="Section" icon="pi pi-plus" text size="small" @click="addSection" />
            </div>
            <p v-if="!draft.definition.sections.length" class="text-sm text-surface-500">
              Start with a section. Add groups, then fields.
            </p>
            <div v-for="(section, si) in draft.definition.sections" :key="section.id" class="mb-4">
              <button
                type="button"
                class="outline-item font-semibold"
                :class="{ 'outline-item--selected': selectedId === section.id }"
                @click="selectedId = section.id"
              >
                {{ section.title || `Section ${si + 1}` }}
                <span class="text-xs text-surface-500">({{ section.columns }} col)</span>
              </button>
              <div v-for="group in section.groups" :key="group.id" class="pl-2">
                <button
                  type="button"
                  class="outline-item"
                  :class="{ 'outline-item--selected': selectedId === group.id }"
                  @click="selectedId = group.id"
                >
                  {{ group.title || "Untitled group" }}
                  <span class="text-xs text-surface-500">· {{ group.column }}</span>
                  <template v-if="group.kind === 'table'"
                    ><i class="pi pi-table text-xs text-surface-400 ml-1" aria-hidden="true" /><span
                      class="sr-only"
                      >, coverage table</span
                    ></template
                  >
                </button>
                <template v-if="group.kind === 'table' && group.table">
                  <p class="outline-caption">Columns</p>
                  <button
                    v-for="column in group.table.columns"
                    :key="column.id"
                    type="button"
                    class="outline-item pl-5!"
                    :class="{ 'outline-item--selected': selectedId === column.id }"
                    @click="selectedId = column.id"
                  >
                    {{ column.label || "Untitled column" }}
                  </button>
                  <Button
                    label="Column"
                    icon="pi pi-plus"
                    text
                    size="small"
                    :disabled="group.table.columns.length >= MAX_TABLE_COLUMNS"
                    @click="addColumn(group.table)"
                  />
                  <p class="outline-caption">Rows</p>
                  <button
                    v-for="row in group.table.rows"
                    :key="row.id"
                    type="button"
                    class="outline-item pl-5!"
                    :class="{ 'outline-item--selected': selectedId === row.id }"
                    @click="selectedId = row.id"
                  >
                    {{ row.label || "Untitled row" }}
                  </button>
                  <Button
                    label="Row"
                    icon="pi pi-plus"
                    text
                    size="small"
                    :disabled="group.table.rows.length >= MAX_TABLE_ROWS"
                    @click="addRow(group.table)"
                  />
                </template>
                <template v-else>
                  <button
                    v-for="field in group.fields"
                    :key="field.id"
                    type="button"
                    class="outline-item pl-5!"
                    :class="{ 'outline-item--selected': selectedId === field.id }"
                    @click="selectedId = field.id"
                  >
                    {{ field.label || "Untitled field" }}
                  </button>
                  <Button
                    label="Field"
                    icon="pi pi-plus"
                    text
                    size="small"
                    @click="addField(group)"
                  />
                </template>
              </div>
              <div class="flex flex-wrap">
                <Button
                  label="Group"
                  icon="pi pi-plus"
                  text
                  size="small"
                  @click="addGroup(section)"
                />
                <Button
                  label="Table"
                  icon="pi pi-table"
                  text
                  size="small"
                  @click="addGroup(section, 'table')"
                />
              </div>
            </div>
          </aside>
          <main class="builder-pane min-w-0" aria-label="Form canvas">
            <div class="flex flex-wrap gap-2 mb-4" role="group" aria-label="Editor mode">
              <Button
                label="Design"
                icon="pi pi-pencil"
                size="small"
                :severity="mode === 'design' ? 'primary' : 'secondary'"
                :aria-pressed="mode === 'design'"
                @click="mode = 'design'"
              />
              <Button
                label="Test form"
                icon="pi pi-eye"
                size="small"
                :severity="mode === 'test' ? 'primary' : 'secondary'"
                :aria-pressed="mode === 'test'"
                @click="mode = 'test'"
              />
            </div>
            <CoverageRewriteRenderer
              v-if="mode === 'design'"
              :definition="draft.definition"
              :model-value="answers"
              design
              :selected-id="selectedId"
              @select="selectedId = $event"
            />
            <template v-else>
              <div
                v-if="usesAccountData"
                class="test-account"
                role="group"
                aria-labelledby="test-account-label"
              >
                <label id="test-account-label" for="test-account" class="builder-label"
                  >Test account</label
                >
                <div class="flex flex-wrap items-center gap-2">
                  <AutoComplete
                    v-model="testAccount"
                    input-id="test-account"
                    :suggestions="accountSuggestions"
                    :option-label="accountLabel"
                    :min-length="2"
                    :delay="250"
                    placeholder="Search accounts by name or code"
                    class="test-account-search"
                    input-class="w-full"
                    @complete="searchAccounts"
                    @option-select="chooseAccount($event.value)"
                    @clear="clearAccount"
                  >
                    <template #option="{ option }">
                      <span class="flex flex-col min-w-0">
                        <span class="text-sm font-semibold text-surface-900 truncate">{{
                          option.name
                        }}</span>
                        <span class="text-xs text-surface-500 truncate">{{
                          [option.customer_code, option.city, option.province]
                            .filter(Boolean)
                            .join(" · ")
                        }}</span>
                      </span>
                    </template>
                  </AutoComplete>
                  <Button
                    v-if="testContext || contextLoading"
                    label="Clear"
                    icon="pi pi-times"
                    size="small"
                    severity="secondary"
                    text
                    @click="clearAccount"
                  />
                </div>
                <p class="text-sm text-surface-500 m-0 mt-1" aria-live="polite">
                  <template v-if="contextLoading">Loading account data…</template>
                  <template v-else-if="testContext"
                    >Locked fields and member pickers use
                    {{ testContext.account.name || testContext.account.customer_code }}.</template
                  >
                  <template v-else
                    >Load an account to fill locked fields and member pickers.</template
                  >
                </p>
                <Message v-if="contextError" severity="error" size="small" class="mt-2">{{
                  contextError
                }}</Message>
              </div>
              <CoverageRewritePreview
                v-model="answers"
                :definition="draft.definition"
                :context="testContext"
              />
            </template>
          </main>
          <aside class="builder-pane properties" aria-label="Selection properties">
            <h3 class="text-sm font-semibold text-surface-900 m-0 mb-3">Properties</h3>
            <template v-if="selectedSection">
              <label for="section-title" class="builder-label">Section title</label
              ><InputText id="section-title" v-model="selectedSection.title" class="w-full" />
              <label for="section-columns" class="builder-label mt-3">Columns</label
              ><Select
                input-id="section-columns"
                :model-value="selectedSection.columns"
                :options="[1, 2]"
                class="w-full"
                @update:model-value="changeColumns(selectedSection, $event)"
              />
              <p class="text-sm text-surface-500">
                One column spans the full form. Mobile stacks column 1 before column 2.
              </p>
              <div class="flex gap-2">
                <Button
                  label="Up"
                  icon="pi pi-arrow-up"
                  size="small"
                  severity="secondary"
                  :disabled="draft.definition.sections.indexOf(selectedSection) === 0"
                  @click="
                    move(
                      draft.definition.sections,
                      draft.definition.sections.indexOf(selectedSection),
                      -1,
                    )
                  "
                />
                <Button
                  label="Down"
                  icon="pi pi-arrow-down"
                  size="small"
                  severity="secondary"
                  :disabled="
                    draft.definition.sections.indexOf(selectedSection) ===
                    draft.definition.sections.length - 1
                  "
                  @click="
                    move(
                      draft.definition.sections,
                      draft.definition.sections.indexOf(selectedSection),
                      1,
                    )
                  "
                />
              </div>
            </template>
            <template v-else-if="selectedGroup && groupSection">
              <label for="group-section" class="builder-label">Section</label>
              <Select
                input-id="group-section"
                :model-value="groupSection.id"
                :options="
                  draft.definition.sections.map((item, index) => ({
                    label: item.title || `Section ${index + 1}`,
                    value: item.id,
                  }))
                "
                option-label="label"
                option-value="value"
                class="w-full mb-3"
                @update:model-value="moveGroup"
              />
              <label for="group-title" class="builder-label">Group title</label
              ><InputText id="group-title" v-model="selectedGroup.title" class="w-full" />
              <label for="group-column" class="builder-label mt-3">Column</label
              ><Select
                input-id="group-column"
                v-model="selectedGroup.column"
                :options="groupSection.columns === 2 ? [1, 2] : [1]"
                class="w-full"
              />
              <label for="group-tone" class="builder-label mt-3">Color</label
              ><Select
                input-id="group-tone"
                v-model="selectedGroup.tone"
                :options="groupTones"
                option-label="label"
                option-value="value"
                class="w-full"
              >
                <template #value="{ value }">
                  <span class="flex items-center gap-2"
                    ><span
                      class="tone-swatch"
                      :class="`tone-swatch--${value}`"
                      aria-hidden="true"
                    />{{ groupTones.find((tone) => tone.value === value)?.label }}</span
                  >
                </template>
                <template #option="{ option }">
                  <span class="flex items-center gap-2"
                    ><span
                      class="tone-swatch"
                      :class="`tone-swatch--${option.value}`"
                      aria-hidden="true"
                    />{{ option.label }}</span
                  >
                </template>
              </Select>
              <label for="group-kind" class="builder-label mt-3">Contents</label
              ><Select
                input-id="group-kind"
                :model-value="selectedGroup.kind"
                :options="[
                  { label: 'Fields', value: 'fields' },
                  { label: 'Coverage table', value: 'table' },
                ]"
                option-label="label"
                option-value="value"
                class="w-full"
                :disabled="!groupEmpty(selectedGroup)"
                @update:model-value="changeKind(selectedGroup, $event)"
              />
              <p v-if="!groupEmpty(selectedGroup)" class="text-sm text-surface-500">
                Remove its {{ selectedGroup.kind === "table" ? "rows" : "fields" }} to change what
                this group contains.
              </p>
              <template v-if="selectedGroup.kind === 'table' && selectedGroup.table">
                <label for="table-row-header" class="builder-label mt-3">Row heading</label
                ><InputText
                  id="table-row-header"
                  v-model="selectedGroup.table.row_header"
                  class="w-full"
                  maxlength="100"
                />
                <div class="flex items-center gap-2 mt-3">
                  <Checkbox
                    v-model="selectedGroup.table.included_column"
                    input-id="table-included"
                    binary
                  /><label for="table-included" class="text-sm text-surface-700"
                    >Include/decline checkbox per row</label
                  >
                </div>
                <template v-if="selectedGroup.table.included_column">
                  <label for="table-included-label" class="builder-label mt-3"
                    >Checkbox heading</label
                  ><InputText
                    id="table-included-label"
                    v-model="selectedGroup.table.included_label"
                    class="w-full"
                    maxlength="100"
                  />
                </template>
              </template>
              <div class="flex gap-2 mt-3">
                <Button
                  label="Up"
                  icon="pi pi-arrow-up"
                  size="small"
                  severity="secondary"
                  :disabled="groupSection.groups.indexOf(selectedGroup) === 0"
                  @click="move(groupSection.groups, groupSection.groups.indexOf(selectedGroup), -1)"
                />
                <Button
                  label="Down"
                  icon="pi pi-arrow-down"
                  size="small"
                  severity="secondary"
                  :disabled="
                    groupSection.groups.indexOf(selectedGroup) === groupSection.groups.length - 1
                  "
                  @click="move(groupSection.groups, groupSection.groups.indexOf(selectedGroup), 1)"
                />
              </div>
            </template>
            <template v-else-if="selectedField && fieldGroup">
              <label for="field-label" class="builder-label">Label</label
              ><InputText id="field-label" v-model="selectedField.label" class="w-full" />
              <label for="field-key" class="builder-label mt-3">Data key</label
              ><InputText
                id="field-key"
                v-model="selectedField.key"
                :disabled="publishedIds.has(selectedField.id)"
                class="w-full"
                placeholder="building_value"
              />
              <label for="field-type" class="builder-label mt-3">Type</label
              ><Select
                input-id="field-type"
                :model-value="selectedField.type"
                :options="fieldTypeChoices"
                option-label="label"
                option-value="value"
                class="w-full"
                :disabled="fieldTypeLocked"
                @update:model-value="changeType(selectedField, $event)"
              />
              <p v-if="fieldTypeLocked" class="text-sm text-surface-500">
                Published field identity and type are locked.
              </p>
              <p v-else-if="fieldPublished" class="text-sm text-surface-500">
                Published data key is locked. Select and Radio buttons store the same values, so
                this field can switch between them.
              </p>
              <div class="flex items-center gap-2 mt-3">
                <Checkbox v-model="selectedField.required" input-id="field-required" binary /><label
                  for="field-required"
                  class="text-sm text-surface-700"
                  >Required</label
                >
              </div>
              <template v-if="selectedField.type === 'checkbox'">
                <label for="field-label-side" class="builder-label mt-3">Label position</label
                ><Select
                  input-id="field-label-side"
                  v-model="selectedField.checkbox_label_position"
                  :options="['left', 'right']"
                  class="w-full"
                />
              </template>
              <template v-if="selectedField.type === 'radio'">
                <label for="field-radio-layout" class="builder-label mt-3">Option layout</label
                ><Select
                  input-id="field-radio-layout"
                  v-model="selectedField.radio_layout"
                  :options="radioLayouts"
                  option-label="label"
                  option-value="value"
                  class="w-full"
                />
              </template>
              <template v-if="selectedField.type === 'member'">
                <label for="field-member-default" class="builder-label mt-3">Start with</label
                ><Select
                  input-id="field-member-default"
                  v-model="selectedField.member_default"
                  :options="memberDefaults"
                  option-label="label"
                  option-value="value"
                  class="w-full"
                />
              </template>
              <template v-if="selectedField.type === 'address' && !selectedLocked">
                <div class="flex items-center gap-2 mt-3">
                  <Checkbox
                    v-model="selectedField.address_line2"
                    input-id="field-address-line2"
                    binary
                  /><label for="field-address-line2" class="text-sm text-surface-700"
                    >Include address line 2</label
                  >
                </div>
                <label for="field-default-province" class="builder-label mt-3"
                  >Default province</label
                ><Select
                  input-id="field-default-province"
                  v-model="selectedField.default_province"
                  :options="provinces"
                  option-label="label"
                  option-value="value"
                  placeholder="None"
                  show-clear
                  class="w-full"
                />
              </template>
              <template v-if="isLockableType(selectedField.type)">
                <h4 class="text-sm font-semibold text-surface-700 mt-4 mb-2">Data source</h4>
                <label for="field-source" class="builder-label">Fill from</label
                ><Select
                  input-id="field-source"
                  :model-value="selectedField.source?.entity ?? null"
                  :options="sourceEntityChoices"
                  option-label="label"
                  option-value="value"
                  placeholder="Nothing (staff enter it)"
                  show-clear
                  class="w-full"
                  @update:model-value="setSourceEntity(selectedField, $event ?? null)"
                />
                <template v-if="selectedField.source">
                  <label for="field-source-attribute" class="builder-label mt-3">Value</label
                  ><Select
                    input-id="field-source-attribute"
                    :model-value="selectedField.source.attribute"
                    :options="sourceAttributeChoices"
                    option-label="label"
                    option-value="value"
                    class="w-full"
                    @update:model-value="setSourceAttribute(selectedField, $event)"
                  />
                  <template v-if="selectedField.source.entity === 'member'">
                    <label for="field-source-picker" class="builder-label mt-3">Member picker</label
                    ><Select
                      v-if="pickerFields.length"
                      input-id="field-source-picker"
                      v-model="selectedField.source.picker_field_id"
                      :options="pickerFields"
                      option-label="label"
                      option-value="value"
                      placeholder="Choose a member picker"
                      class="w-full"
                    />
                    <p v-else class="text-sm text-surface-500 m-0">
                      Add a Member picker field first.
                    </p>
                    <template v-if="selectedField.source.attribute === 'address'">
                      <label for="field-source-address" class="builder-label mt-3"
                        >Address type</label
                      ><Select
                        input-id="field-source-address"
                        v-model="selectedField.source.address_type"
                        :options="addressTypes"
                        option-label="label"
                        option-value="value"
                        class="w-full"
                      />
                    </template>
                  </template>
                  <p class="source-preview">
                    <i class="pi pi-lock" aria-hidden="true" />{{
                      sourceCaption(selectedField, draft.definition)
                    }}
                  </p>
                  <p class="text-sm text-surface-500 m-0">
                    Staff see the value on file and can't edit it here. Required locked fields flag
                    accounts with nothing on file.
                  </p>
                </template>
              </template>
              <template v-if="isChoiceType(selectedField.type)">
                <h4 class="text-sm font-semibold text-surface-700 mt-4 mb-2">Options</h4>
                <CoverageRewriteOptionsEditor
                  v-model="selectedField.options"
                  :locked="publishedOptions"
                />
              </template>
              <label for="field-group" class="builder-label mt-3">Group</label
              ><Select
                input-id="field-group"
                :model-value="fieldGroup.id"
                :options="allGroups"
                option-label="label"
                option-value="value"
                class="w-full"
                @update:model-value="moveField"
              />
              <div class="flex gap-2 mt-3">
                <Button
                  label="Up"
                  icon="pi pi-arrow-up"
                  size="small"
                  severity="secondary"
                  :disabled="fieldGroup.fields.indexOf(selectedField) === 0"
                  @click="move(fieldGroup.fields, fieldGroup.fields.indexOf(selectedField), -1)"
                />
                <Button
                  label="Down"
                  icon="pi pi-arrow-down"
                  size="small"
                  severity="secondary"
                  :disabled="
                    fieldGroup.fields.indexOf(selectedField) === fieldGroup.fields.length - 1
                  "
                  @click="move(fieldGroup.fields, fieldGroup.fields.indexOf(selectedField), 1)"
                />
              </div>
              <CoverageRewriteRuleEditor
                :rule="selectedField.show_when"
                :fields="ruleFields"
                @change="setRule(selectedField, $event)"
              />
            </template>
            <template v-else-if="selectedColumn && selectedTable">
              <label for="column-label" class="builder-label">Column heading</label
              ><InputText
                id="column-label"
                v-model="selectedColumn.label"
                class="w-full"
                maxlength="200"
              />
              <label for="column-key" class="builder-label mt-3">Data key</label
              ><InputText
                id="column-key"
                v-model="selectedColumn.key"
                :disabled="publishedIds.has(selectedColumn.id)"
                class="w-full"
                maxlength="100"
                placeholder="deductible"
              />
              <label for="column-type" class="builder-label mt-3">Type</label
              ><Select
                input-id="column-type"
                :model-value="selectedColumn.type"
                :options="columnTypes"
                option-label="label"
                option-value="value"
                class="w-full"
                :disabled="publishedIds.has(selectedColumn.id)"
                @update:model-value="changeColumnType(selectedTable, selectedColumn, $event)"
              />
              <p class="text-sm text-surface-500">
                {{
                  publishedIds.has(selectedColumn.id)
                    ? "Published column key and type are locked."
                    : "Saved on every row under this key."
                }}
              </p>
              <template v-if="selectedColumn.type === 'select'">
                <h4 class="text-sm font-semibold text-surface-700 mt-4 mb-2">Options</h4>
                <CoverageRewriteOptionsEditor
                  v-model="selectedColumn.options"
                  :locked="publishedOptions"
                />
              </template>
              <div class="flex gap-2 mt-3">
                <Button
                  label="Left"
                  icon="pi pi-arrow-left"
                  size="small"
                  severity="secondary"
                  :disabled="selectedTable.columns.indexOf(selectedColumn) === 0"
                  @click="
                    move(selectedTable.columns, selectedTable.columns.indexOf(selectedColumn), -1)
                  "
                />
                <Button
                  label="Right"
                  icon="pi pi-arrow-right"
                  icon-pos="right"
                  size="small"
                  severity="secondary"
                  :disabled="
                    selectedTable.columns.indexOf(selectedColumn) ===
                    selectedTable.columns.length - 1
                  "
                  @click="
                    move(selectedTable.columns, selectedTable.columns.indexOf(selectedColumn), 1)
                  "
                />
              </div>
            </template>
            <template v-else-if="selectedRow && selectedTable">
              <label for="row-label" class="builder-label">Coverage name</label
              ><InputText
                id="row-label"
                v-model="selectedRow.label"
                class="w-full"
                maxlength="200"
              />
              <label for="row-key" class="builder-label mt-3">Data key</label
              ><InputText
                id="row-key"
                v-model="selectedRow.key"
                :disabled="publishedIds.has(selectedRow.id)"
                class="w-full"
                maxlength="100"
                placeholder="water_damage"
              />
              <p v-if="publishedIds.has(selectedRow.id)" class="text-sm text-surface-500">
                Published row key is locked.
              </p>
              <div class="flex items-center gap-2 mt-3">
                <Checkbox v-model="selectedRow.required" input-id="row-required" binary /><label
                  for="row-required"
                  class="text-sm text-surface-700"
                  >{{
                    selectedTable.included_column
                      ? "Require every cell when included"
                      : "Require every cell"
                  }}</label
                >
              </div>
              <h4 class="text-sm font-semibold text-surface-700 mt-4 mb-2">Cells</h4>
              <p v-if="!selectedTable.columns.length" class="text-sm text-surface-500">
                This table has no columns.
              </p>
              <div
                v-for="column in selectedTable.columns"
                :key="column.id"
                class="row-cell-settings"
              >
                <p class="text-sm font-semibold text-surface-900 m-0">
                  {{ column.label || "Untitled column" }}
                </p>
                <div class="flex items-center gap-2 mt-1">
                  <Checkbox
                    :model-value="selectedRow.na_column_ids.includes(column.id)"
                    :input-id="`row-na-${column.id}`"
                    binary
                    @update:model-value="setNotApplicable(selectedRow, column, $event)"
                  /><label :for="`row-na-${column.id}`" class="text-sm text-surface-700"
                    >Not applicable</label
                  >
                </div>
                <template
                  v-if="column.type === 'select' && !selectedRow.na_column_ids.includes(column.id)"
                >
                  <div class="flex items-center gap-2 mt-1">
                    <Checkbox
                      :model-value="!!overrideFor(selectedRow, column)"
                      :input-id="`row-options-${column.id}`"
                      binary
                      @update:model-value="setCustomOptions(selectedRow, column, $event)"
                    /><label :for="`row-options-${column.id}`" class="text-sm text-surface-700"
                      >Custom options for this row</label
                    >
                  </div>
                  <CoverageRewriteOptionsEditor
                    v-if="overrideFor(selectedRow, column)"
                    class="mt-2"
                    :model-value="overrideFor(selectedRow, column)!.options"
                    :locked="publishedOptions"
                    :context="column.label || 'Column'"
                    @update:model-value="setOverrideOptions(selectedRow, column, $event)"
                  />
                </template>
              </div>
              <CoverageRewriteRuleEditor
                :rule="selectedRow.show_when"
                :fields="ruleFields"
                @change="setRule(selectedRow, $event)"
              />
              <div class="flex gap-2 mt-3">
                <Button
                  label="Up"
                  icon="pi pi-arrow-up"
                  size="small"
                  severity="secondary"
                  :disabled="selectedTable.rows.indexOf(selectedRow) === 0"
                  @click="move(selectedTable.rows, selectedTable.rows.indexOf(selectedRow), -1)"
                />
                <Button
                  label="Down"
                  icon="pi pi-arrow-down"
                  size="small"
                  severity="secondary"
                  :disabled="
                    selectedTable.rows.indexOf(selectedRow) === selectedTable.rows.length - 1
                  "
                  @click="move(selectedTable.rows, selectedTable.rows.indexOf(selectedRow), 1)"
                />
              </div>
            </template>
            <p v-else class="text-sm text-surface-500">
              Select a section, group, field, column or row to edit it.
            </p>
            <Button
              v-if="
                selectedSection || selectedGroup || selectedField || selectedRow || selectedColumn
              "
              label="Remove from draft"
              icon="pi pi-trash"
              severity="danger"
              text
              size="small"
              class="mt-4"
              @click="removeSelected"
            />
          </aside>
        </div>
      </fieldset>
    </template>
    <Dialog
      v-model:visible="historyVisible"
      header="Published versions"
      modal
      :style="{ width: '1100px', maxWidth: '95vw' }"
    >
      <div class="flex flex-wrap gap-2 mb-4">
        <Button
          v-for="version in record?.versions"
          :key="version.number"
          :label="`Version ${version.number}`"
          size="small"
          :severity="historyVersion?.number === version.number ? 'primary' : 'secondary'"
          :disabled="historyLoading"
          @click="openVersion(version.number)"
        />
      </div>
      <Message v-if="historyError" severity="error">{{ historyError }}</Message>
      <Skeleton v-else-if="historyLoading" height="10rem" />
      <template v-else-if="historyVersion"
        ><h3 class="text-base font-semibold text-surface-900">{{ historyVersion.name }}</h3>
        <p class="text-sm text-surface-500">
          Published by {{ historyVersion.published_by }} · {{ historyVersion.published_at }}
        </p>
        <CoverageRewriteRenderer
          :definition="historyVersion.definition"
          :model-value="{}"
          design
          readonly
      /></template>
      <p v-else class="text-sm text-surface-500">Select a version to view its saved definition.</p>
    </Dialog>
  </div>
</template>
<style scoped>
.coverage-builder-page {
  container-type: inline-size;
}
.rewrite-workspace {
  display: grid;
  grid-template-columns: 220px minmax(0, 1fr) 280px;
  gap: 1rem;
  align-items: start;
}
.builder-pane {
  padding: 1rem;
  border: 1px solid var(--p-content-border-color);
  border-radius: 0.5rem;
  background: var(--p-content-background);
  min-width: 0;
}
.builder-label {
  display: block;
  font-size: 0.75rem;
  font-weight: 600;
  color: var(--p-text-muted-color);
  text-transform: uppercase;
  letter-spacing: 0.05em;
  margin-bottom: 0.25rem;
}
.outline-item {
  display: block;
  width: 100%;
  padding: 0.4rem 0.5rem;
  border: 0;
  border-radius: 0.25rem;
  background: transparent;
  text-align: left;
  font-size: 0.875rem;
  color: var(--p-text-color);
  cursor: pointer;
  overflow-wrap: anywhere;
}
.outline-item:hover {
  background: var(--p-content-hover-background);
}
.outline-item--selected {
  background: var(--p-highlight-background);
  color: var(--p-highlight-color);
}
.outline-caption {
  margin: 0.35rem 0 0.1rem 1.25rem;
  font-size: 0.7rem;
  font-weight: 600;
  letter-spacing: 0.05em;
  text-transform: uppercase;
  color: var(--p-text-muted-color);
}
.tone-swatch {
  flex: none;
  width: 0.85rem;
  height: 0.85rem;
  border-radius: 0.2rem;
  border: 1px solid var(--p-content-border-color);
  background: var(--p-content-background);
}
.tone-swatch--blue {
  border-color: var(--p-blue-500);
  background: var(--p-blue-500);
}
.tone-swatch--green {
  border-color: var(--p-green-500);
  background: var(--p-green-500);
}
.tone-swatch--amber {
  border-color: var(--p-amber-500);
  background: var(--p-amber-500);
}
.tone-swatch--rose {
  border-color: var(--p-rose-500);
  background: var(--p-rose-500);
}
.tone-swatch--violet {
  border-color: var(--p-violet-500);
  background: var(--p-violet-500);
}
.row-cell-settings {
  padding: 0.5rem 0;
}
.row-cell-settings + .row-cell-settings {
  border-top: 1px solid var(--p-content-border-color);
}
.test-account {
  margin-bottom: 1rem;
  padding-bottom: 1rem;
  border-bottom: 1px solid var(--p-content-border-color);
}
.test-account-search {
  flex: 1 1 16rem;
  max-width: 28rem;
}
.source-preview {
  display: flex;
  align-items: center;
  gap: 0.4rem;
  margin: 0.75rem 0 0.35rem;
  padding: 0.4rem 0.55rem;
  border: 1px solid var(--p-content-border-color);
  border-radius: 0.375rem;
  background: var(--p-content-hover-background);
  font-size: 0.8125rem;
  color: var(--p-text-color);
  overflow-wrap: anywhere;
}
.source-preview .pi {
  flex: none;
  font-size: 0.75rem;
  color: var(--p-text-muted-color);
}
@container (max-width: 1100px) {
  .rewrite-workspace {
    grid-template-columns: 180px minmax(0, 1fr);
  }
  .properties {
    grid-column: 1 / -1;
  }
}
@container (max-width: 650px) {
  .rewrite-workspace {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
