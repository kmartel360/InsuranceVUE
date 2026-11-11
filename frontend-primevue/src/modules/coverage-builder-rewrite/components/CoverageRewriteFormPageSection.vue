<script setup lang="ts">
import { nextTick, ref, watch } from "vue";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import Select from "primevue/select";
import Tag from "primevue/tag";
import CoverageRewriteFormRuleEditor from "./CoverageRewriteFormRuleEditor.vue";
import type { FormRow } from "../services/formDefinition";
import type { FormVisibilityRule } from "../services/formsApi";
import { MAX_KEY_LENGTH } from "../services/pageDefinition";
import type { PageSummary } from "../services/pagesApi";

/**
 * One ordered list of a form's pages. It shows the rows it is given and reports what staff ask
 * for; the editor owns the draft. Control ids (`placement-<id>-up|down|remove`) are shared with
 * the editor, which moves focus after a row is removed or reordered.
 */
defineProps<{
  headingId: string;
  heading: string;
  help: string;
  pickerId: string;
  label: string;
  placeholder: string;
  options: PageSummary[];
  pickerEmpty: string;
  /** Names the unpublished pages the picker leaves out; empty when there are none. */
  hint: string;
  rows: FormRow[];
  allowRules: boolean;
  emptyRows: string;
  atLimit: boolean;
  limitMessage: string;
  listLabel: string;
}>();
const emit = defineEmits<{
  add: [pageId: number];
  "set-key": [id: string, key: string];
  "set-scope": [id: string, scope: "policy" | "location"];
  shift: [id: string, delta: -1 | 1];
  "update-pin": [id: string];
  "set-rule": [id: string, rule: FormVisibilityRule | null];
  "request-rule-sources": [id: string];
  "retry-rule-sources": [id: string];
  remove: [id: string];
  retry: [id: string];
}>();

// The picker shows its placeholder again after each choice so several pages can be added.
const picker = ref<number | null>(null);
const openRules = ref(new Set<string>());
function toggleRule(id: string) {
  const next = new Set(openRules.value);
  if (next.has(id)) next.delete(id);
  else {
    next.add(id);
    emit("request-rule-sources", id);
  }
  openRules.value = next;
}
watch(picker, async (id) => {
  if (id === null) return;
  emit("add", id);
  await nextTick();
  picker.value = null;
});
</script>
<template>
  <section class="builder-pane" :aria-labelledby="headingId">
    <h3 :id="headingId" class="text-sm font-semibold text-surface-900 m-0">{{ heading }}</h3>
    <p class="text-sm text-surface-500 m-0 mt-0.5 mb-3">{{ help }}</p>
    <label :for="pickerId" class="builder-label">{{ label }}</label>
    <Select
      v-model="picker"
      :input-id="pickerId"
      :options="options"
      option-label="name"
      option-value="id"
      filter
      :placeholder="placeholder"
      filter-placeholder="Search pages"
      :empty-message="pickerEmpty"
      empty-filter-message="No matching published page."
      :disabled="atLimit"
      class="w-full"
    >
      <template #option="{ option }">
        <span class="flex items-baseline justify-between gap-3 w-full">
          <span class="text-sm text-surface-900">{{ option.name }}</span>
          <span class="text-xs text-surface-500">v{{ option.published_version }}</span>
        </span>
      </template>
    </Select>
    <p v-if="atLimit" class="text-xs text-surface-500 m-0 mt-1">{{ limitMessage }}</p>
    <p v-else-if="hint" class="text-xs text-surface-500 m-0 mt-1">
      {{ hint }}
      <RouterLink
        :to="{ name: 'coverage-builder-rewrite-pages' }"
        class="text-primary hover:underline"
        >Open pages</RouterLink
      >
    </p>
    <p v-if="!rows.length" class="text-sm text-surface-500 mt-4 mb-0">{{ emptyRows }}</p>
    <ol v-else class="placements" :aria-label="listLabel">
      <li v-for="(row, index) in rows" :key="row.id" class="placement">
        <div class="flex flex-col shrink-0">
          <Button
            :id="`placement-${row.id}-up`"
            icon="pi pi-arrow-up"
            text
            rounded
            size="small"
            severity="secondary"
            :aria-label="`Move ${row.name} up`"
            :disabled="index === 0"
            @click="emit('shift', row.id, -1)"
          />
          <Button
            :id="`placement-${row.id}-down`"
            icon="pi pi-arrow-down"
            text
            rounded
            size="small"
            severity="secondary"
            :aria-label="`Move ${row.name} down`"
            :disabled="index === rows.length - 1"
            @click="emit('shift', row.id, 1)"
          />
        </div>
        <div class="min-w-0 flex-1">
          <div class="flex flex-wrap items-center gap-2">
            <span class="min-w-0 break-words text-sm font-semibold text-surface-900">{{
              row.name
            }}</span>
            <Tag severity="secondary" :value="`v${row.version}`" />
          </div>
          <p v-if="row.components" class="text-xs text-surface-500 m-0 mt-0.5 break-words">
            {{ row.components }}
          </p>
          <p v-else-if="row.loading" class="text-xs text-surface-500 m-0 mt-0.5">
            Loading components…
          </p>
          <label :for="`placement-key-${row.id}`" class="builder-label mt-2">Key</label>
          <InputText
            :id="`placement-key-${row.id}`"
            :model-value="row.key"
            class="w-full"
            :maxlength="MAX_KEY_LENGTH"
            autocomplete="off"
            spellcheck="false"
            :disabled="row.frozen"
            :invalid="!!row.error"
            :aria-describedby="row.error ? `placement-error-${row.id}` : undefined"
            @update:model-value="emit('set-key', row.id, $event ?? '')"
          />
          <label :for="`placement-scope-${row.id}`" class="builder-label mt-2">Answer scope</label>
          <Select
            :input-id="`placement-scope-${row.id}`"
            :model-value="row.scope"
            :options="[
              { label: 'Policy-wide', value: 'policy' },
              { label: 'Per location', value: 'location' },
            ]"
            option-label="label"
            option-value="value"
            class="w-full"
            :disabled="row.frozen"
            @update:model-value="emit('set-scope', row.id, $event)"
          />
          <p v-if="row.frozen" class="text-xs text-surface-500 m-0 mt-1">
            Locked because a published version uses this key.
          </p>
          <p
            v-if="row.error"
            :id="`placement-error-${row.id}`"
            class="text-xs text-red-600 dark:text-red-400 m-0 mt-1"
            role="alert"
          >
            {{ row.error }}
          </p>
          <p
            v-if="row.loadError"
            class="text-xs text-red-600 dark:text-red-400 m-0 mt-1"
            role="alert"
          >
            This page version could not be loaded: {{ row.loadError }}
            <Button label="Retry" text size="small" @click="emit('retry', row.id)" />
          </p>
          <p
            v-if="row.warning"
            class="text-xs text-amber-700 dark:text-amber-400 m-0 mt-1 break-words"
          >
            <i class="pi pi-exclamation-triangle" aria-hidden="true" /> {{ row.warning }}
          </p>
          <div v-if="allowRules" class="mt-2">
            <Button
              :label="
                openRules.has(row.id)
                  ? 'Hide visibility settings'
                  : row.showWhen
                    ? 'Edit visibility rule'
                    : 'Add visibility rule'
              "
              :aria-expanded="openRules.has(row.id)"
              :aria-controls="`page-rule-editor-${row.id}`"
              icon="pi pi-filter"
              text
              size="small"
              @click="toggleRule(row.id)"
            />
            <CoverageRewriteFormRuleEditor
              v-if="openRules.has(row.id)"
              :id="row.id"
              :show-when="row.showWhen"
              :sources="row.ruleSources"
              :loading="row.ruleSourcesLoading"
              :source-error="row.ruleSourcesError"
              :previous-page-count="row.previousPageCount"
              @change="emit('set-rule', row.id, $event)"
              @retry="emit('retry-rule-sources', row.id)"
            />
          </div>
          <p
            v-if="row.newer"
            class="flex flex-wrap items-center gap-x-2 text-sm text-surface-700 m-0 mt-2"
          >
            <span
              ><i class="pi pi-info-circle text-xs text-surface-500" aria-hidden="true" /> Version
              {{ row.newer }} is available.</span
            >
            <Button
              :label="`Update to v${row.newer}`"
              text
              size="small"
              @click="emit('update-pin', row.id)"
            />
          </p>
        </div>
        <Button
          :id="`placement-${row.id}-remove`"
          icon="pi pi-trash"
          text
          rounded
          size="small"
          severity="secondary"
          :aria-label="`Remove ${row.name}`"
          @click="emit('remove', row.id)"
        />
      </li>
    </ol>
  </section>
</template>
<style scoped>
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
.placements {
  list-style: none;
  margin: 1rem 0 0;
  padding: 0;
}
.placement {
  display: flex;
  align-items: flex-start;
  gap: 0.5rem;
  padding: 0.75rem 0;
}
.placement + .placement {
  border-top: 1px solid var(--p-content-border-color);
}
</style>
