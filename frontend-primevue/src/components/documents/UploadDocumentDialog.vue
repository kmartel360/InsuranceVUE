<template>
  <Dialog
    v-model:visible="visible"
    header="Upload Document"
    :style="{ width: '480px', maxWidth: '96vw' }"
    modal
    @hide="reset"
  >
    <div class="space-y-4 pt-1">
      <!-- Drop zone -->
      <div
        class="border-2 border-dashed rounded-[2px] p-6 text-center cursor-pointer transition-colors"
        :class="
          dragOver
            ? 'border-primary bg-primary/[0.04]'
            : selectedFile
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
            selectedFile ? 'pi pi-file text-emerald-500' : 'pi pi-cloud-upload text-surface-400'
          "
        />
        <template v-if="selectedFile">
          <p class="text-sm font-semibold text-surface-900 m-0">{{ selectedFile.name }}</p>
          <p class="text-xs text-surface-500 m-0 mt-0.5">{{ formatSize(selectedFile.size) }}</p>
          <button class="text-xs text-red-500 hover:underline mt-1" @click.stop="clearFile">
            Remove
          </button>
        </template>
        <template v-else>
          <p class="text-sm text-surface-600 m-0">Click to browse or drag a file here</p>
          <p class="text-xs text-surface-400 m-0 mt-0.5">
            PDF, Word, Excel, or image &bull; Max 20 MB
          </p>
        </template>
      </div>
      <input
        ref="fileInput"
        type="file"
        class="hidden"
        accept=".pdf,.doc,.docx,.xls,.xlsx,.jpg,.jpeg,.png,.gif,.bmp,.txt"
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

      <!-- Policy (optional) -->
      <div v-if="policies.length">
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
        label="Upload"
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
}

const props = withDefaults(defineProps<Props>(), {
  policies: () => [],
});

const emit = defineEmits<{
  (e: "uploaded"): void;
}>();

const visible = defineModel<boolean>({ default: false });

// ─── State ────────────────────────────────────────────────────────────────────

const toast = useToast();
const fileInput = ref<HTMLInputElement | null>(null);
const selectedFile = ref<File | null>(null);
const dragOver = ref(false);
const categoryId = ref<number | null>(null);
const policyId = ref<number | null>(null);
const notes = ref("");
const uploading = ref(false);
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

const canUpload = computed(() => !!selectedFile.value && !!categoryId.value);

// ─── Lifecycle ────────────────────────────────────────────────────────────────

watch(visible, async (open) => {
  if (open && categories.value.length === 0) {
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
});

// ─── Methods ─────────────────────────────────────────────────────────────────

function onFileChange(event: Event) {
  const input = event.target as HTMLInputElement;
  if (input.files?.[0]) {
    selectedFile.value = input.files[0];
    errorMessage.value = "";
  }
}

function onDrop(event: DragEvent) {
  dragOver.value = false;
  const file = event.dataTransfer?.files?.[0];
  if (file) {
    selectedFile.value = file;
    errorMessage.value = "";
  }
}

function clearFile() {
  selectedFile.value = null;
  if (fileInput.value) fileInput.value.value = "";
}

async function upload() {
  if (!selectedFile.value || !categoryId.value) return;
  errorMessage.value = "";
  uploading.value = true;
  try {
    const form = new FormData();
    form.append("file", selectedFile.value);
    form.append("document_category_id", String(categoryId.value));
    if (policyId.value) form.append("policy_id", String(policyId.value));
    if (notes.value.trim()) form.append("notes", notes.value.trim());

    await documentsApi.upload(props.clientCode, form);

    toast.add({
      severity: "success",
      summary: "Uploaded",
      detail: "Document uploaded successfully.",
      life: 4000,
    });
    visible.value = false;
    emit("uploaded");
  } catch (err: unknown) {
    const msg = (err as { response?: { data?: { error?: string } } })?.response?.data?.error;
    errorMessage.value = msg ?? "Upload failed. Please try again.";
  } finally {
    uploading.value = false;
  }
}

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function reset() {
  selectedFile.value = null;
  if (fileInput.value) fileInput.value.value = "";
  categoryId.value = null;
  policyId.value = null;
  notes.value = "";
  errorMessage.value = "";
  dragOver.value = false;
}
</script>
