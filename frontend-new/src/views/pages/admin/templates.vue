<script setup lang="ts">

import { ref, onMounted, computed } from 'vue'
import { getTemplates, deleteTemplate } from '@/services/templateApi'
import { getCategories } from '@/services/documentApi'
import TemplateUploadDialog from '@/components/TemplateUploadDialog.vue'
import FieldMappingDialog from '@/components/FieldMappingDialog.vue'
import GenerateDocumentDialog from '@/components/GenerateDocumentDialog.vue'

const loading = ref(false)
const templates = ref<any[]>([])
const showUploadDialog = ref(false)
const showFieldMappingDialog = ref(false)
const selectedTemplateId = ref<any>(null)
const showDeleteDialog = ref(false)
const templateToDelete = ref<any>(null)
const showGenerateDialog = ref(false)
const selectedTemplate = ref<any>(null)
const showEditDialog = ref(false)
const editingTemplate = ref<any>(null)
const editForm = ref({
  name: '',
  description: '',
  category: '',
  requires_policy: false,
  show_coverages: false,
  show_certificate_holder: false,
  show_named_insured: false,
  is_active: true
})

// Document categories from API
const categories = ref<any[]>([])
const loadingCategories = ref(false)

// Snackbar
const snackbar = ref(false)
const snackbarMessage = ref('')
const snackbarColor = ref('success')

// Filter
const showInactive = ref(false)
const categoryFilter = ref<any>(null)
const searchQuery = ref('')

const headers: any[] = [
  { title: 'Name', key: 'name', sortable: true },
  { title: 'Category', key: 'category', sortable: true, width: '120px' },
  { title: 'Fields', key: 'field_count', sortable: false, width: '100px' },
  { title: 'Version', key: 'version', sortable: true, width: '100px' },
  { title: 'Uploaded', key: 'created_at', sortable: true, width: '150px' },
  { title: 'Status', key: 'is_active', sortable: true, width: '100px' },
  { title: 'Actions', key: 'actions', sortable: false, width: '200px', align: 'end' },
]

// Computed property to format categories for v-select
const categoryOptions = computed(() => {
  const options = categories.value.map((cat: any) => ({
    value: cat.name,
    title: cat.name
  }))
  
  // When editing, ensure the current template's category is in the list
  if (editingTemplate.value && editingTemplate.value.category) {
    const hasCategory = options.some(opt => opt.value === editingTemplate.value.category)
    if (!hasCategory) {
      // Add the template's current category as an option (legacy/orphaned category)
      options.push({
        value: editingTemplate.value.category,
        title: `${editingTemplate.value.category} (legacy)`
      })
    }
  }
  
  return options
})

const filteredTemplates = computed(() => {
  let result: any[] = templates.value

  // Filter by active status
  if (!showInactive.value) {
    result = result.filter((t: any) => t.is_active)
  }

  // Filter by category
  if (categoryFilter.value) {
    result = result.filter((t: any) => t.category === categoryFilter.value)
  }

  // Filter by search query
  if (searchQuery.value) {
    const query = searchQuery.value.toLowerCase()
    result = result.filter((t: any) => 
      t.name.toLowerCase().includes(query) || 
      (t.description && t.description.toLowerCase().includes(query))
    )
  }

  return result
})

const loadTemplates = async () => {
  loading.value = true
  try {
    const response = await getTemplates({ is_active: showInactive.value ? undefined : true })
    templates.value = (response.data as any) || []
  }
  catch (error) {
    console.error('Failed to load templates:', error)
    showError('Failed to load templates')
  }
  finally {
    loading.value = false
  }
}

const loadCategories = async () => {
  loadingCategories.value = true
  try {
    const data = await getCategories()
    categories.value = (data as any) || []
  }
  catch (error) {
    console.error('Failed to load categories:', error)
    showError('Failed to load document categories')
  }
  finally {
    loadingCategories.value = false
  }
}

const handleUploadComplete = (template: any) => {
  showSuccess(`Template "${template.name}" uploaded successfully`)
  loadTemplates()
  
  // Open field mapping dialog for the new template
  selectedTemplateId.value = template.id
  showFieldMappingDialog.value = true
}

const handleFieldMappingSaved = () => {
  showSuccess('Field mappings saved successfully')
  loadTemplates()
}

const openFieldMapping = (template: any) => {
  selectedTemplateId.value = template.id
  showFieldMappingDialog.value = true
}

const openGenerate = (template: any) => {
  selectedTemplate.value = template
  selectedTemplateId.value = template.id
  showGenerateDialog.value = true
}

const handleDocumentGenerated = (document: any) => {
  showSuccess(`Document "${document.filename}" generated successfully!`)
}

const openEdit = (template: any) => {
  editingTemplate.value = template
  editForm.value = {
    name: template.name,
    description: template.description || '',
    category: template.category,
    requires_policy: template.requires_policy || false,
    show_coverages: template.show_coverages || false,
    show_certificate_holder: template.show_certificate_holder || false,
    show_named_insured: template.show_named_insured || false,
    is_active: template.is_active !== false
  }
  showEditDialog.value = true
}

const handleSaveEdit = async () => {
  if (!editingTemplate.value) return
  
  loading.value = true
  try {
    const { updateTemplate } = await import('@/services/templateApi')
    await updateTemplate(editingTemplate.value.id, editForm.value)
    showSuccess(`Template "${editForm.value.name}" updated successfully`)
    await loadTemplates()
    showEditDialog.value = false
    editingTemplate.value = null
  } catch (error) {
    const err = error as any
    console.error('Update failed:', error)
    showError(err?.response?.data?.message || 'Failed to update template')
  } finally {
    loading.value = false
  }
}

const confirmDelete = (template: any) => {
  templateToDelete.value = template
  showDeleteDialog.value = true
}

const handleDelete = async () => {
  if (!templateToDelete.value) return

  loading.value = true
  try {
    await deleteTemplate(templateToDelete.value.id)
    showSuccess(`Template "${templateToDelete.value.name}" deleted successfully`)
    await loadTemplates()
    showDeleteDialog.value = false
    templateToDelete.value = null
  }
  catch (error) {
    const err = error as any
    console.error('Delete failed:', error)
    showError(err?.response?.data?.message || 'Failed to delete template')
  }
  finally {
    loading.value = false
  }
}

const showSuccess = (message: any) => {
  snackbarMessage.value = message
  snackbarColor.value = 'success'
  snackbar.value = true
}

const showError = (message: any) => {
  snackbarMessage.value = message
  snackbarColor.value = 'error'
  snackbar.value = true
}

const formatDate = (dateString: any) => {
  if (!dateString) return 'N/A'
  const date = new Date(dateString)

  return date.toLocaleDateString('en-US', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  })
}

const getFieldCount = (template: any) => {
  try {
    const mappings = typeof template.field_mappings === 'string' 
      ? JSON.parse(template.field_mappings) 
      : template.field_mappings
    const dbFields = mappings?.database_fields?.length || 0
    const customFields = mappings?.custom_fields?.length || 0

    return dbFields + customFields
  }
  catch {
    return 0
  }
}

onMounted(() => {
  loadTemplates()
  loadCategories()
})
</script>

<template>
  <div>
    <VCard>
      <VCardTitle class="d-flex align-center justify-space-between">
        <div>
          <div class="text-headline-medium">
            Document Templates
          </div>
          <div class="text-body-small text-medium-emphasis">
            Manage .docx templates for automated document generation
          </div>
        </div>
        <VBtn
          color="primary"
          prepend-icon="lucide:upload"
          @click="showUploadDialog = true"
        >
          Upload Template
        </VBtn>
      </VCardTitle>

      <VDivider />

      <!-- Filters -->
      <VCardText>
        <VRow>
          <VCol
            cols="12"
            md="6"
          >
            <VTextField
              v-model="searchQuery"
              label="Search"
              prepend-inner-icon="lucide:search"
              placeholder="Search templates..."
              clearable
              density="compact"
            />
          </VCol>
          <VCol
            cols="12"
            md="3"
          >
            <VSelect
              v-model="categoryFilter"
              label="Category"
              :items="categoryOptions"
              placeholder="All categories"
              clearable
              density="compact"
            />
          </VCol>
          <VCol
            cols="12"
            md="3"
            class="d-flex align-center"
          >
            <VCheckbox
              v-model="showInactive"
              label="Show inactive"
              density="compact"
              hide-details
              @change="loadTemplates"
            />
          </VCol>
        </VRow>
      </VCardText>

      <!-- Data Table -->
      <VDataTable
        :headers="headers"
        :items="filteredTemplates"
        :loading="loading"
        :items-per-page="25"
        class="elevation-0"
      >
        <!-- Category -->
        <template #item.category="{ item }">
          <VChip
            size="small"
            :color="item.category === 'commercial' ? 'primary' : item.category === 'auto' ? 'info' : item.category === 'home' ? 'success' : 'default'"
          >
            {{ item.category || 'N/A' }}
          </VChip>
        </template>

        <!-- Field Count -->
        <template #item.field_count="{ item }">
          <div class="text-center">
            {{ getFieldCount(item) }}
          </div>
        </template>

        <!-- Created At -->
        <template #item.created_at="{ item }">
          {{ formatDate(item.created_at) }}
        </template>

        <!-- Status -->
        <template #item.is_active="{ item }">
          <VChip
            :color="item.is_active ? 'success' : 'default'"
            size="small"
          >
            {{ item.is_active ? 'Active' : 'Inactive' }}
          </VChip>
        </template>

        <!-- Actions -->
        <template #item.actions="{ item }">
          <VBtn
            icon
            size="small"
            variant="text"
            color="primary"
            @click="openGenerate(item)"
          >
            <VIcon>lucide:file-plus</VIcon>
            <VTooltip
              activator="parent"
              location="top"
            >
              Generate Document
            </VTooltip>
          </VBtn>
          
          <VBtn
            icon
            size="small"
            variant="text"
            @click="openFieldMapping(item)"
          >
            <VIcon>lucide:settings</VIcon>
            <VTooltip
              activator="parent"
              location="top"
            >
              Configure Fields
            </VTooltip>
          </VBtn>
          
          <VBtn
            icon
            size="small"
            variant="text"
            @click="openEdit(item)"
          >
            <VIcon>lucide:pencil</VIcon>
            <VTooltip
              activator="parent"
              location="top"
            >
              Edit Template
            </VTooltip>
          </VBtn>
          
          <VBtn
            icon
            size="small"
            variant="text"
            color="error"
            @click="confirmDelete(item)"
          >
            <VIcon>lucide:trash-2</VIcon>
            <VTooltip
              activator="parent"
              location="top"
            >
              Delete
            </VTooltip>
          </VBtn>
        </template>

        <!-- Empty State -->
        <template #no-data>
          <div class="text-center pa-8">
            <VIcon
              size="64"
              color="grey"
              class="mb-4"
            >
              lucide:file-text
            </VIcon>
            <div class="text-headline-small text-medium-emphasis mb-2">
              No templates found
            </div>
            <div class="text-body-medium text-medium-emphasis mb-4">
              Upload a .docx template to get started
            </div>
            <VBtn
              color="primary"
              @click="showUploadDialog = true"
            >
              Upload Template
            </VBtn>
          </div>
        </template>
      </VDataTable>
    </VCard>

    <!-- Upload Dialog -->
    <TemplateUploadDialog
      v-model="showUploadDialog"
      @uploaded="handleUploadComplete"
    />

    <!-- Field Mapping Dialog -->
    <FieldMappingDialog
      v-model="showFieldMappingDialog"
      :template-id="selectedTemplateId"
      @saved="handleFieldMappingSaved"
    />

    <!-- Generate Document Dialog -->
    <GenerateDocumentDialog
      v-model="showGenerateDialog"
      :template="selectedTemplate"
      @generated="handleDocumentGenerated"
    />

    <!-- Edit Template Dialog -->
    <VDialog
      v-model="showEditDialog"
      max-width="600"
    >
      <VCard>
        <VCardTitle class="d-flex justify-space-between align-center">
          <span>Edit Template</span>
          <VBtn
            icon
            variant="text"
            @click="showEditDialog = false"
          >
            <VIcon>lucide:x</VIcon>
          </VBtn>
        </VCardTitle>
        <VCardText>
          <VTextField
            v-model="editForm.name"
            label="Template Name"
            required
            class="mb-4"
          />

          <VTextarea
            v-model="editForm.description"
            label="Description"
            rows="2"
            class="mb-4"
          />

          <VSelect
            v-model="editForm.category"
            label="Category"
            :items="categoryOptions"
            :loading="loadingCategories"
            required
            class="mb-4"
          />

          <VCheckbox
            v-model="editForm.requires_policy"
            label="Requires Policy"
            hint="Enable if this template needs a policy to generate documents"
            persistent-hint
            class="mb-2"
          />

          <VDivider class="my-4" />

          <div class="text-label-large mb-3">
            <VIcon icon="lucide:file-lock" class="me-2" size="20" />
            Certificate Options
            <VChip size="x-small" class="ms-2" variant="outlined">Optional</VChip>
          </div>

          <VCheckbox
            v-model="editForm.show_certificate_holder"
            label="Show Certificate Holder"
            hint="Display certificate holder search field during generation"
            persistent-hint
            density="compact"
            class="mb-2"
          />

          <VCheckbox
            v-model="editForm.show_named_insured"
            label="Show Named Insured"
            hint="Display named insured search field during generation"
            persistent-hint
            density="compact"
            class="mb-2"
          />

          <VCheckbox
            v-model="editForm.show_coverages"
            label="Show Commercial Coverages"
            hint="Display commercial coverage details during generation (requires policy)"
            persistent-hint
            density="compact"
            class="mb-4"
          />

          <VDivider class="my-4" />

          <VCheckbox
            v-model="editForm.is_active"
            label="Active"
            hint="Inactive templates won't appear in document generation"
            persistent-hint
          />
        </VCardText>
        <VCardActions>
          <VSpacer />
          <VBtn
            variant="text"
            @click="showEditDialog = false"
          >
            Cancel
          </VBtn>
          <VBtn
            color="primary"
            :loading="loading"
            @click="handleSaveEdit"
          >
            Save Changes
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>

    <!-- Delete Confirmation Dialog -->
    <VDialog
      v-model="showDeleteDialog"
      max-width="500"
    >
      <VCard>
        <VCardTitle>Confirm Delete</VCardTitle>
        <VCardText>
          Are you sure you want to delete the template "{{ templateToDelete?.name }}"?
          <div class="mt-2 text-body-small text-medium-emphasis">
            This will deactivate the template but preserve historical generation data.
          </div>
        </VCardText>
        <VCardActions>
          <VSpacer />
          <VBtn
            variant="text"
            @click="showDeleteDialog = false"
          >
            Cancel
          </VBtn>
          <VBtn
            color="error"
            :loading="loading"
            @click="handleDelete"
          >
            Delete
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>

    <!-- Snackbar -->
    <VSnackbar
      v-model="snackbar"
      :color="snackbarColor"
      :timeout="3000"
    >
      {{ snackbarMessage }}
    </VSnackbar>
  </div>
</template>
