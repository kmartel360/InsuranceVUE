<template>
  <Dialog
    v-model:visible="visible"
    header="Merge Documents into PDF"
    :style="{ width: '860px', maxWidth: '96vw' }"
    modal
    @show="onOpen"
    @hide="reset"
  >
    <div class="space-y-5 pt-1">
      <!-- ─── Step hint ──────────────────────────────────────────────────── -->
      <p class="text-sm text-surface-500 m-0">
        Select at least 2 documents to merge. Supported formats: PDF, Word, JPG, PNG. Use the arrows
        to set the page order.
      </p>

      <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
        <!-- ─── Source document picker ─────────────────────────────────── -->
        <div>
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
            Available Documents
          </p>
          <div v-if="loadingDocs" class="flex justify-center py-8">
            <i class="pi pi-spin pi-spinner text-2xl text-surface-400" />
          </div>
          <DataTable
            v-else
            v-model:selection="pickedDocs"
            :value="supportedDocs"
            size="small"
            data-key="id"
            class="text-xs"
            scrollable
            scroll-height="320px"
          >
            <template #empty>
              <div class="text-center py-6 text-surface-400 text-xs">
                No supported documents found
              </div>
            </template>
            <Column selection-mode="multiple" style="width: 36px" />
            <Column header="Filename">
              <template #body="{ data: d }">
                <div class="flex items-center gap-2">
                  <i :class="fileIcon(d.filename)" class="text-surface-400 shrink-0" />
                  <span class="font-semibold text-surface-900 leading-tight">{{
                    displayFilename(d.filename)
                  }}</span>
                </div>
                <div class="text-surface-400 mt-0.5 pl-5">
                  {{ d.category_name ?? d.category?.name ?? d.document_category?.name ?? "—" }}
                </div>
              </template>
            </Column>
            <Column v-if="!isPolicyScope" header="Policy" style="width: 110px">
              <template #body="{ data: d }">
                <span class="text-surface-500">{{
                  d.policy?.policy_number ?? (d.policy_id ? "#" + d.policy_id : "General")
                }}</span>
              </template>
            </Column>
          </DataTable>
        </div>

        <!-- ─── Merge order ────────────────────────────────────────────── -->
        <div>
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
            Merge Order
            <span class="text-surface-400 font-normal normal-case tracking-normal ml-2">
              ({{ orderedDocs.length }} selected)
            </span>
          </p>

          <div
            v-if="orderedDocs.length === 0"
            class="rounded-[2px] border border-dashed border-surface-300 flex items-center justify-center text-surface-400 text-xs"
            style="height: 320px"
          >
            Select documents on the left
          </div>

          <div
            v-else
            class="rounded-[2px] border border-surface-200 overflow-hidden"
            style="height: 320px; overflow-y: auto"
          >
            <div
              v-for="(doc, idx) in orderedDocs"
              :key="doc.id"
              class="flex items-center gap-2 px-3 py-2 border-b border-surface-100 last:border-b-0 hover:bg-surface-50"
            >
              <span class="text-xs text-surface-400 w-5 text-center shrink-0 font-semibold">{{
                idx + 1
              }}</span>
              <i :class="fileIcon(doc.filename)" class="text-surface-400 shrink-0 text-xs" />
              <span
                class="text-xs font-semibold text-surface-900 flex-1 truncate"
                :title="displayFilename(doc.filename)"
              >
                {{ displayFilename(doc.filename) }}
              </span>
              <div class="flex flex-col gap-0.5 shrink-0">
                <Button
                  icon="pi pi-chevron-up"
                  text
                  rounded
                  size="small"
                  :disabled="idx === 0"
                  class="w-5! h-5! p-0!"
                  @click="moveUp(idx)"
                />
                <Button
                  icon="pi pi-chevron-down"
                  text
                  rounded
                  size="small"
                  :disabled="idx === orderedDocs.length - 1"
                  class="w-5! h-5! p-0!"
                  @click="moveDown(idx)"
                />
              </div>
              <Button
                icon="pi pi-times"
                text
                rounded
                size="small"
                severity="danger"
                class="w-5! h-5! p-0! shrink-0"
                @click="removeDoc(doc)"
              />
            </div>
          </div>
        </div>
      </div>

      <!-- ─── Output options ─────────────────────────────────────────────── -->
      <div class="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-1">
        <div>
          <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
            Output Filename <span class="text-red-500">*</span>
          </label>
          <InputText
            v-model="outputFilename"
            class="w-full"
            size="small"
            placeholder="Merged_Document.pdf"
          />
        </div>
        <div>
          <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
            Category <span class="text-red-500">*</span>
          </label>
          <Select
            v-model="categoryId"
            :options="categories"
            option-label="name"
            option-value="id"
            placeholder="Select a category…"
            class="w-full"
            size="small"
            :loading="loadingCategories"
          />
        </div>
        <div v-if="!isPolicyScope && policies.length">
          <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
            Policy
            <span class="text-surface-400 font-normal normal-case tracking-normal ml-1"
              >(optional)</span
            >
          </label>
          <Select
            v-model="policyId"
            :options="policyOptions"
            option-label="label"
            option-value="value"
            placeholder="General (no policy)"
            class="w-full"
            size="small"
            show-clear
          />
        </div>
        <div>
          <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
            Notes
            <span class="text-surface-400 font-normal normal-case tracking-normal ml-1"
              >(optional)</span
            >
          </label>
          <InputText
            v-model="notes"
            class="w-full"
            size="small"
            placeholder="e.g. Renewal package"
          />
        </div>
      </div>

      <!-- Error -->
      <p v-if="errorMessage" class="text-xs text-red-500 m-0">{{ errorMessage }}</p>
    </div>

    <template #footer>
      <Button label="Cancel" severity="secondary" size="small" text @click="visible = false" />
      <Button
        :label="`Merge ${orderedDocs.length > 0 ? orderedDocs.length + ' ' : ''}Documents`"
        icon="pi pi-file-pdf"
        size="small"
        :loading="merging"
        :disabled="!canMerge || merging"
        @click="doMerge"
      />
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, computed, watch } from "vue";
import Dialog from "primevue/dialog";
import Button from "primevue/button";
import Select from "primevue/select";
import InputText from "primevue/inputtext";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import { useToast } from "primevue/usetoast";
import { getClientDocumentCategories } from "@/services/documentCategoriesApi";
import { documentsApi, type ClientDocument } from "@/services/documentsApi";
import {
  policyRewriteDocumentsApi,
  rewriteDocumentDisplayName,
} from "@/services/policyRewriteDocumentsApi";
import type { Policy } from "@/services/accountsApi";

type DocumentItem = Pick<
  ClientDocument,
  "id" | "filename" | "mime_type" | "policy_id" | "category" | "document_category" | "policy"
> & {
  category_name?: string | null;
};

interface Props {
  clientCode: string;
  /** When provided, lists and merges documents belonging to this policy. */
  quoteId?: number | null;
  policies?: Policy[];
}

const props = withDefaults(defineProps<Props>(), { quoteId: null, policies: () => [] });

const emit = defineEmits<{
  (e: "merged"): void;
}>();

const visible = defineModel<boolean>({ default: false });
const toast = useToast();
const isPolicyScope = computed(() => props.quoteId != null);

// ─── State ────────────────────────────────────────────────────────────────────

const allDocs = ref<DocumentItem[]>([]);
const loadingDocs = ref(false);
const pickedDocs = ref<DocumentItem[]>([]);
const orderedDocs = ref<DocumentItem[]>([]);

const outputFilename = ref("Merged_Document.pdf");
const categoryId = ref<number | null>(null);
const policyId = ref<number | null>(null);
const notes = ref("");
const merging = ref(false);
const errorMessage = ref("");

const categories = ref<Array<{ id: number; name: string }>>([]);
const loadingCategories = ref(false);

// ─── Supported MIME types for merging ─────────────────────────────────────────

function isSupported(doc: DocumentItem): boolean {
  const m = (doc.mime_type ?? "").toLowerCase();
  const ext = doc.filename.toLowerCase().split(".").pop() ?? "";
  return (
    m.includes("pdf") ||
    m.includes("image") ||
    m.includes("wordprocessingml") ||
    ["jpg", "jpeg", "png", "pdf", "doc", "docx"].includes(ext)
  );
}

function displayFilename(filename: string): string {
  return isPolicyScope.value ? rewriteDocumentDisplayName(filename) : filename;
}

const supportedDocs = computed(() => allDocs.value.filter(isSupported));

// ─── Sync left-panel selection → ordered list ────────────────────────────────

watch(pickedDocs, (newPicked) => {
  // Add newly picked docs to the end of orderedDocs
  for (const d of newPicked) {
    if (!orderedDocs.value.find((o) => o.id === d.id)) {
      orderedDocs.value.push(d);
    }
  }
  // Remove docs that were unchecked
  orderedDocs.value = orderedDocs.value.filter((o) => newPicked.find((p) => p.id === o.id));
});

// ─── Computed ─────────────────────────────────────────────────────────────────

const policyOptions = computed(() => [
  { value: null, label: "General (no policy)" },
  ...props.policies.map((p) => ({
    value: p.id,
    label: `${p.policy_number}${p.insurance_company ? " — " + p.insurance_company : ""}`,
  })),
]);

const canMerge = computed(
  () =>
    orderedDocs.value.length >= 2 && outputFilename.value.trim() !== "" && categoryId.value != null,
);

// ─── Lifecycle ────────────────────────────────────────────────────────────────

async function onOpen() {
  await Promise.all([loadDocs(), loadCategories()]);
}

async function loadDocs() {
  loadingDocs.value = true;
  try {
    if (props.quoteId != null) {
      const policyDocs = await policyRewriteDocumentsApi.listPolicyDocuments(
        props.clientCode,
        props.quoteId,
      );
      allDocs.value = policyDocs.map((d) => ({
        id: d.id,
        filename: d.filename,
        mime_type: d.mime_type,
        policy_id: d.policy_rewrite_quote_id,
        category_name: d.category_name,
      }));
    } else {
      allDocs.value = await documentsApi.list(props.clientCode);
    }
  } catch {
    allDocs.value = [];
  } finally {
    loadingDocs.value = false;
  }
}

async function loadCategories() {
  if (categories.value.length > 0) return;
  loadingCategories.value = true;
  try {
    const all = await getClientDocumentCategories();
    categories.value = all.filter((c) => c.is_active);
  } catch {
    // non-fatal
  } finally {
    loadingCategories.value = false;
  }
}

// ─── Methods ─────────────────────────────────────────────────────────────────

function moveUp(idx: number) {
  if (idx === 0) return;
  const arr = [...orderedDocs.value];
  [arr[idx - 1], arr[idx]] = [arr[idx], arr[idx - 1]];
  orderedDocs.value = arr;
}

function moveDown(idx: number) {
  if (idx === orderedDocs.value.length - 1) return;
  const arr = [...orderedDocs.value];
  [arr[idx], arr[idx + 1]] = [arr[idx + 1], arr[idx]];
  orderedDocs.value = arr;
}

function removeDoc(doc: DocumentItem) {
  orderedDocs.value = orderedDocs.value.filter((d) => d.id !== doc.id);
  pickedDocs.value = pickedDocs.value.filter((d) => d.id !== doc.id);
}

async function doMerge() {
  if (!canMerge.value) return;
  errorMessage.value = "";

  // Ensure filename ends with .pdf
  let filename = outputFilename.value.trim();
  if (!filename.toLowerCase().endsWith(".pdf")) filename += ".pdf";

  merging.value = true;
  try {
    let successDetail = `Documents merged into ${filename}`;
    if (props.quoteId != null) {
      await policyRewriteDocumentsApi.mergePolicyDocuments(props.clientCode, props.quoteId, {
        document_ids: orderedDocs.value.map((d) => d.id),
        output_filename: filename,
        category_id: categoryId.value,
        ...(notes.value.trim() ? { notes: notes.value.trim() } : {}),
      });
    } else {
      const { message } = await documentsApi.merge({
        document_ids: orderedDocs.value.map((d) => d.id),
        output_filename: filename,
        client_customer_code: props.clientCode,
        policy_id: policyId.value ?? null,
        category_id: categoryId.value,
        ...(notes.value.trim() ? { notes: notes.value.trim() } : {}),
      });
      if (message) successDetail = message;
    }

    toast.add({
      severity: "success",
      summary: "Merge Complete",
      detail: successDetail,
      life: 5000,
    });
    visible.value = false;
    emit("merged");
  } catch (err: unknown) {
    const resp = err as { response?: { data?: { message?: string; error?: string } } };
    errorMessage.value =
      resp?.response?.data?.message ??
      resp?.response?.data?.error ??
      "Merge failed. Please try again.";
  } finally {
    merging.value = false;
  }
}

function reset() {
  allDocs.value = [];
  pickedDocs.value = [];
  orderedDocs.value = [];
  outputFilename.value = "Merged_Document.pdf";
  categoryId.value = null;
  policyId.value = null;
  notes.value = "";
  errorMessage.value = "";
}

function fileIcon(filename: string): string {
  const ext = (filename ?? "").split(".").pop()?.toLowerCase() ?? "";
  if (ext === "pdf") return "pi pi-file-pdf";
  if (["doc", "docx"].includes(ext)) return "pi pi-file-word";
  if (["jpg", "jpeg", "png", "gif", "bmp", "webp"].includes(ext)) return "pi pi-image";
  return "pi pi-file";
}
</script>
