<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useToast } from 'primevue/usetoast'
import { templateManagementApi, type SectionTemplate } from '@/services/templateManagementApi'

const toast = useToast()

// ─── State ─────────────────────────────────────────────────────────────────────

const templates = ref<SectionTemplate[]>([])
const loading = ref(true)
const searchQuery = ref('')
const filterCategory = ref<string | null>(null)
const filterActive = ref<boolean | null>(null)
const page = ref(1)
const totalPages = ref(1)
const PER_PAGE = 9

// Upload dialog
const uploadDialog = ref(false)
const uploadName = ref('')
const uploadDescription = ref('')
const uploadCategory = ref<string>('commercial_application')
const uploadFile = ref<File | null>(null)
const uploading = ref(false)
const uploadSuccessCount = ref<number | null>(null)

// View dialog
const viewDialog = ref(false)
const viewTemplate = ref<SectionTemplate | null>(null)
const extracting = ref(false)

// Edit dialog
const editDialog = ref(false)
const editTemplate = ref<SectionTemplate | null>(null)
const editName = ref('')
const editDescription = ref('')
const editCategory = ref('')
const editActive = ref(true)
const saving = ref(false)

// Delete dialog
const deleteDialog = ref(false)
const deleteTemplate = ref<SectionTemplate | null>(null)
const deleting = ref(false)

// ─── Constants ────────────────────────────────────────────────────────────────

const categoryOptions = [
  { label: 'Commercial Application', value: 'commercial_application' },
  { label: 'Binder',                 value: 'binder'                 },
  { label: 'Certificate',            value: 'certificate'            },
  { label: 'Other',                  value: 'other'                  },
]

const statusOptions = [
  { label: 'Active',   value: true  },
  { label: 'Inactive', value: false },
]

const getCategoryLabel = (cat?: string) =>
  categoryOptions.find(o => o.value === cat)?.label ?? cat ?? '—'

// ─── Computed ─────────────────────────────────────────────────────────────────

const filteredTemplates = computed(() => {
  let list = templates.value
  if (searchQuery.value) {
    const q = searchQuery.value.toLowerCase()
    list = list.filter(t => t.name.toLowerCase().includes(q) || (t.description ?? '').toLowerCase().includes(q))
  }
  if (filterCategory.value !== null) {
    list = list.filter(t => t.category === filterCategory.value)
  }
  if (filterActive.value !== null) {
    list = list.filter(t => t.is_active === filterActive.value)
  }
  return list
})

// ─── Data loading ──────────────────────────────────────────────────────────────

let searchTimer: ReturnType<typeof setTimeout> | null = null

const debouncedLoad = () => {
  if (searchTimer) clearTimeout(searchTimer)
  searchTimer = setTimeout(loadTemplates, 300)
}

const loadTemplates = async () => {
  loading.value = true
  try {
    const res = await templateManagementApi.getTemplates({ page: page.value, per_page: PER_PAGE })
    templates.value = res.data.templates ?? []
    totalPages.value = res.data.pagination?.pages ?? 1
  } catch (err) {
    console.error('Failed to load templates', err)
    toast.add({ severity: 'error', summary: 'Load failed', detail: 'Could not fetch templates.', life: 4000 })
  } finally {
    loading.value = false
  }
}

const resetFilters = () => {
  searchQuery.value = ''
  filterCategory.value = null
  filterActive.value = null
}

// ─── Upload ───────────────────────────────────────────────────────────────────

const onFileSelect = (event: Event) => {
  const input = event.target as HTMLInputElement
  uploadFile.value = input.files?.[0] ?? null
  if (uploadFile.value && !uploadName.value) {
    uploadName.value = uploadFile.value.name.replace(/\.docx$/i, '')
  }
}

const doUpload = async () => {
  if (!uploadFile.value || !uploadName.value.trim() || !uploadCategory.value) return

  uploading.value = true
  uploadSuccessCount.value = null
  try {
    const fd = new FormData()
    fd.append('file', uploadFile.value)
    fd.append('name', uploadName.value)
    fd.append('description', uploadDescription.value)
    fd.append('category', uploadCategory.value)

    const res = await templateManagementApi.uploadTemplate(fd)
    uploadSuccessCount.value = (res.data as SectionTemplate).placeholder_count ?? 0
    toast.add({
      severity: 'success',
      summary: 'Uploaded',
      detail: `"${uploadName.value}" uploaded with ${uploadSuccessCount.value} placeholder(s).`,
      life: 4000,
    })
    closeUploadDialog()
    loadTemplates()
  } catch (err) {
    console.error('Upload failed', err)
    toast.add({ severity: 'error', summary: 'Upload failed', detail: 'Could not upload template.', life: 4000 })
  } finally {
    uploading.value = false
  }
}

const closeUploadDialog = () => {
  uploadDialog.value = false
  uploadFile.value = null
  uploadName.value = ''
  uploadDescription.value = ''
  uploadCategory.value = 'commercial_application'
  uploadSuccessCount.value = null
}

// ─── View ─────────────────────────────────────────────────────────────────────

const openView = (t: SectionTemplate) => {
  viewTemplate.value = { ...t }
  viewDialog.value = true
}

const doExtractPlaceholders = async () => {
  if (!viewTemplate.value) return
  extracting.value = true
  try {
    const res = await templateManagementApi.extractTemplatePlaceholders(viewTemplate.value.id)
    viewTemplate.value = {
      ...viewTemplate.value,
      placeholders: res.data.placeholders,
      placeholder_count: res.data.placeholders.length,
    }
    toast.add({ severity: 'success', summary: 'Done', detail: `${res.data.placeholders.length} placeholder(s) found.`, life: 3000 })
  } catch (err) {
    console.error('Extraction failed', err)
    toast.add({ severity: 'error', summary: 'Error', detail: 'Could not extract placeholders.', life: 4000 })
  } finally {
    extracting.value = false
  }
}

// ─── Edit ─────────────────────────────────────────────────────────────────────

const openEdit = (t: SectionTemplate) => {
  editTemplate.value = t
  editName.value = t.name
  editDescription.value = t.description ?? ''
  editCategory.value = t.category ?? 'commercial_application'
  editActive.value = t.is_active
  editDialog.value = true
}

const doSave = async () => {
  if (!editTemplate.value || !editName.value.trim()) return
  saving.value = true
  try {
    await templateManagementApi.updateTemplate(editTemplate.value.id, {
      name: editName.value,
      description: editDescription.value,
      category: editCategory.value,
      is_active: editActive.value,
    })
    toast.add({ severity: 'success', summary: 'Saved', detail: 'Template updated.', life: 2500 })
    editDialog.value = false
    loadTemplates()
  } catch (err) {
    console.error('Save failed', err)
    toast.add({ severity: 'error', summary: 'Error', detail: 'Could not save changes.', life: 4000 })
  } finally {
    saving.value = false
  }
}

// ─── Delete ───────────────────────────────────────────────────────────────────

const openDelete = (t: SectionTemplate) => {
  deleteTemplate.value = t
  deleteDialog.value = true
}

const doDelete = async () => {
  if (!deleteTemplate.value) return
  deleting.value = true
  try {
    await templateManagementApi.deleteTemplate(deleteTemplate.value.id)
    toast.add({ severity: 'success', summary: 'Deleted', detail: `"${deleteTemplate.value.name}" deleted.`, life: 3000 })
    deleteDialog.value = false
    loadTemplates()
  } catch (err) {
    console.error('Delete failed', err)
    toast.add({ severity: 'error', summary: 'Error', detail: 'Could not delete template.', life: 4000 })
  } finally {
    deleting.value = false
  }
}

// ─── Lifecycle ────────────────────────────────────────────────────────────────

onMounted(loadTemplates)
</script>

<template>
  <div class="space-y-5">
    <!-- Page header -->
    <div class="flex items-start justify-between gap-4">
      <div>
        <h2 class="text-xl font-semibold text-surface-900 m-0">System Templates</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">
          Upload and manage Word (.docx) templates with Jinja2 placeholders for the commercial
          application wizard
        </p>
      </div>
      <Button
        label="Upload Template"
        icon="pi pi-upload"
        size="small"
        @click="uploadDialog = true"
      />
    </div>

    <!-- Filters -->
    <div class="flex flex-wrap items-center gap-3">
      <div class="relative flex-1 min-w-48">
        <i class="pi pi-search absolute left-2.5 top-1/2 -translate-y-1/2 text-surface-400 text-xs z-10" />
        <InputText
          v-model="searchQuery"
          placeholder="Search templates..."
          class="w-full pl-8!"
          size="small"
          @input="debouncedLoad"
        />
      </div>
      <Select
        v-model="filterCategory"
        :options="categoryOptions"
        option-label="label"
        option-value="value"
        placeholder="All categories"
        show-clear
        size="small"
        class="w-44"
      />
      <Select
        v-model="filterActive"
        :options="statusOptions"
        option-label="label"
        option-value="value"
        placeholder="All statuses"
        show-clear
        size="small"
        class="w-36"
      />
      <Button label="Reset" severity="secondary" size="small" outlined @click="resetFilters" />
    </div>

    <!-- Loading -->
    <div v-if="loading" class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
      <Skeleton v-for="n in 6" :key="n" height="160px" border-radius="12px" />
    </div>

    <!-- Empty state -->
    <div v-else-if="filteredTemplates.length === 0" class="text-center py-16 text-surface-400">
      <i class="pi pi-file-word text-5xl mb-4 block opacity-40" />
      <p class="text-sm font-semibold m-0">No templates found</p>
      <p class="text-xs m-0 mt-1">Upload your first Word template to get started</p>
      <Button label="Upload Template" icon="pi pi-upload" size="small" class="mt-4" @click="uploadDialog = true" />
    </div>

    <!-- Template cards grid -->
    <div v-else class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
      <div
        v-for="tpl in filteredTemplates"
        :key="tpl.id"
        class="bg-white border border-surface-200 rounded-xl p-4 shadow-sm flex flex-col gap-3"
        :class="{ 'opacity-60': !tpl.is_active }"
      >
        <!-- Template header -->
        <div class="flex items-start gap-3">
          <div class="w-10 h-10 rounded-lg bg-primary-50 flex items-center justify-center shrink-0">
            <i class="pi pi-file-word text-primary text-lg" />
          </div>
          <div class="flex-1 min-w-0">
            <p class="text-sm font-semibold text-surface-900 m-0 truncate">{{ tpl.name }}</p>
            <p class="text-xs text-surface-500 m-0 mt-0.5 truncate">
              {{ tpl.description || 'No description' }}
            </p>
          </div>
          <Tag
            :value="tpl.is_active ? 'Active' : 'Inactive'"
            :severity="tpl.is_active ? 'success' : 'secondary'"
            class="shrink-0"
          />
        </div>

        <!-- Metadata chips -->
        <div class="flex flex-wrap gap-1.5">
          <Tag :value="getCategoryLabel(tpl.category)" severity="secondary" />
          <Tag
            :value="`${tpl.placeholder_count ?? 0} placeholder(s)`"
            severity="info"
          />
        </div>

        <!-- Actions -->
        <div class="flex items-center gap-2 mt-auto pt-2 border-t border-surface-100">
          <Button
            label="View"
            icon="pi pi-eye"
            severity="secondary"
            size="small"
            outlined
            @click="openView(tpl)"
          />
          <Button
            label="Edit"
            icon="pi pi-pencil"
            severity="secondary"
            size="small"
            outlined
            @click="openEdit(tpl)"
          />
          <Button
            icon="pi pi-trash"
            severity="danger"
            size="small"
            text
            rounded
            class="ml-auto"
            v-tooltip.top="'Delete template'"
            @click="openDelete(tpl)"
          />
        </div>
      </div>
    </div>

    <!-- Pagination -->
    <div v-if="totalPages > 1" class="flex justify-center pt-2">
      <Paginator
        v-model:first="page"
        :rows="1"
        :total-records="totalPages"
        template="PrevPageLink PageLinks NextPageLink"
        @page="loadTemplates"
      />
    </div>

    <!-- ── Upload Dialog ───────────────────────────────────────────────────── -->
    <Dialog
      v-model:visible="uploadDialog"
      header="Upload New Template"
      :style="{ width: '520px' }"
      modal
      :draggable="false"
    >
      <div class="space-y-4 pt-2">
        <!-- File input -->
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
            Word Template File (.docx) <span class="text-red-500">*</span>
          </label>
          <input
            type="file"
            accept=".docx"
            class="block w-full text-sm text-surface-700 file:mr-3 file:py-1.5 file:px-3 file:rounded file:border file:border-surface-300 file:text-xs file:font-semibold file:bg-surface-50 hover:file:bg-surface-100 cursor-pointer"
            @change="onFileSelect"
          />
        </div>

        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
            Template Name <span class="text-red-500">*</span>
          </label>
          <InputText v-model="uploadName" placeholder="e.g. Commercial Application v2" class="w-full" />
        </div>

        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Description</label>
          <Textarea v-model="uploadDescription" rows="3" class="w-full" auto-resize placeholder="Optional description" />
        </div>

        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
            Category <span class="text-red-500">*</span>
          </label>
          <Select
            v-model="uploadCategory"
            :options="categoryOptions"
            option-label="label"
            option-value="value"
            class="w-full"
          />
        </div>
      </div>

      <template #footer>
        <Button label="Cancel" severity="secondary" text @click="closeUploadDialog" />
        <Button
          label="Upload"
          icon="pi pi-upload"
          :loading="uploading"
          :disabled="!uploadFile || !uploadName.trim()"
          @click="doUpload"
        />
      </template>
    </Dialog>

    <!-- ── View Dialog ─────────────────────────────────────────────────────── -->
    <Dialog
      v-model:visible="viewDialog"
      :header="viewTemplate?.name ?? 'Template'"
      :style="{ width: '640px' }"
      modal
      :draggable="false"
    >
      <div v-if="viewTemplate" class="space-y-4 pt-2">
        <div class="grid grid-cols-2 gap-4">
          <div>
            <p class="text-xs text-surface-500 m-0">Category</p>
            <p class="text-sm font-semibold text-surface-900 m-0 mt-0.5">
              {{ getCategoryLabel(viewTemplate.category) }}
            </p>
          </div>
          <div>
            <p class="text-xs text-surface-500 m-0">Status</p>
            <Tag
              :value="viewTemplate.is_active ? 'Active' : 'Inactive'"
              :severity="viewTemplate.is_active ? 'success' : 'secondary'"
              class="mt-0.5"
            />
          </div>
        </div>

        <div v-if="viewTemplate.description">
          <p class="text-xs text-surface-500 m-0">Description</p>
          <p class="text-sm text-surface-700 m-0 mt-0.5">{{ viewTemplate.description }}</p>
        </div>

        <div>
          <div class="flex items-center justify-between mb-2">
            <p class="text-xs text-surface-500 m-0">
              Placeholders ({{ viewTemplate.placeholder_count ?? 0 }})
            </p>
            <Button
              label="Re-extract"
              icon="pi pi-sync"
              severity="secondary"
              size="small"
              text
              :loading="extracting"
              @click="doExtractPlaceholders"
            />
          </div>
          <div
            v-if="viewTemplate.placeholders?.length"
            class="flex flex-wrap gap-1.5"
          >
            <Tag
              v-for="ph in viewTemplate.placeholders.slice(0, 30)"
              :key="ph"
              :value="ph"
              severity="secondary"
            />
            <Tag
              v-if="viewTemplate.placeholders.length > 30"
              :value="`+${viewTemplate.placeholders.length - 30} more`"
              severity="secondary"
            />
          </div>
          <p v-else class="text-xs text-surface-400 m-0">
            No placeholders extracted yet. Click "Re-extract" to scan the file.
          </p>
        </div>
      </div>

      <template #footer>
        <Button label="Close" severity="secondary" @click="viewDialog = false" />
      </template>
    </Dialog>

    <!-- ── Edit Dialog ─────────────────────────────────────────────────────── -->
    <Dialog
      v-model:visible="editDialog"
      header="Edit Template"
      :style="{ width: '460px' }"
      modal
      :draggable="false"
    >
      <div class="space-y-4 pt-2">
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
            Name <span class="text-red-500">*</span>
          </label>
          <InputText v-model="editName" class="w-full" />
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Description</label>
          <Textarea v-model="editDescription" rows="3" class="w-full" auto-resize />
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Category</label>
          <Select v-model="editCategory" :options="categoryOptions" option-label="label" option-value="value" class="w-full" />
        </div>
        <div class="flex items-center gap-2">
          <ToggleSwitch v-model="editActive" inputId="edit-active" size="small" />
          <label for="edit-active" class="text-sm text-surface-700 cursor-pointer select-none">Active</label>
        </div>
      </div>

      <template #footer>
        <Button label="Cancel" severity="secondary" text @click="editDialog = false" />
        <Button label="Save" icon="pi pi-check" :loading="saving" @click="doSave" />
      </template>
    </Dialog>

    <!-- ── Delete Confirm ─────────────────────────────────────────────────── -->
    <Dialog
      v-model:visible="deleteDialog"
      header="Delete Template"
      :style="{ width: '400px' }"
      modal
      :draggable="false"
    >
      <p class="text-sm text-surface-700 m-0">
        Are you sure you want to delete
        <strong>{{ deleteTemplate?.name }}</strong>? This action cannot be undone.
      </p>
      <template #footer>
        <Button label="Cancel" severity="secondary" text @click="deleteDialog = false" />
        <Button label="Delete" icon="pi pi-trash" severity="danger" :loading="deleting" @click="doDelete" />
      </template>
    </Dialog>
  </div>
</template>
