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
import Skeleton from "primevue/skeleton";
import Tag from "primevue/tag";
import CoverageRewriteFormPageSection from "../components/CoverageRewriteFormPageSection.vue";
import CoverageRewriteFormPreview from "../components/CoverageRewriteFormPreview.vue";
import CoverageRewriteTestAccount from "../components/CoverageRewriteTestAccount.vue";
import { builderError, type SourceContext } from "../services/coverageBuilderApi";
import { fieldsOf, move } from "../services/definition";
import {
  blankForm,
  duplicateComponents,
  formKeyErrors,
  formLists,
  formRuleSources,
  lightPin,
  pinOf,
  suggestPageKey,
  type FormList,
  type FormPin,
  type FormRow,
  type PreviewPage,
} from "../services/formDefinition";
import {
  formFailure,
  formsApi,
  type FormDraft,
  type FormPlacement,
  type FormVisibilityRule,
  type PublishedForm,
  type PublishedFormPlacement,
  type ResolvedPage,
  type RewriteForm,
} from "../services/formsApi";
import { pinKey, withoutBlockMemberChoices, type PageAnswers } from "../services/pageDefinition";
import { pagesApi, type PageSummary } from "../services/pagesApi";

const route = useRoute();
const router = useRouter();
const toast = useToast();
const confirm = useConfirm();
const draft = ref<FormDraft>(blankForm());
const record = ref<RewriteForm | null>(null);
const loading = ref(false);
const busy = ref(false);
const error = ref("");
const failures = ref<Record<string, string>>({});
const status = ref("");
const baseline = ref(JSON.stringify(draft.value));
const dirty = computed(() => baseline.value !== JSON.stringify(draft.value));
const definition = computed(() => draft.value.definition);
const everyPlacement = computed(() => [
  ...definition.value.pages,
  ...definition.value.specialty_pages,
]);
const publishedPlacements = ref<PublishedFormPlacement[]>([]);
const frozenIds = computed(() => new Set(publishedPlacements.value.map((item) => item.id)));
const reservedKeys = computed(() => publishedPlacements.value.map((item) => item.key));

const library = ref<PageSummary[]>([]);
const libraryError = ref("");
const latest = reactive<Record<number, number>>({});
const placedPageIds = computed(() => new Set(everyPlacement.value.map((item) => item.page_id)));
const publishedOf = (list: FormList) =>
  library.value.filter((page) => page.published_version > 0 && page.kind === formLists[list].kind);
const optionsOf = (list: FormList) =>
  publishedOf(list).filter((page) => !placedPageIds.value.has(page.id));
const atLimit = (list: FormList) => definition.value[list].length >= formLists[list].limit;
const noun = (list: FormList) => (list === "pages" ? "regular" : "specialty");
function emptyPicker(list: FormList) {
  return publishedOf(list).length
    ? `Every published ${noun(list)} page is already in this form.`
    : `No published ${noun(list)} pages yet.`;
}
function unpublishedHint(list: FormList) {
  const count = library.value.filter(
    (page) => page.published_version === 0 && page.kind === formLists[list].kind,
  ).length;
  return count
    ? `${count} unpublished ${noun(list)} ${count === 1 ? "page isn't" : "pages aren't"} listed.`
    : "";
}

// Pinned versions are immutable, so each is loaded once. The form payload already names a page's
// components; the page version itself is only fetched when its preview or components are needed.
const pins = shallowReactive<Record<string, FormPin>>({});
const pinErrors = reactive<Record<string, string>>({});
const requests = new Map<string, Promise<void>>();
const pinFor = (placement: { page_id: number; version: number }): FormPin | undefined =>
  pins[pinKey(placement.page_id, placement.version)];
const pinErrorFor = (placement: { page_id: number; version: number }): string | undefined =>
  pinErrors[pinKey(placement.page_id, placement.version)];
function ensurePin(pageId: number, version: number) {
  const key = pinKey(pageId, version);
  if (pins[key]?.blocks) return Promise.resolve();
  const running = requests.get(key);
  if (running) return running;
  delete pinErrors[key];
  const request = (async () => {
    try {
      pins[key] = pinOf(await pagesApi.published(pageId, version));
    } catch (cause) {
      pinErrors[key] = builderError(cause);
    } finally {
      requests.delete(key);
    }
  })();
  requests.set(key, request);
  return request;
}
const nameOf = (placement: FormPlacement) =>
  pinFor(placement)?.name ??
  library.value.find((item) => item.id === placement.page_id)?.name ??
  `Page ${placement.page_id}`;
const newerVersion = (placement: FormPlacement) => {
  const version = latest[placement.page_id];
  return version !== undefined && version > placement.version ? version : 0;
};

const keyErrors = computed(() => formKeyErrors(definition.value));
const duplicates = computed(() => duplicateComponents(everyPlacement.value, pinFor));
const hasDuplicates = computed(() => Object.keys(duplicates.value).length > 0);
const canSave = computed(
  () => !loading.value && !!draft.value.name.trim() && !Object.keys(keyErrors.value).length,
);
const canPublish = computed(
  () =>
    !loading.value &&
    !busy.value &&
    !dirty.value &&
    !!record.value?.has_unpublished_changes &&
    definition.value.pages.length > 0 &&
    !hasDuplicates.value,
);
function rowsOf(list: FormList): FormRow[] {
  return definition.value[list].map((placement) => {
    const pin = pinFor(placement);
    const loadError = pinErrorFor(placement) ?? "";
    const message = keyErrors.value[placement.id] ?? failures.value[placement.id] ?? "";
    const index =
      list === "pages" ? definition.value.pages.findIndex((item) => item.id === placement.id) : -1;
    const earlier = index > 0 ? definition.value.pages.slice(0, index) : [];
    const ruleSources = formRuleSources(definition.value.pages, placement.id, pinFor);
    return {
      id: placement.id,
      key: placement.key,
      scope: placement.scope ?? "policy",
      name: nameOf(placement),
      version: placement.version,
      newer: newerVersion(placement),
      components: pin ? pin.components.map((item) => item.name).join(", ") : "",
      loading: !pin && !loadError,
      frozen: frozenIds.value.has(placement.id),
      error: message,
      warning: duplicates.value[placement.id] ?? "",
      loadError,
      ...(placement.show_when ? { showWhen: placement.show_when } : {}),
      previousPageCount: earlier.length,
      ruleSources,
      ruleSourcesLoading: earlier.some((item) => !pinFor(item)?.blocks && !pinErrorFor(item)),
      ruleSourcesError: earlier
        .flatMap((item) => {
          const failure = pinErrorFor(item);
          return failure ? [`${nameOf(item)}: ${failure}`] : [];
        })
        .join(" "),
    };
  });
}
const pageRows = computed(() => rowsOf("pages"));
const specialtyRows = computed(() => rowsOf("specialty_pages"));

const answers = ref<Record<string, PageAnswers>>({});
const testContext = ref<SourceContext | null>(null);
function previewOf(placement: FormPlacement): PreviewPage {
  const key = pinKey(placement.page_id, placement.version);
  return {
    id: placement.id,
    name: nameOf(placement),
    blocks: pins[key]?.blocks ?? null,
    error: pinErrors[key] ?? "",
    ...(placement.show_when ? { show_when: placement.show_when } : {}),
  };
}
const previewPages = computed(() => definition.value.pages.map(previewOf));
const previewSpecialty = computed(() => definition.value.specialty_pages.map(previewOf));
const usesAccountData = computed(() =>
  everyPlacement.value.some((placement) =>
    (pinFor(placement)?.blocks ?? []).some((block) =>
      fieldsOf(block.definition).some((field) => field.type === "member" || !!field.source),
    ),
  ),
);
watch(testContext, () => {
  answers.value = Object.fromEntries(
    Object.entries(answers.value).map(([id, value]) => {
      const placement = everyPlacement.value.find((item) => item.id === id);
      return [id, withoutBlockMemberChoices((placement && pinFor(placement)?.blocks) || [], value)];
    }),
  );
});
watch(usesAccountData, (uses) => {
  if (!uses) testContext.value = null;
});
const dropAnswers = (id: string) => {
  answers.value = Object.fromEntries(Object.entries(answers.value).filter(([key]) => key !== id));
};
function activate(id: string) {
  const placement = everyPlacement.value.find((item) => item.id === id);
  if (placement) {
    void ensurePin(placement.page_id, placement.version);
    if (placement.show_when) void ensureRuleDependencies(placement);
  }
}

const historyVisible = ref(false);
const historyVersion = ref<PublishedForm | null>(null);
const historyLoading = ref(false);
const historyError = ref("");
const historyKey = (placementId: string) =>
  [
    ...(historyVersion.value?.definition.pages ?? []),
    ...(historyVersion.value?.definition.specialty_pages ?? []),
  ].find((item) => item.id === placementId)?.key ?? "";
const historyGroups = computed<{ heading: string; pages: ResolvedPage[] }[]>(() => {
  const pages = historyVersion.value?.pages ?? [];
  return [
    { heading: "Pages", pages: pages.filter((page) => page.kind === "standard") },
    {
      heading: "Specialty pages offered",
      pages: pages.filter((page) => page.kind === "specialty"),
    },
  ];
});

const json = (): FormDraft => JSON.parse(JSON.stringify(draft.value));

async function refreshLibrary() {
  try {
    library.value = await pagesApi.list();
    libraryError.value = "";
    for (const item of library.value) latest[item.id] = item.published_version;
  } catch (cause) {
    libraryError.value = builderError(cause);
  }
}
function adopt(form: RewriteForm) {
  record.value = form;
  draft.value = {
    name: form.name,
    description: form.description,
    definition: JSON.parse(JSON.stringify(form.definition)),
  };
  baseline.value = JSON.stringify(draft.value);
  publishedPlacements.value = form.published_placements ?? [];
  failures.value = {};
  const present = new Set(
    [...form.definition.pages, ...form.definition.specialty_pages].map((item) => item.id),
  );
  answers.value = Object.fromEntries(
    Object.entries(answers.value).filter(([id]) => present.has(id)),
  );
  for (const page of form.pages) {
    const key = pinKey(page.page_id, page.version);
    pins[key] ??= lightPin(page);
    latest[page.page_id] = Math.max(latest[page.page_id] ?? 0, page.latest_version);
  }
  for (const placement of form.definition.pages) {
    if (placement.show_when) void ensureRuleDependencies(placement);
  }
}
function fail(cause: unknown) {
  const result = formFailure(
    cause,
    everyPlacement.value.map((item) => item.id),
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
    adopt(await formsApi.get(Number(id)));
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
    const form = record.value
      ? await formsApi.save(record.value.id, record.value.version, json())
      : await formsApi.create(json());
    adopt(form);
    toast.add({ severity: "success", summary: "Draft saved", life: 3000 });
    if (route.params.id === "new")
      await router.replace({
        name: "coverage-builder-rewrite-form-editor",
        params: { id: form.id },
      });
  } catch (cause) {
    fail(cause);
  } finally {
    busy.value = false;
  }
}
function publish() {
  confirm.require({
    header: "Publish this form?",
    message:
      "Creates an immutable version of the saved draft. Each page stays pinned to the version shown. This does not attach the form to any policy.",
    acceptLabel: "Publish",
    rejectLabel: "Cancel",
    accept: async () => {
      if (!record.value || dirty.value) return;
      busy.value = true;
      error.value = "";
      failures.value = {};
      try {
        const form = await formsApi.publish(record.value.id, record.value.version);
        adopt(form);
        toast.add({
          severity: "success",
          summary: `Version ${form.published_version} published`,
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

const pickerIds: Record<FormList, string> = {
  pages: "form-add-page",
  specialty_pages: "form-add-specialty",
};
const find = (list: FormList, id: string) => definition.value[list].find((item) => item.id === id);
function add(list: FormList, pageId: number) {
  const summary = library.value.find((item) => item.id === pageId);
  if (
    !summary?.published_version ||
    summary.kind !== formLists[list].kind ||
    atLimit(list) ||
    placedPageIds.value.has(summary.id)
  )
    return;
  const placement: FormPlacement = {
    id: crypto.randomUUID(),
    key: suggestPageKey(summary.name, [
      ...everyPlacement.value.map((item) => item.key),
      ...reservedKeys.value,
    ]),
    page_id: summary.id,
    version: summary.published_version,
    scope: "policy",
  };
  definition.value[list].push(placement);
  status.value = `Added ${summary.name}.`;
  void ensurePin(placement.page_id, placement.version);
}
async function loadRuleSources(id: string) {
  const index = definition.value.pages.findIndex((placement) => placement.id === id);
  if (index < 0) return;
  await Promise.all(
    definition.value.pages
      .slice(0, index)
      .map((placement) => ensurePin(placement.page_id, placement.version)),
  );
}
async function ensureRuleDependencies(placement: FormPlacement) {
  const visited = new Set<string>();
  let current: FormPlacement | undefined = placement;
  while (current?.show_when) {
    const sourceId: string = current.show_when.page_placement_id;
    if (visited.has(sourceId)) return;
    visited.add(sourceId);
    const source: FormPlacement | undefined = definition.value.pages.find(
      (item) => item.id === sourceId,
    );
    if (!source) return;
    await ensurePin(source.page_id, source.version);
    current = source;
  }
}
function setRule(id: string, rule: FormVisibilityRule | null) {
  const placement = find("pages", id);
  if (!placement) return;
  if (rule) {
    placement.show_when = rule;
    void ensureRuleDependencies(placement);
  } else {
    delete placement.show_when;
  }
  delete failures.value[id];
  status.value = rule
    ? `Visibility rule updated for ${nameOf(placement)}.`
    : `Visibility rule removed from ${nameOf(placement)}.`;
}
function setKey(list: FormList, id: string, key: string) {
  const placement = find(list, id);
  if (!placement) return;
  placement.key = key;
  delete failures.value[id];
}
function setScope(list: FormList, id: string, scope: "policy" | "location") {
  const placement = find(list, id);
  if (!placement || frozenIds.value.has(id)) return;
  placement.scope = scope;
  delete failures.value[id];
}
async function remove(list: FormList, id: string) {
  const placements = definition.value[list];
  const index = placements.findIndex((item) => item.id === id);
  const placement = placements[index];
  if (!placement) return;
  const name = nameOf(placement);
  placements.splice(index, 1);
  delete failures.value[id];
  dropAnswers(id);
  status.value = `Removed ${name}.`;
  await nextTick();
  // The removed row takes its focused button with it; keep the keyboard in the list.
  const neighbour = placements[index] ?? placements[index - 1];
  document
    .getElementById(neighbour ? `placement-${neighbour.id}-remove` : pickerIds[list])
    ?.focus();
}
async function shift(list: FormList, id: string, delta: -1 | 1) {
  const placements = definition.value[list];
  const index = placements.findIndex((item) => item.id === id);
  const placement = placements[index];
  const next = index + delta;
  if (!placement || next < 0 || next >= placements.length) return;
  move(placements, index, delta);
  status.value = `${nameOf(placement)} moved to position ${next + 1} of ${placements.length}.`;
  await nextTick();
  // Moving re-inserts the row, which drops focus; keep the keyboard on the same control.
  const direction =
    delta < 0 ? (next > 0 ? "up" : "down") : next < placements.length - 1 ? "down" : "up";
  document.getElementById(`placement-${id}-${direction}`)?.focus();
}
async function update(list: FormList, id: string) {
  const placement = find(list, id);
  const version = placement && newerVersion(placement);
  if (!placement || !version) return;
  const name = nameOf(placement);
  placement.version = version;
  delete failures.value[id];
  dropAnswers(id);
  status.value = `${name} updated to version ${version}.`;
  await ensurePin(placement.page_id, version);
}

async function openVersion(number: number) {
  if (!record.value) return;
  historyLoading.value = true;
  historyError.value = "";
  historyVersion.value = null;
  try {
    historyVersion.value = await formsApi.published(record.value.id, number);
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
  // `/forms/new` stays cached after a form is created, so it must start blank again.
  if (route.params.id === "new" && record.value) {
    record.value = null;
    draft.value = blankForm();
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
      <div class="min-w-0">
        <RouterLink
          :to="{ name: 'coverage-builder-rewrite-forms' }"
          class="text-xs font-medium text-primary hover:underline"
          >Coverage Builder Rewrite forms</RouterLink
        >
        <h2 class="text-xl font-semibold tracking-tight text-surface-900 m-0 break-words">
          {{ record?.name || "New form" }}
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
          :loading="busy"
          :disabled="busy || !canSave"
          @click="save"
        />
        <Button
          label="Publish"
          icon="pi pi-check"
          severity="success"
          size="small"
          :disabled="!canPublish"
          @click="publish"
        />
      </div>
    </header>
    <Message v-if="error" severity="error" :closable="false">{{ error }}</Message>
    <Message v-if="hasDuplicates" severity="warn" :closable="false">
      Some pages share a component. A form can place each component only once, so publishing is
      blocked until every component is on a single page.
    </Message>
    <p class="sr-only" role="status">{{ status }}</p>
    <Skeleton v-if="loading" height="28rem" border-radius="2px" />
    <template v-else-if="route.params.id === 'new' || record">
      <fieldset :disabled="busy" :inert="busy" class="border-0 p-0 m-0 min-w-0">
        <div class="im-panel p-4 mb-4">
          <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
            <div>
              <label for="form-name" class="builder-label">Form name</label
              ><InputText
                id="form-name"
                v-model="draft.name"
                size="small"
                class="w-full"
                maxlength="200"
              />
            </div>
            <div>
              <label for="form-description" class="builder-label">Description</label
              ><InputText
                id="form-description"
                v-model="draft.description"
                size="small"
                class="w-full"
                maxlength="2000"
              />
            </div>
          </div>
        </div>
        <Message v-if="libraryError" severity="warn" size="small" :closable="false" class="mb-3"
          >{{ libraryError }} <Button label="Retry" text size="small" @click="refreshLibrary"
        /></Message>
        <div class="form-workspace">
          <div class="form-lists">
            <CoverageRewriteFormPageSection
              heading-id="form-pages-heading"
              heading="Pages"
              help="Part of the form in this order. Pages can be shown only when an earlier page's answer matches."
              :picker-id="pickerIds.pages"
              label="Add page"
              placeholder="Choose a published page"
              :options="optionsOf('pages')"
              :picker-empty="emptyPicker('pages')"
              :hint="unpublishedHint('pages')"
              :rows="pageRows"
              allow-rules
              empty-rows="No pages yet. Add a regular page to start the form."
              :at-limit="atLimit('pages')"
              :limit-message="`A form holds up to ${formLists.pages.limit} pages.`"
              list-label="Pages in form order"
              @add="add('pages', $event)"
              @set-key="(id, key) => setKey('pages', id, key)"
              @set-scope="(id, scope) => setScope('pages', id, scope)"
              @set-rule="setRule"
              @request-rule-sources="loadRuleSources"
              @retry-rule-sources="loadRuleSources"
              @shift="(id, delta) => shift('pages', id, delta)"
              @update-pin="update('pages', $event)"
              @remove="remove('pages', $event)"
              @retry="activate"
            />
            <CoverageRewriteFormPageSection
              heading-id="form-specialty-heading"
              heading="Specialty pages"
              help="Offered by the form. Staff add one to a policy from a list only when it applies."
              :picker-id="pickerIds.specialty_pages"
              label="Offer specialty page"
              placeholder="Choose a published specialty page"
              :options="optionsOf('specialty_pages')"
              :picker-empty="emptyPicker('specialty_pages')"
              :hint="unpublishedHint('specialty_pages')"
              :rows="specialtyRows"
              :allow-rules="false"
              empty-rows="None offered. Offer a specialty page if staff should be able to add it to a policy."
              :at-limit="atLimit('specialty_pages')"
              :limit-message="`A form can offer up to ${formLists.specialty_pages.limit} specialty pages.`"
              list-label="Specialty pages offered"
              @add="add('specialty_pages', $event)"
              @set-key="(id, key) => setKey('specialty_pages', id, key)"
              @set-scope="(id, scope) => setScope('specialty_pages', id, scope)"
              @shift="(id, delta) => shift('specialty_pages', id, delta)"
              @update-pin="update('specialty_pages', $event)"
              @remove="remove('specialty_pages', $event)"
              @retry="activate"
            />
          </div>
          <section class="builder-pane" aria-labelledby="form-preview-heading">
            <h3 id="form-preview-heading" class="text-sm font-semibold text-surface-900 m-0 mb-3">
              Preview
            </h3>
            <CoverageRewriteTestAccount v-if="usesAccountData" v-model="testContext" />
            <CoverageRewriteFormPreview
              v-model="answers"
              :pages="previewPages"
              :specialty="previewSpecialty"
              :context="testContext"
              @activate="activate"
              @retry="activate"
            />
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
        <h3 class="text-base font-semibold text-surface-900 m-0 break-words">
          {{ historyVersion.name }}
        </h3>
        <p class="text-xs text-surface-500 m-0 mt-0.5 break-words tabular-nums">
          Published by {{ historyVersion.published_by }} · {{ historyVersion.published_at }}
        </p>
        <p v-if="historyVersion.description" class="text-sm text-surface-700 mt-2 mb-0 break-words">
          {{ historyVersion.description }}
        </p>
        <section v-for="group in historyGroups" :key="group.heading" class="history-block">
          <h4 class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider m-0 mb-2">
            {{ group.heading }}
          </h4>
          <p v-if="!group.pages.length" class="text-sm text-surface-500 m-0">None.</p>
          <ol v-else class="list-none m-0 p-0 space-y-2">
            <li v-for="page in group.pages" :key="page.placement_id">
              <p class="text-sm m-0 break-words">
                <span class="font-semibold text-surface-900">{{ page.name }}</span>
                <span class="text-surface-500 tabular-nums">
                  · v{{ page.version }} · {{ historyKey(page.placement_id) }}</span
                >
              </p>
              <p class="text-xs text-surface-500 m-0 mt-0.5 break-words">
                {{ page.components.map((item) => item.name).join(", ") }}
              </p>
            </li>
          </ol>
        </section>
      </template>
      <p v-else class="text-sm text-surface-500">Select a version to view its saved form.</p>
    </Dialog>
  </div>
</template>
<style scoped>
.coverage-builder-page {
  container-type: inline-size;
}
.form-workspace {
  display: grid;
  grid-template-columns: minmax(18rem, 26rem) minmax(0, 1fr);
  gap: 1rem;
  align-items: start;
}
.form-lists {
  display: grid;
  gap: 1rem;
  min-width: 0;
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
.history-block {
  margin-top: 1.25rem;
  padding-top: 1rem;
  border-top: 1px solid var(--p-content-border-color);
}
@container (max-width: 900px) {
  .form-workspace {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
