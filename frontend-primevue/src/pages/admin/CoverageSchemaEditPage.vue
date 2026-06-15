<template>
  <div class="p-6" :class="previewMode ? 'max-w-full' : 'max-w-5xl'">
    <!-- Header -->
    <div class="flex items-center gap-3 mb-6">
      <Button
        icon="pi pi-arrow-left"
        text
        rounded
        severity="secondary"
        @click="router.push('/admin/coverage-schemas')"
      />
      <div>
        <h2 class="text-2xl font-bold text-surface-900 m-0">
          {{ isNew ? "New Coverage Schema" : form.name || "Edit Schema" }}
        </h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">
          {{ isNew ? "Define a new coverage type and its form fields" : `slug: ${form.slug}` }}
        </p>
      </div>
      <div class="ml-auto flex gap-2">
        <Button
          :label="previewMode ? 'Close Preview' : 'Preview'"
          :icon="previewMode ? 'pi pi-times' : 'pi pi-eye'"
          :severity="previewMode ? 'secondary' : 'info'"
          outlined
          @click="previewMode = !previewMode"
        />
        <Button
          label="Cancel"
          severity="secondary"
          @click="router.push('/admin/coverage-schemas')"
        />
        <Button label="Save" icon="pi pi-check" :loading="saving" @click="save" />
      </div>
    </div>

    <!-- Split: builder left, preview right -->
    <div :class="previewMode ? 'grid grid-cols-2 gap-6 items-start' : ''">
      <!-- ── Builder panel ───────────────────────────────────────────────── -->
      <div>
        <!-- Metadata card -->
        <Card class="mb-4">
          <template #title
            ><span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
              >Schema Details</span
            ></template
          >
          <template #content>
            <div class="grid grid-cols-2 gap-4">
              <div>
                <label
                  class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                >
                  Name <span class="text-red-500">*</span>
                </label>
                <InputText
                  v-model="form.name"
                  class="w-full"
                  placeholder="e.g. Home Insurance"
                  @input="autoSlug"
                />
              </div>
              <div>
                <label
                  class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                >
                  Slug <span class="text-red-500">*</span>
                  <span
                    class="text-xs text-surface-400 font-normal ml-1 normal-case tracking-normal"
                    >(URL key, must be unique)</span
                  >
                </label>
                <InputText v-model="form.slug" class="w-full" placeholder="home_insurance" />
              </div>
              <div class="col-span-2">
                <label
                  class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                  >Description</label
                >
                <Textarea
                  v-model="form.description"
                  rows="2"
                  class="w-full"
                  placeholder="Optional description…"
                />
              </div>
              <div>
                <label
                  class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                  >Icon</label
                >
                <Select
                  v-model="form.icon"
                  :options="iconOptions"
                  option-label="label"
                  option-value="value"
                  show-clear
                  placeholder="Choose icon…"
                  class="w-full"
                >
                  <template #option="{ option }">
                    <div class="flex items-center gap-2">
                      <i :class="['pi', option.value, 'text-sm']" />
                      <span class="text-sm">{{ option.label }}</span>
                    </div>
                  </template>
                  <template #value="{ value }">
                    <div v-if="value" class="flex items-center gap-2">
                      <i :class="['pi', value, 'text-sm']" />
                      <span class="text-sm">{{ value }}</span>
                    </div>
                    <span v-else class="text-surface-400 text-sm">Choose icon…</span>
                  </template>
                </Select>
              </div>
              <div>
                <label
                  class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                  >Layout Mode</label
                >
                <Select
                  v-model="form.layout_mode"
                  :options="layoutModeOptions"
                  option-label="label"
                  option-value="value"
                  class="w-full"
                />
              </div>
              <div class="flex gap-4 items-end">
                <div class="flex-1">
                  <label
                    class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                    >Sort Order</label
                  >
                  <InputNumber v-model="form.sort_order" class="w-full" :min="0" />
                </div>
                <div class="flex items-center gap-2 pb-2">
                  <Checkbox v-model="form.is_active" :binary="true" input-id="is-active" />
                  <label for="is-active" class="text-sm text-surface-700 cursor-pointer"
                    >Active</label
                  >
                </div>
              </div>
            </div>
          </template>
        </Card>

        <!-- Sections header -->
        <div class="flex items-center justify-between mb-3">
          <h3 class="text-sm font-semibold text-surface-500 uppercase tracking-wider m-0">
            Sections
          </h3>
          <Button
            label="Add Section"
            icon="pi pi-plus"
            size="small"
            severity="secondary"
            @click="addSection"
          />
        </div>

        <div
          v-if="form.sections.length === 0"
          class="border border-dashed border-surface-200 rounded-lg p-8 text-center text-sm text-surface-400 mb-4"
        >
          No sections yet. Click "Add Section" to define the form structure.
        </div>

        <!-- Draggable sections -->
        <VueDraggable
          v-model="form.sections"
          handle=".section-drag-handle"
          :animation="150"
          class="flex flex-col gap-3"
        >
          <div v-for="(section, si) in form.sections" :key="`sec-${si}`">
            <Card>
              <template #content>
                <!-- Section header -->
                <div class="flex items-center gap-3 mb-3">
                  <i
                    class="pi pi-bars section-drag-handle text-surface-300 cursor-grab text-base shrink-0 mt-0.5"
                  />
                  <div
                    :class="[
                      'grid gap-3 flex-1',
                      form.layout_mode === 'pages' ? 'grid-cols-3' : 'grid-cols-2',
                    ]"
                  >
                    <div>
                      <label
                        class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                        >Section Label</label
                      >
                      <InputText
                        v-model="section.label"
                        class="w-full"
                        placeholder="e.g. Liability Limits"
                        @input="autoSectionKey(section)"
                      />
                    </div>
                    <div>
                      <label
                        class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                        >Section Key</label
                      >
                      <InputText
                        v-model="section.key"
                        class="w-full"
                        placeholder="liability_limits"
                      />
                    </div>
                    <div v-if="form.layout_mode === 'pages'">
                      <label
                        class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                      >
                        Page
                        <span
                          class="text-xs text-surface-400 font-normal normal-case tracking-normal ml-1"
                          >(1-based)</span
                        >
                      </label>
                      <InputNumber
                        :model-value="section.page ?? 1"
                        :min="1"
                        class="w-full"
                        @update:model-value="section.page = $event ?? 1"
                      />
                    </div>
                  </div>
                  <div class="flex items-center gap-2 shrink-0 mt-4">
                    <Checkbox
                      v-model="section.collapsible"
                      :binary="true"
                      :input-id="`coll-${si}`"
                    />
                    <label :for="`coll-${si}`" class="text-xs text-surface-500 cursor-pointer"
                      >Collapsible</label
                    >
                  </div>
                  <Button
                    icon="pi pi-trash"
                    text
                    rounded
                    size="small"
                    severity="danger"
                    class="mt-4 shrink-0"
                    v-tooltip.top="'Remove section'"
                    @click="removeSection(si)"
                  />
                </div>

                <!-- Draggable fields -->
                <VueDraggable
                  v-model="section.fields"
                  handle=".field-drag-handle"
                  :animation="150"
                  class="flex flex-col gap-1"
                >
                  <template v-for="(field, fi) in section.fields" :key="`f-${si}-${fi}`">
                    <!-- Field row -->
                    <div
                      :class="[
                        'flex items-center gap-2 px-3 py-2 rounded border transition-colors',
                        expandedFieldKey === `${si}-${fi}`
                          ? 'border-primary/40 bg-primary/5'
                          : 'border-surface-200 bg-surface-50 hover:border-surface-300',
                      ]"
                    >
                      <i
                        class="pi pi-bars field-drag-handle text-surface-300 cursor-grab text-xs shrink-0"
                      />
                      <Tag
                        :value="fieldTypeLabel(field.type)"
                        :severity="fieldTypeSeverity(field.type)"
                        style="font-size: 0.65rem; padding: 2px 6px; line-height: 1.2"
                        class="shrink-0"
                      />
                      <div class="flex-1 min-w-0">
                        <span class="text-sm font-semibold text-surface-900">{{
                          field.label || "(unlabelled)"
                        }}</span>
                        <span
                          v-if="field.type !== 'heading' && field.type !== 'divider'"
                          class="text-xs text-surface-400 ml-2"
                          >{{ field.key }}</span
                        >
                        <i
                          v-if="field.show_if"
                          class="pi pi-filter text-blue-400 text-xs ml-1"
                          v-tooltip.top="
                            `shown when ${field.show_if.field} = ${field.show_if.value}`
                          "
                        />
                      </div>
                      <span
                        v-if="field.type !== 'heading' && field.type !== 'divider'"
                        class="text-xs text-surface-400 shrink-0"
                        >{{ field.width ?? "full" }}</span
                      >
                      <div class="flex gap-1 shrink-0">
                        <Button
                          :icon="
                            expandedFieldKey === `${si}-${fi}` ? 'pi pi-chevron-up' : 'pi pi-pencil'
                          "
                          text
                          rounded
                          size="small"
                          severity="secondary"
                          v-tooltip.top="expandedFieldKey === `${si}-${fi}` ? 'Collapse' : 'Edit'"
                          @click="toggleFieldExpand(si, fi)"
                        />
                        <Button
                          icon="pi pi-copy"
                          text
                          rounded
                          size="small"
                          severity="secondary"
                          v-tooltip.top="'Duplicate'"
                          @click="duplicateField(si, fi)"
                        />
                        <Button
                          icon="pi pi-trash"
                          text
                          rounded
                          size="small"
                          severity="danger"
                          @click="removeField(section, fi)"
                        />
                      </div>
                    </div>

                    <!-- Inline field editor (expands under the row) -->
                    <div
                      v-if="expandedFieldKey === `${si}-${fi}`"
                      class="border border-primary/20 rounded-lg bg-white px-4 py-4 mb-1"
                    >
                      <!-- Layout types: heading / divider only need Label + Type -->
                      <div
                        v-if="editingField.type === 'heading' || editingField.type === 'divider'"
                        class="grid grid-cols-2 gap-3 mb-3"
                      >
                        <div>
                          <label
                            class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                            >Label</label
                          >
                          <InputText
                            v-model="editingField.label"
                            class="w-full"
                            placeholder="Heading text"
                          />
                        </div>
                        <div>
                          <label
                            class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                            >Type</label
                          >
                          <Select
                            v-model="editingField.type"
                            :options="fieldTypeOptions"
                            option-label="label"
                            option-value="value"
                            class="w-full"
                          />
                        </div>
                      </div>

                      <!-- Regular fields: Label, Key, Type, Width -->
                      <div v-else class="grid grid-cols-2 gap-3 mb-3">
                        <div>
                          <label
                            class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                          >
                            Label <span class="text-red-500">*</span>
                          </label>
                          <InputText
                            v-model="editingField.label"
                            class="w-full"
                            @input="editingAutoKey"
                          />
                        </div>
                        <div>
                          <label
                            class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                          >
                            Key <span class="text-red-500">*</span>
                          </label>
                          <InputText
                            v-model="editingField.key"
                            class="w-full"
                            placeholder="field_key"
                          />
                        </div>
                        <div>
                          <label
                            class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                            >Type</label
                          >
                          <Select
                            v-model="editingField.type"
                            :options="fieldTypeOptions"
                            option-label="label"
                            option-value="value"
                            class="w-full"
                          />
                        </div>
                        <div>
                          <label
                            class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                            >Width</label
                          >
                          <Select
                            :model-value="editingField.width ?? 'full'"
                            :options="fieldWidthOptions"
                            option-label="label"
                            option-value="value"
                            class="w-full"
                            @update:model-value="editingField.width = $event"
                          />
                        </div>
                      </div>

                      <!-- Placeholder (non-layout) -->
                      <div
                        v-if="editingField.type !== 'heading' && editingField.type !== 'divider'"
                        class="mb-3"
                      >
                        <label
                          class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                          >Placeholder</label
                        >
                        <InputText
                          :model-value="editingField.placeholder ?? ''"
                          class="w-full"
                          @update:model-value="editingField.placeholder = $event ?? ''"
                        />
                      </div>

                      <!-- Options (select / radio) -->
                      <div
                        v-if="editingField.type === 'select' || editingField.type === 'radio'"
                        class="mb-3"
                      >
                        <label
                          class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                        >
                          Options
                          <span
                            class="text-xs text-surface-400 font-normal normal-case tracking-normal ml-1"
                            >(one per line)</span
                          >
                        </label>
                        <Textarea
                          v-model="editingOptionsText"
                          rows="4"
                          class="w-full"
                          placeholder="Option A&#10;Option B&#10;Option C"
                        />
                      </div>

                      <!-- Conditional show_if -->
                      <div
                        v-if="editingField.type !== 'heading' && editingField.type !== 'divider'"
                        class="mb-3"
                      >
                        <div class="flex items-center gap-2 mb-2">
                          <Checkbox
                            v-model="editingShowIfEnabled"
                            :binary="true"
                            :input-id="`cond-${si}-${fi}`"
                          />
                          <label
                            :for="`cond-${si}-${fi}`"
                            class="text-xs font-semibold text-surface-500 uppercase tracking-wider cursor-pointer"
                          >
                            Conditional (Show If)
                          </label>
                        </div>
                        <div v-if="editingShowIfEnabled" class="grid grid-cols-2 gap-3 pl-6">
                          <div>
                            <label
                              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                              >When field key</label
                            >
                            <AutoComplete
                              v-model="editingShowIfFieldKey"
                              :suggestions="editingShowIfSuggestions"
                              placeholder="other_field_key"
                              class="w-full"
                              @complete="filterShowIfSuggestions"
                            />
                          </div>
                          <div>
                            <label
                              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                              >Equals value</label
                            >
                            <InputText
                              v-model="editingShowIfValue"
                              placeholder="true / false / text / number"
                              class="w-full"
                            />
                          </div>
                        </div>
                      </div>

                      <!-- Required (non-layout, non-checkbox) -->
                      <div
                        v-if="
                          editingField.type !== 'heading' &&
                          editingField.type !== 'divider' &&
                          editingField.type !== 'checkbox'
                        "
                        class="flex items-center gap-2 mb-3"
                      >
                        <Checkbox
                          :model-value="editingField.required ?? false"
                          :binary="true"
                          :input-id="`req-${si}-${fi}`"
                          @update:model-value="editingField.required = $event"
                        />
                        <label
                          :for="`req-${si}-${fi}`"
                          class="text-sm text-surface-700 cursor-pointer"
                          >Required</label
                        >
                      </div>

                      <!-- Footer -->
                      <div class="flex justify-end gap-2 pt-2 border-t border-surface-100">
                        <Button
                          label="Cancel"
                          severity="secondary"
                          size="small"
                          @click="expandedFieldKey = null"
                        />
                        <Button
                          label="Apply"
                          icon="pi pi-check"
                          size="small"
                          @click="applyFieldEdit"
                        />
                      </div>
                    </div>
                  </template>
                </VueDraggable>

                <!-- Add field toolbar -->
                <div class="mt-3 pt-2 border-t border-surface-100 flex flex-wrap gap-1">
                  <span class="text-xs text-surface-400 self-center mr-1">Add:</span>
                  <Button
                    v-for="ft in addFieldButtons"
                    :key="ft.type"
                    :label="ft.label"
                    :icon="ft.icon"
                    size="small"
                    text
                    severity="secondary"
                    class="!text-xs !py-1"
                    @click="addField(si, ft.type as FieldType)"
                  />
                </div>
              </template>
            </Card>
          </div>
        </VueDraggable>
      </div>
      <!-- end builder panel -->

      <!-- ── Live Preview panel ──────────────────────────────────────────── -->
      <div v-if="previewMode" class="sticky top-4">
        <Card>
          <template #title>
            <div class="flex items-center justify-between">
              <div class="flex items-center gap-2">
                <i class="pi pi-eye text-sm text-primary" />
                <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
                  >Form Preview</span
                >
                <span class="text-xs text-surface-400 font-normal ml-1 normal-case tracking-normal"
                  >live — interactions are not saved</span
                >
              </div>
              <Button
                label="Reset"
                icon="pi pi-refresh"
                text
                size="small"
                severity="secondary"
                @click="resetPreviewData"
              />
            </div>
          </template>
          <template #content>
            <div
              v-if="form.sections.length === 0"
              class="text-sm text-surface-400 py-4 text-center"
            >
              Add sections and fields to see a preview.
            </div>
            <div v-else class="max-h-[calc(100vh-160px)] overflow-y-auto pr-1">
              <!-- Tabs preview -->
              <template v-if="form.layout_mode === 'tabs'">
                <Tabs :value="0">
                  <TabList>
                    <Tab
                      v-for="(section, idx) in form.sections"
                      :key="section.key || idx"
                      :value="idx"
                    >
                      {{ section.label || `Section ${idx + 1}` }}
                    </Tab>
                  </TabList>
                  <TabPanels>
                    <TabPanel
                      v-for="(section, idx) in form.sections"
                      :key="section.key || idx"
                      :value="idx"
                      class="pt-4"
                    >
                      <DynamicCoverageSection
                        :section="section"
                        :section-data="previewData[section.key] ?? {}"
                        @update:section-data="previewData[section.key] = $event"
                      />
                    </TabPanel>
                  </TabPanels>
                </Tabs>
              </template>

              <!-- Pages preview: show page 1 with a note -->
              <template v-else-if="form.layout_mode === 'pages'">
                <div class="flex gap-1 mb-4 flex-wrap">
                  <span
                    v-for="(pg, idx) in previewPages"
                    :key="idx"
                    :class="[
                      'px-2.5 py-1 rounded-full text-xs font-semibold',
                      idx === 0 ? 'bg-primary text-white' : 'bg-surface-100 text-surface-400',
                    ]"
                    >{{ idx + 1 }}. {{ pg.label }}</span
                  >
                </div>
                <div class="flex flex-col gap-3">
                  <DynamicCoverageSection
                    v-for="section in previewPages[0]?.sections ?? []"
                    :key="section.key || section.label"
                    :section="section"
                    :section-data="previewData[section.key] ?? {}"
                    @update:section-data="previewData[section.key] = $event"
                  />
                </div>
                <p v-if="previewPages.length > 1" class="text-xs text-surface-400 mt-3 text-center">
                  Showing page 1 of {{ previewPages.length }} — full navigation in policy view
                </p>
              </template>

              <!-- Sections preview (default) -->
              <template v-else>
                <div class="flex flex-col gap-3">
                  <DynamicCoverageSection
                    v-for="section in form.sections"
                    :key="section.key || section.label"
                    :section="section"
                    :section-data="previewData[section.key] ?? {}"
                    @update:section-data="previewData[section.key] = $event"
                  />
                </div>
              </template>
            </div>
          </template>
        </Card>
      </div>
    </div>
    <!-- end split grid -->
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, watch, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import { VueDraggable } from "vue-draggable-plus";
import DynamicCoverageSection from "@/components/coverage/DynamicCoverageSection.vue";
import {
  getCoverageSchema,
  createCoverageSchema,
  updateCoverageSchema,
} from "@/services/coverageSchemaApi";
import type {
  CoverageSchemaRecord,
  CoverageSectionDef,
  CoverageFieldDef,
  FieldType,
  FieldWidth,
  LayoutMode,
} from "@/services/coverageSchemaApi";

const route = useRoute();
const router = useRouter();
const toast = useToast();

const isNew = computed(() => route.params.id === "new");
const saving = ref(false);
const previewMode = ref(false);

// ─── Form state ───────────────────────────────────────────────────────────────

const form = reactive<{
  name: string;
  slug: string;
  description: string;
  icon: string | null;
  layout_mode: LayoutMode;
  is_active: boolean;
  sort_order: number;
  sections: CoverageSectionDef[];
}>({
  name: "",
  slug: "",
  description: "",
  icon: null,
  layout_mode: "sections",
  is_active: true,
  sort_order: 0,
  sections: [],
});

// ─── Preview data (live interactive state, never persisted) ───────────────────

const previewData = reactive<Record<string, Record<string, unknown>>>({});

watch(
  () => form.sections.map((s) => s.key),
  (keys) => {
    for (const key of keys) {
      if (key && !previewData[key]) previewData[key] = {};
    }
  },
  { deep: true },
);

function resetPreviewData() {
  for (const key of Object.keys(previewData)) {
    delete previewData[key];
  }
}

// Preview page groups (mirrors the renderer logic)
const previewPages = computed(() => {
  const map = new Map<number, CoverageSectionDef[]>();
  for (const section of form.sections) {
    const p = section.page ?? 1;
    if (!map.has(p)) map.set(p, []);
    map.get(p)!.push(section);
  }
  return [...map.entries()]
    .sort(([a], [b]) => a - b)
    .map(([pageNum, sections]) => ({ label: `Page ${pageNum}`, sections }));
});

// ─── Inline field expansion + editing state ─────────────────────────────────

const expandedFieldKey = ref<string | null>(null);
const editingSectionIdx = ref(-1);
const editingFieldIdx = ref(-1);

const editingField = reactive<CoverageFieldDef>({ key: "", label: "", type: "text" });
const editingShowIfEnabled = ref(false);
const editingShowIfFieldKey = ref("");
const editingShowIfValue = ref("");
const editingOptionsText = ref("");
const editingShowIfSuggestions = ref<string[]>([]);

const editingSiblingKeys = computed<string[]>(() => {
  const si = editingSectionIdx.value;
  const fi = editingFieldIdx.value;
  if (si < 0) return [];
  return (form.sections[si]?.fields ?? [])
    .filter((_, i) => i !== fi)
    .map((f) => f.key)
    .filter((k): k is string => !!k);
});

function filterShowIfSuggestions(event: { query: string }) {
  editingShowIfSuggestions.value = editingSiblingKeys.value.filter((k) =>
    k.toLowerCase().includes(event.query.toLowerCase()),
  );
}

function openFieldEditor(si: number, fi: number) {
  const field = form.sections[si]?.fields[fi];
  if (!field) return;
  editingSectionIdx.value = si;
  editingFieldIdx.value = fi;
  editingField.key = field.key ?? "";
  editingField.label = field.label ?? "";
  editingField.type = field.type ?? "text";
  editingField.width = field.width ?? "full";
  editingField.required = field.required ?? false;
  editingField.placeholder = field.placeholder ?? "";
  editingShowIfEnabled.value = !!field.show_if;
  editingShowIfFieldKey.value = field.show_if?.field ?? "";
  editingShowIfValue.value = field.show_if?.value !== undefined ? String(field.show_if.value) : "";
  editingOptionsText.value = (field.options ?? []).join("\n");
}

function toggleFieldExpand(si: number, fi: number) {
  const key = `${si}-${fi}`;
  if (expandedFieldKey.value === key) {
    expandedFieldKey.value = null;
  } else {
    openFieldEditor(si, fi);
    expandedFieldKey.value = key;
  }
}

function editingAutoKey() {
  if (!editingField.key) editingField.key = toKey(editingField.label ?? "");
}

function applyFieldEdit() {
  const si = editingSectionIdx.value;
  const fi = editingFieldIdx.value;
  const field = form.sections[si]?.fields[fi];
  if (!field) return;
  const isLayout = editingField.type === "heading" || editingField.type === "divider";
  if (!isLayout && (!editingField.key?.trim() || !editingField.label?.trim())) {
    toast.add({
      severity: "warn",
      summary: "Validation",
      detail: "Label and Key are required",
      life: 3000,
    });
    return;
  }
  field.key = editingField.key;
  field.label = editingField.label;
  field.type = editingField.type;
  if (editingField.width) field.width = editingField.width;
  else delete field.width;
  if (editingField.required !== undefined) field.required = editingField.required;
  else delete field.required;
  const trimmedPlaceholder = editingField.placeholder?.trim();
  if (trimmedPlaceholder) field.placeholder = trimmedPlaceholder;
  else delete field.placeholder;
  const hasOptions = editingField.type === "select" || editingField.type === "radio";
  if (hasOptions) {
    field.options = editingOptionsText.value
      .split("\n")
      .map((s: string) => s.trim())
      .filter(Boolean);
  } else {
    delete field.options;
  }
  if (editingShowIfEnabled.value && editingShowIfFieldKey.value.trim()) {
    let val: unknown = editingShowIfValue.value;
    if (val === "true") val = true;
    else if (val === "false") val = false;
    else if (!isNaN(Number(val as string)) && (val as string) !== "") val = Number(val as string);
    field.show_if = { field: editingShowIfFieldKey.value.trim(), value: val };
  } else {
    delete field.show_if;
  }
  expandedFieldKey.value = null;
}

// ─── Add-field toolbar buttons ────────────────────────────────────────────────

const addFieldButtons = [
  { type: "text", label: "Text", icon: "pi pi-pencil" },
  { type: "number", label: "Number", icon: "pi pi-hashtag" },
  { type: "currency", label: "Currency", icon: "pi pi-dollar" },
  { type: "date", label: "Date", icon: "pi pi-calendar" },
  { type: "checkbox", label: "Checkbox", icon: "pi pi-check-square" },
  { type: "select", label: "Select", icon: "pi pi-list" },
  { type: "radio", label: "Radio", icon: "pi pi-circle" },
  { type: "textarea", label: "Textarea", icon: "pi pi-align-left" },
  { type: "heading", label: "Heading", icon: "pi pi-minus" },
  { type: "divider", label: "Divider", icon: "pi pi-minus" },
];

const fieldTypeOptions: Array<{ label: string; value: FieldType }> = [
  { label: "Text", value: "text" },
  { label: "Number", value: "number" },
  { label: "Currency ($)", value: "currency" },
  { label: "Date", value: "date" },
  { label: "Checkbox", value: "checkbox" },
  { label: "Select (dropdown)", value: "select" },
  { label: "Radio Buttons", value: "radio" },
  { label: "Textarea", value: "textarea" },
  { label: "— Heading (layout)", value: "heading" },
  { label: "— Divider (layout)", value: "divider" },
];

const layoutModeOptions: Array<{ label: string; value: LayoutMode }> = [
  { label: "Sections — stacked vertically (default)", value: "sections" },
  { label: "Tabs — each section is a tab panel", value: "tabs" },
  { label: "Pages — multi-step wizard with Prev/Next", value: "pages" },
];

const fieldWidthOptions: Array<{ label: string; value: FieldWidth }> = [
  { label: "Full (12/12)", value: "full" },
  { label: "Half (6/12)", value: "half" },
  { label: "Third (4/12)", value: "third" },
  { label: "Quarter (3/12)", value: "quarter" },
];

// ─── Static option lists ──────────────────────────────────────────────────────

const iconOptions = [
  { label: "Building", value: "pi-building" },
  { label: "Car", value: "pi-car" },
  { label: "Home", value: "pi-home" },
  { label: "Shield", value: "pi-shield" },
  { label: "Heart (Life)", value: "pi-heart" },
  { label: "Briefcase", value: "pi-briefcase" },
  { label: "Umbrella", value: "pi-umbrella" },
  { label: "Truck", value: "pi-truck" },
  { label: "Anchor", value: "pi-anchor" },
  { label: "Wrench", value: "pi-wrench" },
];

// ─── Field type helpers ───────────────────────────────────────────────────────

function fieldTypeLabel(type: FieldType): string {
  const map: Record<FieldType, string> = {
    text: "Text",
    number: "#",
    currency: "$",
    date: "Date",
    checkbox: "Check",
    select: "Select",
    textarea: "Area",
    radio: "Radio",
    heading: "Heading",
    divider: "Divider",
  };
  return map[type] ?? type;
}

function fieldTypeSeverity(type: FieldType): "secondary" | "info" | "success" | "warn" {
  if (type === "heading" || type === "divider") return "secondary";
  if (type === "checkbox" || type === "radio") return "info";
  if (type === "currency") return "success";
  return "secondary";
}

// ─── Load ─────────────────────────────────────────────────────────────────────

async function load() {
  if (isNew.value) return;
  try {
    const schema = await getCoverageSchema(Number(route.params.id));
    form.name = schema.name;
    form.slug = schema.slug;
    form.description = schema.description ?? "";
    form.icon = schema.icon;
    form.is_active = schema.is_active;
    form.sort_order = schema.sort_order;
    form.layout_mode = schema.layout_mode ?? "sections";
    form.sections = JSON.parse(JSON.stringify(schema.sections ?? []));
  } catch {
    toast.add({ severity: "error", summary: "Error", detail: "Failed to load schema", life: 4000 });
    router.push("/admin/coverage-schemas");
  }
}

onMounted(load);

// ─── Auto-slug/key helpers ────────────────────────────────────────────────────

function toKey(str: string): string {
  return str
    .toLowerCase()
    .replace(/\s+/g, "_")
    .replace(/[^a-z0-9_]/g, "");
}

let slugManuallyEdited = false;
function autoSlug() {
  if (!slugManuallyEdited || !form.slug) form.slug = toKey(form.name);
}

function autoSectionKey(section: CoverageSectionDef) {
  if (!section.key) section.key = toKey(section.label);
}

// ─── Section management ───────────────────────────────────────────────────────

function addSection() {
  form.sections.push({ key: "", label: "", collapsible: false, fields: [] });
}

function removeSection(si: number) {
  if (expandedFieldKey.value?.startsWith(`${si}-`)) expandedFieldKey.value = null;
  form.sections.splice(si, 1);
}

// ─── Field management ─────────────────────────────────────────────────────────

function addField(si: number, type: FieldType) {
  const isLayout = type === "heading" || type === "divider";
  const newField: CoverageFieldDef = {
    key: isLayout ? `${type}_${Date.now()}` : "",
    label: isLayout ? (type === "heading" ? "New Heading" : "") : "",
    type,
    width: "full",
    required: false,
  };
  form.sections[si].fields.push(newField);
  if (!isLayout) {
    const fi = form.sections[si].fields.length - 1;
    openFieldEditor(si, fi);
    expandedFieldKey.value = `${si}-${fi}`;
  }
}

function removeField(section: CoverageSectionDef, fi: number) {
  section.fields.splice(fi, 1);
  expandedFieldKey.value = null;
}

function duplicateField(si: number, fi: number) {
  const copy = JSON.parse(JSON.stringify(form.sections[si].fields[fi])) as CoverageFieldDef;
  copy.key = copy.key ? `${copy.key}_copy` : `copy_${Date.now()}`;
  form.sections[si].fields.splice(fi + 1, 0, copy);
}

// ─── Save ─────────────────────────────────────────────────────────────────────

async function save() {
  if (!form.name.trim() || !form.slug.trim()) {
    toast.add({
      severity: "warn",
      summary: "Validation",
      detail: "Name and Slug are required",
      life: 3000,
    });
    return;
  }
  saving.value = true;
  try {
    const payload: Partial<CoverageSchemaRecord> = {
      name: form.name.trim(),
      slug: form.slug.trim(),
      description: form.description || null,
      icon: form.icon,
      is_active: form.is_active,
      sort_order: form.sort_order,
      layout_mode: form.layout_mode,
      sections: form.sections,
    };
    if (isNew.value) {
      const created = await createCoverageSchema(payload);
      toast.add({
        severity: "success",
        summary: "Created",
        detail: `"${created.name}" saved`,
        life: 3000,
      });
      router.replace(`/admin/coverage-schemas/${created.id}`);
    } else {
      await updateCoverageSchema(Number(route.params.id), payload);
      toast.add({ severity: "success", summary: "Saved", detail: "Schema updated", life: 3000 });
    }
  } catch (err: unknown) {
    const msg =
      (err as { response?: { data?: { error?: string } } })?.response?.data?.error ??
      "Failed to save schema";
    toast.add({ severity: "error", summary: "Error", detail: msg, life: 5000 });
  } finally {
    saving.value = false;
  }
}
</script>
