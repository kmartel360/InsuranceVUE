<script setup lang="ts">
import { ref, onMounted } from "vue";
import { useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import { useConfirm } from "primevue/useconfirm";
import { docWizardApi, type DocWizardTemplate } from "@/services/docWizardApi";

const router = useRouter();
const toast = useToast();
const confirm = useConfirm();

const templates = ref<DocWizardTemplate[]>([]);
const loading = ref(false);

const showUploadDialog = ref(false);
const uploading = ref(false);
const uploadFile = ref<File | null>(null);
const uploadName = ref("");
const uploadDescription = ref("");
const fileInput = ref<HTMLInputElement | null>(null);

async function load() {
  loading.value = true;
  try {
    templates.value = await docWizardApi.list();
  } finally {
    loading.value = false;
  }
}

function onFileSelected(e: Event) {
  const f = (e.target as HTMLInputElement).files?.[0];
  if (!f) return;
  uploadFile.value = f;
  if (!uploadName.value) uploadName.value = f.name.replace(/\.(docx|pdf)$/i, "");
}

async function submitUpload() {
  if (!uploadFile.value || !uploadName.value.trim()) return;
  uploading.value = true;
  try {
    await docWizardApi.upload(uploadFile.value, uploadName.value.trim(), uploadDescription.value.trim() || undefined);
    toast.add({ severity: "success", summary: "Uploaded", detail: "Template uploaded and placeholders extracted.", life: 3000 });
    showUploadDialog.value = false;
    uploadFile.value = null;
    uploadName.value = "";
    uploadDescription.value = "";
    await load();
  } catch (e: any) {
    toast.add({ severity: "error", summary: "Upload failed", detail: e?.response?.data?.error ?? "Unknown error", life: 5000 });
  } finally {
    uploading.value = false;
  }
}

function confirmDelete(t: DocWizardTemplate) {
  confirm.require({
    message: `Delete template "${t.name}"? The docx file will also be removed.`,
    header: "Delete Template",
    icon: "pi pi-trash",
    rejectProps: { label: "Cancel", severity: "secondary", outlined: true },
    acceptProps: { label: "Delete", severity: "danger" },
    accept: async () => {
      try {
        await docWizardApi.del(t.id);
        toast.add({ severity: "success", summary: "Deleted", life: 3000 });
        await load();
      } catch {
        toast.add({ severity: "error", summary: "Delete failed", life: 3000 });
      }
    },
  });
}

function formatBytes(b: number | null): string {
  if (!b) return "—";
  if (b < 1024) return `${b} B`;
  if (b < 1024 * 1024) return `${(b / 1024).toFixed(1)} KB`;
  return `${(b / 1024 / 1024).toFixed(1)} MB`;
}

onMounted(load);
</script>

<template>
  <div class="p-6 max-w-6xl mx-auto">
    <div class="flex items-start justify-between mb-6">
      <div>
        <h2 class="text-xl font-semibold text-surface-900 m-0">Doc Wizard Templates</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">Upload .docx or .pdf templates and configure wizard steps to collect fill-in data.</p>
      </div>
      <Button label="Upload Template" icon="pi pi-upload" @click="showUploadDialog = true" />
    </div>

    <div v-if="loading" class="flex justify-center py-16">
      <i class="pi pi-spin pi-spinner text-2xl text-surface-400" />
    </div>

    <DataTable v-else :value="templates" size="small" striped-rows>
      <template #empty>
        <div class="text-center py-12 text-surface-400 text-sm">
          <i class="pi pi-file-word text-4xl mb-3 block opacity-30" />
          <p class="m-0 font-medium text-surface-600">No templates yet</p>
          <p class="m-0 text-xs mt-1">Upload a .docx file to get started.</p>
        </div>
      </template>

      <Column header="Name" style="min-width: 220px">
        <template #body="{ data: t }">
          <span class="text-sm font-semibold text-surface-900">{{ t.name }}</span>
          <p v-if="t.description" class="text-xs text-surface-500 m-0 mt-0.5">{{ t.description }}</p>
        </template>
      </Column>
      <Column header="File" style="width: 220px">
        <template #body="{ data: t }">
          <span class="text-sm text-surface-700">{{ t.original_filename }}</span>
          <span class="text-xs text-surface-400 ml-2">{{ formatBytes(t.file_size) }}</span>
        </template>
      </Column>
      <Column header="Placeholders" style="width: 130px">
        <template #body="{ data: t }">
          <span class="text-sm text-surface-700">{{ t.placeholders.length }}</span>
        </template>
      </Column>
      <Column header="Wizard Steps" style="width: 130px">
        <template #body="{ data: t }">
          <span class="text-sm text-surface-700">{{ t.wizard_config.steps.length }}</span>
        </template>
      </Column>
      <Column header="Status" style="width: 100px">
        <template #body="{ data: t }">
          <Tag :value="t.is_active ? 'Active' : 'Inactive'" :severity="t.is_active ? 'success' : 'secondary'" class="text-xs" />
        </template>
      </Column>
      <Column header="" style="width: 130px" body-class="text-right">
        <template #body="{ data: t }">
          <div class="flex items-center justify-end gap-0.5">
            <Button
              icon="pi pi-play"
              text rounded size="small" severity="success"
              v-tooltip.left="'Run Wizard'"
              @click="router.push({ name: 'doc-wizard-runner', params: { templateId: t.id } })"
            />
            <Button
              icon="pi pi-pencil"
              text rounded size="small" severity="secondary"
              v-tooltip.left="'Edit / Configure Steps'"
              @click="router.push({ name: 'doc-wizard-editor', params: { templateId: t.id } })"
            />
            <Button
              icon="pi pi-trash"
              text rounded size="small" severity="danger"
              v-tooltip.left="'Delete'"
              @click="confirmDelete(t)"
            />
          </div>
        </template>
      </Column>
    </DataTable>

    <!-- Upload dialog -->
    <Dialog v-model:visible="showUploadDialog" header="Upload Template" :style="{ width: '480px' }" modal>
      <div class="flex flex-col gap-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">Template Name *</label>
          <InputText v-model="uploadName" class="w-full" placeholder="e.g. Certificate of Insurance" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">Description</label>
          <Textarea v-model="uploadDescription" rows="2" class="w-full" placeholder="Optional description" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">File (.docx or .pdf) *</label>
          <input ref="fileInput" type="file" accept=".docx,.pdf" class="hidden" @change="onFileSelected" />
          <div
            class="border border-dashed border-surface-300 rounded-lg p-4 text-center cursor-pointer hover:border-primary transition-colors"
            @click="fileInput?.click()"
          >
            <i class="pi pi-file-word text-2xl text-surface-400 block mb-1" />
            <span v-if="uploadFile" class="text-sm text-surface-700 font-semibold">{{ uploadFile.name }}</span>
            <span v-else class="text-sm text-surface-500">Click to select a .docx or .pdf file</span>
          </div>
        </div>
      </div>
      <template #footer>
        <Button label="Cancel" severity="secondary" outlined @click="showUploadDialog = false" />
        <Button
          label="Upload"
          icon="pi pi-upload"
          :loading="uploading"
          :disabled="!uploadFile || !uploadName.trim()"
          @click="submitUpload"
        />
      </template>
    </Dialog>
  </div>
</template>
