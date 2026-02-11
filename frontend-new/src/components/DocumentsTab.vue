<script setup>
import { ref, onMounted, computed } from 'vue'
import documentApi from '@/services/documentApi'
import DocumentUploadDialog from '@/components/DocumentUploadDialog.vue'
import EditDocumentDialog from '@/components/EditDocumentDialog.vue'
import GenerateDocumentDialog from '@/components/GenerateDocumentDialog.vue'
import DocumentMergeDialog from '@/components/DocumentMergeDialog.vue'
import ImportDocumentsDialog from '@/components/ImportDocumentsDialog.vue'

const props = defineProps({
  customerCode: {
    type: String,
    required: true,
  },
  policies: {
    type: Array,
    default: () => [],
  },
  categories: {
    type: Array,
    default: null, // null means we need to fetch, empty array means already loaded
  },
})

const documents = ref([])
const categories = ref([])
const loading = ref(false)
const showUploadDialog = ref(false)
const showDeleteDialog = ref(false)
const documentToDelete = ref(null)
const showEditDialog = ref(false)
const documentToEdit = ref(null)
const showGenerateDialog = ref(false)
const showMergeDialog = ref(false)
const showViewDialog = ref(false)
const documentToView = ref(null)
const showImportDialog = ref(false)

// Filters
const selectedCategoryFilter = ref(null)
const selectedPolicyFilter = ref(null)
const searchQuery = ref('')

// Snackbar
const snackbar = ref(false)
const snackbarMessage = ref('')
const snackbarColor = ref('success')

const headers = [
  { title: 'Policy', key: 'policy_number', sortable: true },
  { title: 'Category', key: 'category_name', sortable: true },
  { title: 'File Name', key: 'filename', sortable: true },
  { title: 'Notes', key: 'notes', sortable: false },
  { title: 'Actions', key: 'actions', sortable: false, align: 'end' },
]

const loadCategories = async () => {
  // If categories provided as prop, use them instead of fetching
  if (props.categories !== null) {
    categories.value = props.categories
    return
  }
  
  try {
    // Only load client document categories
    const data = await documentApi.getCategories('client_document')
    categories.value = data.data || []
  } catch (error) {
    console.error('Failed to load categories:', error)
    showError('Failed to load categories')
  }
}

const loadDocuments = async () => {
  loading.value = true
  try {
    const params = {}
    if (selectedCategoryFilter.value) {
      params.category_id = selectedCategoryFilter.value
    }
    if (selectedPolicyFilter.value) {
      params.policy_id = selectedPolicyFilter.value
    }

    const data = await documentApi.getClientDocuments(props.customerCode, params)
    documents.value = data.data || []
  } catch (error) {
    console.error('Failed to load documents:', error)
    showError('Failed to load documents')
  } finally {
    loading.value = false
  }
}

const handleUpload = async (formData) => {
  try {
    await documentApi.uploadDocument(props.customerCode, formData)
    showSuccess('Document uploaded successfully')
    await loadDocuments()
  } catch (error) {
    console.error('Upload failed:', error)
    showError(error.response?.data?.error || 'Upload failed')
  }
}

const onDocumentGenerated = async () => {
  showGenerateDialog.value = false
  showSuccess('Document generated successfully')
  await loadDocuments()
}

const handleMerge = async () => {
  showMergeDialog.value = false
  await loadDocuments()
}

const handleMergeSuccess = (message) => {
  showSuccess(message)
}

const handleMergeError = (message) => {
  showError(message)
}

const handleImported = async () => {
  showImportDialog.value = false
  await loadDocuments()
  showSuccess('Documents imported successfully')
}

const handleView = (document) => {
  // Open document in new tab to bypass CSP frame-src restrictions
  const viewUrl = `/api/documents/${document.id}/view`
  window.open(viewUrl, '_blank')
  
  // Old iframe approach - disabled due to CSP
  // documentToView.value = document
  // showViewDialog.value = true
}

const handleDownload = async (document) => {
  try {
    const blob = await documentApi.downloadDocument(document.id)
    
    // Create download link
    const url = window.URL.createObjectURL(blob)
    const link = window.document.createElement('a')
    link.href = url
    link.download = document.filename
    window.document.body.appendChild(link)
    link.click()
    window.document.body.removeChild(link)
    window.URL.revokeObjectURL(url)
    
    showSuccess('Document downloaded')
  } catch (error) {
    console.error('Download failed:', error)
    showError('Failed to download document')
  }
}

const viewerUrl = computed(() => {
  if (!documentToView.value) return null
  return `/api/documents/${documentToView.value.id}/view`
})

const isViewableInline = computed(() => {
  if (!documentToView.value) return false
  const mimeType = documentToView.value.mime_type?.toLowerCase() || ''
  const filename = documentToView.value.filename?.toLowerCase() || ''
  
  // Check if it's a PDF
  if (mimeType.includes('pdf') || filename.endsWith('.pdf')) {
    return 'pdf'
  }
  
  // Check if it's an image
  if (mimeType.includes('image') || /\.(jpg|jpeg|png|gif|bmp|webp|svg)$/i.test(filename)) {
    return 'image'
  }
  
  // Check if it's a Word document (now viewable via PDF conversion)
  if (mimeType.includes('wordprocessingml') || mimeType.includes('msword') || /\.(docx?|doc)$/i.test(filename)) {
    return 'docx'
  }
  
  // For other types, show download option
  return false
})

const confirmDelete = (document) => {
  documentToDelete.value = document
  showDeleteDialog.value = true
}

const handleDelete = async () => {
  if (!documentToDelete.value) return

  try {
    await documentApi.deleteDocument(documentToDelete.value.id)
    showSuccess('Document deleted successfully')
    await loadDocuments()
  } catch (error) {
    console.error('Delete failed:', error)
    showError('Failed to delete document')
  } finally {
    showDeleteDialog.value = false
    documentToDelete.value = null
  }
}

const openEditDialog = (document) => {
  documentToEdit.value = document
  showEditDialog.value = true
}

const handleUpdate = async (updateData) => {
  if (!documentToEdit.value) return

  try {
    await documentApi.updateDocument(documentToEdit.value.id, updateData)
    showSuccess('Document updated successfully')
    await loadDocuments()
    showEditDialog.value = false
    documentToEdit.value = null
  } catch (error) {
    console.error('Update failed:', error)
    showError(error.response?.data?.error || 'Failed to update document')
  }
}

const formatFileSize = (bytes) => {
  if (!bytes) return '—'
  const kb = bytes / 1024
  if (kb < 1024) {
    return `${kb.toFixed(1)} KB`
  }
  return `${(kb / 1024).toFixed(2)} MB`
}

const formatDate = (dateString) => {
  if (!dateString) return '—'
  return new Date(dateString).toLocaleDateString('en-US', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  })
}

const showSuccess = (message) => {
  snackbarMessage.value = message
  snackbarColor.value = 'success'
  snackbar.value = true
}

const showError = (message) => {
  snackbarMessage.value = message
  snackbarColor.value = 'error'
  snackbar.value = true
}

const categoryFilterOptions = computed(() => {
  return [
    { title: 'All Categories', value: null },
    ...categories.value
      .filter(c => c.is_active)
      .map(c => ({ title: c.name, value: c.id })),
  ]
})

const policyFilterOptions = computed(() => {
  return [
    { title: 'All Policies', value: null },
    { title: 'General (No Policy)', value: 'general' },
    ...props.policies.map(p => ({
      title: `${p.policy_number} - ${p.line_of_business}`,
      value: p.id,
    })),
  ]
})

const filteredDocuments = computed(() => {
  if (!searchQuery.value) {
    return documents.value
  }
  
  const query = searchQuery.value.toLowerCase()
  return documents.value.filter(doc => {
    return doc.filename?.toLowerCase().includes(query) ||
           doc.notes?.toLowerCase().includes(query) ||
           doc.category_name?.toLowerCase().includes(query) ||
           doc.policy_number?.toLowerCase().includes(query)
  })
})

onMounted(async () => {
  await Promise.all([loadCategories(), loadDocuments()])
})
</script>

<template>
  <div>
    <!-- Filters and Actions -->
    <VRow class="mb-4">
      <VCol cols="12" md="3">
        <VTextField
          v-model="searchQuery"
          label="Search documents"
          prepend-inner-icon="ri-search-line"
          clearable
          density="compact"
          placeholder="Search by filename, notes, category..."
        />
      </VCol>
      <VCol cols="12" md="3">
        <VSelect
          v-model="selectedCategoryFilter"
          label="Filter by Category"
          :items="categoryFilterOptions"
          item-title="title"
          item-value="value"
          density="compact"
          @update:model-value="loadDocuments"
        />
      </VCol>
      <VCol cols="12" md="3">
        <VSelect
          v-model="selectedPolicyFilter"
          label="Filter by Policy"
          :items="policyFilterOptions"
          item-title="title"
          item-value="value"
          density="compact"
          @update:model-value="loadDocuments"
        />
      </VCol>
      <VCol cols="12" md="3" class="d-flex gap-2 align-center">
        <VBtn
          color="primary"
          variant="tonal"
          prepend-icon="ri-file-copy-line"
          @click="showMergeDialog = true"
          :disabled="documents.length < 2"
        >
          Merge PDFs
        </VBtn>
        <VBtn
          color="secondary"
          variant="tonal"
          prepend-icon="ri-folder-open-line"
          @click="showImportDialog = true"
        >
          Import
        </VBtn>
        <VBtn
          color="primary"
          variant="tonal"
          prepend-icon="ri-upload-cloud-line"
          @click="showUploadDialog = true"
        >
          Upload
        </VBtn>
        <VBtn
          color="primary"
          variant="tonal"
          prepend-icon="ri-file-add-line"
          @click="showGenerateDialog = true"
        >
          Generate
        </VBtn>
      </VCol>
    </VRow>

    <!-- Documents Table -->
    <VCard flat>
      <VCardText>
        <VDataTable
          :headers="headers"
          :items="filteredDocuments"
          :loading="loading"
          density="comfortable"
          :items-per-page="25"
          :items-per-page-options="[10, 25, 50, 100]"
          :show-current-page="true"
        >
          <template #item.filename="{ item }">
            <div class="d-flex align-center">
              <VIcon
                :icon="getFileIcon(item.filename)"
                size="20"
                class="me-2"
              />
              <span>{{ item.filename }}</span>
            </div>
          </template>

          <template #item.category_name="{ item }">
            <VChip
              v-if="item.category_name"
              size="small"
              variant="tonal"
              color="primary"
            >
              {{ item.category_name }}
            </VChip>
            <span v-else class="text-disabled">—</span>
          </template>

          <template #item.policy_number="{ item }">
            <span v-if="item.policy_number">{{ item.policy_number }}</span>
            <VChip v-else size="small" variant="tonal">General</VChip>
          </template>

          <template #item.created_at="{ item }">
            {{ formatDate(item.created_at) }}
          </template>

          <template #item.notes="{ item }">
            <span v-if="item.notes" class="text-body-2">{{ item.notes }}</span>
            <span v-else class="text-disabled">—</span>
          </template>

          <template #item.actions="{ item }">
            <div class="d-flex gap-1">
              <VTooltip location="top">
                <template #activator="{ props }">
                  <VBtn
                    v-bind="props"
                    icon
                    size="small"
                    variant="text"
                    color="info"
                    @click="handleView(item)"
                  >
                    <VIcon icon="ri-eye-line" size="20" />
                  </VBtn>
                </template>
                <span>View</span>
              </VTooltip>

              <VTooltip location="top">
                <template #activator="{ props }">
                  <VBtn
                    v-bind="props"
                    icon
                    size="small"
                    variant="text"
                    color="primary"
                    @click="openEditDialog(item)"
                  >
                    <VIcon icon="ri-edit-line" size="20" />
                  </VBtn>
                </template>
                <span>Edit</span>
              </VTooltip>

              <VTooltip location="top">
                <template #activator="{ props }">
                  <VBtn
                    v-bind="props"
                    icon
                    size="small"
                    variant="text"
                    color="primary"
                    @click="handleDownload(item)"
                  >
                    <VIcon icon="ri-download-line" size="20" />
                  </VBtn>
                </template>
                <span>Download</span>
              </VTooltip>

              <VTooltip location="top">
                <template #activator="{ props }">
                  <VBtn
                    v-bind="props"
                    icon
                    size="small"
                    variant="text"
                    color="error"
                    @click="confirmDelete(item)"
                  >
                    <VIcon icon="ri-delete-bin-line" size="20" />
                  </VBtn>
                </template>
                <span>Delete</span>
              </VTooltip>
            </div>
          </template>

          <template #no-data>
            <div class="text-center py-8">
              <VIcon
                icon="ri-file-list-3-line"
                size="48"
                color="grey"
                class="mb-2"
              />
              <div class="text-h6 mb-1">No documents yet</div>
              <div class="text-caption text-disabled mb-4">
                Upload your first document to get started
              </div>
              <VBtn
                color="primary"
                variant="tonal"
                prepend-icon="ri-upload-cloud-line"
                @click="showUploadDialog = true"
              >
                Upload Document
              </VBtn>
            </div>
          </template>
        </VDataTable>
      </VCardText>
    </VCard>

    <!-- Upload Dialog -->
    <DocumentUploadDialog
      v-model="showUploadDialog"
      :categories="categories"
      :policies="policies"
      @upload="handleUpload"
    />

    <!-- Edit Document Dialog -->
    <EditDocumentDialog
      v-model="showEditDialog"
      :document="documentToEdit"
      :categories="categories"
      :policies="policies"
      @save="handleUpdate"
    />

    <!-- Generate Document Dialog -->
    <GenerateDocumentDialog
      v-if="showGenerateDialog"
      v-model="showGenerateDialog"
      :pre-selected-client="customerCode"
      @generated="onDocumentGenerated"
    />

    <!-- Merge Documents Dialog -->
    <DocumentMergeDialog
      v-model="showMergeDialog"
      :documents="documents"
      :client-customer-code="customerCode"
      :policies="policies"
      :category-id="selectedCategoryFilter"
      @merged="handleMerge"
      @success="handleMergeSuccess"
      @error="handleMergeError"
    />

    <!-- Import Documents Dialog -->
    <ImportDocumentsDialog
      v-model="showImportDialog"
      :customer-code="customerCode"
      :categories="categories"
      :policies="policies"
      @imported="handleImported"
    />

    <!-- View Document Dialog -->
    <VDialog
      v-model="showViewDialog"
      max-width="1200px"
      scrollable
    >
      <VCard v-if="documentToView">
        <VCardTitle class="d-flex align-center justify-space-between">
          <div class="d-flex align-items-center gap-2">
            <VIcon icon="ri-file-line" />
            <span>{{ documentToView.filename }}</span>
          </div>
          <VBtn
            icon="ri-close-line"
            variant="text"
            size="small"
            @click="showViewDialog = false"
          />
        </VCardTitle>
        
        <VDivider />
        
        <VCardText style="min-height: 600px; max-height: 80vh;" class="pa-0">
          <!-- PDF Viewer -->
          <template v-if="isViewableInline === 'pdf'">
            <iframe
              :src="viewerUrl"
              style="width: 100%; height: 600px; border: none;"
              title="Document Viewer"
            />
          </template>
          
          <!-- DOCX Viewer (converted to PDF) -->
          <template v-else-if="isViewableInline === 'docx'">
            <div class="d-flex align-center justify-center pa-2" style="background: #f5f5f5;">
              <VChip size="small" color="info" variant="tonal">
                <VIcon icon="ri-information-line" size="16" class="me-1" />
                Word document converted to PDF for viewing
              </VChip>
            </div>
            <iframe
              :src="viewerUrl"
              style="width: 100%; height: 570px; border: none;"
              title="Document Viewer"
            />
          </template>
          
          <!-- Image Viewer -->
          <template v-else-if="isViewableInline === 'image'">
            <div class="d-flex justify-center align-center pa-4" style="min-height: 600px; background: #f5f5f5;">
              <img
                :src="viewerUrl"
                :alt="documentToView.filename"
                style="max-width: 100%; max-height: 600px; object-fit: contain;"
              />
            </div>
          </template>
          
          <!-- Non-viewable files -->
          <template v-else>
            <div class="d-flex flex-column justify-center align-center pa-8" style="min-height: 600px;">
              <VIcon
                icon="ri-file-unknow-line"
                size="64"
                color="grey"
                class="mb-4"
              />
              <div class="text-h6 mb-2">Preview not available</div>
              <div class="text-body-2 text-disabled mb-6">
                This file type cannot be previewed in the browser.
              </div>
              <VBtn
                color="primary"
                prepend-icon="ri-download-line"
                @click="handleDownload(documentToView); showViewDialog = false"
              >
                Download to view
              </VBtn>
            </div>
          </template>
        </VCardText>
        
        <VDivider />
        
        <VCardActions class="d-flex justify-space-between">
          <div class="text-caption text-disabled px-2">
            <span v-if="documentToView.category_name">{{ documentToView.category_name }}</span>
            <span v-if="documentToView.category_name && documentToView.policy_number"> • </span>
            <span v-if="documentToView.policy_number">{{ documentToView.policy_number }}</span>
          </div>
          <div class="d-flex gap-2">
            <VBtn
              variant="tonal"
              prepend-icon="ri-download-line"
              @click="handleDownload(documentToView)"
            >
              Download
            </VBtn>
            <VBtn
              variant="text"
              @click="showViewDialog = false"
            >
              Close
            </VBtn>
          </div>
        </VCardActions>
      </VCard>
    </VDialog>

    <!-- Delete Confirmation Dialog -->
    <VDialog
      v-model="showDeleteDialog"
      max-width="400"
    >
      <VCard>
        <VCardTitle class="d-flex align-center">
          <VIcon icon="ri-alert-line" color="error" class="me-2" />
          Confirm Delete
        </VCardTitle>
        <VCardText>
          Are you sure you want to delete <strong>{{ documentToDelete?.filename }}</strong>?
          This action cannot be undone.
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

<script>
// File icon helper
const getFileIcon = (filename) => {
  const ext = filename.split('.').pop().toLowerCase()
  const iconMap = {
    pdf: 'ri-file-pdf-line',
    doc: 'ri-file-word-line',
    docx: 'ri-file-word-line',
    xls: 'ri-file-excel-line',
    xlsx: 'ri-file-excel-line',
    jpg: 'ri-image-line',
    jpeg: 'ri-image-line',
    png: 'ri-image-line',
    gif: 'ri-image-line',
    bmp: 'ri-image-line',
    webp: 'ri-image-line',
    txt: 'ri-file-text-line',
    csv: 'ri-file-excel-line',
  }
  return iconMap[ext] || 'ri-file-line'
}

export { getFileIcon }
</script>

<style scoped>
.cursor-pointer {
  cursor: pointer;
}
</style>
