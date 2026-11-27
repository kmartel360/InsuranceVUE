<script setup lang="ts">
import {
  computed,
  nextTick,
  onActivated,
  onDeactivated,
  onMounted,
  onUnmounted,
  reactive,
  ref,
  shallowReactive,
  watch,
} from "vue";
import { onBeforeRouteLeave, useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import { useConfirm } from "primevue/useconfirm";
import Button from "primevue/button";
import Dialog from "primevue/dialog";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import Select from "primevue/select";
import Skeleton from "primevue/skeleton";
import Tag from "primevue/tag";
import CoverageRewritePagePreview from "../components/CoverageRewritePagePreview.vue";
import CoverageRewriteRenderer from "../components/CoverageRewriteRenderer.vue";
import CoverageRewriteTestAccount from "../components/CoverageRewriteTestAccount.vue";
import {
  builderError,
  coverageBuilderApi,
  type ComponentSummary,
  type CoverageDefinition,
  type SourceContext,
} from "../services/coverageBuilderApi";
import { fieldsOf, move } from "../services/definition";
import {
  MAX_KEY_LENGTH,
  MAX_PLACEMENTS,
  blankPage,
  pageKinds,
  placementErrors,
  pinKey,
  suggestKey,
  withoutBlockMemberChoices,
  kindLabel,
  type PageAnswers,
  type PreviewBlock,
} from "../services/pageDefinition";
import {
  pageFailure,
  pagesApi,
  type PageDraft,
  type PagePlacement,
  type PublishedPage,
  type PublishedPlacement,
  type RewritePage,
} from "../services/pagesApi";

interface Pin {
  name: string;
  definition: CoverageDefinition;
}

const route = useRoute();
const router = useRouter();
const toast = useToast();
const confirm = useConfirm();
const draft = ref<PageDraft>(blankPage());
const record = ref<RewritePage | null>(null);
const loading = ref(false);
const busy = ref(false);
const error = ref("");
const failures = ref<Record<string, string>>({});
const status = ref("");
const baseline = ref(JSON.stringify(draft.value));
const dirty = computed(() => baseline.value !== JSON.stringify(draft.value));
const placements = computed(() => draft.value.definition.components);
const publishedPlacements = ref<PublishedPlacement[]>([]);
const frozenIds = computed(() => new Set(publishedPlacements.value.map((item) => item.id)));
const reservedKeys = computed(() => publishedPlacements.value.map((item) => item.key));
const kindLocked = computed(() => !!record.value?.published_version);
const kindHelp = computed(
  () =>
    `${pageKinds.find((item) => item.value === draft.value.kind)?.help ?? ""} Fixed once published.`,
);

const library = ref<ComponentSummary[]>([]);
const libraryError = ref("");
const latest = reactive<Record<number, number>>({});
const picker = ref<number | null>(null);
const placedIds = computed(() => new Set(placements.value.map((item) => item.component_id)));
const publishedLibrary = computed(() => library.value.filter((item) => item.published_version > 0));
const addable = computed(() =>
  publishedLibrary.value.filter((item) => !placedIds.value.has(item.id)),
);
const unpublishedCount = computed(() => library.value.length - publishedLibrary.value.length);
const atLimit = computed(() => placements.value.length >= MAX_PLACEMENTS);
const pickerEmpty = computed(() =>
  publishedLibrary.value.length
    ? "Every published component is already on this page."
    : "No published components yet.",
);

// Pinned versions are immutable, so each one is fetched once and then reused.
const pins = shallowReactive<Record<string, Pin>>({});
const pinErrors = reactive<Record<string, string>>({});
const pinFor = (placement: PagePlacement) =>
  pins[pinKey(placement.component_id, placement.version)];
const pinErrorFor = (placement: PagePlacement) =>
  pinErrors[pinKey(placement.component_id, placement.version)];
const nameOf = (placement: PagePlacement) =>
  pinFor(placement)?.name ??
  library.value.find((item) => item.id === placement.component_id)?.name ??
  `Component ${placement.component_id}`;
const newerVersion = (placement: PagePlacement) => {
  const version = latest[placement.component_id];
  return version !== undefined && version > placement.version ? version : 0;
};

const keyErrors = computed(() => placementErrors(draft.value.definition));
const rowError = (id: string) => keyErrors.value[id] ?? failures.value[id] ?? "";
const canSave = computed(
  () => !loading.value && !!draft.value.name.trim() && !Object.keys(keyErrors.value).length,
);

const answers = ref<PageAnswers>({});
const testContext = ref<SourceContext | null>(null);
const blocks = computed<PreviewBlock[]>(() =>
  placements.value.flatMap((placement) => {
    const pin = pinFor(placement);
    return pin
      ? [{ id: placement.id, key: placement.key, title: pin.name, definition: pin.definition }]
      : [];
  }),
);
const usesAccountData = computed(() =>
  blocks.value.some((block) =>
    fieldsOf(block.definition).some((field) => field.type === "member" || !!field.source),
  ),
);
watch(testContext, () => {
  answers.value = withoutBlockMemberChoices(blocks.value, answers.value);
});
watch(usesAccountData, (uses) => {
  if (!uses) testContext.value = null;
});

const historyVisible = ref(false);
const historyVersion = ref<PublishedPage | null>(null);
const historyLoading = ref(false);
const historyError = ref("");
const historyKey = (placementId: string) =>
  historyVersion.value?.definition.components.find((item) => item.id === placementId)?.key ?? "";

const json = (): PageDraft => JSON.parse(JSON.stringify(draft.value));

async function loadPin(componentId: number, version: number) {
  const key = pinKey(componentId, version);
  if (pins[key]) return;
  try {
    const published = await coverageBuilderApi.published(componentId, version);
    pins[key] = { name: published.name, definition: published.definition };
    delete pinErrors[key];
  } catch (cause) {
    pinErrors[key] = builderError(cause);
  }
}
async function refreshLibrary() {
  try {
    library.value = await coverageBuilderApi.list();
    libraryError.value = "";
    for (const item of library.value) latest[item.id] = item.published_version;
  } catch (cause) {
    libraryError.value = builderError(cause);
  }
}
function adopt(page: RewritePage) {
  record.value = page;
  draft.value = {
    name: page.name,
    description: page.description,
    kind: page.kind,
    definition: page.definition,
  };
  baseline.value = JSON.stringify(draft.value);
  publishedPlacements.value = page.published_placements ?? [];
  failures.value = {};
  const present = new Set(page.definition.components.map((item) => item.id));
  answers.value = Object.fromEntries(
    Object.entries(answers.value).filter(([id]) => present.has(id)),
  );
  for (const item of page.components) {
    pins[pinKey(item.component_id, item.version)] = {
      name: item.name,
      definition: item.definition,
    };
    latest[item.component_id] = Math.max(latest[item.component_id] ?? 0, item.latest_version);
  }
  for (const placement of page.definition.components)
    void loadPin(placement.component_id, placement.version);
}
function fail(cause: unknown) {
  const result = pageFailure(
    cause,
    placements.value.map((item) => item.id),
  );
  error.value = result.message;
  failures.value = result.placements;
}
async function load() {
  const id = route.params.id;
  if (id === "new") return;
  loading.value = true;
  error.value = "";
  try {
    adopt(await pagesApi.get(Number(id)));
  } catch (cause) {
    error.value = builderError(cause);
  } finally {
    loading.value = false;
  }
}
async function save() {
  busy.value = true;
  error.value = "";
  failures.value = {};
  try {
    const page = record.value
      ? await pagesApi.save(record.value.id, record.value.version, json())
      : await pagesApi.create(json());
    adopt(page);
    toast.add({ severity: "success", summary: "Draft saved", life: 3000 });
    if (route.params.id === "new")
      await router.replace({
        name: "coverage-builder-rewrite-page-editor",
        params: { id: page.id },
      });
  } catch (cause) {
    fail(cause);
  } finally {
    busy.value = false;
  }
}
function publish() {
  confirm.require({
    header: "Publish this page?",
    message:
      "Creates an immutable version of the saved draft. Each component stays pinned to the version shown. This does not attach the page to any form or policy.",
    acceptLabel: "Publish",
    rejectLabel: "Cancel",
    accept: async () => {
      if (!record.value || dirty.value) return;
      busy.value = true;
      error.value = "";
      failures.value = {};
      try {
        const page = await pagesApi.publish(record.value.id, record.value.version);
        adopt(page);
        toast.add({
          severity: "success",
          summary: `Version ${page.published_version} published`,
          life: 3000,
        });
      } catch (cause) {
        fail(cause);
      } finally {
        busy.value = false;
      }
    },
  });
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

function add(componentId: number) {
  const summary = library.value.find((item) => item.id === componentId);
  if (!summary?.published_version || atLimit.value || placedIds.value.has(summary.id)) return;
  const placement: PagePlacement = {
    id: crypto.randomUUID(),
    key: suggestKey(summary.name, [
      ...placements.value.map((item) => item.key),
      ...reservedKeys.value,
    ]),
    component_id: summary.id,
    version: summary.published_version,
  };
  placements.value.push(placement);
  status.value = `Added ${summary.name}.`;
  void loadPin(placement.component_id, placement.version);
}
// The picker shows its placeholder again after each choice so several components can be added.
watch(picker, async (id) => {
  if (id === null) return;
  add(id);
  await nextTick();
  picker.value = null;
});
async function remove(placement: PagePlacement) {
  const name = nameOf(placement);
  const index = placements.value.findIndex((item) => item.id === placement.id);
  if (index < 0) return;
  placements.value.splice(index, 1);
  delete failures.value[placement.id];
  delete answers.value[placement.id];
  status.value = `Removed ${name}.`;
  await nextTick();
  // The removed row takes its focused button with it; keep the keyboard in the list.
  const neighbour = placements.value[index] ?? placements.value[index - 1];
  document
    .getElementById(neighbour ? `placement-${neighbour.id}-remove` : "page-add-component")
    ?.focus();
}
async function shift(placement: PagePlacement, delta: -1 | 1) {
  const index = placements.value.findIndex((item) => item.id === placement.id);
  const next = index + delta;
  if (index < 0 || next < 0 || next >= placements.value.length) return;
  move(placements.value, index, delta);
  status.value = `${nameOf(placement)} moved to position ${next + 1} of ${placements.value.length}.`;
  await nextTick();
  // Moving re-inserts the row, which drops focus; keep the keyboard on the same control.
  const direction =
    delta < 0 ? (next > 0 ? "up" : "down") : next < placements.value.length - 1 ? "down" : "up";
  document.getElementById(`placement-${placement.id}-${direction}`)?.focus();
}
async function update(placement: PagePlacement) {
  const version = newerVersion(placement);
  if (!version) return;
  const name = nameOf(placement);
  placement.version = version;
  delete failures.value[placement.id];
  answers.value = { ...answers.value, [placement.id]: {} };
  status.value = `${name} updated to version ${version}.`;
  await loadPin(placement.component_id, version);
}

async function openVersion(number: number) {
  if (!record.value) return;
  historyLoading.value = true;
  historyError.value = "";
  historyVersion.value = null;
  try {
    historyVersion.value = await pagesApi.published(record.value.id, number);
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
  void refreshLibrary();
  window.addEventListener("beforeunload", beforeUnload);
});
let activated = false;
onActivated(() => {
  window.addEventListener("beforeunload", beforeUnload);
  // `/pages/new` stays cached after a page is created, so it must start blank again.
  if (route.params.id === "new" && record.value) {
    record.value = null;
    draft.value = blankPage();
    baseline.value = JSON.stringify(draft.value);
    publishedPlacements.value = [];
    failures.value = {};
    error.value = "";
    status.value = "";
    answers.value = {};
    testContext.value = null;
  }
  if (activated) void refreshLibrary();
  activated = true;
});
onDeactivated(() => window.removeEventListener("beforeunload", beforeUnload));
onUnmounted(() => window.removeEventListener("beforeunload", beforeUnload));
</script>
<template>
  <div class="space-y-4 coverage-builder-page">
    <header class="flex flex-wrap justify-between items-start gap-3">
      <div>
        <RouterLink
          :to="{ name: 'coverage-builder-rewrite-pages' }"
          class="text-xs font-medium text-primary hover:underline"
          >Coverage Builder Rewrite pages</RouterLink
        >
        <h2 class="text-xl font-semibold tracking-tight text-surface-900 m-0">
          {{ record?.name || "New page" }}
        </h2>
        <p class="text-xs text-surface-500 m-0 mt-0.5">
          Draft workspace · not connected to forms or policies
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
          :loading="busy"
          :disabled="busy || !canSave"
          @click="save"
        />
        <Button
          label="Publish"
          icon="pi pi-check"
          severity="success"
          size="small"
          :disabled="
            loading || busy || dirty || !record?.has_unpublished_changes || !placements.length
          "
          @click="publish"
        />
      </div>
    </header>
    <Message v-if="error" severity="error" :closable="false">{{ error }}</Message>
    <p class="sr-only" role="status">{{ status }}</p>
    <Skeleton v-if="loading" height="28rem" border-radius="2px" />
    <template v-else-if="route.params.id === 'new' || record">
      <fieldset :disabled="busy" :inert="busy" class="border-0 p-0 m-0 min-w-0">
        <div class="im-panel p-4 mb-4">
          <div class="grid grid-cols-1 md:grid-cols-3 gap-3">
            <div>
              <label for="page-name" class="builder-label">Page name</label
              ><InputText
                id="page-name"
                v-model="draft.name"
                size="small"
                class="w-full"
                maxlength="200"
              />
            </div>
            <div>
              <label for="page-description" class="builder-label">Description</label
              ><InputText
                id="page-description"
                v-model="draft.description"
                size="small"
                class="w-full"
                maxlength="2000"
              />
            </div>
            <div>
              <label for="page-kind" class="builder-label">Page type</label
              ><Select
                v-model="draft.kind"
                input-id="page-kind"
                :options="pageKinds"
                option-label="label"
                option-value="value"
                :disabled="kindLocked"
                size="small"
                class="w-full"
                aria-describedby="page-kind-help"
              />
              <p id="page-kind-help" class="text-xs text-surface-500 m-0 mt-1">{{ kindHelp }}</p>
            </div>
          </div>
        </div>
        <div class="page-workspace">
          <section class="builder-pane" aria-labelledby="page-components-heading">
            <h3 id="page-components-heading" class="text-sm font-semibold text-surface-900 m-0">
              Components on this page
            </h3>
            <p class="text-sm text-surface-500 m-0 mt-0.5 mb-3">
              Shown top to bottom in this order. A component's key names its answers on this page.
            </p>
            <label for="page-add-component" class="builder-label">Add component</label>
            <Select
              v-model="picker"
              input-id="page-add-component"
              :options="addable"
              option-label="name"
              option-value="id"
              filter
              size="small"
              placeholder="Choose a published component"
              filter-placeholder="Search components"
              :empty-message="pickerEmpty"
              :empty-filter-message="'No matching published component.'"
              :disabled="atLimit"
              class="w-full"
            >
              <template #option="{ option }">
                <span class="flex items-baseline justify-between gap-3 w-full">
                  <span class="text-sm text-surface-900">{{ option.name }}</span>
                  <span class="text-xs text-surface-500 tabular-nums"
                    >v{{ option.published_version }}</span
                  >
                </span>
              </template>
            </Select>
            <p v-if="atLimit" class="text-xs text-surface-500 m-0 mt-1">
              A page holds up to {{ MAX_PLACEMENTS }} components.
            </p>
            <p v-else-if="unpublishedCount" class="text-xs text-surface-500 m-0 mt-1">
              {{ unpublishedCount }} unpublished
              {{ unpublishedCount === 1 ? "component isn't" : "components aren't" }} listed.
              <RouterLink
                :to="{ name: 'coverage-builder-rewrite' }"
                class="text-primary hover:underline"
                >Open components</RouterLink
              >
            </p>
            <Message v-if="libraryError" severity="warn" size="small" :closable="false" class="mt-2"
              >{{ libraryError }} <Button label="Retry" text size="small" @click="refreshLibrary"
            /></Message>
            <p v-if="!placements.length" class="text-sm text-surface-500 mt-4 mb-0">
              No components yet. Pick a published component above to start the page.
            </p>
            <ol v-else class="placements" aria-label="Components in page order">
              <li v-for="(placement, index) in placements" :key="placement.id" class="placement">
                <div class="flex flex-col shrink-0">
                  <Button
                    :id="`placement-${placement.id}-up`"
                    icon="pi pi-arrow-up"
                    text
                    size="small"
                    severity="secondary"
                    :aria-label="`Move ${nameOf(placement)} up`"
                    :disabled="index === 0"
                    @click="shift(placement, -1)"
                  />
                  <Button
                    :id="`placement-${placement.id}-down`"
                    icon="pi pi-arrow-down"
                    text
                    size="small"
                    severity="secondary"
                    :aria-label="`Move ${nameOf(placement)} down`"
                    :disabled="index === placements.length - 1"
                    @click="shift(placement, 1)"
                  />
                </div>
                <div class="min-w-0 flex-1">
                  <div class="flex flex-wrap items-center gap-2">
                    <span class="text-sm font-semibold text-surface-900">{{
                      nameOf(placement)
                    }}</span>
                    <Tag severity="secondary" :value="`v${placement.version}`" />
                  </div>
                  <label :for="`placement-key-${placement.id}`" class="builder-label mt-2"
                    >Key</label
                  >
                  <InputText
                    :id="`placement-key-${placement.id}`"
                    v-model="placement.key"
                    size="small"
                    class="w-full"
                    :maxlength="MAX_KEY_LENGTH"
                    autocomplete="off"
                    spellcheck="false"
                    :disabled="frozenIds.has(placement.id)"
                    :invalid="!!rowError(placement.id)"
                    :aria-describedby="
                      rowError(placement.id) ? `placement-error-${placement.id}` : undefined
                    "
                    @input="delete failures[placement.id]"
                  />
                  <p v-if="frozenIds.has(placement.id)" class="text-xs text-surface-500 m-0 mt-1">
                    Locked because a published version uses this key.
                  </p>
                  <p
                    v-if="rowError(placement.id)"
                    :id="`placement-error-${placement.id}`"
                    class="text-xs text-red-600 dark:text-red-400 m-0 mt-1"
                    role="alert"
                  >
                    {{ rowError(placement.id) }}
                  </p>
                  <p
                    v-if="pinErrorFor(placement)"
                    class="text-xs text-red-600 dark:text-red-400 m-0 mt-1"
                    role="alert"
                  >
                    This component version could not be loaded: {{ pinErrorFor(placement) }}
                    <Button
                      label="Retry"
                      text
                      size="small"
                      @click="loadPin(placement.component_id, placement.version)"
                    />
                  </p>
                  <p
                    v-if="newerVersion(placement)"
                    class="flex flex-wrap items-center gap-x-2 text-sm text-surface-700 m-0 mt-2"
                  >
                    <span
                      ><i class="pi pi-info-circle text-xs text-surface-500" aria-hidden="true" />
                      Version {{ newerVersion(placement) }} is available.</span
                    >
                    <Button
                      :label="`Update to v${newerVersion(placement)}`"
                      text
                      size="small"
                      @click="update(placement)"
                    />
                  </p>
                </div>
                <Button
                  :id="`placement-${placement.id}-remove`"
                  icon="pi pi-trash"
                  text
                  size="small"
                  severity="secondary"
                  :aria-label="`Remove ${nameOf(placement)}`"
                  @click="remove(placement)"
                />
              </li>
            </ol>
          </section>
          <section class="builder-pane" aria-labelledby="page-preview-heading">
            <h3 id="page-preview-heading" class="text-sm font-semibold text-surface-900 m-0 mb-3">
              Preview
            </h3>
            <CoverageRewriteTestAccount v-if="usesAccountData" v-model="testContext" />
            <CoverageRewritePagePreview
              v-if="blocks.length"
              v-model="answers"
              :blocks="blocks"
              :context="testContext"
            />
            <p v-else class="text-sm text-surface-500 m-0">
              {{
                placements.length
                  ? "The preview appears once the components have loaded."
                  : "Add a component to preview the page."
              }}
            </p>
          </section>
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
      <template v-else-if="historyVersion">
        <h3 class="text-base font-semibold text-surface-900 m-0">{{ historyVersion.name }}</h3>
        <p class="text-xs text-surface-500 m-0 mt-0.5 tabular-nums">
          {{ kindLabel(historyVersion.kind) }} · Published by {{ historyVersion.published_by }} ·
          {{ historyVersion.published_at }}
        </p>
        <p v-if="historyVersion.description" class="text-sm text-surface-700 mt-2 mb-0">
          {{ historyVersion.description }}
        </p>
        <p v-if="!historyVersion.components.length" class="text-sm text-surface-500 mt-4">
          None of this version's components could be loaded.
        </p>
        <section
          v-for="item in historyVersion.components"
          :key="item.placement_id"
          class="history-block"
        >
          <h4
            class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider m-0 mb-2 tabular-nums"
          >
            {{ item.name }} · v{{ item.version }} · {{ historyKey(item.placement_id) }}
          </h4>
          <CoverageRewriteRenderer
            :definition="item.definition"
            :model-value="{}"
            design
            readonly
          />
        </section>
      </template>
      <p v-else class="text-sm text-surface-500">Select a version to view its saved page.</p>
    </Dialog>
  </div>
</template>
<style scoped>
.coverage-builder-page {
  container-type: inline-size;
}
.page-workspace {
  display: grid;
  grid-template-columns: minmax(18rem, 26rem) minmax(0, 1fr);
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
.history-block {
  margin-top: 1.25rem;
  padding-top: 1rem;
  border-top: 1px solid var(--p-content-border-color);
}
@container (max-width: 900px) {
  .page-workspace {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
