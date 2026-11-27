<script setup lang="ts">
import {
  computed,
  nextTick,
  onMounted,
  onUnmounted,
  onActivated,
  onDeactivated,
  ref,
  watch,
} from "vue";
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
import InputNumber from "primevue/inputnumber";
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
  type PublishReadinessIssue,
  type RepeatSettings,
  type RowInput,
  type RewriteComponent,
  type SourceContext,
  type SourceEntity,
  type TableColumn,
  type TableRow,
  type VisibilityRule,
} from "../services/coverageBuilderApi";
import {
  MAX_LINE_FIELDS,
  MAX_REPEAT_ITEMS,
  MAX_ROW_INPUTS,
  MAX_TABLE_COLUMNS,
  MAX_TABLE_ROWS,
  MAX_TITLE_FIELDS,
  addressTypes,
  allowedControllers,
  blankDraft,
  cellKey,
  columnTypes,
  fieldTypes,
  fieldsOf,
  fieldLines,
  groupTones,
  identityIds,
  isChoiceType,
  isAnswerField,
  isLockableType,
  isOptionType,
  labelDisplays,
  lineFieldTypes,
  isLocked,
  memberDefaults,
  move,
  newColumn,
  newField,
  newGroup,
  newRepeat,
  newRow,
  newRowInput,
  newSection,
  newTable,
  provinces,
  radioLayouts,
  repeatLayouts,
  rowHasIncluded,
  rowInputTypes,
  rowsOf,
  ruleFits,
  scopeMessages,
  scopeProblem,
  sourceAttribute,
  sourceAttributes,
  sourceCaption,
  sourceEntities,
  useRowLayout,
  titleFieldTypes,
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
const actionLoading = ref<"save" | "publish" | "">("");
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
const publishIssues = ref<PublishReadinessIssue[]>([]);
const selectionAnnouncement = ref("");
const editorRoot = ref<HTMLElement | null>(null);
const structureOutline = ref<HTMLElement | null>(null);
const compactPanels = ref(false);
const activePanel = ref<"structure" | "canvas" | "properties">("canvas");
const editorPanels = [
  { value: "structure", label: "Structure" },
  { value: "canvas", label: "Canvas" },
  { value: "properties", label: "Properties" },
] as const;
let editorResizeObserver: ResizeObserver | null = null;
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
const ruleFields = computed(() => allowedControllers(draft.value.definition, selectedId.value));
/** Repeat settings of the selected field's group, when it is a repeating group. */
const fieldRepeat = computed(() =>
  fieldGroup.value?.kind === "repeat" ? fieldGroup.value.repeat : undefined,
);
const groupKinds: { label: string; value: GroupKind }[] = [
  { label: "Fields", value: "fields" },
  { label: "Repeating items", value: "repeat" },
  { label: "Coverage table", value: "table" },
];
const kindChoices = computed(() =>
  groupKinds.map((kind) => ({
    ...kind,
    disabled: !!selectedGroup.value && !canBecome(selectedGroup.value, kind.value),
  })),
);
const placements = [
  { label: "Column 1", value: "1" },
  { label: "Column 2", value: "2" },
  { label: "Both columns", value: "span" },
];
const labelPlacements = [
  { label: "Beside controls", value: "beside" },
  { label: "Above controls", value: "above" },
];
const widthChoices = computed(() => [
  ...Array.from({ length: fieldGroup.value?.field_columns ?? 1 }, (_, index) => ({
    label: `${index + 1} ${index ? "cells" : "cell"}`,
    value: index + 1,
  })),
  { label: "Full line", value: "full" },
]);
const selectedCell = computed(
  () =>
    fieldGroup.value &&
    fieldLines(
      fieldGroup.value.fields,
      fieldGroup.value.field_columns,
      fieldGroup.value.field_layout,
    )
      .flat()
      .find((cell) => cell.field.id === selectedId.value),
);
const includedPositions = [
  { label: "Before the coverage name", value: "left" },
  { label: "After the last column", value: "right" },
];
const titleChoices = computed(() =>
  selectedGroup.value?.kind === "repeat"
    ? selectedGroup.value.fields.filter((field) => titleFieldTypes.has(field.type))
    : [],
);
const publishedScopeMove =
  "Published fields can't move into or out of a repeating group, because their saved answers live there. Add a new field instead.";
const ruleBreaks =
  "Another field or row has a visibility rule that reads this field and wouldn't fit the new type. Change that rule first.";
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
const saveHint = computed(() =>
  draft.value.name.trim() ? "" : "Enter a component name before saving.",
);
const publishHint = computed(() => {
  if (loading.value || busy.value) return "";
  if (!record.value) return "Save this component before publishing.";
  if (dirty.value) return "Save the draft before publishing.";
  if (!record.value.has_unpublished_changes)
    return "No unpublished changes are available to publish.";
  return "";
});
let contextRequest = 0;
const allGroups = computed(() =>
  draft.value.definition.sections.flatMap((section, index) =>
    section.groups
      .filter((group) => group.kind !== "table")
      .map((group) => ({
        label: `${section.title || `Section ${index + 1}`} / ${group.title || "Group"}${group.kind === "repeat" ? " (repeating)" : ""}`,
        value: group.id,
      })),
  ),
);
const json = () => JSON.parse(JSON.stringify(draft.value));
watch(
  draft,
  () => {
    publishIssues.value = [];
    selectionAnnouncement.value = "";
  },
  { deep: true },
);

function handlePanelKeydown(event: KeyboardEvent, current: (typeof editorPanels)[number]["value"]) {
  const index = editorPanels.findIndex((panel) => panel.value === current);
  let nextIndex = index;
  if (event.key === "ArrowRight" || event.key === "ArrowDown")
    nextIndex = (index + 1) % editorPanels.length;
  else if (event.key === "ArrowLeft" || event.key === "ArrowUp")
    nextIndex = (index + editorPanels.length - 1) % editorPanels.length;
  else if (event.key === "Home") nextIndex = 0;
  else if (event.key === "End") nextIndex = editorPanels.length - 1;
  else return;

  event.preventDefault();
  const next = editorPanels[nextIndex]!;
  activePanel.value = next.value;
  void nextTick(() => document.getElementById(`editor-tab-${next.value}`)?.focus());
}

function handleOutlineKeydown(event: KeyboardEvent) {
  if (!(event.target instanceof HTMLElement) || !event.target.matches("[data-outline-select]"))
    return;
  const items = Array.from(
    structureOutline.value?.querySelectorAll<HTMLButtonElement>("[data-outline-select]") ?? [],
  );
  const index = items.indexOf(event.target as HTMLButtonElement);
  if (index < 0) return;
  let nextIndex = index;
  if (event.key === "ArrowDown") nextIndex = Math.min(index + 1, items.length - 1);
  else if (event.key === "ArrowUp") nextIndex = Math.max(index - 1, 0);
  else if (event.key === "Home") nextIndex = 0;
  else if (event.key === "End") nextIndex = items.length - 1;
  else return;

  event.preventDefault();
  const next = items[nextIndex];
  next?.focus();
  next?.click();
}

function selectCanvasItem(id: string) {
  selectedId.value = id;
  if (compactPanels.value) {
    activePanel.value = "properties";
    focusCompactProperty("properties-heading");
  }
}

function focusCompactProperty(controlId: string) {
  if (compactPanels.value) void nextTick(() => document.getElementById(controlId)?.focus());
}

async function openPublishIssue(issue: PublishReadinessIssue) {
  if (!issue.target_id) return;
  selectedId.value = issue.target_id;
  activePanel.value = "properties";
  selectionAnnouncement.value = `${issue.target_label || "Related item"} selected. Its properties are open.`;
  await nextTick();
  document.getElementById("properties-heading")?.focus();
}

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
  actionLoading.value = "save";
  error.value = "";
  publishIssues.value = [];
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
    actionLoading.value = "";
  }
}
async function publish() {
  const component = record.value;
  if (!component || dirty.value) return;

  busy.value = true;
  actionLoading.value = "publish";
  error.value = "";
  publishIssues.value = [];
  let ready = false;
  try {
    const result = await coverageBuilderApi.publishReadiness(component.id, component.version);
    publishIssues.value = result.issues;
    ready = result.ready;
    if (!ready) {
      if (!result.issues.length)
        error.value = "The saved draft did not pass readiness validation. Try again or reload it.";
      await nextTick();
      document.getElementById("publish-readiness")?.focus();
    }
  } catch (cause) {
    error.value = builderError(cause);
  } finally {
    busy.value = false;
    actionLoading.value = "";
  }
  if (!ready) return;

  confirm.require({
    header: "Publish this component?",
    message:
      "All publish checks passed. This creates an immutable version of the saved draft and does not attach it to any policies.",
    acceptLabel: "Publish",
    rejectLabel: "Cancel",
    accept: async () => {
      if (!record.value || dirty.value) return;
      busy.value = true;
      actionLoading.value = "publish";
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
        actionLoading.value = "";
      }
    },
  });
}
function addSection() {
  const section = newSection();
  draft.value.definition.sections.push(section);
  selectedId.value = section.id;
  activePanel.value = "properties";
  focusCompactProperty("section-title");
}
function addGroup(section: CoverageSection, kind: GroupKind = "fields") {
  const group = newGroup(kind);
  section.groups.push(group);
  if (group.table) addRow(group.table);
  else {
    selectedId.value = group.id;
    activePanel.value = "properties";
    focusCompactProperty("group-title");
  }
}
function addColumn(table: CoverageTable) {
  if (table.columns.length >= MAX_TABLE_COLUMNS) return;
  const column = newColumn();
  table.columns.push(column);
  selectedId.value = column.id;
  activePanel.value = "properties";
  focusCompactProperty("column-label");
}
function addRow(table: CoverageTable, type: NonNullable<TableRow["type"]> = "coverage") {
  if (table.rows.length >= MAX_TABLE_ROWS) return;
  const row = newRow(type);
  if (type !== "spacer") row.included_checkbox = table.included_column;
  table.rows.push(row);
  selectedId.value = row.id;
  activePanel.value = "properties";
  focusCompactProperty(type === "spacer" ? "table-blank-row" : "row-label");
}
const groupEmpty = (group: CoverageGroup) => !group.fields.length && !group.table?.rows.length;
/** Fields and repeating groups convert into each other while none of their fields is published; tables only when empty. */
function canBecome(group: CoverageGroup, kind: GroupKind) {
  if (group.kind === kind || groupEmpty(group)) return true;
  if (kind === "table" || group.kind === "table") return false;
  return !group.fields.some((field) => publishedIds.value.has(field.id));
}
function changeKind(group: CoverageGroup, kind: GroupKind) {
  if (group.kind === kind || !canBecome(group, kind)) return;
  const previous = { kind: group.kind, table: group.table, repeat: group.repeat };
  group.kind = kind;
  delete group.table;
  delete group.repeat;
  if (kind === "table") group.table = newTable();
  if (kind === "repeat") group.repeat = newRepeat();
  const problem = scopeProblem(draft.value.definition);
  if (problem) {
    group.kind = previous.kind;
    delete group.repeat;
    delete group.table;
    if (previous.table) group.table = previous.table;
    if (previous.repeat) group.repeat = previous.repeat;
    error.value = scopeMessages[problem];
    return;
  }
  if (kind === "table" || previous.repeat?.layout === "line") changeFieldColumns(group, 1);
}
const placementOf = (group: CoverageGroup) => (group.span ? "span" : String(group.column));
function setPlacement(group: CoverageGroup, placement: string) {
  group.span = placement === "span";
  group.column = placement === "2" ? 2 : 1;
}
function enableRows(group: CoverageGroup) {
  if (useRowLayout(group)) return true;
  error.value =
    "Converting this group needs more than 50 fields including blank cells. Split it into smaller groups first.";
  return false;
}
function changeFieldColumns(group: CoverageGroup, columns: CoverageGroup["field_columns"]) {
  const singleColumn =
    group.field_layout !== "rows" &&
    fieldLines(group.fields, group.field_columns, group.field_layout).every(
      (line) => line.length === 1 && line[0]?.span === group.field_columns,
    );
  if (!enableRows(group)) return false;
  group.field_columns = columns;
  for (const field of group.fields) {
    field.column = 1;
    if (singleColumn) {
      field.cell_span = 1;
      field.new_line = false;
    }
    if (typeof field.cell_span === "number" && field.cell_span > columns) field.cell_span = columns;
  }
  return true;
}
function setFieldLayout(
  group: CoverageGroup,
  id: string,
  value: NonNullable<CoverageField["cell_span"]> | boolean,
) {
  if (!enableRows(group)) return;
  const field = group.fields.find((item) => item.id === id);
  if (!field) return;
  if (typeof value === "boolean") field.new_line = value;
  else field.cell_span = value;
}
function changeRepeatLayout(group: CoverageGroup, layout: RepeatSettings["layout"]) {
  if (!group.repeat) return;
  if (layout === "line" && !changeFieldColumns(group, 1)) return;
  group.repeat.layout = layout;
}
/** Keeps min ≤ max by moving the other bound, rather than rejecting the edit. */
function setItemBounds(
  repeat: RepeatSettings,
  bound: "min_items" | "max_items",
  value: number | null,
) {
  if (bound === "min_items") {
    repeat.min_items = Math.min(Math.max(value ?? 0, 0), MAX_REPEAT_ITEMS);
    repeat.max_items = Math.max(repeat.max_items, repeat.min_items, 1);
  } else {
    repeat.max_items = Math.min(Math.max(value ?? 1, 1), MAX_REPEAT_ITEMS);
    repeat.min_items = Math.min(repeat.min_items, repeat.max_items);
  }
}
function setTitleField(group: CoverageGroup, fieldId: string, on: boolean) {
  if (!group.repeat) return;
  const chosen = new Set(group.repeat.title_field_ids);
  if (on) chosen.add(fieldId);
  else chosen.delete(fieldId);
  // Stored in field order, so the title reads the way the item's fields do.
  group.repeat.title_field_ids = group.fields
    .map((field) => field.id)
    .filter((id) => chosen.has(id));
}
function dropTitleField(group: CoverageGroup | undefined, fieldId: string) {
  if (group?.repeat)
    group.repeat.title_field_ids = group.repeat.title_field_ids.filter((id) => id !== fieldId);
}
/** Publishing rejects line layouts that can't fit their fields; the inspector says so earlier. */
function lineProblem(group: CoverageGroup) {
  if (group.kind !== "repeat" || group.repeat?.layout !== "line") return "";
  if (group.fields.length > MAX_LINE_FIELDS)
    return `One line per item fits at most ${MAX_LINE_FIELDS} fields. Move some out or use stacked blocks before publishing.`;
  if (group.fields.some((field) => !lineFieldTypes.has(field.type)))
    return "One line per item fits text, number, currency, date, select, checkbox and member picker fields. Change the others or use stacked blocks before publishing.";
  return "";
}
async function addRowInput(row: TableRow) {
  if (row.inputs.length >= MAX_ROW_INPUTS) return;
  const input = newRowInput();
  row.inputs.push(input);
  await nextTick();
  document.getElementById(`row-input-label-${input.id}`)?.focus();
}
function forgetAnswer(id: string) {
  const next = { ...answers.value };
  delete next[id];
  answers.value = next;
}
function removeRowInput(row: TableRow, input: RowInput) {
  row.inputs.splice(row.inputs.indexOf(input), 1);
  forgetAnswer(input.id);
}
function changeRowInputType(input: RowInput, type: RowInput["type"]) {
  input.type = type;
  if (type !== "number") {
    input.unit = "";
    input.use_grouping = false;
  }
  forgetAnswer(input.id);
}
function changeColumnType(table: CoverageTable, column: TableColumn, type: TableColumn["type"]) {
  column.type = type;
  if (type !== "number") column.use_grouping = false;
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
  activePanel.value = "properties";
  focusCompactProperty("field-label");
}
function sharedDataKeys() {
  return new Set(
    groups.value
      .flatMap((group) => {
        if (group.kind === "repeat") return [group.repeat?.key ?? ""];
        if (group.kind === "table") return group.table?.rows.map((row) => row.key) ?? [];
        return group.fields.filter(isAnswerField).map((field) => field.key);
      })
      .filter(Boolean),
  );
}
function uniqueDataKey(seed: string, taken: Set<string>) {
  let stem = seed
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9_]+/g, "_")
    .replace(/_+/g, "_")
    .replace(/^_+|_+$/g, "");
  if (!stem) stem = "field";
  if (!/^[a-z]/.test(stem)) stem = `field_${stem}`;
  for (let index = 1; ; index++) {
    const suffix = index === 1 ? "_copy" : `_copy_${index}`;
    const candidate = `${stem.slice(0, 100 - suffix.length)}${suffix}`;
    if (!taken.has(candidate)) return candidate;
  }
}
async function duplicateField(group: CoverageGroup, field: CoverageField) {
  if (publishedIds.value.has(field.id)) return;
  const copy = JSON.parse(JSON.stringify(field)) as CoverageField;
  copy.id = crypto.randomUUID();
  copy.label = field.label ? `${field.label} (copy)`.slice(0, 200) : "";
  if (isAnswerField(field)) {
    const used =
      group.kind === "repeat"
        ? new Set(group.fields.map((item) => item.key).filter(Boolean))
        : sharedDataKeys();
    copy.key = uniqueDataKey(field.key || field.label, used);
  }
  copy.options = copy.options.map((option) => ({ ...option, id: crypto.randomUUID() }));
  group.fields.splice(group.fields.indexOf(field) + 1, 0, copy);
  selectedId.value = copy.id;
  activePanel.value = "properties";
  await nextTick();
  document.getElementById(copy.type === "spacer" ? "field-type" : "field-label")?.focus();
}
async function duplicateRow(table: CoverageTable, row: TableRow) {
  if (publishedIds.value.has(row.id)) return;
  const copy = JSON.parse(JSON.stringify(row)) as TableRow;
  copy.id = crypto.randomUUID();
  copy.label = row.label ? `${row.label} (copy)`.slice(0, 200) : "";
  if (row.type !== "spacer") copy.key = uniqueDataKey(row.key || row.label, sharedDataKeys());
  copy.inputs = copy.inputs.map((input) => ({ ...input, id: crypto.randomUUID() }));
  copy.option_overrides = copy.option_overrides.map((override) => ({
    ...override,
    options: override.options.map((option) => ({ ...option, id: crypto.randomUUID() })),
  }));
  table.rows.splice(table.rows.indexOf(row) + 1, 0, copy);
  selectedId.value = copy.id;
  activePanel.value = "properties";
  await nextTick();
  document.getElementById(row.type === "spacer" ? "table-blank-row" : "row-label")?.focus();
}
function changeColumns(section: CoverageSection, columns: 1 | 2) {
  section.columns = columns;
  if (columns === 1)
    section.groups.forEach((group) => {
      group.column = 1;
      group.span = false;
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
  const reshaped = { ...field, type };
  if (
    [...fields.value, ...rowsOf(draft.value.definition)].some(
      (item) => item.show_when?.field_id === field.id && !ruleFits(item.show_when, reshaped),
    )
  ) {
    error.value = ruleBreaks;
    return;
  }
  const sameValues = isChoiceType(previous) && isChoiceType(type);
  const keepOptions = isOptionType(previous) && isOptionType(type);
  field.type = type;
  if (field.source && sourceAttribute(field.source)?.type !== type) field.source = null;
  if (type !== "number") {
    field.unit = "";
    field.use_grouping = false;
  }
  if (type === "spacer" || type === "label") {
    field.key = "";
    if (type === "spacer") field.label = "";
    field.required = false;
    field.source = null;
    field.label_display = "visible";
  }
  if (!titleFieldTypes.has(type)) dropTitleField(fieldGroup.value, field.id);
  if (sameValues) return;
  if (!keepOptions) field.options = [];
  // Untouched answers let defaults (primary insured, default province) apply to the new type.
  // IDs hold no colons, so this matches the field's own, address-part and repeating-item keys.
  answers.value = Object.fromEntries(
    Object.entries(answers.value).filter(([key]) => !key.split(":").includes(field.id)),
  );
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
  const from = fieldGroup.value;
  if (!group || !field || !from || group === from) return;
  const scope = (item: CoverageGroup) => (item.kind === "repeat" ? item.id : "");
  if (publishedIds.value.has(field.id) && scope(group) !== scope(from)) {
    error.value = publishedScopeMove;
    return;
  }
  const index = from.fields.indexOf(field);
  from.fields.splice(index, 1);
  group.fields.push(field);
  const problem = scopeProblem(draft.value.definition);
  if (problem) {
    group.fields.pop();
    from.fields.splice(index, 0, field);
    error.value = scopeMessages[problem];
    return;
  }
  dropTitleField(from, field.id);
  if (field.column > group.field_columns) field.column = 1;
  if (typeof field.cell_span === "number" && field.cell_span > group.field_columns)
    field.cell_span = group.field_columns;
}
function moveGroup(sectionId: string) {
  const section = draft.value.definition.sections.find((item) => item.id === sectionId);
  const group = selectedGroup.value;
  if (!section || !group || !groupSection.value || section === groupSection.value) return;
  groupSection.value.groups.splice(groupSection.value.groups.indexOf(group), 1);
  if (section.columns === 1) {
    group.column = 1;
    group.span = false;
  }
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
      if (field && fieldGroup.value) {
        fieldGroup.value.fields.splice(fieldGroup.value.fields.indexOf(field), 1);
        dropTitleField(fieldGroup.value, field.id);
      }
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
  if (editorRoot.value) {
    editorResizeObserver = new ResizeObserver((entries) => {
      const width = entries[0]?.contentRect.width;
      if (typeof width === "number") compactPanels.value = width <= 1100;
    });
    editorResizeObserver.observe(editorRoot.value);
  }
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
    publishIssues.value = [];
    activePanel.value = "canvas";
  }
});
onDeactivated(() => window.removeEventListener("beforeunload", beforeUnload));
onUnmounted(() => {
  window.removeEventListener("beforeunload", beforeUnload);
  editorResizeObserver?.disconnect();
});
</script>
<template>
  <div ref="editorRoot" class="space-y-4 coverage-builder-page">
    <header class="flex flex-wrap justify-between items-start gap-3">
      <div>
        <RouterLink
          :to="{ name: 'coverage-builder-rewrite' }"
          class="text-xs font-medium text-primary hover:underline"
          >Coverage Builder Rewrite</RouterLink
        >
        <h2 class="text-xl font-semibold tracking-tight text-surface-900 m-0">
          {{ record?.name || "New component" }}
        </h2>
        <p class="text-xs text-surface-500 m-0 mt-0.5">
          Draft workspace · not connected to policies
        </p>
      </div>
      <div class="flex flex-wrap gap-2 items-center">
        <Button
          v-if="route.params.id !== 'new'"
          label="Reload saved"
          icon="pi pi-refresh"
          severity="secondary"
          size="small"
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
          size="small"
          :disabled="!record?.published_version || busy"
          @click="historyVisible = true"
        />
        <Button
          label="Save draft"
          icon="pi pi-save"
          size="small"
          :loading="actionLoading === 'save'"
          :disabled="loading || !draft.name.trim()"
          :aria-describedby="saveHint ? 'save-draft-hint' : undefined"
          @click="save"
        />
        <Button
          label="Publish"
          icon="pi pi-check"
          severity="success"
          size="small"
          :loading="actionLoading === 'publish'"
          :disabled="loading || busy || dirty || !record?.has_unpublished_changes"
          :aria-describedby="publishHint ? 'publish-hint' : undefined"
          @click="publish"
        />
        <div
          v-if="saveHint || publishHint"
          class="editor-action-hints"
          aria-live="polite"
          aria-atomic="true"
        >
          <span v-if="saveHint" id="save-draft-hint">{{ saveHint }}</span>
          <span v-if="publishHint" id="publish-hint">{{ publishHint }}</span>
        </div>
      </div>
    </header>
    <Message v-if="error" severity="error" :closable="false">{{ error }}</Message>
    <section
      v-if="publishIssues.length"
      id="publish-readiness"
      class="publish-readiness"
      tabindex="-1"
      aria-labelledby="publish-readiness-title"
    >
      <p
        id="publish-readiness-title"
        role="alert"
        class="text-sm font-semibold text-surface-900 m-0"
      >
        {{ publishIssues.length }} issue{{ publishIssues.length === 1 ? "" : "s" }} need attention
        before this draft can be published.
      </p>
      <ul class="publish-readiness-list" aria-label="Publish readiness issues">
        <li v-for="(issue, index) in publishIssues" :key="`${issue.path}-${index}`">
          <button
            v-if="issue.target_id"
            type="button"
            class="publish-issue-link"
            @click="openPublishIssue(issue)"
          >
            {{ issue.target_label || "Related item" }}: {{ issue.message }}
          </button>
          <span v-else>{{ issue.message }}</span>
        </li>
      </ul>
    </section>
    <span class="sr-only" aria-live="polite">{{ selectionAnnouncement }}</span>
    <Skeleton v-if="loading" height="28rem" border-radius="2px" />
    <template v-else-if="route.params.id === 'new' || record">
      <fieldset :disabled="busy" :inert="busy" class="border-0 p-0 m-0 min-w-0">
        <div class="im-panel p-4 mb-4">
          <div class="grid grid-cols-1 md:grid-cols-3 gap-3">
            <div>
              <label for="rewrite-name" class="builder-label">Component name</label
              ><InputText
                id="rewrite-name"
                v-model="draft.name"
                size="small"
                class="w-full"
                maxlength="200"
              />
            </div>
            <div>
              <label for="rewrite-description" class="builder-label">Description</label
              ><InputText
                id="rewrite-description"
                v-model="draft.description"
                size="small"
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
                size="small"
                class="w-full"
              />
            </div>
          </div>
        </div>
        <div
          v-if="compactPanels"
          class="editor-panel-switcher"
          role="tablist"
          aria-label="Editor panels"
        >
          <button
            v-for="panel in editorPanels"
            :id="`editor-tab-${panel.value}`"
            :key="panel.value"
            type="button"
            role="tab"
            class="editor-panel-tab"
            :aria-selected="activePanel === panel.value"
            :aria-controls="`panel-${panel.value}`"
            :tabindex="activePanel === panel.value ? 0 : -1"
            @click="activePanel = panel.value"
            @keydown="handlePanelKeydown($event, panel.value)"
          >
            {{ panel.label }}
          </button>
        </div>
        <div class="rewrite-workspace">
          <aside
            id="panel-structure"
            ref="structureOutline"
            v-show="!compactPanels || activePanel === 'structure'"
            class="builder-pane"
            :role="compactPanels ? 'tabpanel' : undefined"
            :aria-labelledby="compactPanels ? 'editor-tab-structure' : undefined"
            aria-label="Form structure"
            @keydown="handleOutlineKeydown"
          >
            <div class="flex items-center justify-between mb-3">
              <h3 id="structure-heading" class="text-sm font-semibold text-surface-900 m-0">
                Structure
              </h3>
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
                data-outline-select
                :aria-label="`Section: ${section.title || `Section ${si + 1}`}, ${section.columns} columns`"
                :aria-pressed="selectedId === section.id"
                aria-keyshortcuts="ArrowUp ArrowDown Home End"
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
                  data-outline-select
                  :aria-label="`Group: ${group.title || 'Untitled group'}`"
                  :aria-pressed="selectedId === group.id"
                  aria-keyshortcuts="ArrowUp ArrowDown Home End"
                  @click="selectedId = group.id"
                >
                  {{ group.title || "Untitled group" }}
                  <span v-if="section.columns === 2" class="text-xs text-surface-500"
                    >· {{ group.span ? "both" : group.column }}</span
                  >
                  <template v-if="group.kind === 'table'"
                    ><i class="pi pi-table text-xs text-surface-400 ml-1" aria-hidden="true" /><span
                      class="sr-only"
                      >, coverage table</span
                    ></template
                  >
                  <template v-else-if="group.kind === 'repeat'"
                    ><i class="pi pi-clone text-xs text-surface-400 ml-1" aria-hidden="true" /><span
                      class="sr-only"
                      >, repeating group</span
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
                    data-outline-select
                    :aria-label="`Column: ${column.label || 'Untitled column'}`"
                    :aria-pressed="selectedId === column.id"
                    aria-keyshortcuts="ArrowUp ArrowDown Home End"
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
                    data-outline-select
                    :aria-label="
                      row.type === 'spacer'
                        ? 'Blank row'
                        : `Coverage row: ${row.label || 'Untitled row'}`
                    "
                    :aria-pressed="selectedId === row.id"
                    aria-keyshortcuts="ArrowUp ArrowDown Home End"
                    @click="selectedId = row.id"
                  >
                    {{ row.type === "spacer" ? "Blank row" : row.label || "Untitled row" }}
                  </button>
                  <Button
                    label="Row"
                    icon="pi pi-plus"
                    text
                    size="small"
                    :disabled="group.table.rows.length >= MAX_TABLE_ROWS"
                    @click="addRow(group.table)"
                  />
                  <Button
                    label="Blank row"
                    icon="pi pi-plus"
                    text
                    size="small"
                    :disabled="group.table.rows.length >= MAX_TABLE_ROWS"
                    @click="addRow(group.table, 'spacer')"
                  />
                </template>
                <template v-else>
                  <button
                    v-for="field in group.fields"
                    :key="field.id"
                    type="button"
                    class="outline-item pl-5!"
                    :class="{ 'outline-item--selected': selectedId === field.id }"
                    data-outline-select
                    :aria-label="
                      field.type === 'spacer'
                        ? 'Blank row'
                        : `Field: ${field.label || 'Untitled field'}`
                    "
                    :aria-pressed="selectedId === field.id"
                    aria-keyshortcuts="ArrowUp ArrowDown Home End"
                    @click="selectedId = field.id"
                  >
                    {{ field.type === "spacer" ? "Blank row" : field.label || "Untitled field" }}
                  </button>
                  <Button
                    label="Field"
                    icon="pi pi-plus"
                    text
                    size="small"
                    :disabled="
                      group.repeat?.layout === 'line' && group.fields.length >= MAX_LINE_FIELDS
                    "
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
                <Button
                  label="Repeating"
                  icon="pi pi-clone"
                  text
                  size="small"
                  @click="addGroup(section, 'repeat')"
                />
              </div>
            </div>
          </aside>
          <main
            id="panel-canvas"
            v-show="!compactPanels || activePanel === 'canvas'"
            class="builder-pane min-w-0"
            :role="compactPanels ? 'tabpanel' : undefined"
            :aria-labelledby="compactPanels ? 'editor-tab-canvas' : undefined"
            aria-label="Form canvas"
          >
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
              @select="selectCanvasItem"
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
          <aside
            id="panel-properties"
            v-show="!compactPanels || activePanel === 'properties'"
            class="builder-pane properties"
            :role="compactPanels ? 'tabpanel' : undefined"
            :aria-labelledby="compactPanels ? 'editor-tab-properties' : undefined"
            aria-label="Selection properties"
          >
            <h3
              id="properties-heading"
              tabindex="-1"
              class="text-sm font-semibold text-surface-900 m-0 mb-3"
            >
              Properties
            </h3>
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
              <template v-if="groupSection.columns === 2">
                <label for="group-placement" class="builder-label mt-3">Position</label
                ><Select
                  input-id="group-placement"
                  :model-value="placementOf(selectedGroup)"
                  :options="placements"
                  option-label="label"
                  option-value="value"
                  class="w-full"
                  @update:model-value="setPlacement(selectedGroup, $event)"
                />
                <p v-if="selectedGroup.span" class="text-sm text-surface-500 m-0 mt-1">
                  Runs across both columns. Groups before and after it stay in their columns.
                </p>
              </template>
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
                :options="kindChoices"
                option-label="label"
                option-value="value"
                option-disabled="disabled"
                class="w-full"
                @update:model-value="changeKind(selectedGroup, $event)"
              />
              <p v-if="!groupEmpty(selectedGroup)" class="text-sm text-surface-500 m-0 mt-1">
                <template v-if="selectedGroup.kind === 'table'"
                  >Remove its rows to change what this group contains.</template
                >
                <template
                  v-else-if="
                    !canBecome(selectedGroup, selectedGroup.kind === 'repeat' ? 'fields' : 'repeat')
                  "
                  >Its fields are published, so it stays
                  {{ selectedGroup.kind === "repeat" ? "repeating" : "a fields group" }}. Remove its
                  fields to make it a coverage table.</template
                >
                <template v-else>Remove its fields to make it a coverage table.</template>
              </p>
              <template
                v-if="selectedGroup.kind !== 'table' && selectedGroup.repeat?.layout !== 'line'"
              >
                <label for="group-field-columns" class="builder-label mt-3">Fields per line</label
                ><Select
                  input-id="group-field-columns"
                  :model-value="selectedGroup.field_columns"
                  :options="[1, 2, 3, 4]"
                  class="w-full"
                  @update:model-value="changeFieldColumns(selectedGroup, $event)"
                />
                <p class="text-sm text-surface-500 m-0 mt-1">
                  Equal cells fill left to right. Narrow screens stack each line automatically.
                  Hidden fields leave their cell empty.
                </p>
                <label for="group-label-placement" class="builder-label mt-3">Labels</label>
                <Select
                  input-id="group-label-placement"
                  :model-value="
                    selectedGroup.label_placement ??
                    (draft.definition.layout === 'compact' ? 'beside' : 'above')
                  "
                  :options="labelPlacements"
                  option-label="label"
                  option-value="value"
                  class="w-full"
                  @update:model-value="selectedGroup.label_placement = $event"
                />
              </template>
              <template v-if="selectedGroup.kind === 'repeat' && selectedGroup.repeat">
                <h4 class="text-sm font-semibold text-surface-700 mt-4 mb-2">Repeating items</h4>
                <label for="repeat-item-label" class="builder-label">Item name</label
                ><InputText
                  id="repeat-item-label"
                  v-model="selectedGroup.repeat.item_label"
                  class="w-full"
                  maxlength="100"
                  placeholder="Vehicle"
                />
                <label for="repeat-key" class="builder-label mt-3">Data key</label
                ><InputText
                  id="repeat-key"
                  v-model="selectedGroup.repeat.key"
                  :disabled="publishedIds.has(selectedGroup.id)"
                  class="w-full"
                  maxlength="100"
                  placeholder="vehicles"
                />
                <p class="text-sm text-surface-500 m-0 mt-1">
                  {{
                    publishedIds.has(selectedGroup.id)
                      ? "Published data key is locked."
                      : "Saves the items as a list under this key."
                  }}
                </p>
                <div class="grid grid-cols-2 gap-2 mt-3">
                  <div>
                    <label for="repeat-min" class="builder-label">At least</label
                    ><InputNumber
                      input-id="repeat-min"
                      :model-value="selectedGroup.repeat.min_items"
                      :min="0"
                      :max="MAX_REPEAT_ITEMS"
                      show-buttons
                      size="small"
                      fluid
                      @update:model-value="setItemBounds(selectedGroup.repeat, 'min_items', $event)"
                    />
                  </div>
                  <div>
                    <label for="repeat-max" class="builder-label">At most</label
                    ><InputNumber
                      input-id="repeat-max"
                      :model-value="selectedGroup.repeat.max_items"
                      :min="1"
                      :max="MAX_REPEAT_ITEMS"
                      show-buttons
                      size="small"
                      fluid
                      @update:model-value="setItemBounds(selectedGroup.repeat, 'max_items', $event)"
                    />
                  </div>
                </div>
                <label for="repeat-layout" class="builder-label mt-3">Layout</label
                ><Select
                  input-id="repeat-layout"
                  :model-value="selectedGroup.repeat.layout"
                  :options="repeatLayouts"
                  option-label="label"
                  option-value="value"
                  class="w-full"
                  @update:model-value="changeRepeatLayout(selectedGroup, $event)"
                />
                <Message
                  v-if="lineProblem(selectedGroup)"
                  severity="warn"
                  size="small"
                  :closable="false"
                  class="mt-2"
                  >{{ lineProblem(selectedGroup) }}</Message
                >
                <fieldset class="title-fields">
                  <legend class="builder-label mt-3">Item title</legend>
                  <p class="text-sm text-surface-500 m-0 mb-2">
                    Add up to {{ MAX_TITLE_FIELDS }} answers after the item number, e.g. “{{
                      selectedGroup.repeat.item_label.trim() || "Item"
                    }}
                    1 · 2019 Honda Civic”.
                  </p>
                  <p v-if="!titleChoices.length" class="text-sm text-surface-500 m-0">
                    Add a text, number, currency, date, select or radio field first.
                  </p>
                  <div
                    v-for="field in titleChoices"
                    :key="field.id"
                    class="flex items-center gap-2 mt-1"
                  >
                    <Checkbox
                      :model-value="selectedGroup.repeat.title_field_ids.includes(field.id)"
                      :input-id="`repeat-title-${field.id}`"
                      binary
                      :disabled="
                        !selectedGroup.repeat.title_field_ids.includes(field.id) &&
                        selectedGroup.repeat.title_field_ids.length >= MAX_TITLE_FIELDS
                      "
                      @update:model-value="setTitleField(selectedGroup, field.id, $event)"
                    /><label :for="`repeat-title-${field.id}`" class="text-sm text-surface-700">{{
                      field.label || field.key || "Untitled field"
                    }}</label>
                  </div>
                </fieldset>
              </template>
              <template v-if="selectedGroup.kind === 'table' && selectedGroup.table">
                <label for="table-row-header" class="builder-label mt-3">Row heading</label
                ><InputText
                  id="table-row-header"
                  v-model="selectedGroup.table.row_header"
                  class="w-full"
                  maxlength="100"
                />
                <p class="text-sm text-surface-500 m-0 mt-3">
                  Select a coverage row to show or hide its Included checkbox.
                </p>
                <label for="table-included-label" class="builder-label mt-3">Checkbox heading</label
                ><InputText
                  id="table-included-label"
                  v-model="selectedGroup.table.included_label"
                  class="w-full"
                  maxlength="100"
                />
                <label for="table-included-side" class="builder-label mt-3">Checkbox position</label
                ><Select
                  input-id="table-included-side"
                  v-model="selectedGroup.table.included_position"
                  :options="includedPositions"
                  option-label="label"
                  option-value="value"
                  class="w-full"
                />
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
              <Button
                label="Duplicate field"
                icon="pi pi-copy"
                severity="secondary"
                text
                size="small"
                class="mb-3"
                :disabled="publishedIds.has(selectedField.id)"
                @click="duplicateField(fieldGroup, selectedField)"
              />
              <p
                v-if="publishedIds.has(selectedField.id)"
                class="text-sm text-surface-500 m-0 mb-3"
              >
                Published fields cannot be duplicated. Add a new field instead.
              </p>
              <template v-if="selectedField.type !== 'spacer'">
                <label for="field-label" class="builder-label">Label</label
                ><InputText id="field-label" v-model="selectedField.label" class="w-full" />
              </template>
              <template v-if="isAnswerField(selectedField)">
                <label for="field-key" class="builder-label mt-3">Data key</label
                ><InputText
                  id="field-key"
                  v-model="selectedField.key"
                  :disabled="publishedIds.has(selectedField.id)"
                  class="w-full"
                  placeholder="building_value"
                />
              </template>
              <label
                for="field-type"
                class="builder-label"
                :class="{ 'mt-3': selectedField.type !== 'spacer' }"
                >Type</label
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
              <p v-if="selectedField.type === 'spacer'" class="text-sm text-surface-500 m-0 mt-1">
                Leaves an empty cell. Choose Full line to leave a whole line blank.
              </p>
              <p
                v-else-if="selectedField.type === 'label'"
                class="text-sm text-surface-500 m-0 mt-1"
              >
                Displays this text only. No input, data key or saved answer.
              </p>
              <Message
                v-if="fieldRepeat?.layout === 'line' && !lineFieldTypes.has(selectedField.type)"
                severity="warn"
                size="small"
                :closable="false"
                class="mt-2"
                >This type doesn't fit one line per item. Change it, or the group's layout, before
                publishing.</Message
              >
              <div v-if="isAnswerField(selectedField)" class="flex items-center gap-2 mt-3">
                <Checkbox v-model="selectedField.required" input-id="field-required" binary /><label
                  for="field-required"
                  class="text-sm text-surface-700"
                  >Required</label
                >
              </div>
              <template v-if="isAnswerField(selectedField) && fieldRepeat?.layout !== 'line'">
                <label for="field-label-display" class="builder-label mt-3">Label display</label
                ><Select
                  input-id="field-label-display"
                  v-model="selectedField.label_display"
                  :options="labelDisplays"
                  option-label="label"
                  option-value="value"
                  class="w-full"
                />
                <p
                  v-if="selectedField.label_display !== 'visible'"
                  class="text-sm text-surface-500 m-0 mt-1"
                >
                  Screen readers still announce the label.
                </p>
              </template>
              <template v-if="fieldRepeat?.layout !== 'line'">
                <label for="field-cell-span" class="builder-label mt-3">Width</label
                ><Select
                  input-id="field-cell-span"
                  :model-value="
                    fieldGroup.field_layout === 'rows'
                      ? (selectedField.cell_span ?? 1)
                      : selectedCell?.span === fieldGroup.field_columns
                        ? 'full'
                        : 1
                  "
                  :options="widthChoices"
                  option-label="label"
                  option-value="value"
                  class="w-full"
                  @update:model-value="setFieldLayout(fieldGroup, selectedField.id, $event)"
                />
                <div class="flex items-center gap-2 mt-3">
                  <Checkbox
                    input-id="field-new-line"
                    :model-value="
                      selectedField.new_line ??
                      (selectedCell?.start === 1 && fieldGroup.field_layout !== 'rows')
                    "
                    binary
                    @update:model-value="setFieldLayout(fieldGroup, selectedField.id, $event)"
                  />
                  <label for="field-new-line" class="text-sm text-surface-700"
                    >Start on a new line</label
                  >
                </div>
              </template>
              <template v-if="selectedField.type === 'number'">
                <label for="field-unit" class="builder-label mt-3">Unit</label
                ><InputText
                  id="field-unit"
                  v-model="selectedField.unit"
                  class="w-full"
                  maxlength="20"
                  placeholder="sq ft"
                />
                <div class="flex items-center gap-2 mt-3">
                  <Checkbox
                    v-model="selectedField.use_grouping"
                    input-id="field-use-grouping"
                    binary
                  /><label for="field-use-grouping" class="text-sm text-surface-700"
                    >Use thousands separators</label
                  >
                </div>
              </template>
              <template v-if="selectedField.type === 'checkbox'">
                <label for="field-label-side" class="builder-label mt-3">Label position</label
                ><Select
                  input-id="field-label-side"
                  v-model="selectedField.checkbox_label_position"
                  :options="['left', 'right']"
                  class="w-full"
                />
              </template>
              <template
                v-if="selectedField.type === 'radio' || selectedField.type === 'checkbox_group'"
              >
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
              <template v-if="isOptionType(selectedField.type)">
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
              <div v-if="selectedColumn.type === 'number'" class="flex items-center gap-2 mt-3">
                <Checkbox
                  v-model="selectedColumn.use_grouping"
                  input-id="column-use-grouping"
                  binary
                /><label for="column-use-grouping" class="text-sm text-surface-700"
                  >Use thousands separators</label
                >
              </div>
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
              <Button
                label="Duplicate row"
                icon="pi pi-copy"
                severity="secondary"
                text
                size="small"
                class="mb-3"
                :disabled="publishedIds.has(selectedRow.id)"
                @click="duplicateRow(selectedTable, selectedRow)"
              />
              <p v-if="publishedIds.has(selectedRow.id)" class="text-sm text-surface-500 m-0 mb-3">
                Published rows cannot be duplicated. Add a new row instead.
              </p>
              <p
                v-if="selectedRow.type === 'spacer'"
                id="table-blank-row"
                tabindex="-1"
                class="text-sm text-surface-700 m-0"
              >
                Blank row. Adds spacing only, with no inputs or saved values.
              </p>
              <template v-else>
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
                  <Checkbox
                    :model-value="rowHasIncluded(selectedTable, selectedRow)"
                    input-id="row-included"
                    binary
                    @update:model-value="selectedRow.included_checkbox = $event"
                  /><label for="row-included" class="text-sm text-surface-700"
                    >Show Included checkbox</label
                  >
                </div>
                <p class="text-sm text-surface-500 m-0 mt-1">
                  Without a checkbox, this row is always included when visible.
                </p>
                <div class="flex items-center gap-2 mt-3">
                  <Checkbox v-model="selectedRow.required" input-id="row-required" binary /><label
                    for="row-required"
                    class="text-sm text-surface-700"
                    >{{
                      `Require every ${selectedRow.inputs.length ? "cell and input" : "cell"}${
                        rowHasIncluded(selectedTable, selectedRow) ? " when included" : ""
                      }`
                    }}</label
                  >
                </div>
                <h4 class="text-sm font-semibold text-surface-700 mt-4 mb-1">Extra inputs</h4>
                <p class="text-sm text-surface-500 m-0 mb-2">
                  Sit beside the coverage name, before the columns, e.g. square footage.
                </p>
                <div
                  v-for="(input, index) in selectedRow.inputs"
                  :key="input.id"
                  class="row-cell-settings"
                >
                  <div class="grid grid-cols-2 gap-2">
                    <div>
                      <label :for="`row-input-label-${input.id}`" class="builder-label">Label</label
                      ><InputText
                        :id="`row-input-label-${input.id}`"
                        v-model="input.label"
                        size="small"
                        class="w-full"
                        maxlength="200"
                        placeholder="Square footage"
                      />
                    </div>
                    <div>
                      <label :for="`row-input-key-${input.id}`" class="builder-label"
                        >Data key</label
                      ><InputText
                        :id="`row-input-key-${input.id}`"
                        v-model="input.key"
                        size="small"
                        class="w-full"
                        maxlength="100"
                        placeholder="sq_ft"
                        :disabled="publishedIds.has(input.id)"
                      />
                    </div>
                    <div>
                      <label :for="`row-input-type-${input.id}`" class="builder-label">Type</label
                      ><Select
                        :input-id="`row-input-type-${input.id}`"
                        :model-value="input.type"
                        :options="rowInputTypes"
                        option-label="label"
                        option-value="value"
                        size="small"
                        class="w-full"
                        :disabled="publishedIds.has(input.id)"
                        @update:model-value="changeRowInputType(input, $event)"
                      />
                    </div>
                    <div v-if="input.type === 'number'">
                      <label :for="`row-input-unit-${input.id}`" class="builder-label">Unit</label
                      ><InputText
                        :id="`row-input-unit-${input.id}`"
                        v-model="input.unit"
                        size="small"
                        class="w-full"
                        maxlength="20"
                        placeholder="sq ft"
                      />
                    </div>
                  </div>
                  <div v-if="input.type === 'number'" class="flex items-center gap-2 mt-2">
                    <Checkbox
                      v-model="input.use_grouping"
                      :input-id="`row-input-grouping-${input.id}`"
                      binary
                    /><label
                      :for="`row-input-grouping-${input.id}`"
                      class="text-sm text-surface-700"
                      >Use thousands separators</label
                    >
                  </div>
                  <p v-if="publishedIds.has(input.id)" class="text-sm text-surface-500 m-0 mt-1">
                    Published input key and type are locked.
                  </p>
                  <div class="flex items-center gap-1 mt-2">
                    <Button
                      icon="pi pi-arrow-left"
                      text
                      size="small"
                      severity="secondary"
                      :aria-label="`Move ${input.label || 'input'} left`"
                      :disabled="index === 0"
                      @click="move(selectedRow.inputs, index, -1)"
                    />
                    <Button
                      icon="pi pi-arrow-right"
                      text
                      size="small"
                      severity="secondary"
                      :aria-label="`Move ${input.label || 'input'} right`"
                      :disabled="index === selectedRow.inputs.length - 1"
                      @click="move(selectedRow.inputs, index, 1)"
                    />
                    <Button
                      label="Remove"
                      icon="pi pi-trash"
                      text
                      size="small"
                      severity="danger"
                      class="ml-auto"
                      :aria-label="`Remove ${input.label || 'input'}`"
                      @click="removeRowInput(selectedRow, input)"
                    />
                  </div>
                </div>
                <Button
                  :label="`Input (${selectedRow.inputs.length}/${MAX_ROW_INPUTS})`"
                  icon="pi pi-plus"
                  text
                  size="small"
                  :disabled="selectedRow.inputs.length >= MAX_ROW_INPUTS"
                  @click="addRowInput(selectedRow)"
                />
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
                    v-if="
                      column.type === 'select' && !selectedRow.na_column_ids.includes(column.id)
                    "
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
              </template>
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
      <Skeleton v-else-if="historyLoading" height="10rem" border-radius="2px" />
      <template v-else-if="historyVersion"
        ><h3 class="text-base font-semibold text-surface-900 m-0">{{ historyVersion.name }}</h3>
        <p class="text-xs text-surface-500 m-0 mt-0.5 tabular-nums">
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
.editor-action-hints {
  display: flex;
  flex-basis: 100%;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 0.25rem 1rem;
  color: var(--p-text-muted-color);
  font-size: 0.75rem;
}
.editor-panel-switcher {
  display: none;
}
.editor-panel-tab {
  min-width: 0;
  padding: 0.5rem 0.75rem;
  border: 1px solid transparent;
  border-radius: 0.125rem;
  background: transparent;
  color: var(--p-text-muted-color);
  font: inherit;
  font-size: 0.875rem;
  cursor: pointer;
}
.editor-panel-tab[aria-selected="true"] {
  background: var(--p-content-background);
  border-color: var(--p-content-border-color);
  color: var(--p-text-color);
  font-weight: 600;
}
.editor-panel-tab:focus-visible,
.outline-item:focus-visible,
.publish-issue-link:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 2px;
}
.publish-readiness {
  padding: 0.875rem 1rem;
  border: 1px solid color-mix(in srgb, var(--p-red-500) 35%, var(--p-content-border-color));
  border-radius: 0.125rem;
  background: color-mix(in srgb, var(--p-red-500) 8%, var(--p-content-background));
}
.publish-readiness-list {
  display: grid;
  gap: 0.35rem;
  max-height: 18rem;
  overflow: auto;
  margin: 0.65rem 0 0;
  padding-left: 1.25rem;
  font-size: 0.875rem;
  color: var(--p-text-color);
}
.publish-issue-link {
  padding: 0;
  border: 0;
  background: transparent;
  color: var(--p-primary-color);
  text-align: left;
  text-decoration: underline;
  text-underline-offset: 0.15em;
  cursor: pointer;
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
  border-radius: 0.125rem;
  background: var(--p-content-background);
  min-width: 0;
}
.builder-label {
  display: block;
  font-size: 0.6875rem;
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
  border-radius: 0.125rem;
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
  font-size: 0.6875rem;
  font-weight: 600;
  letter-spacing: 0.05em;
  text-transform: uppercase;
  color: var(--p-text-muted-color);
}
.tone-swatch {
  flex: none;
  width: 0.85rem;
  height: 0.85rem;
  border-radius: 0.125rem;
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
  border-radius: 0.125rem;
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
  .editor-panel-switcher {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 0.2rem;
    padding: 0.25rem;
    border: 1px solid var(--p-content-border-color);
    border-radius: 0.25rem;
    background: var(--p-content-hover-background);
  }
  .rewrite-workspace {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
