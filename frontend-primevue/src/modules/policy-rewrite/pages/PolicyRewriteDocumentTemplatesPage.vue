<script setup lang="ts">
import { computed, onActivated, onMounted, ref, watch } from "vue";
import { useRouter } from "vue-router";
import Button from "primevue/button";
import Column from "primevue/column";
import DataTable from "primevue/datatable";
import Message from "primevue/message";
import Select from "primevue/select";
import Skeleton from "primevue/skeleton";
import Tag from "primevue/tag";
import ToggleSwitch from "primevue/toggleswitch";
import { useToast } from "primevue/usetoast";
import {
  policyRewriteDocumentsApi,
  REWRITE_DOCUMENT_PURPOSES,
  rewriteDocumentFileTypeLabel,
  rewriteDocumentPurposeLabel,
  type RewriteDocumentPurpose,
  type RewriteDocumentTemplate,
} from "@/services/policyRewriteDocumentsApi";
import { downloadNative } from "@/utils/native";
import { documentErrorMessage, documentFileIcon } from "../services/documentGeneration";
import { scopeLabel } from "../services/documentTemplateEditor";
import RewriteTemplateUploadDialog from "../components/RewriteTemplateUploadDialog.vue";

const router = useRouter();
const toast = useToast();

const LIST_PATH = "/admin/policy-rewrite/document-templates";
const purposeOptions = [...REWRITE_DOCUMENT_PURPOSES];

// null until the first response, so a failed first load is not mistaken for "no templates".
const templates = ref<RewriteDocumentTemplate[] | null>(null);
const loading = ref(false);
const loadError = ref("");
const showInactive = ref(false);
const purposeFilter = ref<RewriteDocumentPurpose | null>(null);
const showUpload = ref(false);
const togglingId = ref<number | null>(null);

const visibleTemplates = computed(() => {
  const all = templates.value ?? [];
  return purposeFilter.value === null
    ? all
    : all.filter((item) => item.purpose === purposeFilter.value);
});
const filteredOut = computed(
  () => (templates.value?.length ?? 0) > 0 && visibleTemplates.value.length === 0,
);

let latestRequest = 0;
async function load() {
  const request = ++latestRequest;
  loadError.value = "";
  loading.value = true;
  try {
    const rows = await policyRewriteDocumentsApi.listTemplates(
      showInactive.value ? { include_inactive: true } : {},
    );
    if (request === latestRequest) templates.value = rows;
  } catch (cause: unknown) {
    if (request === latestRequest) {
      loadError.value = documentErrorMessage(cause, "Could not load the templates.");
    }
  } finally {
    if (request === latestRequest) loading.value = false;
  }
}

watch(showInactive, () => void load());
onMounted(() => void load());
// Templates change on their own page, so coming back to this cached page must show them.
let firstActivation = true;
onActivated(() => {
  if (firstActivation) {
    firstActivation = false;
  } else {
    void load();
  }
});

const appliesTo = (item: RewriteDocumentTemplate) => scopeLabel(item, item.line_of_business_name);

async function downloadSource(item: RewriteDocumentTemplate) {
  try {
    const blob = await policyRewriteDocumentsApi.downloadTemplateFile(item.id);
    const savedMessage = await downloadNative(item.original_filename, blob);
    if (savedMessage) {
      toast.add({ severity: "success", summary: "Saved", detail: savedMessage, life: 4000 });
    }
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Could not download the template file",
      life: 3000,
    });
  }
}

// The list is fetched again, not patched: activating a replacement hides its built-in, and the reverse.
async function toggleActive(item: RewriteDocumentTemplate) {
  if (togglingId.value !== null) return;
  togglingId.value = item.id;
  try {
    const updated = await policyRewriteDocumentsApi.updateTemplate(item.id, {
      is_active: !item.is_active,
    });
    toast.add({
      severity: "success",
      summary: updated.is_active ? "Template activated" : "Template deactivated",
      detail: updated.name,
      life: 3000,
    });
    await load();
  } catch (cause: unknown) {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: documentErrorMessage(cause, "Could not update the template."),
      life: 5000,
    });
  } finally {
    togglingId.value = null;
  }
}

function created(template: RewriteDocumentTemplate) {
  toast.add({
    severity: "success",
    summary: "Template uploaded",
    detail: "Map its fields to finish setting it up.",
    life: 4000,
  });
  void router.push(`${LIST_PATH}/${template.id}?tab=mappings`);
}
</script>

<template>
  <div class="space-y-4">
    <div class="flex flex-wrap items-start justify-between gap-4">
      <div>
        <h2 class="m-0 text-xl font-semibold tracking-tight text-surface-900">
          Policy Document Templates
        </h2>
        <p class="m-0 mt-0.5 text-xs text-surface-500">
          Word and fillable PDF templates for documents generated from policies and quotes.
        </p>
      </div>
      <Button label="Upload template" icon="pi pi-upload" size="small" @click="showUpload = true" />
    </div>

    <section class="im-panel flex flex-wrap items-center justify-between gap-3 px-4 py-2.5">
      <div class="flex flex-wrap items-center gap-4">
        <Select
          v-model="purposeFilter"
          :options="purposeOptions"
          option-label="label"
          option-value="value"
          placeholder="All purposes"
          aria-label="Filter by purpose"
          show-clear
          size="small"
          class="w-56"
        />
        <div class="flex items-center gap-2">
          <ToggleSwitch v-model="showInactive" input-id="rewrite-templates-show-inactive" />
          <label
            for="rewrite-templates-show-inactive"
            class="cursor-pointer select-none text-xs font-medium text-surface-700"
          >
            Show inactive templates
          </label>
        </div>
      </div>
      <span v-if="templates" class="text-xs tabular-nums text-surface-500">
        {{ visibleTemplates.length }} {{ visibleTemplates.length === 1 ? "template" : "templates" }}
      </span>
    </section>

    <div
      v-if="loading && templates === null"
      role="status"
      aria-label="Loading templates"
      class="space-y-2"
    >
      <Skeleton height="2.75rem" border-radius="2px" />
      <Skeleton height="2.75rem" border-radius="2px" />
      <Skeleton height="2.75rem" border-radius="2px" />
    </div>

    <Message v-if="loadError" severity="error" :closable="false">
      <div class="flex flex-wrap items-center gap-3">
        <span>{{ loadError }}</span>
        <Button
          label="Try again"
          size="small"
          severity="secondary"
          :loading="loading"
          @click="load"
        />
      </div>
    </Message>

    <section v-if="templates" class="im-panel overflow-hidden">
      <DataTable
        :value="visibleTemplates"
        data-key="id"
        size="small"
        striped-rows
        paginator
        :rows="25"
        :always-show-paginator="false"
        :loading="loading"
      >
      <template #empty>
        <div class="py-10 text-center text-sm text-surface-500">
          <i class="pi pi-file mb-3 block text-4xl opacity-30" aria-hidden="true" />
          <template v-if="filteredOut">
            <p class="m-0 font-semibold">No templates match this filter.</p>
            <p class="m-0 mt-1 text-xs text-surface-400">
              Choose another purpose or clear the filter.
            </p>
          </template>
          <template v-else>
            <p class="m-0 font-semibold">No templates yet.</p>
            <p class="m-0 mt-1 text-xs text-surface-400">
              Upload a Word template or a fillable PDF to get started.
            </p>
          </template>
        </div>
      </template>

      <Column header="Template" style="min-width: 280px">
        <template #body="{ data }: { data: RewriteDocumentTemplate }">
          <div class="flex items-start gap-2">
            <i
              :class="documentFileIcon(data.original_filename)"
              class="mt-0.5 shrink-0 text-base text-surface-400"
              aria-hidden="true"
            />
            <div class="min-w-0">
              <div class="flex flex-wrap items-center gap-2">
                <RouterLink
                  :to="`${LIST_PATH}/${data.id}`"
                  class="text-sm font-semibold text-primary hover:underline"
                >
                  {{ data.name }}
                </RouterLink>
                <Tag v-if="data.is_builtin" severity="info" value="Built-in" />
                <Tag
                  v-if="data.replaces_template_id"
                  severity="secondary"
                  value="Replaces built-in"
                />
              </div>
              <p v-if="data.description" class="m-0 mt-0.5 line-clamp-2 text-sm text-surface-500">
                {{ data.description }}
              </p>
            </div>
          </div>
        </template>
      </Column>
      <Column header="Purpose" style="width: 170px">
        <template #body="{ data }: { data: RewriteDocumentTemplate }">
          <span class="text-sm text-surface-700">{{
            rewriteDocumentPurposeLabel(data.purpose)
          }}</span>
        </template>
      </Column>
      <Column header="Source" style="width: 230px">
        <template #body="{ data }: { data: RewriteDocumentTemplate }">
          <span class="text-sm text-surface-700">{{ appliesTo(data) }}</span>
        </template>
      </Column>
      <Column header="Format" style="width: 140px">
        <template #body="{ data }: { data: RewriteDocumentTemplate }">
          <span class="text-sm text-surface-500">{{
            rewriteDocumentFileTypeLabel(data.file_type)
          }}</span>
        </template>
      </Column>
      <Column header="Category" style="width: 170px">
        <template #body="{ data }: { data: RewriteDocumentTemplate }">
          <span v-if="data.document_category_name" class="text-sm text-surface-500">{{
            data.document_category_name
          }}</span>
          <span v-else class="text-surface-300">—</span>
        </template>
      </Column>
      <Column header="Status" style="width: 110px">
        <template #body="{ data }: { data: RewriteDocumentTemplate }">
          <Tag
            :value="data.is_active ? 'Active' : 'Inactive'"
            :severity="data.is_active ? 'success' : 'secondary'"
          />
        </template>
      </Column>
      <Column header="" style="width: 100px" body-class="text-right">
        <template #body="{ data }: { data: RewriteDocumentTemplate }">
          <div class="flex items-center justify-end gap-0.5">
            <Button
              icon="pi pi-download"
              text
              rounded
              size="small"
              severity="secondary"
              v-tooltip.top="'Download source file'"
              :aria-label="`Download ${data.name} source file`"
              @click="downloadSource(data)"
            />
            <Button
              :icon="data.is_active ? 'pi pi-eye-slash' : 'pi pi-eye'"
              text
              rounded
              size="small"
              :severity="data.is_active ? 'warn' : 'success'"
              v-tooltip.top="data.is_active ? 'Deactivate' : 'Activate'"
              :aria-label="`${data.is_active ? 'Deactivate' : 'Activate'} ${data.name}`"
              :loading="togglingId === data.id"
              :disabled="togglingId !== null"
              @click="toggleActive(data)"
            />
          </div>
        </template>
      </Column>
      </DataTable>
    </section>

    <RewriteTemplateUploadDialog v-model="showUpload" @created="created" />
  </div>
</template>
