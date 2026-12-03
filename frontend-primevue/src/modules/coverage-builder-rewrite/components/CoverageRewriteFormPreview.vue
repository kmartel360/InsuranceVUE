<script setup lang="ts">
import { computed, nextTick, ref, useId, watch } from "vue";
import Button from "primevue/button";
import Message from "primevue/message";
import Select from "primevue/select";
import Tab from "primevue/tab";
import TabList from "primevue/tablist";
import TabPanel from "primevue/tabpanel";
import TabPanels from "primevue/tabpanels";
import Tabs from "primevue/tabs";
import type { SourceContext } from "../services/coverageBuilderApi";
import type { PreviewPage } from "../services/formDefinition";
import type { PageAnswers, PreviewBlock } from "../services/pageDefinition";
import { evaluateFormPageVisibility } from "../services/formRules";
import CoverageRewritePagePreview from "./CoverageRewritePagePreview.vue";

/**
 * Previews a form one page at a time. Regular pages are always listed; specialty pages are
 * added from a list, as staff will add them on a policy. One preview frame is reused for every
 * page, and each page keeps its own test answers.
 */
const props = withDefaults(
  defineProps<{
    pages: PreviewPage[];
    specialty: PreviewPage[];
    modelValue: Record<string, PageAnswers>;
    lockedAnswers?: Record<string, PageAnswers>;
    specialtyPageIds?: string[];
    context?: SourceContext | null;
    readonly?: boolean;
    mode?: "preview" | "policy";
  }>(),
  {
    context: null,
    lockedAnswers: () => ({}),
    specialtyPageIds: () => [],
    readonly: false,
    mode: "preview",
  },
);
const specialtySelectId = `form-preview-add-specialty-${useId()}`;
const emit = defineEmits<{
  "update:modelValue": [Record<string, PageAnswers>];
  "update:specialtyPageIds": [string[]];
  /** The page now shown, so the editor can load its components. */
  activate: [id: string];
  retry: [id: string];
}>();

// Stable values keep the preview from being sent a fresh message when nothing changed.
const noBlocks: PreviewBlock[] = [];
const noAnswers: PageAnswers = {};

const active = ref("");
const added = ref<string[]>([]);
const picker = ref<string | null>(null);
const pageVisibility = computed(() =>
  evaluateFormPageVisibility(
    props.pages,
    props.modelValue,
    props.context,
    props.lockedAnswers,
  ),
);
watch(
  () => props.specialtyPageIds,
  (ids) => {
    added.value = [...ids];
  },
  { immediate: true },
);
const visibilityErrors = computed(() => Object.entries(pageVisibility.value.errors));
const checkingVisibility = computed(() =>
  Object.values(pageVisibility.value.states).includes("pending"),
);
const tabs = computed(() => [
  ...props.pages
    .filter((page) => pageVisibility.value.states[page.id] === "visible")
    .map((page) => ({ ...page, specialty: false })),
  ...props.specialty
    .filter((page) => added.value.includes(page.id))
    .map((page) => ({ ...page, specialty: true })),
]);
const current = computed(() => tabs.value.find((tab) => tab.id === active.value) ?? tabs.value[0]);
const addable = computed(() => props.specialty.filter((page) => !added.value.includes(page.id)));
const label = (tab: { name: string; specialty: boolean }) =>
  tab.specialty ? `${tab.name} · specialty` : tab.name;

watch(
  () => current.value?.id,
  (id) => {
    if (!id) return;
    // Pin the page being shown, so reordering the form does not move the preview to another page.
    active.value = id;
    emit("activate", id);
  },
  { immediate: true },
);
// The picker shows its placeholder again after each choice so several pages can be added.
watch(picker, async (id) => {
  if (props.readonly || id === null) return;
  added.value = [...added.value, id];
  emit("update:specialtyPageIds", added.value);
  active.value = id;
  await nextTick();
  picker.value = null;
});

const without = (id: string) =>
  Object.fromEntries(Object.entries(props.modelValue).filter(([key]) => key !== id));
async function removeCurrent() {
  if (props.readonly) return;
  const tab = current.value;
  if (!tab?.specialty) return;
  const index = tabs.value.findIndex((item) => item.id === tab.id);
  added.value = added.value.filter((id) => id !== tab.id);
  emit("update:specialtyPageIds", added.value);
  emit("update:modelValue", without(tab.id));
  active.value = tabs.value[index - 1]?.id ?? "";
  await nextTick();
  document.getElementById(specialtySelectId)?.focus();
}
function setAnswers(id: string, value: PageAnswers) {
  if (props.readonly) return;
  const plain = JSON.parse(JSON.stringify({ ...props.modelValue, [id]: value })) as Record<
    string,
    PageAnswers
  >;
  emit("update:modelValue", plain);
}
</script>
<template>
  <div>
    <div v-if="specialty.length && !readonly" class="flex flex-wrap items-end gap-2 mb-3">
      <div class="min-w-0 flex-1 specialty-picker">
        <label :for="specialtySelectId" class="builder-label">{{
          mode === "policy" ? "Add specialty page" : "Add specialty page to preview"
        }}</label>
        <Select
          v-model="picker"
          :input-id="specialtySelectId"
          :options="addable"
          option-label="name"
          option-value="id"
          placeholder="Choose a specialty page"
          :empty-message="
            mode === 'policy'
              ? 'Every offered specialty page has been added.'
              : 'Every offered specialty page is in the preview.'
          "
          class="w-full"
        />
      </div>
      <Button
        v-if="current?.specialty"
        :label="mode === 'policy' ? 'Remove page' : 'Remove from preview'"
        icon="pi pi-times"
        severity="secondary"
        size="small"
        @click="removeCurrent"
      />
    </div>
    <Message v-if="visibilityErrors.length" severity="error" :closable="false" class="mb-3">
      <p v-for="[id, message] in visibilityErrors" :key="id" class="m-0">
        {{ props.pages.find((page) => page.id === id)?.name ?? "Page" }}: {{ message }}
        <Button label="Retry" text size="small" @click="emit('retry', id)" />
      </p>
    </Message>
    <p v-if="!current && !props.pages.length" class="text-sm text-surface-500 m-0">
      Add a regular page to preview the form.
    </p>
    <p
      v-else-if="!current && checkingVisibility"
      role="status"
      class="text-sm text-surface-500 m-0"
    >
      Checking page visibility…
    </p>
    <p v-else-if="!current" class="text-sm text-surface-500 m-0">
      No regular page is currently visible. Change an earlier answer to continue.
    </p>
    <Tabs v-else :value="current.id" scrollable @update:value="active = String($event)">
      <TabList>
        <Tab v-for="tab in tabs" :key="tab.id" :value="tab.id" :title="label(tab)"
          ><span class="inline-block max-w-[16rem] truncate align-bottom">{{ tab.name }}</span
          ><span v-if="tab.specialty"> · specialty</span></Tab
        >
      </TabList>
      <TabPanels>
        <TabPanel :value="current.id" class="pt-4">
          <Message v-if="current.error" severity="error" :closable="false">
            This page version could not be loaded: {{ current.error }}
            <Button label="Retry" text size="small" @click="emit('retry', current.id)" />
          </Message>
          <p v-else-if="!current.blocks" role="status" class="text-sm text-surface-500 m-0">
            Loading page…
          </p>
          <CoverageRewritePagePreview
            v-show="!!current.blocks"
            :blocks="current.blocks ?? noBlocks"
            :model-value="modelValue[current.id] ?? noAnswers"
            :locked-answers="lockedAnswers[current.id] ?? noAnswers"
            :context="context"
            :readonly="readonly"
            :scope="current.id"
            :note="
              mode === 'policy'
                ? ''
                : 'Test answers stay in this editor only. They are never saved with the form.'
            "
            failure-action="reload this form"
            @update:model-value="setAnswers(current.id, $event)"
          />
        </TabPanel>
      </TabPanels>
    </Tabs>
  </div>
</template>
<style scoped>
.builder-label {
  display: block;
  font-size: 0.75rem;
  font-weight: 600;
  color: var(--p-text-muted-color);
  text-transform: uppercase;
  letter-spacing: 0.05em;
  margin-bottom: 0.25rem;
}
.specialty-picker {
  max-width: 22rem;
}
</style>
