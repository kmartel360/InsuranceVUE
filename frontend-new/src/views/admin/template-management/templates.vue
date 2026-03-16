<template>
  <VContainer fluid class="pa-6">
    <!-- Page Header -->
    <div class="d-flex align-center justify-space-between mb-6">
      <div class="d-flex align-center">
        <VBtn
          icon
          variant="text"
          @click="$router.push('/admin/template-management')"
        >
          <VIcon>lucide:arrow-left</VIcon>
        </VBtn>
        <div class="ms-3">
          <h2 class="text-headline-large mb-1">
            Template Manager
          </h2>
          <p class="text-body-medium text-medium-emphasis mb-0">
            Upload and manage Word document templates
          </p>
        </div>
      </div>

      <VBtn
        color="primary"
        prepend-icon="lucide:plus"
        @click="uploadDialog = true"
      >
        Upload Template
      </VBtn>
    </div>

    <!-- Filters -->
    <VCard class="mb-6">
      <VCardText>
        <VRow>
          <VCol cols="12" md="4">
            <VTextField
              v-model="filters.search"
              label="Search templates"
              prepend-inner-icon="lucide:search"
              clearable
              density="compact"
              @input="debouncedSearch"
            />
          </VCol>
          <VCol cols="12" md="3">
            <VSelect
              v-model="filters.category"
              :items="categoryOptions"
              label="Category"
              clearable
              density="compact"
              @update:model-value="loadTemplates"
            />
          </VCol>
          <VCol cols="12" md="3">
            <VSelect
              v-model="filters.is_active"
              :items="statusOptions"
              label="Status"
              clearable
              density="compact"
              @update:model-value="loadTemplates"
            />
          </VCol>
          <VCol cols="12" md="2">
            <VBtn
              block
              variant="outlined"
              @click="resetFilters"
            >
              Reset Filters
            </VBtn>
          </VCol>
        </VRow>
      </VCardText>
    </VCard>

    <!-- Templates Grid -->
    <VRow>
      <VCol
        v-for="template in templates"
        :key="template.id"
        cols="12"
        md="6"
        lg="4"
      >
        <VCard>
          <VCardText>
            <!-- Template Icon & Status -->
            <div class="d-flex align-center mb-3">
              <VAvatar
                size="48"
                color="primary"
                variant="tonal"
              >
                <VIcon size="24">
                  lucide:file-text
                </VIcon>
              </VAvatar>
              <VSpacer />
              <VChip
                :color="template.is_active ? 'success' : 'default'"
                size="small"
                label
              >
                {{ template.is_active ? 'Active' : 'Inactive' }}
              </VChip>
            </div>

            <!-- Template Info -->
            <h3 class="text-headline-small mb-2">
              {{ template.name }}
            </h3>
            <p class="text-body-medium text-medium-emphasis mb-3">
              {{ template.description || 'No description' }}
            </p>

            <!-- Template Stats -->
            <div class="mb-3">
              <VChip size="small" class="me-2">
                <VIcon start size="16">
                  lucide:tag
                </VIcon>
                {{ getCategoryLabel(template.category) }}
              </VChip>
              <VChip size="small">
                <VIcon start size="16">
                  lucide:code-2
                </VIcon>
                {{ template.placeholder_count || 0 }} placeholders
              </VChip>
            </div>

            <!-- Actions -->
            <div class="d-flex gap-2">
              <VBtn
                size="small"
                variant="outlined"
                prepend-icon="lucide:eye"
                @click="viewTemplate(template)"
              >
                View
              </VBtn>
              <VBtn
                size="small"
                variant="outlined"
                prepend-icon="lucide:pencil"
                @click="editTemplate(template)"
              >
                Edit
              </VBtn>
              <VBtn
                size="small"
                variant="outlined"
                color="error"
                icon="lucide:trash-2"
                @click="confirmDelete(template)"
              />
            </div>
          </VCardText>
        </VCard>
      </VCol>

      <!-- Empty State -->
      <VCol v-if="templates.length === 0" cols="12">
        <VCard>
          <VCardText class="text-center pa-12">
            <VIcon size="64" color="grey" class="mb-4">
              lucide:file-text
            </VIcon>
            <h3 class="text-headline-small mb-2">
              No templates found
            </h3>
            <p class="text-body-medium text-medium-emphasis mb-4">
              Upload your first Word template to get started
            </p>
            <VBtn
              color="primary"
              prepend-icon="lucide:plus"
              @click="uploadDialog = true"
            >
              Upload Template
            </VBtn>
          </VCardText>
        </VCard>
      </VCol>
    </VRow>

    <!-- Pagination -->
    <div v-if="pagination.pages > 1" class="d-flex justify-center mt-6">
      <VPagination
        v-model="pagination.page"
        :length="pagination.pages"
        @update:model-value="loadTemplates"
      />
    </div>

    <!-- Upload Dialog -->
    <VDialog
      v-model="uploadDialog"
      max-width="600"
      persistent
    >
      <VCard>
        <VCardTitle>
          Upload New Template
        </VCardTitle>
        <VDivider />
        <VCardText>
          <VForm ref="uploadForm">
            <VFileInput
              v-model="uploadData.file"
              label="Select Word Template"
              accept=".docx"
              prepend-icon="lucide:file-text"
              :rules="[v => !!v || 'Template file is required']"
              show-size
            />

            <VTextField
              v-model="uploadData.name"
              label="Template Name"
              :rules="[v => !!v || 'Name is required']"
            />

            <VTextarea
              v-model="uploadData.description"
              label="Description"
              rows="3"
            />

            <VSelect
              v-model="uploadData.category"
              :items="categoryOptions"
              label="Category"
              :rules="[v => !!v || 'Category is required']"
            />

            <VAlert
              v-if="uploadError"
              type="error"
              class="mt-3"
            >
              {{ uploadError }}
            </VAlert>

            <VAlert
              v-if="uploadSuccess"
              type="success"
              class="mt-3"
            >
              Template uploaded successfully! Found {{ uploadSuccess.placeholder_count }} placeholders.
            </VAlert>
          </VForm>
        </VCardText>
        <VDivider />
        <VCardActions>
          <VSpacer />
          <VBtn
            variant="text"
            @click="closeUploadDialog"
          >
            Cancel
          </VBtn>
          <VBtn
            color="primary"
            :loading="uploading"
            @click="handleUpload"
          >
            Upload
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>

    <!-- View Template Dialog -->
    <VDialog
      v-model="viewDialog"
      max-width="800"
    >
      <VCard v-if="selectedTemplate">
        <VCardTitle>
          <div class="d-flex align-center">
            <VIcon class="me-2">
              lucide:file-text
            </VIcon>
            {{ selectedTemplate.name }}
          </div>
        </VCardTitle>
        <VDivider />
        <VCardText>
          <VRow>
            <VCol cols="12" md="6">
              <div class="mb-4">
                <div class="text-body-small text-medium-emphasis">
                  Category
                </div>
                <div class="text-body-large">
                  {{ getCategoryLabel(selectedTemplate.category) }}
                </div>
              </div>
            </VCol>
            <VCol cols="12" md="6">
              <div class="mb-4">
                <div class="text-body-small text-medium-emphasis">
                  Status
                </div>
                <VChip
                  :color="selectedTemplate.is_active ? 'success' : 'default'"
                  size="small"
                >
                  {{ selectedTemplate.is_active ? 'Active' : 'Inactive' }}
                </VChip>
              </div>
            </VCol>
          </VRow>

          <div class="mb-4">
            <div class="text-body-small text-medium-emphasis mb-1">
              Description
            </div>
            <div class="text-body-large">
              {{ selectedTemplate.description || 'No description' }}
            </div>
          </div>

          <div class="mb-4">
            <div class="text-body-small text-medium-emphasis mb-2">
              Placeholders ({{ selectedTemplate.placeholder_count || 0 }})
            </div>
            <VChipGroup v-if="selectedTemplate.placeholders && selectedTemplate.placeholders.length > 0">
              <VChip
                v-for="placeholder in selectedTemplate.placeholders.slice(0, 20)"
                :key="placeholder"
                size="small"
              >
                {{ placeholder }}
              </VChip>
              <VChip
                v-if="selectedTemplate.placeholders.length > 20"
                size="small"
                variant="outlined"
              >
                +{{ selectedTemplate.placeholders.length - 20 }} more
              </VChip>
            </VChipGroup>
            <div v-else class="text-body-medium text-medium-emphasis">
              No placeholders found
            </div>
          </div>

          <VBtn
            variant="outlined"
            prepend-icon="lucide:refresh-cw"
            :loading="extracting"
            @click="extractPlaceholders(selectedTemplate)"
          >
            Re-extract Placeholders
          </VBtn>
        </VCardText>
        <VDivider />
        <VCardActions>
          <VSpacer />
          <VBtn @click="viewDialog = false">
            Close
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>

    <!-- Edit Template Dialog -->
    <VDialog
      v-model="editDialog"
      max-width="600"
    >
      <VCard v-if="selectedTemplate">
        <VCardTitle>
          Edit Template
        </VCardTitle>
        <VDivider />
        <VCardText>
          <VForm ref="editForm">
            <VTextField
              v-model="editData.name"
              label="Template Name"
              :rules="[v => !!v || 'Name is required']"
            />

            <VTextarea
              v-model="editData.description"
              label="Description"
              rows="3"
            />

            <VSelect
              v-model="editData.category"
              :items="categoryOptions"
              label="Category"
              :rules="[v => !!v || 'Category is required']"
            />

            <VSwitch
              v-model="editData.is_active"
              label="Active"
              color="success"
            />
          </VForm>
        </VCardText>
        <VDivider />
        <VCardActions>
          <VSpacer />
          <VBtn
            variant="text"
            @click="editDialog = false"
          >
            Cancel
          </VBtn>
          <VBtn
            color="primary"
            :loading="saving"
            @click="saveTemplate"
          >
            Save
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>

    <!-- Delete Confirmation Dialog -->
    <VDialog
      v-model="deleteDialog"
      max-width="400"
    >
      <VCard>
        <VCardTitle>
          Confirm Delete
        </VCardTitle>
        <VDivider />
        <VCardText>
          Are you sure you want to delete this template?
          <strong>{{ selectedTemplate?.name }}</strong>
        </VCardText>
        <VDivider />
        <VCardActions>
          <VSpacer />
          <VBtn
            variant="text"
            @click="deleteDialog = false"
          >
            Cancel
          </VBtn>
          <VBtn
            color="error"
            :loading="deleting"
            @click="deleteTemplate"
          >
            Delete
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>
  </VContainer>
</template>

<script setup lang="ts">

import { ref, onMounted } from 'vue'
import templateManagementService from '@/services/templateManagementService'

// Simple debounce utility
const debounce = (fn: (...args: any[]) => void, delay: number) => {
  let timeoutId: ReturnType<typeof setTimeout>
  return (...args: any[]) => {
    clearTimeout(timeoutId)
    timeoutId = setTimeout(() => fn(...args), delay)
  }
}

const templates = ref<any[]>([])
const pagination = ref({
  page: 1,
  per_page: 9,
  total: 0,
  pages: 1,
})

const filters = ref<Record<string, any>>({
  search: '',
  category: null,
  is_active: null,
})

const categoryOptions = [
  { title: 'Commercial Application', value: 'commercial_application' },
  { title: 'Binder', value: 'binder' },
  { title: 'Certificate', value: 'certificate' },
  { title: 'Other', value: 'other' },
]

const statusOptions = [
  { title: 'Active', value: true },
  { title: 'Inactive', value: false },
]

// Upload dialog
const uploadDialog = ref(false)
const uploadForm = ref(null)
const uploading = ref(false)
const uploadError = ref<any>(null)
const uploadSuccess = ref<any>(null)
const uploadData = ref<Record<string, any>>({
  file: null,
  name: '',
  description: '',
  category: 'commercial_application',
})

// View dialog
const viewDialog = ref(false)
const selectedTemplate = ref<any>(null)
const extracting = ref(false)

// Edit dialog
const editDialog = ref(false)
const editForm = ref(null)
const editData = ref<Record<string, any>>({})
const saving = ref(false)

// Delete dialog
const deleteDialog = ref(false)
const deleting = ref(false)

const getCategoryLabel = (category: string) => {
  const option = categoryOptions.find(opt => opt.value === category)
  return option?.title || category
}

const loadTemplates = async () => {
  try {
    const params: Record<string, any> = {
      page: pagination.value.page,
      per_page: pagination.value.per_page,
    }

    if (filters.value.category) params.category = filters.value.category
    if (filters.value.is_active !== null) params.is_active = filters.value.is_active

    const response = await templateManagementService.getTemplates(params as any)
    templates.value = (response as any).templates || []
    if ((response as any).pagination) {
      pagination.value = (response as any).pagination
    }
  }
  catch (error) {
    console.error('Failed to load templates:', error)
  }
}

const debouncedSearch = debounce(loadTemplates, 300)

const resetFilters = () => {
  filters.value = {
    search: '',
    category: null,
    is_active: null,
  }
  pagination.value.page = 1
  loadTemplates()
}

const handleUpload = async () => {
  const { valid } = await (uploadForm.value as any).validate()
  if (!valid) return

  uploading.value = true
  uploadError.value = null
  uploadSuccess.value = null

  try {
    const formData = new FormData()
    formData.append('file', uploadData.value.file[0] as File)
    formData.append('name', uploadData.value.name)
    formData.append('description', uploadData.value.description)
    formData.append('category', uploadData.value.category)

    const response = await templateManagementService.uploadTemplate(formData)
    uploadSuccess.value = response

    // Reload templates after 2 seconds
    setTimeout(() => {
      closeUploadDialog()
      loadTemplates()
    }, 2000)
  }
  catch (error) {
    console.error('Upload failed:', error)
    const err = error as any
    uploadError.value = err.response?.data?.message || 'Failed to upload template'
  }
  finally {
    uploading.value = false
  }
}

const closeUploadDialog = () => {
  uploadDialog.value = false
  uploadData.value = {
    file: null,
    name: '',
    description: '',
    category: 'commercial_application',
  }
  uploadError.value = null
  uploadSuccess.value = null
}

const viewTemplate = async (template: any) => {
  try {
    const response = await templateManagementService.getTemplate(template.id)
    selectedTemplate.value = response
    viewDialog.value = true
  }
  catch (error) {
    console.error('Failed to load template:', error)
  }
}

const extractPlaceholders = async (template: any) => {
  extracting.value = true
  try {
    const response = await templateManagementService.extractPlaceholders(template.id)
    selectedTemplate.value = {
      ...selectedTemplate.value,
      placeholders: (response as any).placeholders,
      placeholder_count: (response as any).placeholder_count,
    }
  }
  catch (error) {
    console.error('Failed to extract placeholders:', error)
  }
  finally {
    extracting.value = false
  }
}

const editTemplate = (template: any) => {
  selectedTemplate.value = template
  editData.value = {
    name: template.name,
    description: template.description,
    category: template.category,
    is_active: template.is_active,
  }
  editDialog.value = true
}

const saveTemplate = async () => {
  const { valid } = await (editForm.value as any).validate()
  if (!valid) return

  saving.value = true
  try {
    await templateManagementService.updateTemplate((selectedTemplate.value as any).id, editData.value)
    editDialog.value = false
    loadTemplates()
  }
  catch (error) {
    console.error('Failed to update template:', error)
  }
  finally {
    saving.value = false
  }
}

const confirmDelete = (template: any) => {
  selectedTemplate.value = template
  deleteDialog.value = true
}

const deleteTemplate = async () => {
  deleting.value = true
  try {
    await templateManagementService.deleteTemplate((selectedTemplate.value as any).id)
    deleteDialog.value = false
    loadTemplates()
  }
  catch (error) {
    console.error('Failed to delete template:', error)
  }
  finally {
    deleting.value = false
  }
}

onMounted(() => {
  loadTemplates()
})
</script>
