<template>
  <Dialog
    v-model:visible="visible"
    :header="fixedPolicyId ? 'Upload Policy Document' : 'Upload Document'"
    :style="{ width: '480px', maxWidth: '96vw' }"
    modal
    @hide="reset"
  >
    <div class="space-y-4 pt-1">
      <!-- Drop zone -->
      <div
        class="border-2 border-dashed rounded-[2px] p-5 text-center cursor-pointer transition-colors"
        :class="
          dragOver
            ? 'border-primary bg-primary/[0.04]'
            : selectedFiles.length > 0
              ? 'border-emerald-400 bg-emerald-50/50 dark:border-emerald-700 dark:bg-emerald-950/30'
              : 'border-surface-300 hover:border-primary/60 hover:bg-surface-50'
        "
        @click="fileInput?.click()"
        @dragover.prevent="dragOver = true"
        @dragleave.prevent="dragOver = false"
        @drop.prevent="onDrop"
      >
        <i
          class="text-3xl mb-2 block"
          :class="
            selectedFiles.length > 0
              ? 'pi pi-file text-emerald-500'
              : 'pi pi-cloud-upload text-surface-400'
          "
        />
        <template v-if="selectedFiles.length === 1 && selectedFiles[0]">
          <p class="text-sm font-semibold text-surface-900 m-0 break-all">
            {{ selectedFiles[0].name }}
          </p>
          <p class="text-xs text-surface-500 m-0 mt-0.5">
            {{ formatSize(selectedFiles[0].size) }} &bull; Click or drop to add more
          </p>
          <button
            type="button"
            class="text-xs text-red-500 hover:underline mt-1"
            @click.stop="clearFiles"
          >
            Remove
          </button>
        </template>
        <template v-else-if="selectedFiles.length > 1">
          <p class="text-sm font-semibold text-surface-900 m-0">
            {{ selectedFiles.length }} files selected
          </p>
          <p class="text-xs text-surface-500 m-0 mt-0.5">
            {{ formatSize(totalSize) }} total &bull; Click or drop to add more
          </p>
          <div class="mt-3 max-h-32 overflow-y-auto text-left space-y-1 border-t border-surface-200 pt-2">
            <div
              v-for="(file, idx) in selectedFiles"
              :key="fileKey(file)"
              class="flex items-center justify-between gap-2 text-xs px-2 py-1 rounded bg-surface-0/80"
              @click.stop
            >
              <span class="truncate font-medium text-surface-800">{{ file.name }}</span>
              <div class="flex items-center gap-2 shrink-0">
                <span class="text-surface-400 tabular-nums">{{ formatSize(file.size) }}</span>
                <button
                  type="button"
                  class="text-red-500 hover:text-red-700"
                  aria-label="Remove file"
                  @click.stop="removeFileAt(idx)"
                >
                  <i class="pi pi-times text-[10px]" />
                </button>
              </div>
            </div>
          </div>
          <button
            type="button"
            class="text-xs text-red-500 hover:underline mt-2"
            @click.stop="clearFiles"
          >
            Clear all
          </button>
        </template>
        <template v-else>
          <p class="text-sm text-surface-600 m-0">Click to browse or drag files here</p>
          <p class="text-xs text-surface-400 m-0 mt-0.5">
            PDF, Word, Excel, CSV, text, or image &bull; Multiple files supported
          </p>
        </template>
      </div>
      <input
        ref="fileInput"
        type="file"
        multiple
        class="hidden"
        accept=".pdf,.doc,.docx,.xls,.xlsx,.jpg,.jpeg,.png,.gif,.bmp,.webp,.txt,.csv,.odt,.ods"
        @change="onFileChange"
      />

      <!-- Category -->
      <div>
        <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
          Category <span class="text-red-500">*</span>
        </label>
        <Select
          v-model="categoryId"
          :options="categories"
          option-label="name"
          option-value="id"
          placeholder="Select a category..."
          class="w-full"
          size="small"
          :loading="loadingCategories"
        />
      </div>

      <!-- Policy (optional, hidden when locked to a specific policy) -->
      <div v-if="!fixedPolicyId && policies.length">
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
          placeholder="Select a policy..."
          class="w-full"
          size="small"
          show-clear
        />
      </div>

      <!-- Notes -->
      <div>
        <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
          Notes
          <span class="text-surface-400 font-normal normal-case tracking-normal ml-1"
            >(optional)</span
          >
        </label>
        <Textarea
          v-model="notes"
          rows="2"
          class="w-full"
          size="small"
          placeholder="Add a note about this document..."
          auto-resize
        />
      </div>

      <!-- Error -->
      <p v-if="errorMessage" class="text-xs text-red-500 m-0 flex items-center gap-1">
        <i class="pi pi-exclamation-circle" />
        {{ errorMessage }}
      </p>
    </div>

    <template #footer>
      <Button label="Cancel" severity="secondary" size="small" text @click="visible = false" />
      <Button
        :label="uploadButtonLabel"
        icon="pi pi-upload"
        size="small"
        :loading="uploading"
        :disabled="!canUpload || uploading"
        @click="upload"
      />
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, computed, watch } from "vue";
import Dialog from "primevue/dialog";
import Button from "primevue/button";
import Select from "primevue/select";
import Textarea from "primevue/textarea";
import { useToast } from "primevue/usetoast";
import { getClientDocumentCategories } from "@/services/documentCategoriesApi";
import { documentsApi } from "@/services/documentsApi";
import type { Policy } from "@/services/accountsApi";

// ─── Props / Emits ────────────────────────────────────────────────────────────

interface Props {
  clientCode: string;
  policies?: Policy[];
  fixedPolicyId?: number | null;
  initialFiles?: File[];
}

const props = withDefaults(defineProps<Props>(), {
  policies: () => [],
  fixedPolicyId: null,
  initialFiles: () => [],
});

const emit = defineEmits<{
  (e: "uploaded"): void;
}>();

const visible = defineModel<boolean>({ default: false });

// ─── State ────────────────────────────────────────────────────────────────────

const toast = useToast();
const fileInput = ref<HTMLInputElement | null>(null);
const selectedFiles = ref<File[]>([]);
const dragOver = ref(false);
const categoryId = ref<number | null>(null);
const policyId = ref<number | null>(null);
const notes = ref("");
const uploading = ref(false);
const uploadProgress = ref("");
const errorMessage = ref("");

const categories = ref<Array<{ id: number; name: string }>>([]);
const loadingCategories = ref(false);

// ─── Computed ─────────────────────────────────────────────────────────────────

const policyOptions = computed(() => [
  { value: null, label: "General (no policy)" },
  ...props.policies.map((p) => ({
    value: p.id,
    label: `${p.policy_number}${p.insurance_company ? " — " + p.insurance_company : ""}`,
  })),
]);

const totalSize = computed(() => selectedFiles.value.reduce((sum, f) => sum + f.size, 0));

const canUpload = computed(() => selectedFiles.value.length > 0 && !!categoryId.value);

const uploadButtonLabel = computed(() => {
  if (uploading.value && uploadProgress.value) return uploadProgress.value;
  if (selectedFiles.value.length > 1) return `Upload ${selectedFiles.value.length} Files`;
  return "Upload";
});

// ─── Lifecycle ────────────────────────────────────────────────────────────────

function addFiles(incoming: Iterable<File>) {
  const existingKeys = new Set(selectedFiles.value.map(fileKey));
  const next = [...selectedFiles.value];
  for (const file of incoming) {
    const key = fileKey(file);
    if (!existingKeys.has(key)) {
      existingKeys.add(key);
      next.push(file);
    }
  }
  selectedFiles.value = next;
  errorMessage.value = "";
}

watch(visible, async (open) => {
  if (open) {
    if (props.initialFiles?.length) {
      addFiles(props.initialFiles);
    }
    if (categories.value.length === 0) {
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
  }
});

watch(
  () => props.initialFiles,
  (files) => {
    if (visible.value && files?.length) {
      addFiles(files);
    }
  },
);

// ─── Methods ─────────────────────────────────────────────────────────────────

function fileKey(file: File): string {
  return `${file.name}:${file.size}:${file.lastModified}`;
}

function onFileChange(event: Event) {
  const input = event.target as HTMLInputElement;
  if (input.files?.length) {
    addFiles(Array.from(input.files));
    input.value = "";
  }
}

function onDrop(event: DragEvent) {
  dragOver.value = false;
  const files = event.dataTransfer?.files;
  if (files?.length) {
    addFiles(Array.from(files));
  }
}

function removeFileAt(index: number) {
  selectedFiles.value = selectedFiles.value.filter((_, idx) => idx !== index);
}

function clearFiles() {
  selectedFiles.value = [];
  if (fileInput.value) fileInput.value.value = "";
}

async function upload() {
  if (selectedFiles.value.length === 0 || !categoryId.value) return;
  errorMessage.value = "";
  uploading.value = true;

  const targetPolicyId = props.fixedPolicyId ?? policyId.value;
  const queue = [...selectedFiles.value];
  const failed: File[] = [];
  let firstError = "";
  let uploadedCount = 0;

  try {
    for (let idx = 0; idx < queue.length; idx += 1) {
      const file = queue[idx]!;
      uploadProgress.value =
        queue.length > 1 ? `Uploading ${idx + 1} of ${queue.length}...` : "Uploading...";
      try {
        const form = new FormData();
        form.append("file", file);
        form.append("document_category_id", String(categoryId.value));
        if (targetPolicyId) form.append("policy_id", String(targetPolicyId));
        if (notes.value.trim()) form.append("notes", notes.value.trim());

        await documentsApi.upload(props.clientCode, form);
        uploadedCount += 1;
      } catch (err: unknown) {
        failed.push(file);
        if (!firstError) {
          const msg = (err as { response?: { data?: { error?: string } } })?.response?.data?.error;
          firstError = msg ? `${file.name}: ${msg}` : `Failed to upload ${file.name}.`;
        }
      }
    }

    if (uploadedCount > 0) {
      toast.add({
        severity: failed.length === 0 ? "success" : "warn",
        summary: failed.length === 0 ? "Uploaded" : "Partially Uploaded",
        detail:
          failed.length === 0
            ? uploadedCount === 1
              ? "Document uploaded successfully."
              : `${uploadedCount} documents uploaded successfully.`
            : `${uploadedCount} uploaded, ${failed.length} failed.`,
        life: 4000,
      });
      emit("uploaded");
    }

    if (failed.length === 0) {
      visible.value = false;
    } else {
      selectedFiles.value = failed;
      errorMessage.value = firstError || "Some files failed to upload. Please try again.";
    }
  } finally {
    uploading.value = false;
    uploadProgress.value = "";
  }
}

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function reset() {
  selectedFiles.value = [];
  if (fileInput.value) fileInput.value.value = "";
  categoryId.value = null;
  policyId.value = null;
  notes.value = "";
  errorMessage.value = "";
  uploadProgress.value = "";
  dragOver.value = false;
}
</script>
