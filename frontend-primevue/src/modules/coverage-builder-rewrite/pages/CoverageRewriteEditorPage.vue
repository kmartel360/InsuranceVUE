<script setup lang="ts">
import { computed, onMounted, onUnmounted, onActivated, onDeactivated, ref } from "vue";
import { onBeforeRouteLeave, useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import { useConfirm } from "primevue/useconfirm";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import Select from "primevue/select";
import InputNumber from "primevue/inputnumber";
import Checkbox from "primevue/checkbox";
import Dialog from "primevue/dialog";
import Message from "primevue/message";
import Tag from "primevue/tag";
import Skeleton from "primevue/skeleton";
import CoverageRewriteRenderer from "../components/CoverageRewriteRenderer.vue";
import CoverageRewritePreview from "../components/CoverageRewritePreview.vue";
import {
  coverageBuilderApi,
  builderError,
  type Answers,
  type CoverageField,
  type CoverageGroup,
  type CoverageSection,
  type PublishedComponent,
  type RewriteComponent,
} from "../services/coverageBuilderApi";
import {
  blankDraft,
  newSection,
  newGroup,
  newField,
  fieldsOf,
  fieldTypes,
  move,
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
const publishedFields = ref(new Set<string>());
const publishedOptions = ref(new Set<string>());
const fields = computed(() => fieldsOf(draft.value.definition));
const selectedField = computed(() => fields.value.find((field) => field.id === selectedId.value));
const selectedGroup = computed(() =>
  draft.value.definition.sections
    .flatMap((section) => section.groups)
    .find((group) => group.id === selectedId.value),
);
const selectedSection = computed(() =>
  draft.value.definition.sections.find((section) => section.id === selectedId.value),
);
const fieldGroup = computed(() =>
  draft.value.definition.sections
    .flatMap((section) => section.groups)
    .find((group) => group.fields.some((field) => field.id === selectedId.value)),
);
const groupSection = computed(() =>
  draft.value.definition.sections.find((section) =>
    section.groups.some((group) => group.id === selectedId.value),
  ),
);
const controller = computed(() =>
  fields.value.find((field) => field.id === selectedField.value?.show_when?.field_id),
);
const ruleFields = computed(() =>
  fields.value
    .filter((field) => field.id !== selectedId.value)
    .map((field) => ({ label: field.label || field.key || "Untitled field", value: field.id })),
);
const allGroups = computed(() =>
  draft.value.definition.sections.flatMap((section, index) =>
    section.groups.map((group) => ({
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
    publishedFields.value = new Set(
      published ? fieldsOf(published.definition).map((field) => field.id) : [],
    );
    publishedOptions.value = new Set(
      published
        ? fieldsOf(published.definition).flatMap((field) =>
            field.options.map((option) => option.id),
          )
        : [],
    );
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
        publishedFields.value = new Set(fields.value.map((field) => field.id));
        publishedOptions.value = new Set(
          fields.value.flatMap((field) => field.options.map((option) => option.id)),
        );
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
function addGroup(section: CoverageSection) {
  const group = newGroup();
  section.groups.push(group);
  selectedId.value = group.id;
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
  field.type = type;
  field.options = [];
  answers.value = { ...answers.value, [field.id]: null };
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
function addOption(field: CoverageField) {
  field.options.push({ id: crypto.randomUUID(), label: "", value: "" });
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
    section = selectedSection.value;
  const removing = new Set(
    field
      ? [field.id]
      : group
        ? group.fields.map((item) => item.id)
        : section?.groups.flatMap((item) => item.fields.map((f) => f.id)),
  );
  if (
    fields.value.some(
      (item) => !removing.has(item.id) && item.show_when && removing.has(item.show_when.field_id),
    )
  ) {
    error.value =
      "Another field depends on this selection. Remove or change its visibility rule first.";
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
      selectedId.value = "";
    },
  });
}
function setController(field: CoverageField, id: string | null) {
  if (!id) {
    delete field.show_when;
    return;
  }
  const source = fields.value.find((item) => item.id === id);
  field.show_when = {
    field_id: id,
    operator: "equals",
    value:
      source?.type === "checkbox"
        ? true
        : ["number", "currency"].includes(source?.type ?? "")
          ? 0
          : "",
  };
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
    publishedFields.value = new Set();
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
                </button>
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
              </div>
              <Button
                label="Group"
                icon="pi pi-plus"
                text
                size="small"
                @click="addGroup(section)"
              />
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
            <CoverageRewritePreview v-else :definition="draft.definition" v-model="answers" />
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
                :disabled="publishedFields.has(selectedField.id)"
                class="w-full"
                placeholder="building_value"
              />
              <label for="field-type" class="builder-label mt-3">Type</label
              ><Select
                input-id="field-type"
                :model-value="selectedField.type"
                :options="fieldTypes"
                option-label="label"
                option-value="value"
                class="w-full"
                :disabled="publishedFields.has(selectedField.id)"
                @update:model-value="changeType(selectedField, $event)"
              />
              <p v-if="publishedFields.has(selectedField.id)" class="text-sm text-surface-500">
                Published field identity and type are locked.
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
              <template v-if="selectedField.type === 'select'">
                <h4 class="text-sm font-semibold text-surface-700 mt-4 mb-2">Options</h4>
                <div
                  v-for="(option, oi) in selectedField.options"
                  :key="option.id"
                  class="space-y-1 mb-3"
                >
                  <InputText
                    v-model="option.label"
                    :aria-label="`Option ${oi + 1} label`"
                    placeholder="Label"
                    class="w-full"
                    size="small"
                  />
                  <div class="flex gap-1">
                    <InputText
                      v-model="option.value"
                      :disabled="publishedOptions.has(option.id)"
                      :aria-label="`Option ${oi + 1} value`"
                      placeholder="Stored value"
                      class="w-full min-w-0"
                      size="small"
                    /><Button
                      icon="pi pi-times"
                      :aria-label="`Remove option ${oi + 1}`"
                      text
                      severity="danger"
                      @click="selectedField.options.splice(oi, 1)"
                    />
                  </div>
                </div>
                <Button
                  label="Add option"
                  icon="pi pi-plus"
                  text
                  size="small"
                  @click="addOption(selectedField)"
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
              <h4 class="text-sm font-semibold text-surface-700 mt-4 mb-2">Visibility</h4>
              <label for="rule-field" class="builder-label">Show when</label
              ><Select
                input-id="rule-field"
                :model-value="selectedField.show_when?.field_id"
                :options="ruleFields"
                option-label="label"
                option-value="value"
                show-clear
                placeholder="Always visible"
                class="w-full"
                @update:model-value="setController(selectedField, $event)"
              />
              <template v-if="selectedField.show_when">
                <Select
                  v-model="selectedField.show_when.operator"
                  :options="['equals', 'not_equals', 'truthy', 'falsy']"
                  aria-label="Condition operator"
                  class="w-full mt-2"
                />
                <template
                  v-if="['equals', 'not_equals'].includes(selectedField.show_when.operator)"
                >
                  <Select
                    v-if="controller?.type === 'checkbox'"
                    v-model="selectedField.show_when.value"
                    :options="[
                      { label: 'Checked', value: true },
                      { label: 'Unchecked', value: false },
                    ]"
                    option-label="label"
                    option-value="value"
                    aria-label="Condition value"
                    class="w-full mt-2"
                  />
                  <InputNumber
                    v-else-if="controller?.type === 'number' || controller?.type === 'currency'"
                    :model-value="
                      typeof selectedField.show_when.value === 'number'
                        ? selectedField.show_when.value
                        : null
                    "
                    aria-label="Condition value"
                    class="w-full mt-2"
                    @update:model-value="selectedField.show_when.value = $event ?? 0"
                  />
                  <InputText
                    v-else
                    :model-value="String(selectedField.show_when.value ?? '')"
                    aria-label="Condition value"
                    class="w-full mt-2"
                    @update:model-value="selectedField.show_when.value = $event ?? ''"
                  />
                </template>
                <p class="text-sm text-surface-500">
                  Hidden answers are retained in the draft, but excluded from active output and
                  validation.
                </p>
              </template>
            </template>
            <p v-else class="text-sm text-surface-500">
              Select a section, group or field to edit it.
            </p>
            <Button
              v-if="selectedSection || selectedGroup || selectedField"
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
  border: 1px solid var(--p-surface-200);
  border-radius: 0.5rem;
  background: var(--p-surface-0);
  min-width: 0;
}
.builder-label {
  display: block;
  font-size: 0.75rem;
  font-weight: 600;
  color: var(--p-surface-500);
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
  color: var(--p-surface-700);
  cursor: pointer;
  overflow-wrap: anywhere;
}
.outline-item:hover {
  background: var(--p-surface-100);
}
.outline-item--selected {
  background: var(--p-primary-50);
  color: var(--p-primary-700);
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
