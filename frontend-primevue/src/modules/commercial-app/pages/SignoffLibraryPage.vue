<script setup lang="ts">
import { ref, onMounted } from "vue";
import { useToast } from "primevue/usetoast";
import { useConfirm } from "primevue/useconfirm";
import { commappSignoffsApi, type CommAppSignOff } from "@/services/commappSignoffsApi";

const toast = useToast();
const confirm = useConfirm();

const signoffs = ref<CommAppSignOff[]>([]);
const allCategories = ref<string[]>([]);
const loading = ref(false);

// Upload dialog
const showUpload = ref(false);
const uploading = ref(false);
const uploadFile = ref<File | null>(null);
const uploadName = ref("");
const uploadCategory = ref("");
const uploadDescription = ref("");
const fileInput = ref<HTMLInputElement | null>(null);

// Edit inline
const editingId = ref<number | null>(null);
const editName = ref("");
const editCategory = ref("");
const editDescription = ref("");

async function load() {
  loading.value = true;
  try {
    const result = await commappSignoffsApi.list(true);
    signoffs.value = result.data;
    allCategories.value = result.categories;
  } finally {
    loading.value = false;
  }
}

function onFileSelected(e: Event) {
  const f = (e.target as HTMLInputElement).files?.[0];
  if (!f) return;
  uploadFile.value = f;
  if (!uploadName.value) uploadName.value = f.name.replace(/\.(docx|pdf)$/i, "").replace(/_/g, " ");
}

async function submitUpload() {
  if (!uploadFile.value || !uploadName.value?.trim() || !uploadCategory.value?.trim()) return;
  uploading.value = true;
  try {
    await commappSignoffsApi.upload(
      uploadFile.value,
      uploadName.value.trim(),
      (uploadCategory.value ?? "").trim(),
      uploadDescription.value?.trim() || undefined,
    );
    toast.add({
      severity: "success",
      summary: "Uploaded",
      detail: "Sign-off document uploaded.",
      life: 3000,
    });
    showUpload.value = false;
    uploadFile.value = null;
    uploadName.value = "";
    uploadCategory.value = "";
    uploadDescription.value = "";
    await load();
  } catch (e: any) {
    toast.add({
      severity: "error",
      summary: "Upload failed",
      detail: e?.response?.data?.error ?? "Unknown error",
      life: 5000,
    });
  } finally {
    uploading.value = false;
  }
}

function startEdit(s: CommAppSignOff) {
  editingId.value = s.id;
  editName.value = s.name;
  editCategory.value = s.category;
  editDescription.value = s.description ?? "";
}

async function saveEdit(s: CommAppSignOff) {
  try {
    await commappSignoffsApi.update(s.id, {
      name: editName.value,
      category: editCategory.value,
      ...(editDescription.value ? { description: editDescription.value } : {}),
    });
    toast.add({ severity: "success", summary: "Saved", life: 2000 });
    editingId.value = null;
    await load();
  } catch {
    toast.add({ severity: "error", summary: "Save failed", life: 3000 });
  }
}

async function toggleActive(s: CommAppSignOff) {
  await commappSignoffsApi.update(s.id, { is_active: !s.is_active });
  await load();
}

function confirmDelete(s: CommAppSignOff) {
  confirm.require({
    message: `Delete "${s.name}"? The docx file will be removed.`,
    header: "Delete Sign-off",
    icon: "pi pi-trash",
    rejectProps: { label: "Cancel", severity: "secondary", outlined: true },
    acceptProps: { label: "Delete", severity: "danger" },
    accept: async () => {
      try {
        await commappSignoffsApi.del(s.id);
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
  return b < 1024 * 1024 ? `${(b / 1024).toFixed(1)} KB` : `${(b / 1024 / 1024).toFixed(1)} MB`;
}

onMounted(load);
</script>

<template>
  <div class="p-6 max-w-6xl mx-auto">
    <div class="flex items-start justify-between mb-6">
      <div>
        <h2 class="text-xl font-semibold text-surface-900 m-0">Sign-off Library</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">
          Upload .docx or .pdf sign-off and restriction forms for use in commercial applications.
        </p>
      </div>
      <Button label="Upload Sign-off" icon="pi pi-upload" @click="showUpload = true" />
    </div>

    <div v-if="loading" class="flex justify-center py-12">
      <i class="pi pi-spin pi-spinner text-2xl text-surface-400" />
    </div>

    <DataTable v-else :value="signoffs" size="small" striped-rows>
      <template #empty>
        <div class="text-center py-10 text-surface-400 text-sm">
          <i class="pi pi-file-word text-3xl mb-2 block opacity-30" />
          No sign-offs yet. Upload a .docx or .pdf to get started.
        </div>
      </template>

      <Column header="Name / Description" style="min-width: 260px">
        <template #body="{ data: s }">
          <div v-if="editingId === s.id" class="flex flex-col gap-1">
            <InputText v-model="editName" class="w-full" size="small" placeholder="Name" />
            <InputText
              v-model="editDescription"
              class="w-full"
              size="small"
              placeholder="Description (optional)"
            />
          </div>
          <div v-else>
            <span class="text-sm font-semibold text-surface-900">{{ s.name }}</span>
            <p v-if="s.description" class="text-xs text-surface-500 m-0 mt-0.5">
              {{ s.description }}
            </p>
          </div>
        </template>
      </Column>
      <Column header="Category" style="width: 200px">
        <template #body="{ data: s }">
          <AutoComplete
            v-if="editingId === s.id"
            v-model="editCategory"
            :suggestions="
              allCategories.filter((c) => c.toLowerCase().includes(editCategory.toLowerCase()))
            "
            class="w-full"
            size="small"
            placeholder="Category"
          />
          <Tag v-else :value="s.category" severity="secondary" class="text-xs" />
        </template>
      </Column>
      <Column header="File" style="width: 180px">
        <template #body="{ data: s }">
          <span class="text-xs text-surface-500">{{ s.original_filename }}</span>
          <span class="text-xs text-surface-400 ml-1">{{ formatBytes(s.file_size) }}</span>
        </template>
      </Column>
      <Column header="Placeholders" style="width: 110px">
        <template #body="{ data: s }">
          <span class="text-sm text-surface-700">{{ s.placeholders.length }}</span>
        </template>
      </Column>
      <Column header="Status" style="width: 90px">
        <template #body="{ data: s }">
          <Tag
            :value="s.is_active ? 'Active' : 'Inactive'"
            :severity="s.is_active ? 'success' : 'secondary'"
            class="text-xs"
          />
        </template>
      </Column>
      <Column header="" style="width: 130px" body-class="text-right">
        <template #body="{ data: s }">
          <div class="flex items-center justify-end gap-0.5">
            <template v-if="editingId === s.id">
              <Button
                icon="pi pi-check"
                text
                rounded
                size="small"
                severity="success"
                v-tooltip="'Save'"
                @click="saveEdit(s)"
              />
              <Button
                icon="pi pi-times"
                text
                rounded
                size="small"
                severity="secondary"
                v-tooltip="'Cancel'"
                @click="editingId = null"
              />
            </template>
            <template v-else>
              <Button
                icon="pi pi-pencil"
                text
                rounded
                size="small"
                severity="secondary"
                v-tooltip="'Edit'"
                @click="startEdit(s)"
              />
              <Button
                :icon="s.is_active ? 'pi pi-eye-slash' : 'pi pi-eye'"
                text
                rounded
                size="small"
                severity="secondary"
                v-tooltip="s.is_active ? 'Deactivate' : 'Activate'"
                @click="toggleActive(s)"
              />
              <Button
                icon="pi pi-trash"
                text
                rounded
                size="small"
                severity="danger"
                v-tooltip="'Delete'"
                @click="confirmDelete(s)"
              />
            </template>
          </div>
        </template>
      </Column>
    </DataTable>

    <!-- Upload dialog -->
    <Dialog
      v-model:visible="showUpload"
      header="Upload Sign-off Document"
      :style="{ width: '480px' }"
      modal
    >
      <div class="flex flex-col gap-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >Name *</label
          >
          <InputText
            v-model="uploadName"
            class="w-full"
            placeholder="e.g. Declined Crime Coverage"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >Category *</label
          >
          <AutoComplete
            v-model="uploadCategory"
            :suggestions="
              allCategories.filter((c) =>
                c.toLowerCase().includes((uploadCategory ?? '').toLowerCase()),
              )
            "
            class="w-full"
            placeholder="e.g. Coverage Declinations"
          />
          <small class="text-surface-400 text-xs"
            >Type a new category or pick an existing one.</small
          >
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >Description</label
          >
          <Textarea
            v-model="uploadDescription"
            rows="2"
            class="w-full"
            placeholder="Optional description"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >File (.docx or .pdf) *</label
          >
          <input
            ref="fileInput"
            type="file"
            accept=".docx,.pdf"
            class="hidden"
            @change="onFileSelected"
          />
          <div
            class="border border-dashed border-surface-300 rounded-lg p-4 text-center cursor-pointer hover:border-primary transition-colors"
            @click="fileInput?.click()"
          >
            <i class="pi pi-file text-2xl text-surface-400 block mb-1" />
            <span v-if="uploadFile" class="text-sm font-semibold text-surface-700">{{
              uploadFile.name
            }}</span>
            <span v-else class="text-sm text-surface-500"
              >Click to select a .docx or .pdf file</span
            >
          </div>
        </div>
      </div>
      <template #footer>
        <Button label="Cancel" severity="secondary" outlined @click="showUpload = false" />
        <Button
          label="Upload"
          icon="pi pi-upload"
          :loading="uploading"
          :disabled="!uploadFile || !uploadName?.trim() || !uploadCategory?.trim()"
          @click="submitUpload"
        />
      </template>
    </Dialog>
  </div>
</template>
