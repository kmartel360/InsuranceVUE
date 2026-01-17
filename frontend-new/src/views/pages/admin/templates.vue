<script setup>
import { ref, onMounted, computed } from 'vue'
import { getTemplates, deleteTemplate, generateDocument } from '@/services/templateApi'
import TemplateUploadDialog from '@/components/TemplateUploadDialog.vue'
import FieldMappingDialog from '@/components/FieldMappingDialog.vue'
import GenerateDocumentDialog from '@/components/GenerateDocumentDialog.vue'

const loading = ref(false)
const templates = ref([])
const showUploadDialog = ref(false)
const showFieldMappingDialog = ref(false)
const selectedTemplateId = ref(null)
const showDeleteDialog = ref(false)
const templateToDelete = ref(null)
const showGenerateDialog = ref(false)
const selectedTemplate = ref(null)

// Snackbar
const snackbar = ref(false)
const snackbarMessage = ref('')
const snackbarColor = ref('success')

// Filter
const showInactive = ref(false)
const categoryFilter = ref(null)
const searchQuery = ref('')

const headers = [
  { title: 'Name', key: 'name', sortable: true },
  { title: 'Category', key: 'category', sortable: true, width: '120px' },
  { title: 'Fields', key: 'field_count', sortable: false, width: '100px' },
  { title: 'Version', key: 'version', sortable: true, width: '100px' },
  { title: 'Uploaded', key: 'created_at', sortable: true, width: '150px' },
  { title: 'Status', key: 'is_active', sortable: true, width: '100px' },
  { title: 'Actions', key: 'actions', sortable: false, width: '200px', align: 'end' },
]

const categories = [
  { value: 'commercial', title: 'Commercial' },
  { value: 'auto', title: 'Auto' },
  { value: 'home', title: 'Home' },
  { value: 'general', title: 'General' },
]

const filteredTemplates = computed(() => {
  let result = templates.value

  // Filter by active status
  if (!showInactive.value) {
    result = result.filter(t => t.is_active)
  }

  // Filter by category
  if (categoryFilter.value) {
    result = result.filter(t => t.category === categoryFilter.value)
  }

  // Filter by search query
  if (searchQuery.value) {
    const query = searchQuery.value.toLowerCase()
    result = result.filter(t => 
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
    templates.value = response.templates || []
  }
  catch (error) {
    console.error('Failed to load templates:', error)
    showError('Failed to load templates')
  }
  finally {
    loading.value = false
  }
}

const handleUploadComplete = template => {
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

const openFieldMapping = template => {
  selectedTemplateId.value = template.id
  showFieldMappingDialog.value = true
}

const openGenerate = template => {
  selectedTemplate.value = template
  selectedTemplateId.value = template.id
  showGenerateDialog.value = true
}

const handleDocumentGenerated = document => {
  showSuccess(`Document "${document.filename}" generated successfully!`)
}

const confirmDelete = template => {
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
    console.error('Delete failed:', error)
    showError(error.response?.data?.message || 'Failed to delete template')
  }
  finally {
    loading.value = false
  }
}

const showSuccess = message => {
  snackbarMessage.value = message
  snackbarColor.value = 'success'
  snackbar.value = true
}

const showError = message => {
  snackbarMessage.value = message
  snackbarColor.value = 'error'
  snackbar.value = true
}

const formatDate = dateString => {
  if (!dateString) return 'N/A'
  const date = new Date(dateString)

  return date.toLocaleDateString('en-US', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  })
}

const getFieldCount = template => {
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
})
</script>

<template>
  <div>
    <VCard>
      <VCardTitle class="d-flex align-center justify-space-between">
        <div>
          <div class="text-h5">
            Document Templates
          </div>
          <div class="text-caption text-medium-emphasis">
            Manage .docx templates for automated document generation
          </div>
        </div>
        <VBtn
          color="primary"
          prepend-icon="ri-upload-line"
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
              prepend-inner-icon="ri-search-line"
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
              :items="categories"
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
            <VIcon>ri-file-add-line</VIcon>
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
            <VIcon>ri-settings-line</VIcon>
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
            color="error"
            @click="confirmDelete(item)"
          >
            <VIcon>ri-delete-bin-line</VIcon>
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
              ri-file-text-line
            </VIcon>
            <div class="text-h6 text-medium-emphasis mb-2">
              No templates found
            </div>
            <div class="text-body-2 text-medium-emphasis mb-4">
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

    <!-- Delete Confirmation Dialog -->
    <VDialog
      v-model="showDeleteDialog"
      max-width="500"
    >
      <VCard>
        <VCardTitle>Confirm Delete</VCardTitle>
        <VCardText>
          Are you sure you want to delete the template "{{ templateToDelete?.name }}"?
          <div class="mt-2 text-caption text-medium-emphasis">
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
